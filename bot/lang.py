"""CB2 Discord Link: bot texts in English, Russian and Simplified Chinese.

TEXT    — replies and log lines of the bot, by key. The language is [bot] lang in config.toml.
NAMES   — slash command, option and choice names/descriptions. Discord shows them in each
          user's client language (English is the base, Russian and Chinese are localizations).
"""

LANGS = ("en", "ru", "zh")

TEXT = {
    # status, presence
    "offline": ("🔴 The game server is offline right now.", "🔴 Игровой сервер сейчас не на связи.", "🔴 游戏服务器当前离线。"),
    "presence_off": ("🔴 server offline", "🔴 сервер не на связи", "🔴 服务器离线"),
    "round_on": ("round in progress", "раунд идёт", "回合进行中"),
    "lobby": ("lobby", "лобби", "大厅"),
    "online": ("Online: ", "Онлайн: ", "在线："),
    "nobody": ("nobody", "никого", "没有人"),
    # linking
    "code_bad": ("Code not found or expired. Type `!link` in the game chat and enter the new code.",
                 "Код не найден или устарел. Напиши в игровом чате `!link` и введи новый код.",
                 "找不到该代码或已过期。请在游戏聊天中输入 `!link`，然后输入新代码。"),
    "linked": ("✅ Game account **{name}** (`{sid}`) is now linked to you.",
               "✅ Игровой аккаунт **{name}** (`{sid}`) привязан к тебе.",
               "✅ 游戏账号 **{name}**（`{sid}`）已与你绑定。"),
    "not_linked": ("No game account is linked to you.", "К тебе не привязан игровой аккаунт.", "你没有绑定游戏账号。"),
    "unlinked": ("Game account **{name}** unlinked.", "Игровой аккаунт **{name}** отвязан.", "游戏账号 **{name}** 已解绑。"),
    "log_link": ("link:", "привязка:", "绑定："),
    "log_unlink": ("unlink:", "отвязка:", "解绑："),
    # commands
    "need_level": ("You need level {need} ({name}), you have {have}.", "Нужен уровень {need} ({name}), у тебя {have}.",
                   "需要等级 {need}（{name}），你的等级是 {have}。"),
    "no_server": ("The game server is offline right now.", "Игровой сервер сейчас не на связи.", "游戏服务器当前离线。"),
    "timeout": ("The server did not answer (the command may still have run).", "Сервер не ответил (команда могла выполниться).",
                "服务器没有回应（命令可能已执行）。"),
    "dropped": ("The connection to the server was lost.", "Связь с сервером оборвалась.", "与服务器的连接已断开。"),
    # tech log lines
    "game_up": ("Connected to the game server", "Связь с игровым сервером установлена", "已连接到游戏服务器"),
    "game_down": ("Lost connection to the game server", "Связь с игровым сервером потеряна", "与游戏服务器的连接已断开"),
    "cant_post": ("Cannot post to channel {ch}: {why}. Give the bot View Channel, Send Messages and Read Message History there.",
                  "Не могу писать в канал {ch}: {why}. Выдай боту там права «Просматривать канал», «Отправлять сообщения», «Читать историю сообщений».",
                  "无法在频道 {ch} 发送消息：{why}。请在该频道给机器人“查看频道”“发送消息”“阅读消息历史”权限。"),
    "no_access": ("no access", "нет доступа", "没有权限"),
    "not_visible": ("the bot cannot see the channel", "бот не видит канал", "机器人看不到该频道"),
    # setup
    "logs_set": ("{cat} → {ch}", "{cat} → {ch}", "{cat} → {ch}"),
    "off": ("off", "выключено", "已关闭"),
    "level_set": ("{role} → level {lv} ({name})", "{role} → уровень {lv} ({name})", "{role} → 等级 {lv}（{name}）"),
    "cmd_set": ("/{cmd} now needs level {lv}", "/{cmd} теперь требует уровень {lv}", "/{cmd} 现在需要等级 {lv}"),
    "link_role_set": ("Link role: {role}", "Роль за привязку: {role}", "绑定角色：{role}"),
    "not_given": ("not given", "не выдаётся", "不发放"),
    "game_admins_set": ("In-game admin rights from Discord roles: {v}", "Права админа в игре по ролям Discord: {v}",
                        "按 Discord 身份组授予游戏内管理员权限：{v}"),
    "on": ("on", "включено", "已开启"),
    "show_logs": ("**Logs**", "**Логи**", "**日志**"),
    "show_levels": ("**Role levels**", "**Уровни ролей**", "**身份组等级**"),
    "show_no_levels": ("none (Discord administrators = 5)", "нет (администраторы Discord = 5)", "无（Discord 管理员 = 5）"),
    "show_cmds": ("**Commands**", "**Команды**", "**命令**"),
    "show_link_role": ("**Link role**", "**Роль за привязку**", "**绑定角色**"),
    "show_game_admins": ("**In-game admins from Discord**", "**Админы в игре из Discord**", "**来自 Discord 的游戏内管理员**"),
    "show_server": ("**Game server**", "**Игровой сервер**", "**游戏服务器**"),
    "up": ("🟢 connected", "🟢 на связи", "🟢 已连接"),
    "down": ("🔴 offline", "🔴 не на связи", "🔴 离线"),
}

