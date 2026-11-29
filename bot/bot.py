"""CB2 Discord Link: Discord bot for an SCP: Containment Breach 2 (Breach gamemode) server.

The bot listens on a TCP port; the game server (discordlink.as + AngelNet.dll) connects to it
with a shared secret. Over that one connection:
  game -> bot: logs by category, status and online list, role and item catalogs,
               player joins, link codes, command replies;
  bot -> game: commands from Discord, admin levels from Discord roles, link notifications.

Settings: config.toml (token, port, secret, language, time zone). Log channels, role levels
and command levels are set in Discord with /setup (requires the Administrator permission).
"""
import asyncio
import logging
import secrets
import sqlite3
import time
import tomllib
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import discord
from discord import app_commands
from discord.app_commands import locale_str as _

import lang as T

HERE = Path(__file__).resolve().parent
CFG = tomllib.loads((HERE / "config.toml").read_text(encoding="utf-8"))
BOT = CFG.get("bot", {})
LANG = str(BOT.get("lang", "en")).lower()
if LANG not in T.LANGS:
    LANG = "en"
TZ = ZoneInfo(str(BOT.get("timezone", "UTC")))
GUILD_ID = int(CFG.get("discord", {}).get("guild_id", 0) or 0)

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
log = logging.getLogger("discordlink")


def tx(key: str, **kw) -> str:
    return T.text(LANG, key, **kw)


def level_name(lv: int) -> str:
    return T.pick(LANG, T.LEVEL_NAMES.get(lv, (str(lv),) * 3))


ANSI = {"r": "\x1b[31m", "g": "\x1b[32m", "y": "\x1b[33m", "b": "\x1b[34m", "m": "\x1b[35m",
        "c": "\x1b[36m", "w": "\x1b[37m", "d": "\x1b[30m", "x": "\x1b[0m", "B": "\x1b[1m"}


# ----------------------------------------------------------------- storage
class Store:
    def __init__(self, path: Path):
        self.db = sqlite3.connect(path)
        self.db.executescript("""
            CREATE TABLE IF NOT EXISTS links(discord_id INTEGER PRIMARY KEY, steamid TEXT UNIQUE NOT NULL,
                                             name TEXT, linked_at INTEGER);
            CREATE TABLE IF NOT EXISTS settings(key TEXT PRIMARY KEY, value TEXT);
            CREATE TABLE IF NOT EXISTS role_levels(role_id INTEGER PRIMARY KEY, level INTEGER NOT NULL);
        """)
        self.db.commit()

    def get(self, key, default=None):
        r = self.db.execute("SELECT value FROM settings WHERE key=?", (key,)).fetchone()
        return r[0] if r else default

    def set(self, key, value):
        if value is None:
            self.db.execute("DELETE FROM settings WHERE key=?", (key,))
        else:
            self.db.execute("INSERT INTO settings(key,value) VALUES(?,?) ON CONFLICT(key) DO UPDATE SET value=excluded.value",
                            (key, str(value)))
        self.db.commit()

    def role_levels(self) -> dict[int, int]:
        return {r: l for r, l in self.db.execute("SELECT role_id, level FROM role_levels")}

    def set_role_level(self, role_id: int, level: int):
        if level <= 0:
            self.db.execute("DELETE FROM role_levels WHERE role_id=?", (role_id,))
        else:
            self.db.execute("INSERT INTO role_levels VALUES(?,?) ON CONFLICT(role_id) DO UPDATE SET level=excluded.level",
                            (role_id, level))
        self.db.commit()

    def link(self, discord_id: int, steamid: str, name: str):
        self.db.execute("DELETE FROM links WHERE discord_id=? OR steamid=?", (discord_id, steamid))
        self.db.execute("INSERT INTO links VALUES(?,?,?,?)", (discord_id, steamid, name, int(time.time())))
        self.db.commit()

    def unlink(self, discord_id: int):
        r = self.by_discord(discord_id)
        self.db.execute("DELETE FROM links WHERE discord_id=?", (discord_id,))
        self.db.commit()
        return r

    def by_discord(self, discord_id: int):
        return self.db.execute("SELECT steamid, name FROM links WHERE discord_id=?", (discord_id,)).fetchone()

    def by_steam(self, steamid: str):
        r = self.db.execute("SELECT discord_id FROM links WHERE steamid=?", (steamid,)).fetchone()
        return r[0] if r else None


