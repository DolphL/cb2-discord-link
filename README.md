# CB2 Discord Link

**English** · [Русский](README.ru.md) · [简体中文](README.zh-CN.md)

Links an **SCP: Containment Breach Multiplayer 2 (CB2)** dedicated server running the **Breach** gamemode with your Discord server. It has two parts: a script for the game server and a small Python bot.

## Features

- **Logs in Discord.** Seven categories, each one can go to its own channel: game chat, round events (roles, escapes, waves, round start and end), kills and deaths (team kills are marked), joins and leaves, admin actions, punishments, technical messages. They come as coloured blocks and are batched so the bot stays under Discord rate limits.
- **No lost logs.** While the bot is offline the game server keeps up to 3000 log lines and sends them when the link comes back.
- **Account linking.** A player types `!link` in the game chat and gets a code, then enters it with `/link` in Discord. You can give a Discord role to everyone who linked.
- **In-game admin rights from Discord roles.** Map Discord roles to levels 1 to 5. Linked players get that admin level in game (F2 opens the admin panel) while they have the role. The `admins/` files on the server are not touched. You can turn this off.
- **Moderation from Discord:** say, kick, ban (online by name, offline by SteamID64 or IP), unban, ban list, warn, give an item, set a role, spawn a wave, start or restart the round, restart the server, run a console command. Players, items and roles autocomplete from the live server.
- **The bot's status** shows the online count and whether a round is on. `/online` lists the players with their roles.
- **Three languages:** English, Russian, Simplified Chinese. Slash commands follow each user's Discord language. Bot replies, logs and in-game messages use the language you pick in the configs.
- **No extra software on the game server.** The connection is a small TCP plugin (`AngelNet.dll`, source included). The game server connects to the bot, so it does not need an open port.

## What is inside

```
bot/                        Discord bot (Python)
  bot.py                    the bot
  lang.py                   all bot texts and command names (en / ru / zh)
  config.example.toml       bot settings, copy to config.toml
  requirements.txt
  cb2-discord-link.service  systemd unit example
server/                     game server side
  AngelNet.dll              TCP plugin for server scripts (32-bit Windows DLL)
  scripts/AngelNet.as       loads AngelNet.dll and registers the Net_* functions
  Breach/discordlink.as     the integration itself (Breach gamemode)
  tools/patch_breach.py     adds the discordlink.as hooks to stock Breach files
  discordlink.cfg.example   game side settings, copy to Server/discordlink.cfg
  angelnet/src/             AngelNet source code
```

## Download

