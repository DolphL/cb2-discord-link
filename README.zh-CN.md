# CB2 Discord Link

[English](README.md) · [Русский](README.ru.md) · **简体中文**

将运行 **Breach** 模式的 **SCP: Containment Breach Multiplayer 2（CB2）** 专用服务器与你的 Discord 服务器连接起来。由两部分组成：游戏服务器端脚本和一个小型 Python 机器人。

## 功能

- **日志发送到 Discord。** 共七个类别，每个类别都可以发送到单独的频道：游戏聊天、回合事件（角色、逃脱、增援、回合开始和结束）、击杀与死亡（误杀队友会被标出）、进入与离开、管理员操作、处罚、技术消息。日志以彩色代码块分批发送，不会触发 Discord 的速率限制。
- **日志不会丢失。** 机器人离线时，游戏服务器最多缓存 3000 行日志，连接恢复后再发送。
- **账号绑定。** 玩家在游戏聊天中输入 `!绑定`（或 `!link`）获得一个代码，然后在 Discord 中用 `/绑定` 输入该代码。可以给所有已绑定的玩家发放一个 Discord 身份组。
- **按 Discord 身份组授予游戏内管理员权限。** 给 Discord 身份组设置 1 到 5 级。已绑定的玩家拥有该身份组时，在游戏中获得对应的管理员等级（按 F2 打开管理面板）。不会修改服务器上的 `admins/` 文件。此功能可以关闭。
- **在 Discord 中管理：** 发言、踢出、封禁（在线按名字，离线按 SteamID64 或 IP）、解封、封禁列表、警告、给予物品、设置角色、生成增援、开始或重启回合、重启服务器、执行控制台命令。玩家、物品和角色会根据服务器实时数据自动补全。
- **机器人状态** 显示在线人数以及回合是否进行中。`/在线` 列出玩家及其角色。
- **三种语言：** 英语、俄语、简体中文。斜杠命令按每个用户的 Discord 语言显示。机器人回复、日志和游戏内消息使用配置中选择的语言。
- **游戏服务器无需额外软件。** 连接通过一个小型 TCP 插件（`AngelNet.dll`，附带源代码）实现。由游戏服务器主动连接机器人，因此游戏服务器不需要开放端口。

## 目录结构

```
bot/                        Discord 机器人（Python）
  bot.py                    机器人本体
  lang.py                   机器人的全部文本和命令名称（en / ru / zh）
  config.example.toml       机器人设置，复制为 config.toml
  requirements.txt
  cb2-discord-link.service  systemd 单元示例
server/                     游戏服务器端
  AngelNet.dll              供服务器脚本使用的 TCP 插件（32 位 Windows DLL）
  scripts/AngelNet.as       加载 AngelNet.dll 并注册 Net_* 函数
  Breach/discordlink.as     集成本体（Breach 模式）
  tools/patch_breach.py     向原版 Breach 文件添加 discordlink.as 的调用
  discordlink.cfg.example   游戏端设置，复制为 Server/discordlink.cfg
  angelnet/src/             AngelNet 源代码
```

## 下载