store = Store(HERE / "discordlink.db")


# ----------------------------------------------------------------- protocol
def esc(s) -> str:
    return str(s).replace("\\", "\\\\").replace("\t", "\\t").replace("\n", "\\n").replace("\r", "")


def unesc(s: str) -> str:
    out, i = [], 0
    while i < len(s):
        c = s[i]
        if c == "\\" and i + 1 < len(s):
            n = s[i + 1]
            out.append("\t" if n == "t" else "\n" if n == "n" else n)
            i += 2
        else:
            out.append(c)
            i += 1
    return "".join(out)


def to_ansi(text: str) -> str:
    """Game colour marks (byte 1 + letter) -> ANSI codes for ```ansi blocks."""
    text = text.replace("\x1b", "").replace("```", "ʼʼʼ")
    out, i = [], 0
    while i < len(text):
        if text[i] == "\x01" and i + 1 < len(text):
            out.append(ANSI.get(text[i + 1], ""))
            i += 2
        else:
            out.append(text[i])
            i += 1
    return "".join(out) + ANSI["x"]


class Game:
    """Connection to the game server (one at a time; a new one replaces the old one)."""

    def __init__(self):
        self.writer: asyncio.StreamWriter | None = None
        self.status = None          # dict: online, max, started, timer, players
        self.roles: list[tuple[str, str, str]] = []   # (index, name, group)
        self.items: list[tuple[str, str, str]] = []   # (id, name, tab)
        self.pending: dict[str, asyncio.Future] = {}
        self.codes: dict[str, tuple[str, str, float]] = {}  # code -> (steamid, name, expires)
        self.online_sids: set[str] = set()

    @property
    def up(self):
        return self.writer is not None and not self.writer.is_closing()

    def send(self, *fields):
        if not self.up:
            return False
        line = "\t".join([fields[0]] + [esc(f) for f in fields[1:]]) + "\n"
        self.writer.write(line.encode("utf-8"))
        return True

    async def command(self, actor: str, level: int, cmd: str, *args, timeout=8.0):
        if not self.up:
            return False, tx("no_server")
        cid = secrets.token_hex(4)
        fut = asyncio.get_running_loop().create_future()
        self.pending[cid] = fut
        self.send("CMD", cid, actor, str(level), cmd, *[str(a) for a in args])
        try:
            return await asyncio.wait_for(fut, timeout)
        except asyncio.TimeoutError:
            return False, tx("timeout")
        finally:
            self.pending.pop(cid, None)


game = Game()


# ----------------------------------------------------------------- slash command localizations
class Translator(app_commands.Translator):
    """English is the base; Russian and Simplified Chinese come from lang.NAMES."""

    LOCALES = {discord.Locale.russian: 1, discord.Locale.chinese: 2}

    async def translate(self, string: app_commands.locale_str, locale: discord.Locale,
                        context: app_commands.TranslationContext):
        i = self.LOCALES.get(locale)
        if i is None:
            return None
        key = string.extras.get("key")
        if not key:
            return None
        if key.startswith("log."):
            v = T.LOG_CATS.get(key[4:])
            return v[i] if v else None
        if key.startswith("cmdch."):   # "/name: description" choice in /setup command
            k = key[6:]
            n, d = T.NAMES.get("cmd." + k), T.NAMES.get("cmd." + k + ".d")
            return f"/{n[i]}: {d[i]}"[:100] if n and d else None
        v = T.NAMES.get(key)
        return v[i] if v else None


def N(key: str):
    """Base (English) text of a slash command string with its localization key."""
    return _(T.NAMES[key][0], key=key)


# ----------------------------------------------------------------- bot
intents = discord.Intents.default()
intents.members = True


class Client(discord.Client):
    async def setup_hook(self):
        await tree.set_translator(Translator())


client = Client(intents=intents)
tree = app_commands.CommandTree(client)
log_buf: dict[str, list[str]] = {k: [] for k in T.LOG_CATS}
presence_text = ""