LOG_CATS = {
    "chat": ("Game chat", "Игровой чат", "游戏聊天"),
    "game": ("Round events (roles, escapes, waves)", "Ход раунда (роли, побеги, волны)", "回合事件（角色、逃脱、增援）"),
    "kill": ("Kills and deaths", "Убийства и смерти", "击杀与死亡"),
    "join": ("Joins and leaves", "Входы и выходы", "进入与离开"),
    "admin": ("Admin actions", "Действия админов", "管理员操作"),
    "punish": ("Punishments (bans, kicks, warnings)", "Наказания (баны, кики, предупреждения)", "处罚（封禁、踢出、警告）"),
    "tech": ("Technical", "Технические", "技术"),
}

LEVEL_NAMES = {
    0: ("player", "игрок", "玩家"),
    1: ("helper", "помощник", "助手"),
    2: ("moderator", "модератор", "版主"),
    3: ("admin", "админ", "管理员"),
    4: ("senior admin", "старший админ", "高级管理员"),
    5: ("owner", "владелец", "所有者"),
}

# command key -> default level
COMMANDS = {
    "say": 1, "warn": 1, "kick": 2, "bans": 2, "give": 2, "role": 2, "wave": 2, "round": 2,
    "ban": 3, "unban": 3, "restart": 4, "console": 5,
}