Get the latest version from [Releases](https://github.com/DolphL/cb2-discord-link/releases/latest):

- `cb2-discord-link-server.zip`: files for the game server, laid out like the `Server` folder
- `cb2-discord-link-bot.zip`: the Discord bot

Or clone the repository if you prefer git.

## Requirements

- A CB2 dedicated server with the **Breach** gamemode (the one from the server `Tools` folder). It runs on Windows, or on Linux under Wine.
- **Python 3.11 or newer** wherever the bot runs. That can be the same machine or any other one (a VPS, a home PC).
- Python 3 on the game machine, just once, to run `patch_breach.py`. You can also run it on another computer and copy the files back.

## 1. Create the Discord bot

1. Open the [Discord Developer Portal](https://discord.com/developers/applications), click **New Application** and give it a name.
2. Go to **Bot**, click **Reset Token** and copy the token. Keep it secret: anyone with the token controls the bot.
3. On the same page turn on **Server Members Intent**. The bot needs it to see member roles.
4. Go to **OAuth2 → URL Generator**. Tick the scopes `bot` and `applications.commands`. Under bot permissions tick **View Channels**, **Send Messages**, **Read Message History** and **Manage Roles** (Manage Roles is only needed for the link role).
5. Open the generated link and add the bot to your server.
6. If you use the link role, drag the bot's role in the server settings above the role it should give out.

## 2. Install the bot

### Linux (systemd)

```bash
sudo useradd -r -m -d /opt/cb2-discord-link cb2bot
sudo -u cb2bot git clone https://github.com/DolphL/cb2-discord-link /opt/cb2-discord-link/src
sudo -u cb2bot cp -r /opt/cb2-discord-link/src/bot /opt/cb2-discord-link/bot
cd /opt/cb2-discord-link/bot
sudo -u cb2bot python3 -m venv venv
sudo -u cb2bot venv/bin/pip install -r requirements.txt
sudo -u cb2bot cp config.example.toml config.toml
sudo -u cb2bot nano config.toml        # token, secret, language, time zone
sudo cp cb2-discord-link.service /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable --now cb2-discord-link
journalctl -u cb2-discord-link -f      # look for "bot is up: waiting for the game server"
```

### Windows

```bat
cd bot
py -m venv venv
venv\Scripts\pip install -r requirements.txt
copy config.example.toml config.toml
notepad config.toml
venv\Scripts\python bot.py
```

### config.toml

| Key | What it is |
|---|---|
| `discord.token` | The bot token from step 1 |
| `discord.guild_id` | Your Discord server ID (right click the server icon → Copy Server ID, needs Developer Mode). `0` means the first server the bot is in |
| `game.listen` | Address to listen on. Use `127.0.0.1` if the bot and the game server are on one machine |
| `game.port` | TCP port the game server connects to (default 7787) |
| `game.secret` | A long random string (16 characters or more). The same value goes into `token=` in `discordlink.cfg` |
| `game.allow_ips` | IPs allowed to connect, for example `["203.0.113.10"]`. Empty means any |
| `bot.lang` | Language of bot replies and logs: `en`, `ru` or `zh` |
| `bot.timezone` | Time zone for log time stamps, for example `Europe/Berlin` or `Asia/Shanghai` |

A random secret on Linux: `openssl rand -hex 24`. On Windows (PowerShell): `-join ((48..57)+(97..102) | Get-Random -Count 32 | % {[char]$_})`.

The bot keeps its data (links, log channels, levels) in `discordlink.db` next to `bot.py`.

## 3. Install on the game server

Stop the server first. Paths below are inside the `Server` folder (the one with `main_server.exe` and `server.cfg`).

1. Copy `server/AngelNet.dll` next to `main_server.exe`.
2. Copy `server/scripts/AngelNet.as` to `Server/scripts/AngelNet.as`.
3. In `server.cfg` add this line **above** the line that loads Breach:
   ```
   script scripts/AngelNet.as
   script Gamemodes/Breach/breach.as
   ```
   (Your Breach line may have another path. Keep it, just put the AngelNet line before it.)
4. Copy `server/Breach/discordlink.as` into your Breach folder (next to `breach.as`).
5. Add the hooks:
   ```
   python3 server/tools/patch_breach.py "<Server>/Gamemodes/Breach"
   ```
   It saves a `.bak-discordlink` copy of each file it changes, and running it again changes nothing. If it says some hooks were **NOT PATCHED**, your Breach is modified: add those lines by hand (see [Modified Breach](#modified-breach)).
6. Copy `server/discordlink.cfg.example` to `Server/discordlink.cfg` and fill it in:
   ```
   host=IP of the bot machine (127.0.0.1 if it is the same machine)
   port=7787
   token=the same value as [game] secret in config.toml
   lang=en
   ```
7. Start the server. In the console you should see `AngelNet plugin v1.0 loaded`, then `[Discord] bot: ...` and `[Discord] connected to the bot`.

If the bot is on another machine, open its port for the game server only. With ufw: `sudo ufw allow from <game server IP> to any port 7787 proto tcp`.

## 4. Set it up in Discord

Everything below needs the Discord **Administrator** permission. Answers are visible only to you.

| Command | What it does |
|---|---|
| `/setup logs category channel` | Sends one log category to a channel. Leave the channel empty to turn the category off. Several categories can share a channel |
| `/setup level role level` | Gives a Discord role a level from 0 to 5 (bot commands and in-game admin) |
| `/setup command command level` | Changes which level a command needs |
| `/setup link_role role` | Role for players who linked their account. Empty = none |
| `/setup game_admins enabled` | Turns in-game admin rights from Discord roles on or off (on by default) |
| `/setup show` | Shows the current settings and whether the game server is connected |

The bot sees only channels it has access to. If it can't post somewhere, it writes about it in the technical log channel.

## Commands

| Command | Default level | What it does |
|---|---|---|
| `/online` | everyone | Players on the server and their roles |
| `/link code` | everyone | Links your game account (get the code with `!link` in game) |
| `/unlink` | everyone | Unlinks it |
| `/say text` | 1 | Writes to the game chat under your Discord name |
| `/warn player reason` | 1 | Shows a warning on the player's screen and in chat |
| `/kick player [reason]` | 2 | Kicks a player |
| `/bans` | 2 | The latest 25 active bans |
| `/give player item` | 2 | Gives an item |
| `/role player role` | 2 | Sets a role, the player spawns at that role's spawn point |
| `/wave` | 2 | Spawns a reinforcement wave from spectators |
| `/round action` | 2 | Starts the round from the lobby, or restarts it |
| `/ban player minutes reason` | 3 | Bans. Online by name, offline by SteamID64 or IP. `0` minutes = permanent |
| `/unban key` | 3 | Lifts bans by SteamID64 or IP |
| `/restart` | 4 | Restarts the game server |
| `/console command` | 5 | Runs a server console command |

With a Russian or Chinese Discord client the commands show localized names (for example `/онлайн`, `/在线`); they are the same commands.

A player can be given by name (or a part of it that matches only one player), by `#number` from the player list, or by SteamID64. Admins can't kick or ban someone whose level is the same or higher.

## Levels

| Level | Name | In game |
|---|---|---|
| 0 | player | no admin rights |
| 1 | helper | admin level 1 |
| 2 | moderator | admin level 2 |
| 3 | admin | admin level 3 |
| 4 | senior admin | admin level 4 |
| 5 | owner | admin level 5 |

Members with the Discord Administrator permission are always level 5. A member gets the highest level among their roles.

How in-game rights work: when a linked player joins, the bot sends their level. The game sets it with the stock admin panel and does not save it to the `admins/` files. If the file level is higher, the file level stays. When the role is removed or the account unlinked, the player goes back to the file level.

## Languages

There are three settings, and they don't depend on each other:

- **Slash command names and descriptions** follow each user's Discord language: English by default, Russian and Simplified Chinese when the client uses them.
- **Bot replies and log texts:** `lang` in `config.toml`.
- **Game texts (logs and in-game messages):** `lang` in `discordlink.cfg`. Command replies (for example "Kicked ...") come from the game, so they use this language.

Players can type `!link`, `!привязать` or `!绑定` in the game chat.

All texts are in `bot/lang.py` and in the `Strings()` and `FillItems()` functions at the top of `discordlink.as`. To add a language, add a column there.

## Security

- **The secret is the only key.** Anyone who knows it and can reach the port can pretend to be your game server. Use a long random value and `allow_ips`, and open the port only to the game server.
- Never publish `config.toml`, `discordlink.cfg` or `discordlink.db`.
- `/console` can do anything the server console can. Give level 5 only to people you trust.
- If the bot token leaks, reset it in the Developer Portal right away.

## Modified Breach

`patch_breach.py` looks for lines from stock Breach. If your files differ, add the missing lines by hand:

| File | Where | Line |
|---|---|---|
| `breach.as` | after the last `#include` | `#include "discordlink.as"` |
| `breach.as` | after `Lobby::Create();` | `DiscordLink::Create();` |
| `players.as` | first line of `KillPlayer(Player dest, Player killer, string reason)` | `DiscordLink::OnKill(dest, killer, reason);` |
| `players.as` | first line of `SetPlayerRole(Player p, Role@ targetRole, ...)` | `DiscordLink::OnRole(p, targetRole);` |
| `players.as` | before `SetPlayerRole(p, seq.toAssign);` for a normal escape | `DiscordLink::OnEscape(p, false);` |
| `players.as` | before `SetPlayerRole(p, seq.toAssign);` for a cuffed escape | `DiscordLink::OnEscape(p, true);` |
| `players.as` | first line of `bool OnChat(Player player, string message)` | `if(DiscordLink::OnChat(player, message)) return false;` |
| `round.as` | after `Roles::Assign(connPlayers);` in round start | `DiscordLink::OnRoundStart();` |
| `round.as` | after `isRoundEnded = true;` | `DiscordLink::OnRoundEnd(categoryWon);` |
| `round.as` | in `SpawnWave()`, before the loop that spawns players | `if(assigners.size() > 0) DiscordLink::OnWave(assigners[0]);` |

Only `Create()` is required; without the other hooks the matching log lines and `!link` won't work.

## Building AngelNet.dll

The included DLL is built from `server/angelnet/src`. To build it yourself (any OS, with [Zig](https://ziglang.org/) as the C++ cross compiler):

```bash
pip install ziglang
cd server/angelnet/src
python3 -m ziglang c++ -target x86-windows-gnu -O2 -shared -std=c++20 -o AngelNet.dll AngelNet.cpp angelnet.def -lws2_32
```

The server is a 32-bit program, so the DLL must be 32-bit (`x86`). MSVC or MinGW (32-bit) work too.

## Troubleshooting

| Problem | What to check |
|---|---|
| No `AngelNet plugin v1.0 loaded` in the console | `AngelNet.dll` is not next to `main_server.exe`, or the `script scripts/AngelNet.as` line is missing |
| Breach fails to load with `Net_Open` not found | The AngelNet line in `server.cfg` is below the Breach line. Move it up |
| `[Discord] discordlink.cfg not found` | The file must be in the `Server` folder, next to `server.cfg` |
| `[Discord] lost connection to the bot: ...` again and again | The bot is not running, the host or port is wrong, or a firewall blocks the port |
| `the bot refused the connection` / `wrong secret` in the bot log | `token=` in `discordlink.cfg` and `secret` in `config.toml` differ |
| `refused a connection from ... (not in allow_ips)` | Add the game server IP to `allow_ips` |
| Slash commands don't show up | The bot was invited without `applications.commands`. Re-invite it with the link from step 1 |
| Linked players get no rights in game | Check `/setup game_admins` and `/setup level`, and that Server Members Intent is on |
| The link role is not given | The bot's role must be above that role and have Manage Roles |
| No logs in a channel | `/setup show` lists the channels. The bot needs View Channels, Send Messages and Read Message History there |

## License

Free for any use: run it, change it, share it, put it on your servers. The only thing you may not do is sell it. Credit is not required. See [LICENSE](LICENSE).