def guild() -> discord.Guild | None:
    g = client.get_guild(GUILD_ID) if GUILD_ID else None
    return g or (client.guilds[0] if client.guilds else None)


def member_level(m) -> int:
    if not isinstance(m, discord.Member):
        return 0
    lv = 5 if m.guild_permissions.administrator else 0
    levels = store.role_levels()
    for r in m.roles:
        lv = max(lv, levels.get(r.id, 0))
    return min(lv, 5)


def need_level(cmd: str) -> int:
    v = store.get(f"cmd:{cmd}")
    return int(v) if v is not None else T.COMMANDS[cmd]


def game_admins_on() -> bool:
    return store.get("game_admins", "1") == "1"


def push_log(cat: str, text: str):
    if cat not in log_buf:
        cat = "game"
    stamp = datetime.now(TZ).strftime("%H:%M:%S")
    line = f"\x1b[30m{stamp}\x1b[0m " + to_ansi(text[:900])
    buf = log_buf[cat]
    buf.append(line)
    if len(buf) > 2000:
        del buf[:len(buf) - 2000]


warned: dict[int, float] = {}


def warn_channel(cid: int, why: str):
    """Once per 10 minutes per channel: to the bot log and to the tech log channel (if different)."""
    now = time.time()
    if warned.get(cid, 0) > now - 600:
        return
    warned[cid] = now
    log.warning("channel %s: %s", cid, why)
    tech = store.get("log:tech")
    if tech and int(tech) != cid:
        ch = client.get_channel(cid)
        name = f"#{ch.name}" if ch is not None else f"ID {cid}"
        push_log("tech", "\x01r" + tx("cant_post", ch=name, why=why) + "\x01x")


async def send_chunks(ch, lines: list[str]):
    chunk, size = [], 0
    for ln in lines:
        if size + len(ln) + 1 > 1880 and chunk:
            await ch.send("```ansi\n" + "\n".join(chunk) + "\n```")
            chunk, size = [], 0
        chunk.append(ln)
        size += len(ln) + 1
    if chunk:
        await ch.send("```ansi\n" + "\n".join(chunk) + "\n```")


async def flush_logs():
    """Every 2 seconds: lines are grouped by channel and sent as ```ansi blocks."""
    while True:
        await asyncio.sleep(2)
        by_channel: dict[int, list[str]] = {}
        for cat, lines in log_buf.items():
            if not lines:
                continue
            cid = store.get(f"log:{cat}")
            taken = lines[:]
            lines.clear()
            if cid:
                by_channel.setdefault(int(cid), []).extend(taken)
        for cid, lines in by_channel.items():   # each channel on its own: one failure does not block others
            ch = client.get_channel(cid)
            if ch is None:
                warn_channel(cid, tx("not_visible"))
                continue
            try:
                await send_chunks(ch, lines)
            except discord.Forbidden:
                warn_channel(cid, tx("no_access"))
            except Exception:
                log.exception("logs: failed to send to %s", cid)


async def update_presence():
    global presence_text
    while True:
        try:
            if game.up and game.status:
                st = game.status
                text = f"🟢 {st['online']}/{st['max']} · {tx('round_on') if st['started'] else tx('lobby')}"
            else:
                text = tx("presence_off")
            if text != presence_text:
                presence_text = text
                await client.change_presence(activity=discord.CustomActivity(name=text))
        except Exception:
            log.exception("presence")
        await asyncio.sleep(20)


async def send_perms(steamid: str):
    """Level from Discord roles -> game (0 = remove). Off when /setup game_admins is off."""
    did = store.by_steam(steamid)
    g = guild()
    level, name = 0, ""
    if did and g and game_admins_on():
        m = g.get_member(did)
        if m is None:
            try:
                m = await g.fetch_member(did)
            except discord.HTTPException:
                m = None
        if m:
            level, name = member_level(m), m.display_name
    game.send("PERMS", steamid, str(level), name)