# Slash command texts. key -> (en, ru, zh). Names: lowercase, no spaces (Discord rules).
NAMES = {
    # commands: name / description
    "cmd.online": ("online", "онлайн", "在线"),
    "cmd.online.d": ("Who is on the game server right now", "Кто сейчас на игровом сервере", "现在谁在游戏服务器上"),
    "cmd.link": ("link", "привязать", "绑定"),
    "cmd.link.d": ("Link your game account: type !link in the game chat and enter the code here",
                   "Привязать игровой аккаунт: напиши !link в игровом чате и введи код здесь",
                   "绑定游戏账号：在游戏聊天中输入 !link，然后在这里输入代码"),
    "cmd.unlink": ("unlink", "отвязать", "解绑"),
    "cmd.unlink.d": ("Unlink your game account from Discord", "Отвязать игровой аккаунт от Discord", "解除游戏账号与 Discord 的绑定"),
    "cmd.say": ("say", "сказать", "发言"),
    "cmd.say.d": ("Write to the game chat under your name", "Написать в игровой чат от своего имени", "以你的名字在游戏聊天中发言"),
    "cmd.kick": ("kick", "кик", "踢出"),
    "cmd.kick.d": ("Kick a player from the server", "Кикнуть игрока с сервера", "将玩家踢出服务器"),
    "cmd.ban": ("ban", "бан", "封禁"),
    "cmd.ban.d": ("Ban a player (online by name, offline by SteamID64 or IP)", "Забанить игрока (онлайн по нику, офлайн по SteamID64 или IP)",
                  "封禁玩家（在线按名字，离线按 SteamID64 或 IP）"),
    "cmd.unban": ("unban", "разбан", "解封"),
    "cmd.unban.d": ("Lift a ban by SteamID64 or IP", "Снять бан по SteamID64 или IP", "按 SteamID64 或 IP 解除封禁"),
    "cmd.bans": ("bans", "баны", "封禁列表"),
    "cmd.bans.d": ("Active bans (latest 25)", "Активные баны (последние 25)", "生效中的封禁（最近 25 个）"),
    "cmd.warn": ("warn", "предупредить", "警告"),
    "cmd.warn.d": ("Show a warning on a player's screen", "Показать предупреждение на экране игрока", "在玩家屏幕上显示警告"),
    "cmd.give": ("give", "выдать", "给予"),
    "cmd.give.d": ("Give an item to a player", "Выдать предмет игроку", "给玩家一个物品"),
    "cmd.role": ("role", "роль", "角色"),
    "cmd.role.d": ("Set a player's role (spawns at the role spawn point)", "Выдать роль игроку (спавн на точке роли)",
                   "设置玩家角色（在该角色的出生点生成）"),
    "cmd.wave": ("wave", "волна", "增援"),
    "cmd.wave.d": ("Spawn a reinforcement wave from spectators", "Запустить волну подкрепления из наблюдателей", "从观察者中生成一波增援"),
    "cmd.round": ("round", "раунд", "回合"),
    "cmd.round.d": ("Start or restart the round", "Начать или перезапустить раунд", "开始或重启回合"),
    "cmd.restart": ("restart", "рестарт", "重启"),
    "cmd.restart.d": ("Restart the game server", "Перезапустить игровой сервер", "重启游戏服务器"),
    "cmd.console": ("console", "консоль", "控制台"),
    "cmd.console.d": ("Run a server console command", "Выполнить консольную команду сервера", "执行服务器控制台命令"),
    "cmd.setup": ("setup", "настройка", "设置"),
    "cmd.setup.d": ("Integration settings (requires Administrator)", "Настройка интеграции (нужно право «Администратор»)",
                    "集成设置（需要“管理员”权限）"),
    "cmd.logs": ("logs", "логи", "日志"),
    "cmd.logs.d": ("Where to send one log category", "Куда слать логи одной категории", "某一类日志发送到哪里"),
    "cmd.level": ("level", "уровень", "等级"),
    "cmd.level.d": ("Bot and in-game admin level for a Discord role", "Уровень в боте и в игре для роли Discord",
                    "某个 Discord 身份组在机器人和游戏中的管理员等级"),
    "cmd.command": ("command", "команда", "命令"),
    "cmd.command.d": ("Which level a command requires", "Какой уровень нужен для команды", "某个命令需要的等级"),
    "cmd.link_role": ("link_role", "роль_привязки", "绑定身份组"),
    "cmd.link_role.d": ("Role given to players who linked their account (empty = none)",
                        "Роль для тех, кто привязал аккаунт (не указывать — не выдавать)", "绑定账号的玩家获得的身份组（留空 = 不发放）"),
    "cmd.game_admins": ("game_admins", "админы_в_игре", "游戏管理员"),
    "cmd.game_admins.d": ("Give in-game admin rights by Discord role levels (on by default)",
                          "Выдавать права админа в игре по уровням ролей Discord (по умолчанию включено)",
                          "按 Discord 身份组等级授予游戏内管理员权限（默认开启）"),
    "cmd.show": ("show", "показать", "查看"),
    "cmd.show.d": ("Current settings", "Текущие настройки", "当前设置"),
    # options: name / description
    "opt.code": ("code", "код", "代码"),
    "opt.code.d": ("Code from the game (6 digits)", "Код из игры (6 цифр)", "游戏里的代码（6 位数字）"),
    "opt.text": ("text", "текст", "内容"),
    "opt.text.d": ("Message", "Сообщение", "消息"),
    "opt.player": ("player", "игрок", "玩家"),
    "opt.player.d": ("Name, #number or SteamID64", "Ник, #номер или SteamID64", "名字、#编号或 SteamID64"),
    "opt.player_ban.d": ("Name, SteamID64 or IP", "Ник, SteamID64 или IP", "名字、SteamID64 或 IP"),
    "opt.reason": ("reason", "причина", "原因"),
    "opt.reason.d": ("Reason", "Причина", "原因"),
    "opt.minutes": ("minutes", "минуты", "分钟"),
    "opt.minutes.d": ("Duration in minutes, 0 = permanent", "Срок в минутах, 0 — навсегда", "时长（分钟），0 = 永久"),
    "opt.key": ("key", "ключ", "标识"),
    "opt.key.d": ("SteamID64 or IP", "SteamID64 или IP", "SteamID64 或 IP"),
    "opt.item": ("item", "предмет", "物品"),
    "opt.item.d": ("What to give", "Что выдать", "给予什么"),
    "opt.role": ("role", "роль", "角色"),
    "opt.role.d": ("Which role", "Какая роль", "哪个角色"),
    "opt.action": ("action", "действие", "操作"),
    "opt.action.d": ("What to do", "Что сделать", "做什么"),
    "opt.command": ("command", "команда", "命令"),
    "opt.command.d": ("Command", "Команда", "命令"),
    "opt.category": ("category", "категория", "类别"),
    "opt.category.d": ("Which logs", "Какие логи", "哪类日志"),
    "opt.channel": ("channel", "канал", "频道"),
    "opt.channel.d": ("Channel (leave empty to turn off)", "Канал (не указывать — выключить)", "频道（留空 = 关闭）"),
    "opt.drole": ("role", "роль", "身份组"),
    "opt.drole.d": ("Discord role", "Роль Discord", "Discord 身份组"),
    "opt.level": ("level", "уровень", "等级"),
    "opt.level.d": ("0 none, 1 helper, 2 moderator, 3 admin, 4 senior admin, 5 owner",
                    "0 нет, 1 помощник, 2 модератор, 3 админ, 4 старший админ, 5 владелец",
                    "0 无，1 助手，2 版主，3 管理员，4 高级管理员，5 所有者"),
    "opt.enabled": ("enabled", "включено", "开启"),
    "opt.enabled.d": ("On or off", "Включить или выключить", "开启或关闭"),
    # choices
    "ch.start": ("Start", "Начать", "开始"),
    "ch.restart": ("Restart", "Перезапустить", "重启"),
}


def text(lang: str, key: str, **kw) -> str:
    i = LANGS.index(lang) if lang in LANGS else 0
    t = TEXT.get(key)
    s = t[i] if t else key
    return s.format(**kw) if kw else s


def pick(lang: str, triple) -> str:
    return triple[LANGS.index(lang) if lang in LANGS else 0]