在 [Releases](https://github.com/DolphL/cb2-discord-link/releases/latest) 下载最新版本：

- `cb2-discord-link-server.zip`：游戏服务器文件，目录结构与 `Server` 文件夹一致
- `cb2-discord-link-bot.zip`：Discord 机器人

也可以用 git 克隆本仓库。

## 环境要求

- 运行 **Breach** 模式（服务器 `Tools` 文件夹中自带的那个）的 CB2 专用服务器。可在 Windows 上运行，也可以在 Linux 上通过 Wine 运行。
- 运行机器人的机器上需要 **Python 3.11 或更高版本**。可以是同一台机器，也可以是任何其他机器（VPS、家用电脑）。
- 游戏服务器机器上需要 Python 3，只用一次，用来运行 `patch_breach.py`。也可以在别的电脑上运行，再把文件复制回去。

## 1. 创建 Discord 机器人

1. 打开 [Discord Developer Portal](https://discord.com/developers/applications)，点击 **New Application** 并命名。
2. 进入 **Bot**，点击 **Reset Token** 并复制令牌。请妥善保管：拿到令牌的人就能控制机器人。
3. 在同一页面开启 **Server Members Intent**。机器人需要它来查看成员的身份组。
4. 进入 **OAuth2 → URL Generator**。勾选 scopes `bot` 和 `applications.commands`。在机器人权限中勾选 **View Channels**、**Send Messages**、**Read Message History** 和 **Manage Roles**（Manage Roles 仅用于绑定身份组）。
5. 打开生成的链接，把机器人添加到你的服务器。
6. 如果要发放绑定身份组，请在服务器设置中把机器人的身份组拖到该身份组之上。

## 2. 安装机器人

### Linux（systemd）

```bash
sudo useradd -r -m -d /opt/cb2-discord-link cb2bot
sudo -u cb2bot git clone https://github.com/DolphL/cb2-discord-link /opt/cb2-discord-link/src
sudo -u cb2bot cp -r /opt/cb2-discord-link/src/bot /opt/cb2-discord-link/bot
cd /opt/cb2-discord-link/bot
sudo -u cb2bot python3 -m venv venv
sudo -u cb2bot venv/bin/pip install -r requirements.txt
sudo -u cb2bot cp config.example.toml config.toml
sudo -u cb2bot nano config.toml        # 令牌、密钥、语言、时区
sudo cp cb2-discord-link.service /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable --now cb2-discord-link
journalctl -u cb2-discord-link -f      # 看到 "bot is up: waiting for the game server" 即可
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

| 键 | 说明 |
|---|---|
| `discord.token` | 第 1 步中的机器人令牌 |
| `discord.guild_id` | 你的 Discord 服务器 ID（右键服务器图标 → 复制服务器 ID，需要开启开发者模式）。`0` 表示机器人所在的第一个服务器 |
| `game.listen` | 监听地址。机器人和游戏服务器在同一台机器上时用 `127.0.0.1` |
| `game.port` | 游戏服务器连接的 TCP 端口（默认 7787） |
| `game.secret` | 一个较长的随机字符串（至少 16 个字符）。`discordlink.cfg` 中的 `token=` 必须填写相同的值 |
| `game.allow_ips` | 允许连接的 IP，例如 `["203.0.113.10"]`。留空表示任意 IP |
| `bot.lang` | 机器人回复和日志的语言：`en`、`ru` 或 `zh` |
| `bot.timezone` | 日志时间戳使用的时区，例如 `Asia/Shanghai` |

在 Linux 上生成随机密钥：`openssl rand -hex 24`。在 Windows（PowerShell）上：`-join ((48..57)+(97..102) | Get-Random -Count 32 | % {[char]$_})`。

机器人的数据（绑定、日志频道、等级）保存在 `bot.py` 旁边的 `discordlink.db` 中。

## 3. 安装到游戏服务器

先停止服务器。以下路径都位于 `Server` 文件夹内（即 `main_server.exe` 和 `server.cfg` 所在的文件夹）。

1. 把 `server/AngelNet.dll` 放到 `main_server.exe` 旁边。
2. 把 `server/scripts/AngelNet.as` 复制到 `Server/scripts/AngelNet.as`。
3. 在 `server.cfg` 中加载 Breach 的那一行**之前**添加：
   ```
   script scripts/AngelNet.as
   script Gamemodes/Breach/breach.as
   ```
   （你的 Breach 路径可能不同。保持原样，只需把 AngelNet 这一行放在它前面。）
4. 把 `server/Breach/discordlink.as` 复制到 Breach 文件夹（`breach.as` 旁边）。
5. 添加调用：
   ```
   python3 server/tools/patch_breach.py "<Server>/Gamemodes/Breach"
   ```
   脚本会把每个被修改的文件备份为 `.bak-discordlink`，重复运行不会再做改动。如果提示某些调用 **NOT PATCHED**，说明你的 Breach 是修改过的：请手动添加这些行（见[修改过的 Breach](#修改过的-breach)）。
6. 把 `server/discordlink.cfg.example` 复制为 `Server/discordlink.cfg` 并填写：
   ```
   host=机器人所在机器的 IP（同一台机器则为 127.0.0.1）
   port=7787
   token=与 config.toml 中 [game] secret 相同的值
   lang=zh
   ```
7. 启动服务器。控制台中应依次出现 `AngelNet plugin v1.0 loaded`、`[Discord] bot: ...` 和 `[Discord] connected to the bot`。

如果机器人在另一台机器上，请只对游戏服务器开放该端口。使用 ufw：`sudo ufw allow from <游戏服务器 IP> to any port 7787 proto tcp`。

## 4. 在 Discord 中设置

以下命令都需要 Discord 的 **管理员** 权限。回复只有你自己能看到。

| 命令 | 作用 |
|---|---|
| `/设置 日志 类别 频道` | 把某一类日志发送到某个频道。不填频道则关闭该类别。多个类别可以共用一个频道 |
| `/设置 等级 身份组 等级` | 给 Discord 身份组设置 0 到 5 级（机器人命令和游戏内管理员） |
| `/设置 命令 命令 等级` | 修改某个命令需要的等级 |
| `/设置 绑定身份组 身份组` | 绑定账号的玩家获得的身份组。留空表示不发放 |
| `/设置 游戏管理员 开启` | 开启或关闭按 Discord 身份组授予游戏内管理员权限（默认开启） |
| `/设置 查看` | 显示当前设置以及是否已连接游戏服务器 |

机器人只能看到它有权限访问的频道。如果无法在某个频道发消息，它会在技术日志频道中提示。

## 命令

| 命令 | 默认等级 | 作用 |
|---|---|---|
| `/在线` | 所有人 | 服务器上的玩家及其角色 |
| `/绑定 代码` | 所有人 | 绑定你的游戏账号（在游戏中用 `!绑定` 获取代码） |
| `/解绑` | 所有人 | 解除绑定 |
| `/发言 内容` | 1 | 以你的 Discord 名字在游戏聊天中发言 |
| `/警告 玩家 原因` | 1 | 在玩家屏幕和聊天中显示警告 |
| `/踢出 玩家 [原因]` | 2 | 踢出玩家 |
| `/封禁列表` | 2 | 最近 25 个生效中的封禁 |
| `/给予 玩家 物品` | 2 | 给予物品 |
| `/角色 玩家 角色` | 2 | 设置角色，玩家在该角色的出生点生成 |
| `/增援` | 2 | 从观察者中生成一波增援 |
| `/回合 操作` | 2 | 在大厅中开始回合，或重启回合 |
| `/封禁 玩家 分钟 原因` | 3 | 封禁。在线按名字，离线按 SteamID64 或 IP。`0` 分钟表示永久 |
| `/解封 标识` | 3 | 按 SteamID64 或 IP 解除封禁 |
| `/重启` | 4 | 重启游戏服务器 |
| `/控制台 命令` | 5 | 执行服务器控制台命令 |

使用英文 Discord 客户端时，命令显示英文名称（`/online`、`/kick` 等），俄语客户端显示俄语名称。它们是同一组命令。

指定玩家时可以用名字（或只匹配一名玩家的部分名字）、玩家列表中的 `#编号`，或 SteamID64。不能踢出或封禁等级与你相同或更高的玩家。

## 等级

| 等级 | 名称 | 游戏内 |
|---|---|---|
| 0 | 玩家 | 无管理员权限 |
| 1 | 助手 | 1 级管理员 |
| 2 | 版主 | 2 级管理员 |
| 3 | 管理员 | 3 级管理员 |
| 4 | 高级管理员 | 4 级管理员 |
| 5 | 所有者 | 5 级管理员 |

拥有 Discord“管理员”权限的成员始终为 5 级。成员有多个身份组时，取其中最高的等级。

游戏内权限的工作方式：已绑定的玩家进入服务器时，机器人发送其等级。游戏通过原版管理面板授予该等级，不会写入 `admins/` 文件。如果文件中的等级更高，则保留文件中的等级。身份组被移除或账号解绑后，玩家恢复为文件中的等级。

## 语言

有三项互相独立的设置：

- **斜杠命令的名称和说明** 跟随每个用户的 Discord 语言：默认英语，客户端为俄语或简体中文时显示对应语言。
- **机器人回复和日志文本：** `config.toml` 中的 `lang`。
- **游戏文本（日志和游戏内消息）：** `discordlink.cfg` 中的 `lang`。命令的执行结果（例如“已踢出：...”）由游戏返回，因此使用这一语言。

游戏聊天中可以输入 `!link`、`!привязать` 或 `!绑定`。

所有文本都在 `bot/lang.py` 以及 `discordlink.as` 开头的 `Strings()` 和 `FillItems()` 函数中。要添加新语言，在这些地方再加一列即可。

## 安全

- **密钥是唯一的凭证。** 知道密钥并能访问该端口的人，就能冒充你的游戏服务器。请使用较长的随机值，填写 `allow_ips`，并只对游戏服务器开放端口。
- 不要公开 `config.toml`、`discordlink.cfg` 和 `discordlink.db`。
- `/控制台` 能做服务器控制台能做的一切。只把 5 级给你信任的人。
- 如果机器人令牌泄露，请立即在 Developer Portal 中重置。

## 修改过的 Breach

`patch_breach.py` 会查找原版 Breach 中的代码行。如果你的文件不同，请手动添加缺少的行：

| 文件 | 位置 | 代码 |
|---|---|---|
| `breach.as` | 最后一个 `#include` 之后 | `#include "discordlink.as"` |
| `breach.as` | `Lobby::Create();` 之后 | `DiscordLink::Create();` |
| `players.as` | `KillPlayer(Player dest, Player killer, string reason)` 的第一行 | `DiscordLink::OnKill(dest, killer, reason);` |
| `players.as` | `SetPlayerRole(Player p, Role@ targetRole, ...)` 的第一行 | `DiscordLink::OnRole(p, targetRole);` |
| `players.as` | 普通逃脱时 `SetPlayerRole(p, seq.toAssign);` 之前 | `DiscordLink::OnEscape(p, false);` |
| `players.as` | 戴手铐逃脱时 `SetPlayerRole(p, seq.toAssign);` 之前 | `DiscordLink::OnEscape(p, true);` |
| `players.as` | `bool OnChat(Player player, string message)` 的第一行 | `if(DiscordLink::OnChat(player, message)) return false;` |
| `round.as` | 回合开始时 `Roles::Assign(connPlayers);` 之后 | `DiscordLink::OnRoundStart();` |
| `round.as` | `isRoundEnded = true;` 之后 | `DiscordLink::OnRoundEnd(categoryWon);` |
| `round.as` | `SpawnWave()` 中生成玩家的循环之前 | `if(assigners.size() > 0) DiscordLink::OnWave(assigners[0]);` |

只有 `Create()` 是必需的。缺少其他调用时，对应的日志和 `!绑定` 将无法使用。

## 编译 AngelNet.dll

附带的 DLL 由 `server/angelnet/src` 编译而成。可以在任何系统上自行编译，使用 [Zig](https://ziglang.org/) 作为 C++ 交叉编译器：

```bash
pip install ziglang
cd server/angelnet/src
python3 -m ziglang c++ -target x86-windows-gnu -O2 -shared -std=c++20 -o AngelNet.dll AngelNet.cpp angelnet.def -lws2_32
```

服务器是 32 位程序，因此 DLL 也必须是 32 位（`x86`）。也可以使用 MSVC 或 32 位 MinGW。

## 常见问题

| 问题 | 检查什么 |
|---|---|
| 控制台中没有 `AngelNet plugin v1.0 loaded` | `AngelNet.dll` 不在 `main_server.exe` 旁边，或缺少 `script scripts/AngelNet.as` 这一行 |
| Breach 加载失败，找不到 `Net_Open` | `server.cfg` 中 AngelNet 这一行在 Breach 那一行之后。把它移到前面 |
| `[Discord] discordlink.cfg not found` | 该文件必须放在 `Server` 文件夹中，`server.cfg` 旁边 |
| 反复出现 `[Discord] lost connection to the bot: ...` | 机器人未运行、host 或 port 填写错误，或端口被防火墙拦截 |
| `the bot refused the connection` / 机器人日志中出现 `wrong secret` | `discordlink.cfg` 中的 `token=` 与 `config.toml` 中的 `secret` 不一致 |
| `refused a connection from ... (not in allow_ips)` | 把游戏服务器 IP 加入 `allow_ips` |
| 斜杠命令没有出现 | 邀请机器人时没有勾选 `applications.commands`。用第 1 步的链接重新邀请 |
| 已绑定的玩家在游戏中没有权限 | 检查 `/设置 游戏管理员` 和 `/设置 等级`，以及是否开启了 Server Members Intent |
| 绑定身份组没有发放 | 机器人的身份组必须高于该身份组，并拥有 Manage Roles 权限 |
| 频道中没有日志 | `/设置 查看` 会列出频道。机器人在该频道需要 View Channels、Send Messages 和 Read Message History 权限 |

## 许可

可以自由使用：运行、修改、分享、部署到你的服务器上。唯一不允许的是出售。无需署名。详见 [LICENSE](LICENSE)。