# ----------------------------------------------------------------- TCP server for the game
async def handle_game(reader: asyncio.StreamReader, writer: asyncio.StreamWriter):
    peer = writer.get_extra_info("peername")
    ip = peer[0] if peer else "?"
    allow = CFG["game"].get("allow_ips", [])
    if allow and ip not in allow:
        log.warning("refused a connection from %s (not in allow_ips)", ip)
        writer.close()
        return
    try:
        first = await asyncio.wait_for(reader.readline(), 10)
    except (asyncio.TimeoutError, ConnectionError, ValueError):
        writer.close()
        return
    parts = first.decode("utf-8", "replace").rstrip("\r\n").split("\t")
    if len(parts) < 2 or parts[0] != "HELLO" or not secrets.compare_digest(
            unesc(parts[1]).encode("utf-8"), str(CFG["game"]["secret"]).encode("utf-8")):
        log.warning("wrong secret from %s", ip)
        writer.write(b"DENY\twrong secret\n")
        try:
            await writer.drain()
        except ConnectionError:
            pass
        writer.close()
        return

    if game.up:
        game.writer.close()
    game.writer = writer
    game.online_sids.clear()
    log.info("game server connected: %s", ip)
    writer.write(b"WELCOME\n")
    push_log("tech", "\x01g" + tx("game_up") + "\x01x")
    pinger = asyncio.create_task(ping_loop(writer))
    try:
        while True:
            raw = await reader.readline()
            if not raw:
                break
            on_game_line(raw.decode("utf-8", "replace").rstrip("\r\n"))
            await writer.drain()
    except (ConnectionError, asyncio.IncompleteReadError):
        pass
    except Exception:
        log.exception("error in the game connection")
    finally:
        pinger.cancel()
        if game.writer is writer:
            game.writer = None
            game.status = None
            push_log("tech", "\x01r" + tx("game_down") + "\x01x")
            log.info("game server disconnected")
            for f in game.pending.values():
                if not f.done():
                    f.set_result((False, tx("dropped")))
        writer.close()


async def ping_loop(writer):
    while not writer.is_closing():
        await asyncio.sleep(20)
        try:
            writer.write(b"PING\n")
            await writer.drain()
        except ConnectionError:
            return


def on_game_line(line: str):
    if not line:
        return
    f = line.split("\t")
    t, a = f[0], [unesc(x) for x in f[1:]]
    if t == "LOG" and len(a) >= 2:
        push_log(a[0], a[1])
    elif t == "STATUS" and len(a) >= 4:
        players = []
        for p in a[4:]:
            s = p.split("\x1f")
            if len(s) >= 5:
                players.append({"name": s[0], "sid": s[1], "role": s[2], "ansi": s[3], "idx": s[4]})
        try:
            game.status = {"online": int(a[0] or 0), "max": int(a[1] or 0), "started": a[2] == "1",
                           "timer": int(a[3] or 0), "players": players}
        except ValueError:
            pass
    elif t == "ROLES":
        game.roles = [tuple((x.split("\x1f") + ["", "", ""])[:3]) for x in a]
    elif t == "ITEMS":
        game.items = [tuple((x.split("\x1f") + ["", "", ""])[:3]) for x in a]
    elif t == "JOIN" and a:
        game.online_sids.add(a[0])
        if store.by_steam(a[0]):
            asyncio.create_task(send_perms(a[0]))
    elif t == "LEAVE" and a:
        game.online_sids.discard(a[0])
    elif t == "LINKCODE" and len(a) >= 3:
        now = time.time()
        for k in [k for k, v in game.codes.items() if v[2] < now]:
            del game.codes[k]
        game.codes[a[0]] = (a[1], a[2], now + 600)
    elif t == "REPLY" and len(a) >= 3:
        fut = game.pending.get(a[0])
        if fut and not fut.done():
            fut.set_result((a[1] == "1", a[2]))


# ----------------------------------------------------------------- checks and autocomplete
async def check(inter: discord.Interaction, cmd: str) -> int | None:
    lv = member_level(inter.user)
    need = need_level(cmd)
    if lv < need:
        await inter.response.send_message(tx("need_level", need=need, name=level_name(need), have=lv), ephemeral=True)
        return None
    return lv


def actor(inter: discord.Interaction) -> str:
    return f"{inter.user.display_name} (@{inter.user.name})"


async def reply(inter: discord.Interaction, ok: bool, text: str):
    mark = "✅" if ok else "❌"
    text = text.replace("```", "ʼʼʼ")
    if len(text) > 1800 or "\n" in text:
        msg = f"{mark}\n```\n{text[:1850]}\n```"
    else:
        msg = f"{mark} {discord.utils.escape_mentions(text)}"
    await inter.followup.send(msg, allowed_mentions=discord.AllowedMentions.none())


async def run(inter: discord.Interaction, key: str, cmd: str, *args):
    lv = await check(inter, key)
    if lv is None:
        return
    await inter.response.defer()
    await reply(inter, *await game.command(actor(inter), lv, cmd, *args))


async def ac_player(inter: discord.Interaction, current: str):
    cur = current.lower()
    out = []
    for p in (game.status or {}).get("players", []):
        if cur in p["name"].lower() or cur in p["sid"]:
            out.append(app_commands.Choice(name=f"{p['name']} · {p['role']}"[:100], value=p["sid"]))
    return out[:25]


async def ac_item(inter: discord.Interaction, current: str):
    cur = current.lower()
    return [app_commands.Choice(name=f"{n} ({tab})"[:100], value=i)
            for i, n, tab in game.items if cur in n.lower() or cur in tab.lower()][:25]


async def ac_role(inter: discord.Interaction, current: str):
    cur = current.lower()
    return [app_commands.Choice(name=f"{n} ({grp})"[:100], value=i)
            for i, n, grp in game.roles if cur in n.lower() or cur in grp.lower()][:25]


# ----------------------------------------------------------------- commands for everyone
@tree.command(name=N("cmd.online"), description=N("cmd.online.d"))
async def cmd_online(inter: discord.Interaction):
    if not game.up or not game.status:
        await inter.response.send_message(tx("offline"))
        return
    st = game.status
    head = tx("online") + f"{st['online']}/{st['max']} · {tx('round_on') if st['started'] else tx('lobby')}"
    lines = [f"\x1b[{30 + 'drgybmcw'.index(p['ansi']) if p['ansi'] in 'drgybmcw' else 37}m{p['name']}\x1b[0m"
             f" \x1b[30m{p['role']}\x1b[0m" for p in st["players"]]
    body = ("\n".join(lines) if lines else tx("nobody")).replace("```", "ʼʼʼ")
    await inter.response.send_message(f"**{head}**\n```ansi\n{body[:1800]}\n```")


@tree.command(name=N("cmd.link"), description=N("cmd.link.d"))
@app_commands.rename(code=N("opt.code"))
@app_commands.describe(code=N("opt.code.d"))
async def cmd_link(inter: discord.Interaction, code: str):
    rec = game.codes.pop(code.strip(), None)
    if not rec or rec[2] < time.time():
        await inter.response.send_message(tx("code_bad"), ephemeral=True)
        return
    sid, name, _x = rec
    store.link(inter.user.id, sid, name)
    await inter.response.send_message(tx("linked", name=discord.utils.escape_markdown(name), sid=sid), ephemeral=True)
    push_log("admin", f"\x01m{tx('log_link')}\x01x {actor(inter)} ↔ \x01w{name}\x01x \x01d({sid})\x01x")
    game.send("LINKED", sid, inter.user.display_name)
    await send_perms(sid)
    rid = store.get("link_role")
    if rid and isinstance(inter.user, discord.Member) and inter.guild:
        role = inter.guild.get_role(int(rid))
        if role:
            try:
                await inter.user.add_roles(role, reason="CB2 Discord Link: account linked")
            except discord.HTTPException:
                log.warning("could not give the link role (check the bot's role position and Manage Roles)")


@tree.command(name=N("cmd.unlink"), description=N("cmd.unlink.d"))
async def cmd_unlink(inter: discord.Interaction):
    r = store.unlink(inter.user.id)
    if not r:
        await inter.response.send_message(tx("not_linked"), ephemeral=True)
        return
    game.send("PERMS", r[0], "0", "")
    await inter.response.send_message(tx("unlinked", name=discord.utils.escape_markdown(r[1] or r[0])), ephemeral=True)
    push_log("admin", f"\x01m{tx('log_unlink')}\x01x {actor(inter)} ↔ {r[1]} \x01d({r[0]})\x01x")
    rid = store.get("link_role")
    if rid and isinstance(inter.user, discord.Member) and inter.guild:
        role = inter.guild.get_role(int(rid))
        if role:
            try:
                await inter.user.remove_roles(role, reason="CB2 Discord Link: account unlinked")
            except discord.HTTPException:
                pass


# ----------------------------------------------------------------- staff commands
@tree.command(name=N("cmd.say"), description=N("cmd.say.d"))
@app_commands.rename(text=N("opt.text"))
@app_commands.describe(text=N("opt.text.d"))
async def cmd_say(inter: discord.Interaction, text: app_commands.Range[str, 1, 200]):
    lv = await check(inter, "say")
    if lv is None:
        return
    await inter.response.defer()
    await reply(inter, *await game.command(inter.user.display_name, lv, "say", text))


@tree.command(name=N("cmd.kick"), description=N("cmd.kick.d"))
@app_commands.rename(player=N("opt.player"), reason=N("opt.reason"))
@app_commands.describe(player=N("opt.player.d"), reason=N("opt.reason.d"))
@app_commands.autocomplete(player=ac_player)
async def cmd_kick(inter: discord.Interaction, player: str, reason: str = ""):
    await run(inter, "kick", "kick", player, reason)


@tree.command(name=N("cmd.ban"), description=N("cmd.ban.d"))
@app_commands.rename(player=N("opt.player"), minutes=N("opt.minutes"), reason=N("opt.reason"))
@app_commands.describe(player=N("opt.player_ban.d"), minutes=N("opt.minutes.d"), reason=N("opt.reason.d"))
@app_commands.autocomplete(player=ac_player)
async def cmd_ban(inter: discord.Interaction, player: str, minutes: app_commands.Range[int, 0, 5256000], reason: str):
    await run(inter, "ban", "ban", player, minutes, reason)


@tree.command(name=N("cmd.unban"), description=N("cmd.unban.d"))
@app_commands.rename(key=N("opt.key"))
@app_commands.describe(key=N("opt.key.d"))
async def cmd_unban(inter: discord.Interaction, key: str):
    await run(inter, "unban", "unban", key)


@tree.command(name=N("cmd.bans"), description=N("cmd.bans.d"))
async def cmd_bans(inter: discord.Interaction):
    await run(inter, "bans", "bans")


@tree.command(name=N("cmd.warn"), description=N("cmd.warn.d"))
@app_commands.rename(player=N("opt.player"), reason=N("opt.reason"))
@app_commands.describe(player=N("opt.player.d"), reason=N("opt.reason.d"))
@app_commands.autocomplete(player=ac_player)
async def cmd_warn(inter: discord.Interaction, player: str, reason: str):
    await run(inter, "warn", "warn", player, reason)


@tree.command(name=N("cmd.give"), description=N("cmd.give.d"))
@app_commands.rename(player=N("opt.player"), item=N("opt.item"))
@app_commands.describe(player=N("opt.player.d"), item=N("opt.item.d"))
@app_commands.autocomplete(player=ac_player, item=ac_item)
async def cmd_give(inter: discord.Interaction, player: str, item: str):
    await run(inter, "give", "give", player, item)


@tree.command(name=N("cmd.role"), description=N("cmd.role.d"))
@app_commands.rename(player=N("opt.player"), role=N("opt.role"))
@app_commands.describe(player=N("opt.player.d"), role=N("opt.role.d"))
@app_commands.autocomplete(player=ac_player, role=ac_role)
async def cmd_role(inter: discord.Interaction, player: str, role: str):
    await run(inter, "role", "role", player, role)


@tree.command(name=N("cmd.wave"), description=N("cmd.wave.d"))
async def cmd_wave(inter: discord.Interaction):
    await run(inter, "wave", "wave")


@tree.command(name=N("cmd.round"), description=N("cmd.round.d"))
@app_commands.rename(action=N("opt.action"))
@app_commands.describe(action=N("opt.action.d"))
@app_commands.choices(action=[
    app_commands.Choice(name=N("ch.start"), value="start"),
    app_commands.Choice(name=N("ch.restart"), value="restart"),
])
async def cmd_round(inter: discord.Interaction, action: app_commands.Choice[str]):
    await run(inter, "round", "round", action.value)


@tree.command(name=N("cmd.restart"), description=N("cmd.restart.d"))
async def cmd_restart(inter: discord.Interaction):
    await run(inter, "restart", "restart")


@tree.command(name=N("cmd.console"), description=N("cmd.console.d"))
@app_commands.rename(command=N("opt.command"))
@app_commands.describe(command=N("opt.command.d"))
async def cmd_console(inter: discord.Interaction, command: str):
    await run(inter, "console", "console", command)


# ----------------------------------------------------------------- /setup
setup = app_commands.Group(name=N("cmd.setup"), description=N("cmd.setup.d"),
                           default_permissions=discord.Permissions(administrator=True), guild_only=True)


def is_admin(inter: discord.Interaction) -> bool:
    return isinstance(inter.user, discord.Member) and inter.user.guild_permissions.administrator


async def deny_not_admin(inter: discord.Interaction) -> bool:
    if is_admin(inter):
        return False
    await inter.response.send_message(tx("need_level", need=5, name=level_name(5), have=member_level(inter.user)),
                                      ephemeral=True)
    return True


async def resend_all_perms():
    for sid in list(game.online_sids):
        if store.by_steam(sid):
            await send_perms(sid)


@setup.command(name=N("cmd.logs"), description=N("cmd.logs.d"))
@app_commands.rename(category=N("opt.category"), channel=N("opt.channel"))
@app_commands.describe(category=N("opt.category.d"), channel=N("opt.channel.d"))
@app_commands.choices(category=[app_commands.Choice(name=_(v[0], key="log." + k), value=k) for k, v in T.LOG_CATS.items()])
async def set_logs(inter: discord.Interaction, category: app_commands.Choice[str], channel: discord.TextChannel | None = None):
    if await deny_not_admin(inter):
        return
    store.set(f"log:{category.value}", channel.id if channel else None)
    cat = T.pick(LANG, T.LOG_CATS[category.value])
    await inter.response.send_message(tx("logs_set", cat=cat, ch=channel.mention if channel else tx("off")), ephemeral=True)


@setup.command(name=N("cmd.level"), description=N("cmd.level.d"))
@app_commands.rename(role=N("opt.drole"), level=N("opt.level"))
@app_commands.describe(role=N("opt.drole.d"), level=N("opt.level.d"))
async def set_level(inter: discord.Interaction, role: discord.Role, level: app_commands.Range[int, 0, 5]):
    if await deny_not_admin(inter):
        return
    store.set_role_level(role.id, level)
    await inter.response.send_message(tx("level_set", role=role.mention, lv=level, name=level_name(level)), ephemeral=True,
                                      allowed_mentions=discord.AllowedMentions.none())
    for m in role.members:
        r = store.by_discord(m.id)
        if r:
            await send_perms(r[0])


@setup.command(name=N("cmd.command"), description=N("cmd.command.d"))
@app_commands.rename(command=N("opt.command"), level=N("opt.level"))
@app_commands.describe(command=N("opt.command.d"), level=N("opt.level.d"))
@app_commands.choices(command=[app_commands.Choice(name=_(f"/{T.NAMES['cmd.' + k][0]}: {T.NAMES['cmd.' + k + '.d'][0]}"[:100],
                                                          key="cmdch." + k), value=k) for k in T.COMMANDS])
async def set_cmd(inter: discord.Interaction, command: app_commands.Choice[str], level: app_commands.Range[int, 0, 5]):
    if await deny_not_admin(inter):
        return
    store.set(f"cmd:{command.value}", level)
    await inter.response.send_message(tx("cmd_set", cmd=T.pick(LANG, T.NAMES["cmd." + command.value]), lv=level), ephemeral=True)


@setup.command(name=N("cmd.link_role"), description=N("cmd.link_role.d"))
@app_commands.rename(role=N("opt.drole"))
@app_commands.describe(role=N("opt.drole.d"))
async def set_link_role(inter: discord.Interaction, role: discord.Role | None = None):
    if await deny_not_admin(inter):
        return
    store.set("link_role", role.id if role else None)
    await inter.response.send_message(tx("link_role_set", role=role.mention if role else tx("not_given")), ephemeral=True,
                                      allowed_mentions=discord.AllowedMentions.none())


@setup.command(name=N("cmd.game_admins"), description=N("cmd.game_admins.d"))
@app_commands.rename(enabled=N("opt.enabled"))
@app_commands.describe(enabled=N("opt.enabled.d"))
async def set_game_admins(inter: discord.Interaction, enabled: bool):
    if await deny_not_admin(inter):
        return
    store.set("game_admins", "1" if enabled else "0")
    await inter.response.send_message(tx("game_admins_set", v=tx("on") if enabled else tx("off")), ephemeral=True)
    await resend_all_perms()


@setup.command(name=N("cmd.show"), description=N("cmd.show.d"))
async def set_show(inter: discord.Interaction):
    if await deny_not_admin(inter):
        return
    lines = [tx("show_logs")]
    for k, v in T.LOG_CATS.items():
        cid = store.get(f"log:{k}")
        lines.append(f"• {T.pick(LANG, v)}: {f'<#{cid}>' if cid else '—'}")
    lines.append(tx("show_levels"))
    lv = store.role_levels()
    lines += [f"• <@&{r}> → {l} ({level_name(l)})" for r, l in sorted(lv.items(), key=lambda x: -x[1])] \
        or ["• " + tx("show_no_levels")]
    lines.append(tx("show_cmds") + ": " + ", ".join(f"/{T.pick(LANG, T.NAMES['cmd.' + k])} ≥{need_level(k)}" for k in T.COMMANDS))
    rid = store.get("link_role")
    lines.append(tx("show_link_role") + f": {f'<@&{rid}>' if rid else '—'}")
    lines.append(tx("show_game_admins") + ": " + (tx("on") if game_admins_on() else tx("off")))
    lines.append(tx("show_server") + ": " + (tx("up") if game.up else tx("down")))
    await inter.response.send_message("\n".join(lines), ephemeral=True, allowed_mentions=discord.AllowedMentions.none())


tree.add_command(setup)


# ----------------------------------------------------------------- Discord events
@client.event
async def on_member_update(before: discord.Member, after: discord.Member):
    if before.roles == after.roles and before.guild_permissions == after.guild_permissions:
        return
    r = store.by_discord(after.id)
    if r:
        await send_perms(r[0])


@client.event
async def on_member_remove(m: discord.Member):
    r = store.by_discord(m.id)
    if r:
        game.send("PERMS", r[0], "0", "")


started = False


async def sync_guild(g: discord.Guild):
    if GUILD_ID and g.id != GUILD_ID:
        return
    try:
        tree.copy_global_to(guild=g)
        await tree.sync(guild=g)
        log.info("commands registered on %s", g.name)
    except discord.HTTPException:
        log.exception("could not register commands on %s", g.name)


@client.event
async def on_guild_join(g: discord.Guild):
    await sync_guild(g)


@client.event
async def on_ready():
    global started
    log.info("logged in as %s, guilds: %d", client.user, len(client.guilds))
    if started:
        return
    started = True
    # commands go to each guild (they show up at once); nothing is registered globally
    for g in client.guilds:
        await sync_guild(g)
    port = int(CFG["game"]["port"])
    server = await asyncio.start_server(handle_game, CFG["game"].get("listen", "0.0.0.0"), port, limit=1 << 20)
    log.info("bot is up: waiting for the game server on port %d", port)
    asyncio.create_task(flush_logs())
    asyncio.create_task(update_presence())
    asyncio.create_task(server.serve_forever())


def check_config():
    secret = str(CFG.get("game", {}).get("secret", ""))
    if len(secret) < 16 or secret.startswith("CHANGE_ME"):
        raise SystemExit("config.toml: set [game] secret to a random string of 16+ characters "
                         "(the same as token= in discordlink.cfg on the game server)")
    if not str(CFG.get("discord", {}).get("token", "")) or "PASTE" in str(CFG["discord"]["token"]):
        raise SystemExit("config.toml: set [discord] token")


if __name__ == "__main__":
    check_config()
    client.run(CFG["discord"]["token"], log_handler=None)
