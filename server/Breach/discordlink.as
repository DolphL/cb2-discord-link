// ============================================================================
// CB2 Discord Link: game side (Breach gamemode).
//
// The game server connects to the Discord bot over TCP (AngelNet.dll) and keeps the link up:
//   -> bot: logs by category (chat, game, kill, join, admin, punish, tech), status and online list,
//           role and item catalogs, account link codes, command replies;
//   <- bot: commands from Discord (say, kick, ban, unban, bans, warn, give, role, wave, round,
//           restart, console) and admin levels taken from Discord roles.
// While the bot is offline, log lines wait in a queue (up to 3000) and are sent on reconnect.
//
// Protocol: lines "TYPE\tfield\tfield...\n", fields escape \\ \t \n.
// Colour in logs: byte 0x01 + a letter, the bot turns it into ANSI colours.
//
// Settings: Server/discordlink.cfg
//   host=bot IP   port=bot port   token=shared secret   lang=en | ru | zh
// In game: !link gives a code for /link in Discord.
// ============================================================================
namespace DiscordLink
{
	const string CFG = "discordlink.cfg";
	const string PROTO = "1";

	// colour markup (bot -> ANSI): byte 0x01 + letter. Built at runtime: in a literal "\x01b"
	// AngelScript would read "b" as another hex digit.
	string Ch(uint8 c) { string s = " "; s[0] = c; return s; }
	string Mk(string c) { return Ch(1) + c; }
	string R = Mk("r");
	string G = Mk("g");
	string Y = Mk("y");
	string B = Mk("b");
	string M = Mk("m");
	string C = Mk("c");
	string W = Mk("w");
	string D = Mk("d");
	string X = Mk("x");
	string BOLD = Mk("B");
	string US = Ch(31);   // sub-field separator

	string Host = "";
	int Port = 0;
	string Token = "";
	string Lang = "en";
	bool Enabled = false;

	int Conn = 0;          // AngelNet connection id, 0 = none
	int State = -1;        // -1 none, 0 connecting, 1 waiting for WELCOME, 2 working
	int RetryIn = 0;       // ticks (100 ms) before the next attempt
	int Silent = 0;        // ticks without incoming lines
	bool WasUp = false;
	int Ticks = 0;

	array<string> Queue;
	const uint QUEUE_MAX = 3000;

	int[] KillTick(MAX_PLAYERS + 1);
	uint64[] JoinTime(MAX_PLAYERS + 1);
	int[] LinkCode(MAX_PLAYERS + 1);
	uint64[] LinkUntil(MAX_PLAYERS + 1);

	// admin levels given from Discord roles, on top of Server/admins/ files
	array<uint64> DsSid;
	array<int> DsLevel;
	array<int> DsBase;     // level the player had before Discord (from admins/), restored on revoke

	// ======================= languages =======================

	array<string> TK, TEN, TRU, TZH;
	void S(string k, string en, string ru, string zh) { TK.push_back(k); TEN.push_back(en); TRU.push_back(ru); TZH.push_back(zh); }

	string T(string k)
	{
		int i = TK.find(k);
		if(i < 0) return k;
		if(Lang == "ru") return TRU[i];
		if(Lang == "zh") return TZH[i];
		return TEN[i];
	}

	string Repl(string s, string a, string b)
	{
		string o = "";
		uint p = 0;
		while(true) {
			int i = s.findFirst(a, p);
			if(i < 0) { o += s.substr(p); break; }
			o += s.substr(p, uint(i) - p) + b;
			p = uint(i) + a.length();
		}
		return o;
	}

	string F(string k, string a = "", string b = "", string c = "")
	{
		return Repl(Repl(Repl(T(k), "{1}", a), "{2}", b), "{3}", c);
	}

	void Strings()
	{
		if(TK.size() > 0) return;
		S("loaded", "Server scripts loaded", "Скрипты сервера загружены", "服务器脚本已加载");
		S("silent", "the bot has been silent for over 90 seconds", "бот молчит больше 90 секунд", "机器人超过 90 秒没有响应");
		S("denied", "refused", "отказ", "被拒绝");
		S("ban_try", "Banned player {1} tried to join", "Забаненный {1} пытался зайти", "被封禁的玩家 {1} 试图进入");
		S("left", "{1} left", "{1} вышел", "{1} 离开了");
		S("h", "h", "ч", "小时");
		S("min", "min", "мин", "分钟");
		S("lobby", "lobby", "лобби", "大厅");
		S("in_head", "headshot", "в голову", "爆头");
		S("explosion", "explosion", "взрывом", "爆炸");
		S("unknown", "unknown reason", "по неизвестной причине", "原因不明");
		S("died", "{1} died", "{1} погиб", "{1} 死亡");
		S("killed", "{1} killed {2}", "{1} убил {2}", "{1} 击杀了 {2}");
		S("teamkill", "TEAMKILL", "ТИМКИЛЛ", "误杀队友");
		S("escaped", "{1} escaped", "{1} сбежал", "{1} 逃脱了");
		S("escaped_cuffed", "{1} escaped while cuffed", "{1} сбежал в наручниках", "{1} 戴着手铐逃脱了");
		S("round_start", "Round started · players: {1}", "Раунд начался · игроков: {1}", "回合开始 · 玩家：{1}");
		S("round_end", "Round over · winner: {1}", "Раунд окончен · победа: {1}", "回合结束 · 胜方：{1}");
		S("draw_time", "time is up, draw", "время вышло, ничья", "时间到，平局");
		S("draw", "draw", "ничья", "平局");
		S("w_inmate", "Class D and Chaos", "Класс D и Хаос", "D 级人员与混沌分裂者");
		S("w_staff", "researchers", "учёные", "研究员");
		S("w_security", "security and MTF", "охрана и МОГ", "安保与机动特遣队");
		S("w_anomaly", "SCPs", "SCP", "SCP");
		S("w_goc", "GOC", "ГОК", "全球超自然联盟");
		S("wave", "Squad arrived: {1}", "Прибыл отряд: {1}", "小队抵达：{1}");
		S("t_mtf", "Mobile Task Force", "МОГ", "机动特遣队");
		S("t_chaos", "Chaos Insurgency", "Повстанцы Хаоса", "混沌分裂者");
		S("t_goc", "GOC", "ГОК", "全球超自然联盟");
		S("console", "server console:", "консоль сервера:", "服务器控制台：");
		S("admin_lv", "level {1}", "ур. {1}", "等级 {1}");
		S("no_bot", "The Discord bot is not connected right now, try again later.", "Связи с Discord-ботом сейчас нет, попробуй позже.", "现在没有连接到 Discord 机器人，请稍后再试。");
		S("link_code", "Link code: {1}. Type /link {1} in Discord (valid for 10 minutes).", "Код привязки: {1}. Введи в Discord /привязать {1} (или /link {1}), код действует 10 минут.", "绑定码：{1}。请在 Discord 输入 /绑定 {1}（或 /link {1}），10 分钟内有效。");
		S("linked", "Account linked: {1}", "Аккаунт привязан: {1}", "账号已绑定：{1}");
		S("perm_on", "Admin rights from Discord: level {1}. F2 opens the admin panel.", "Права администратора из Discord: уровень {1}. F2 открывает админ-панель.", "来自 Discord 的管理员权限：等级 {1}。按 F2 打开管理面板。");
		S("perm_off", "Admin rights from Discord removed.", "Права администратора из Discord сняты.", "来自 Discord 的管理员权限已撤销。");
		// command replies and logs
		S("sent", "Sent to the game chat.", "Отправлено в игровой чат.", "已发送到游戏聊天。");
		S("say_log", "to chat: {1}", "в чат: {1}", "发到聊天：{1}");
		S("not_found", "Player \"{1}\" is not on the server.", "Игрок «{1}» не найден на сервере.", "服务器上没有找到玩家“{1}”。");
		S("not_found_ban", "Player \"{1}\" is not on the server. For an offline ban use a SteamID64 or an IP.", "Игрока «{1}» нет на сервере. Для офлайн-бана укажи SteamID64 или IP.", "玩家“{1}”不在服务器上。离线封禁请输入 SteamID64 或 IP。");
		S("higher", "Not allowed: {1} has an admin level not lower than yours.", "Нельзя: у {1} уровень админки не ниже твоего.", "不允许：{1} 的管理员等级不低于你。");
		S("kicked_you", "You were kicked from Discord", "Вас кикнули из Discord", "你已被 Discord 管理员踢出");
		S("kick_log", "kick {1}", "кик {1}", "踢出 {1}");
		S("kicked", "Kicked: {1}", "Кикнут: {1}", "已踢出：{1}");
		S("no_reason", "No reason", "Без причины", "无理由");
		S("forever", "permanent", "навсегда", "永久");
		S("ban_log", "ban {1} · {2} · {3}", "бан {1} · {2} · {3}", "封禁 {1} · {2} · {3}");
		S("banned", "Banned {1}: {2}, {3}", "Забанен {1}: {2}, {3}", "已封禁 {1}：{2}，{3}");
		S("no_bans_for", "No bans for \"{1}\".", "Банов по «{1}» нет.", "没有“{1}”的封禁。");
		S("unban_log", "unban {1}", "разбан {1}", "解封 {1}");
		S("unbanned", "Unbanned {1} (bans removed: {2}).", "Разбанен {1} (снято банов: {2}).", "已解封 {1}（移除封禁：{2}）。");
		S("left_min", "{1} min left", "ещё {1} мин", "剩余 {1} 分钟");
		S("no_bans", "No active bans.", "Активных банов нет.", "没有生效的封禁。");
		S("warn_you", "Warning from the administration: {1}", "Предупреждение от администрации: {1}", "管理员警告：{1}");
		S("warn_log", "warning {1} · {2}", "предупреждение {1} · {2}", "警告 {1} · {2}");
		S("warned", "Warning shown to {1}.", "Предупреждение показано: {1}.", "已向 {1} 显示警告。");
		S("no_item", "No such item.", "Нет такого предмета.", "没有这个物品。");
		S("give_fail", "The item was not created (item limit reached?).", "Предмет не создался (достигнут лимит предметов?).", "物品没有生成（可能已达到物品上限）。");
		S("give_log", "gave {1} to {2}", "выдал {1} → {2}", "给予 {1} → {2}");
		S("given", "Given: {1} to {2}", "Выдано: {1} → {2}", "已给予：{1} → {2}");
		S("no_role", "No such role.", "Нет такой роли.", "没有这个角色。");
		S("role_log", "role {1} to {2}", "роль {1} → {2}", "角色 {1} → {2}");
		S("role_set", "Role {1} given to {2}", "Роль {1} выдана: {2}", "已将角色 {1} 给予 {2}");
		S("no_spect", "No spectators to spawn a wave from.", "Нет наблюдателей, волну заспавнить не из кого.", "没有观察者，无法生成增援。");
		S("wave_log", "reinforcement wave", "волна подкрепления", "增援波次");
		S("wave_ok", "A reinforcement wave was spawned.", "Волна подкрепления запущена.", "已生成增援波次。");
		S("round_on", "The round is already running.", "Раунд уже идёт.", "回合已在进行中。");
		S("rstart_log", "round start", "старт раунда", "开始回合");
		S("rstart_ok", "The round has started.", "Раунд запущен.", "回合已开始。");
		S("rre_log", "round restart", "перезапуск раунда", "重启回合");
		S("rre_ok", "The round was restarted.", "Раунд перезапущен.", "回合已重启。");
		S("restart_log", "server restart", "перезапуск сервера", "重启服务器");
		S("restart_ok", "The server is restarting.", "Сервер перезапускается.", "服务器正在重启。");
		S("console_log", "console: {1}", "консоль: {1}", "控制台：{1}");
		S("console_ok", "Done: {1}", "Выполнено: {1}", "已执行：{1}");
		S("unknown_cmd", "The server does not know the command \"{1}\".", "Сервер не знает команду «{1}».", "服务器不认识命令“{1}”。");
		// item tabs
		S("tab0", "Weapons", "Оружие", "武器");
		S("tab1", "Keys", "Ключи", "钥匙");
		S("tab2", "Armor", "Защита", "护甲");
		S("tab3", "Devices", "Устройства", "设备");
		S("tab4", "Medical", "Медицина", "医疗");
		S("tab5", "SCP", "SCP", "SCP");
		S("tab6", "Misc", "Прочее", "杂项");
	}

	// ======================= item catalog for /give =======================

	array<int> ItId, ItTab;
	array<string> ItEN, ItRU, ItZH;
	void I(int tab, int id, string en, string ru, string zh) { ItTab.push_back(tab); ItId.push_back(id); ItEN.push_back(en); ItRU.push_back(ru); ItZH.push_back(zh); }
	string ItemName(uint i) { return Lang == "ru" ? ItRU[i] : Lang == "zh" ? ItZH[i] : ItEN[i]; }

	void FillItems()
	{
		if(ItId.size() > 0) return;
		I(0, it_m4, "M4A1", "M4A1", "M4A1");
		I(0, it_ak74, "AK-74", "AK-74", "AK-74");
		I(0, it_g36, "G36", "G36", "G36");
		I(0, it_sr556, "SR-556", "SR-556", "SR-556");
		I(0, it_m60, "M60", "M60", "M60");
		I(0, it_m134, "M134", "M134", "M134");
		I(0, it_p90, "P90", "P90", "P90");
		I(0, it_mp5, "MP5", "MP5", "MP5");
		I(0, it_mp7, "MP7", "MP7", "MP7");
		I(0, it_krissvector, "Kriss Vector", "Kriss Vector", "Kriss Vector");
		I(0, it_remington, "Remington", "Remington", "Remington");
		I(0, it_glock, "Glock", "Glock", "Glock");
		I(0, it_fs, "Five-seveN", "Five-seveN", "Five-seveN");
		I(0, it_m9, "M9", "M9", "M9");
		I(0, it_rpg, "RPG", "РПГ", "火箭筒");
		I(0, it_m69, "M69 grenade", "Граната M69", "M69 手榴弹");
		I(0, it_emp, "EMP", "ЭМИ", "电磁脉冲");
		I(0, it_handcuffs, "Handcuffs", "Наручники", "手铐");
		I(0, it_ammocrate, "Ammo crate", "Ящик патронов", "弹药箱");
		I(1, it_key0, "Keycard L0", "Карта ур. 0", "0 级钥匙卡");
		I(1, it_key1, "Keycard L1", "Карта ур. 1", "1 级钥匙卡");
		I(1, it_key2, "Keycard L2", "Карта ур. 2", "2 级钥匙卡");
		I(1, it_key3, "Keycard L3", "Карта ур. 3", "3 级钥匙卡");
		I(1, it_key4, "Keycard L4", "Карта ур. 4", "4 级钥匙卡");
		I(1, it_key5, "Keycard L5", "Карта ур. 5", "5 级钥匙卡");
		I(1, it_key6, "Keycard L6", "Карта ур. 6", "6 级钥匙卡");
		I(1, it_keyomni, "Omni card", "Омни-карта", "万能卡");
		I(1, it_keyci, "Chaos card", "Карта Хаоса", "混沌卡");
		I(1, it_mastercard, "MasterCard", "MasterCard", "万事达卡");
		I(1, it_mastercard_golden, "Golden card", "Золотая карта", "金卡");
		I(1, it_playcard, "Playing card", "Игральная карта", "扑克牌");
		I(1, it_hand, "Hand", "Рука", "手");
		I(1, it_hand2, "Black hand", "Чёрная рука", "黑手");
		I(1, it_hand3, "Yellow hand", "Жёлтая рука", "黄手");
		I(1, it_key_yellow, "Yellow key", "Жёлтый ключ", "黄钥匙");
		I(1, it_key_white, "White key", "Белый ключ", "白钥匙");
		I(1, it_lostkey, "Lost key", "Потерянный ключ", "遗失的钥匙");
		I(2, it_helmet, "Helmet", "Шлем", "头盔");
		I(2, it_finehelmet, "Heavy helmet", "Тяж. шлем", "重型头盔");
		I(2, it_vest, "Vest", "Бронежилет", "防弹衣");
		I(2, it_finevest, "Heavy vest", "Тяж. бронежилет", "重型防弹衣");
		I(2, it_veryfinevest, "Bulky vest", "Громоздкий жилет", "笨重防弹衣");
		I(2, it_corrvest, "Corrosive vest", "Едкий жилет", "腐蚀防弹衣");
		I(2, it_gasmask, "Gas mask", "Противогаз", "防毒面具");
		I(2, it_finegasmask, "Gas mask+", "Противогаз+", "防毒面具+");
		I(2, it_veryfinegasmask, "Gas mask++", "Противогаз++", "防毒面具++");
		I(2, it_gasmask148, "Heavy gas mask", "Тяж. противогаз", "重型防毒面具");
		I(2, it_hazmatsuit, "Hazmat suit", "Костюм РХБЗ", "防化服");
		I(2, it_finehazmatsuit, "Hazmat+", "РХБЗ+", "防化服+");
		I(2, it_veryfinehazmatsuit, "Hazmat++", "РХБЗ++", "防化服++");
		I(2, it_hazmatsuit148, "Heavy hazmat", "Тяж. РХБЗ", "重型防化服");
		I(2, it_backpack, "Backpack", "Рюкзак", "背包");
		I(2, it_headphones, "Headphones", "Наушники", "耳机");
		I(3, it_nvg, "NVG", "ПНВ", "夜视仪");
		I(3, it_finenvg, "NVG+", "ПНВ+", "夜视仪+");
		I(3, it_veryfinenvg, "NVG++", "ПНВ++", "夜视仪++");
		I(3, it_scramble, "SCRAMBLE", "SCRAMBLE", "SCRAMBLE");
		I(3, it_finescramble, "SCRAMBLE+", "SCRAMBLE+", "SCRAMBLE+");
		I(3, it_radio, "Radio", "Рация", "对讲机");
		I(3, it_18vradio, "Radio 18V", "Рация 18V", "对讲机 18V");
		I(3, it_fineradio, "Radio+", "Рация+", "对讲机+");
		I(3, it_veryfineradio, "Radio++", "Рация++", "对讲机++");
		I(3, it_nav, "S-NAV", "Навигатор", "S-NAV 导航仪");
		I(3, it_nav300, "S-NAV 300", "Навигатор 300", "S-NAV 300");
		I(3, it_nav310, "S-NAV 310", "Навигатор 310", "S-NAV 310");
		I(3, it_navulti, "S-NAV Ultimate", "Навигатор Ultimate", "S-NAV Ultimate");
		I(3, it_e_reader, "E-reader", "Э-книга", "电子阅读器");
		I(3, it_e_reader20, "E-reader 2.0", "Э-книга 2.0", "电子阅读器 2.0");
		I(3, it_e_readerulti, "E-reader Ultimate", "Э-книга Ultimate", "电子阅读器 Ultimate");
		I(3, it_bat, "9V battery", "Батарейка 9V", "9V 电池");
		I(3, it_coarsebat, "4.5V battery", "Батарейка 4.5V", "4.5V 电池");
		I(3, it_finebat, "18V battery", "Батарейка 18V", "18V 电池");
		I(3, it_veryfinebat, "999V battery", "Батарейка 999V", "999V 电池");
		I(3, it_killbat, "Strange battery", "Странная батарейка", "奇怪的电池");
		I(3, it_electronics, "Electronics", "Электроника", "电子元件");
		I(3, it_stemtex, "Stemtex", "Stemtex", "Stemtex");
		I(4, it_firstaid, "First aid kit", "Аптечка", "急救包");
		I(4, it_finefirstaid, "Small first aid kit", "Мал. аптечка", "小急救包");
		I(4, it_firstaid2, "Blue first aid kit", "Синяя аптечка", "蓝色急救包");
		I(4, it_veryfinefirstaid, "Strange bottle", "Странная бутылка", "奇怪的瓶子");
		I(4, it_syringe, "Syringe", "Шприц", "注射器");
		I(4, it_finesyringe, "Syringe+", "Шприц+", "注射器+");
		I(4, it_veryfinesyringe, "Syringe++", "Шприц++", "注射器++");
		I(4, it_syringeinf, "Infected syringe", "Заражённый шприц", "感染的注射器");
		I(4, it_eyedrops, "Eyedrops", "Глазные капли", "眼药水");
		I(4, it_eyedrops2, "Red eyedrops", "Красные капли", "红色眼药水");
		I(4, it_fineeyedrops, "Eyedrops+", "Капли+", "眼药水+");
		I(4, it_veryfineeyedrops, "Eyedrops++", "Капли++", "眼药水++");
		I(4, it_pill, "Pill", "Таблетка", "药丸");
		I(5, it_scp005, "SCP-005", "SCP-005", "SCP-005");
		I(5, it_coarse005, "SCP-005 (coarse)", "SCP-005 (грубый)", "SCP-005（粗糙）");
		I(5, it_crystal005, "SCP-005 (crystal)", "SCP-005 (кристалл)", "SCP-005（水晶）");
		I(5, it_scp148, "SCP-148", "SCP-148", "SCP-148");
		I(5, it_scp148ingot, "SCP-148 ingot", "Слиток SCP-148", "SCP-148 锭");
		I(5, it_scp268, "SCP-268", "SCP-268", "SCP-268");
		I(5, it_fine268, "SCP-268+", "SCP-268+", "SCP-268+");
		I(5, it_cap, "Cap", "Кепка", "帽子");
		I(5, it_scp420j, "SCP-420-J", "SCP-420-J", "SCP-420-J");
		I(5, it_joint, "Joint", "Косяк", "大麻烟");
		I(5, it_joint_smelly, "Smelly joint", "Вонючий косяк", "难闻的大麻烟");
		I(5, it_scp427, "SCP-427", "SCP-427", "SCP-427");
		I(5, it_scp500, "SCP-500", "SCP-500", "SCP-500");
		I(5, it_scp500pill, "SCP-500 pill", "Таблетка SCP-500", "SCP-500 药丸");
		I(5, it_scp500pilldeath, "SCP-500 pill (poison)", "Таблетка-500 (яд)", "SCP-500 药丸（毒）");
		I(5, it_scp513, "SCP-513", "SCP-513", "SCP-513");
		I(5, it_fine513, "SCP-513+", "SCP-513+", "SCP-513+");
		I(5, it_scp714, "SCP-714", "SCP-714", "SCP-714");
		I(5, it_coarse714, "SCP-714 (coarse)", "SCP-714 (грубое)", "SCP-714（粗糙）");
		I(5, it_fine714, "SCP-714+", "SCP-714+", "SCP-714+");
		I(5, it_ring, "Ring", "Кольцо", "戒指");
		I(5, it_scp860, "SCP-860", "SCP-860", "SCP-860");
		I(5, it_fine860, "SCP-860+", "SCP-860+", "SCP-860+");
		I(5, it_scp1025, "SCP-1025", "SCP-1025", "SCP-1025");
		I(5, it_fine1025, "SCP-1025+", "SCP-1025+", "SCP-1025+");
		I(5, it_scp1123, "SCP-1123", "SCP-1123", "SCP-1123");
		I(5, it_scp1499, "SCP-1499", "SCP-1499", "SCP-1499");
		I(5, it_fine1499, "SCP-1499+", "SCP-1499+", "SCP-1499+");
		I(5, it_scp2022, "SCP-2022", "SCP-2022", "SCP-2022");
		I(5, it_scp2022pill, "SCP-2022 pill", "Таблетка SCP-2022", "SCP-2022 药丸");
		I(6, it_paper, "Document", "Документ", "文件");
		I(6, it_oldpaper, "Old document", "Старый документ", "旧文件");
		I(6, it_origami, "Origami", "Оригами", "折纸");
		I(6, it_badge, "Badge", "Бейдж", "徽章");
		I(6, it_badge2, "Badge 2", "Бейдж 2", "徽章 2");
		I(6, it_ticket, "Ticket", "Билет", "票");
		I(6, it_book, "Book", "Книга", "书");
		I(6, it_clipboard, "Tablet", "Планшет", "写字板");
		I(6, it_wallet, "Wallet", "Кошелёк", "钱包");
		I(6, it_cup, "Cup", "Стакан", "杯子");
		I(6, it_emptycup, "Empty cup", "Пустой стакан", "空杯子");
		I(6, it_cigarette, "Cigarette", "Сигарета", "香烟");
		I(6, it_coin, "Coin", "Монета", "硬币");
		I(6, it_25ct, "Quarter", "Монета 25 ц.", "25 美分硬币");
		I(6, it_pizza, "Pizza", "Пицца", "披萨");
	}

	// ======================= start =======================

	void Create()
	{
		LoadCfg();
		Strings();
		FillItems();
		Net_CloseAll(); // after a script reload old connections stay in the DLL
		RegisterCallback(PlayerConnect_c, OnJoin);
		RegisterCallback(PlayerDisconnect_c, OnLeave);
		RegisterCallback(PlayerDeath_c, OnDeath);
		RegisterCallback(ServerConsole_c, OnConsole);
		CreateTimer(Tick, 100, true);
		Log("tech", G + T("loaded") + X);
	}

	void LoadCfg()
	{
		file f;
		if(f.open(CFG, "r") < 0) { print("[Discord] " + CFG + " not found, Discord link is off"); return; }
		while(!f.isEndOfFile()) {
			string line = f.readLine();
			int eq = line.findFirst("=");
			if(eq <= 0) continue;
			string k = line.substr(0, eq).trim().lower();
			string v = line.substr(eq + 1).trim();
			if(k == "host") Host = v;
			else if(k == "port") Port = parseInt(v);
			else if(k == "token") Token = v;
			else if(k == "lang") Lang = v.lower();
		}
		f.close();
		if(Lang != "ru" && Lang != "zh") Lang = "en";
		Enabled = Host != "" && Port > 0 && Token != "";
		print(Enabled ? "[Discord] bot: " + Host + ":" + Port + ", language: " + Lang : "[Discord] " + CFG + " is missing host/port/token");
	}

	// ======================= strings and sending =======================

	// foreign text (names, chat): drop markup bytes and ESC
	string U(string s)
	{
		string o = "";
		for(uint i = 0; i < s.length(); i++) {
			uint8 c = s[i];
			if(c == 1 || c == 27) continue;
			o += s.substr(i, 1);
		}
		return o;
	}

	string Esc(string s)
	{
		string o = "";
		for(uint i = 0; i < s.length(); i++) {
			uint8 c = s[i];
			if(c == 92) o += "\\\\";
			else if(c == 9) o += "\\t";
			else if(c == 10) o += "\\n";
			else if(c == 13) continue;
			else o += s.substr(i, 1);
		}
		return o;
	}

	string Unesc(string s)
	{
		string o = "";
		for(uint i = 0; i < s.length(); i++) {
			uint8 c = s[i];
			if(c == 92 && i + 1 < s.length()) {
				uint8 n = s[i + 1];
				if(n == 116) o += "\t";
				else if(n == 110) o += "\n";
				else o += s.substr(i + 1, 1);
				i++;
			}
			else o += s.substr(i, 1);
		}
		return o;
	}

	void Raw(string line, bool queue = true)
	{
		if(!Enabled) return;
		if(State == 2 && Conn != 0) { Net_Send(Conn, line); return; }
		if(!queue) return;
		if(Queue.size() >= QUEUE_MAX) Queue.removeAt(0);
		Queue.push_back(line);
	}

	void Send(string type, const array<string> &in fields, bool queue = true)
	{
		string line = type;
		for(uint i = 0; i < fields.size(); i++) line += "\t" + Esc(fields[i]);
		Raw(line + "\n", queue);
	}

	array<string> L(string a) { array<string> r; r.push_back(a); return r; }
	array<string> L(string a, string b) { array<string> r; r.push_back(a); r.push_back(b); return r; }
	array<string> L(string a, string b, string c) { array<string> r; r.push_back(a); r.push_back(b); r.push_back(c); return r; }

	void Log(string cat, string text)
	{
		Raw("LOG\t" + cat + "\t" + Esc(text) + "\n");
	}

	// ======================= connection =======================

	void Tick()
	{
		Ticks++;
		if(!Enabled) return;
		if(Conn == 0) {
			if(RetryIn > 0) { RetryIn--; return; }
			Conn = Net_Open(Host, Port);
			State = 0; Silent = 0;
			return;
		}
		int st = Net_Pump(Conn);
		if(st < 0) { Drop(Net_Error(Conn), 100); return; }
		if(st == 1 && State == 0) {
			State = 1;
			Net_Send(Conn, "HELLO\t" + Esc(Token) + "\t" + PROTO + "\n");
		}
		int n = 0;
		while(Conn != 0 && n < 50 && Net_HasLine(Conn)) {
			string line = Net_ReadLine(Conn);
			Silent = 0; n++;
			Handle(line);
		}
		if(Conn == 0) return;
		Silent++;
		if(Silent > 900) { Drop(T("silent"), 50); return; }
		if(State == 2 && (Ticks % 150) == 0) SendStatus();
	}

	void Drop(string why, int retry)
	{
		if(WasUp) print("[Discord] lost connection to the bot: " + why);
		WasUp = false;
		if(Conn != 0) Net_Close(Conn);
		Conn = 0; State = -1; RetryIn = retry;
	}

	void Handle(string line)
	{
		array<string>@ f = line.split("\t");
		if(@f == null || f.size() == 0) return;
		for(uint i = 1; i < f.size(); i++) f[i] = Unesc(f[i]);
		string t = f[0];

		if(t == "PING") { Net_Send(Conn, "PONG\n"); return; }
		if(t == "WELCOME") {
			State = 2;
			WasUp = true;
			print("[Discord] connected to the bot, queued lines: " + Queue.size());
			for(uint i = 0; i < Queue.size(); i++) Net_Send(Conn, Queue[i]);
			Queue.resize(0);
			SendCatalog();
			SendStatus();
			for(uint i = 0; i < connPlayers.size(); i++) {
				Player p = connPlayers[i];
				if(p != NULL && !p.IsBot()) Send("JOIN", L(p.GetSteamID(), U(p.GetName())));
			}
			return;
		}
		if(t == "DENY") { print("[Discord] the bot refused the connection: " + (f.size() > 1 ? f[1] : "")); Drop(T("denied"), 600); return; }
		if(t == "CMD" && f.size() >= 5) { RunCmd(f); return; }
		if(t == "PERMS" && f.size() >= 3) { SetDsLevel(parseUInt(f[1]), parseInt(f[2])); return; }
		if(t == "LINKED" && f.size() >= 3) {
			Player p = BySteam(f[1]);
			if(p != NULL) {
				LinkCode[p.GetIndex()] = 0;
				chat.SendPlayer(p, "&colr[114 137 218][Discord] &colr[110 200 110]" + F("linked", "&col[ffffff]" + f[2]));
			}
			return;
		}
	}

	// ======================= admin levels from Discord =======================

	int FileLevel(uint64 sid)
	{
		for(uint i = 0; i < AdminPanel::Admins.size(); i++) if(AdminPanel::Admins[i].steamid == sid) return AdminPanel::Admins[i].level;
		return 0;
	}

	int LevelOf(uint64 sid) { return FileLevel(sid); }

	void SetDsLevel(uint64 sid, int level)
	{
		if(sid == 0) return;
		if(level < 0) level = 0;
		if(level > 5) level = 5;
		int k = DsSid.find(sid);
		int before = FileLevel(sid);
		if(k < 0) {
			if(level == 0) return;
			DsSid.push_back(sid); DsLevel.push_back(level); DsBase.push_back(before);
			k = int(DsSid.size()) - 1;
		}
		int base = DsBase[k];
		int target = level > base ? level : base;
		if(level == 0) { DsSid.removeAt(k); DsLevel.removeAt(k); DsBase.removeAt(k); }
		else DsLevel[k] = level;
		if(target == before) return;
		AdminPanel::SetAdmin(sid, target, false);   // false: admins/ files are not touched
		Player p = BySteam(formatUInt(sid));
		if(p == NULL) return;
		p.SetAdmin(target > 0);
		if(target > base) chat.SendPlayer(p, "&colr[114 137 218][Discord] &col[ffffff]" + F("perm_on", "" + target));
		else chat.SendPlayer(p, "&colr[114 137 218][Discord] &col[ffffff]" + T("perm_off"));
	}

	// ======================= data for the bot =======================

	string CatName(int cat)
	{
		Category@ c = Roles::GetCategory(cat);
		return @c != null ? U(StripColor(c.name)) : "";
	}

	// "&colr[..]" / "&col[..]" / "&r[]" markup out of stock names
	string StripColor(string s)
	{
		string o = "";
		for(uint i = 0; i < s.length(); i++) {
			if(s.substr(i, 1) == "&") {
				int e = s.findFirst("]", i);
				if(e > int(i) && e - int(i) < 24) { i = uint(e); continue; }
			}
			o += s.substr(i, 1);
		}
		return o;
	}

	void SendCatalog()
	{
		array<string> roles;
		for(uint i = 0; i < Roles::roles.size(); i++) {
			Role@ r = Roles::roles[i];
			if(@r == null) continue;
			roles.push_back("" + i + US + U(StripColor(r.name)) + US + CatName(r.category));
		}
		Send("ROLES", roles);
		array<string> items;
		for(uint i = 0; i < ItId.size(); i++) items.push_back("" + ItId[i] + US + ItemName(i) + US + T("tab" + ItTab[i]));
		Send("ITEMS", items);
	}

	void SendStatus()
	{
		array<string> f;
		int humans = 0;
		array<string> pl;
		for(uint i = 0; i < connPlayers.size(); i++) {
			Player p = connPlayers[i];
			if(p == NULL || p.IsBot()) continue;
			humans++;
			info_Player@ info = GetPlayerInfo(p);
			Role@ r = null;
			if(@info != null) @r = info.pClass;
			pl.push_back(U(p.GetName()) + US + p.GetSteamID() + US + RoleName(r) + US + RoleAnsi(r) + US + p.GetIndex());
		}
		f.push_back("" + humans);
		f.push_back("" + server.maxplayers);
		f.push_back(Round::IsStarted() ? "1" : "0");
		f.push_back("" + Round::GetTimer());
		for(uint i = 0; i < pl.size(); i++) f.push_back(pl[i]);
		Send("STATUS", f, false);
	}

	// ======================= names and colours =======================

	string RoleName(Role@ r)
	{
		if(@r == null) return T("lobby");
		return U(StripColor(r.name));
	}

	// nearest log colour letter for a role colour
	string RoleAnsi(Role@ r)
	{
		if(@r == null || r.roleid == 0) return "d";
		int cr = r.color.R(), cg = r.color.G(), cb = r.color.B();
		int hi = cr > cg ? (cr > cb ? cr : cb) : (cg > cb ? cg : cb);
		if(hi < 60) return "w";
		bool rr = cr > hi * 6 / 10, gg = cg > hi * 6 / 10, bb = cb > hi * 6 / 10;
		if(rr && gg && bb) return "w";
		if(rr && gg) return "y";
		if(rr && bb) return "m";
		if(gg && bb) return "c";
		if(rr) return "r";
		if(gg) return "g";
		return "b";
	}

	string RoleTag(Role@ r) { return Mk(RoleAnsi(r)) + RoleName(r) + X; }

	// "Name [role]" in the role colour
	string PName(Player p)
	{
		if(p == NULL) return "?";
		info_Player@ info = GetPlayerInfo(p);
		Role@ r = null;
		if(@info != null) @r = info.pClass;
		return Mk(RoleAnsi(r)) + U(p.GetName()) + X + D + " [" + RoleName(r) + "]" + X;
	}

	string Who(Player p) { return W + U(p.GetName()) + X + D + " (" + p.GetSteamID() + ")" + X; }

	Player BySteam(string sid)
	{
		for(uint i = 0; i < connPlayers.size(); i++) if(connPlayers[i] != NULL && connPlayers[i].GetSteamID() == sid) return connPlayers[i];
		return NULL;
	}

	// player by name / #index / SteamID
	Player Find(string q)
	{
		q = q.trim();
		if(q == "") return NULL;
		if(q.substr(0, 1) == "#") { Player p = GetPlayer(parseInt(q.substr(1))); return p; }
		Player byPart = NULL; int parts = 0;
		string ql = q.lower();
		for(uint i = 0; i < connPlayers.size(); i++) {
			Player p = connPlayers[i];
			if(p == NULL) continue;
			if(p.GetSteamID() == q || p.GetName().lower() == ql) return p;
			if(p.GetName().lower().findFirst(ql) >= 0) { byPart = p; parts++; }
		}
		return parts == 1 ? byPart : NULL;
	}

	int Humans()
	{
		int n = 0;
		for(uint i = 0; i < connPlayers.size(); i++) if(connPlayers[i] != NULL && !connPlayers[i].IsBot()) n++;
		return n;
	}

	bool IsSteamId(string s)
	{
		if(s.length() != 17 || s.substr(0, 4) != "7656") return false;
		for(uint i = 0; i < s.length(); i++) if(s[i] < 48 || s[i] > 57) return false;
		return true;
	}

	bool IsIP(string s)
	{
		array<string>@ v = s.split(".");
		if(v.size() != 4) return false;
		for(uint i = 0; i < 4; i++) {
			if(v[i].length() == 0 || v[i].length() > 3) return false;
			for(uint c = 0; c < v[i].length(); c++) if(v[i][c] < 48 || v[i][c] > 57) return false;
			if(parseInt(v[i]) > 255) return false;
		}
		return true;
	}

	string Mins(int sec) { return (sec >= 3600 ? "" + (sec / 3600) + " " + T("h") + " " : "") + ((sec / 60) % 60) + " " + T("min"); }

	// ======================= game events =======================

	void OnJoin(Player p)
	{
		if(p == NULL || p.IsBot()) return;
		int i = p.GetIndex();
		if(GlobalBans.Contains(parseUInt(p.GetSteamID()), IPToDecimal(p.GetIP())) >= 0) {
			Log("punish", R + "⛔" + X + " " + F("ban_try", Who(p)) + D + " · " + p.GetIP() + X);
			return;
		}
		JoinTime[i] = datetime().time;
		LinkCode[i] = 0;
		Log("join", G + "+" + X + " " + Who(p) + D + " · " + p.GetIP() + " · " + Humans() + "/" + server.maxplayers + X);
		Send("JOIN", L(p.GetSteamID(), U(p.GetName())), false);
	}

	void OnLeave(Player p)
	{
		if(p == NULL || p.IsBot()) return;
		int i = p.GetIndex();
		string dur = "";
		if(JoinTime[i] > 0) dur = D + " · " + Mins(int(datetime().time - JoinTime[i])) + X;
		JoinTime[i] = 0;
		LinkCode[i] = 0;
		Log("join", R + "−" + X + " " + F("left", Who(p)) + dur);
		Send("LEAVE", L(p.GetSteamID()), false);
	}

	// chat (from players.as OnChat). true = handled, the message is hidden
	bool OnChat(Player p, string msg)
	{
		if(p == NULL) return false;
		string m = msg.trim().lower();
		if(m == "!link" || m == "!привязать" || m == "!绑定") { LinkRequest(p); return true; }
		if(!p.IsBot()) Log("chat", PName(p) + D + ":" + X + " " + U(msg));
		return false;
	}

	void LinkRequest(Player p)
	{
		int i = p.GetIndex();
		if(State != 2) { chat.SendPlayer(p, "&colr[205 60 60]" + T("no_bot")); return; }
		uint64 now = datetime().time;
		if(LinkCode[i] == 0 || LinkUntil[i] < now) {
			LinkCode[i] = rand(100000, 999999);
			LinkUntil[i] = now + 600;
		}
		Send("LINKCODE", L("" + LinkCode[i], p.GetSteamID(), U(p.GetName())));
		chat.SendPlayer(p, "&colr[114 137 218][Discord] &colr[240 200 80]" + F("link_code", "" + LinkCode[i]));
	}

	string Reason(string r)
	{
		if(r == "in head") return T("in_head");
		if(r == "by explosion") return T("explosion");
		if(r == "for unknown reason") return T("unknown");
		return U(r);
	}

	// from KillPlayer (players.as), before dest.Kill()
	void OnKill(Player dest, Player killer, string reason)
	{
		if(dest == NULL) return;
		KillTick[dest.GetIndex()] = Ticks;
		string why = reason != "" ? D + " (" + Reason(reason) + ")" + X : "";
		if(killer == NULL || killer == dest) { Log("kill", D + "☠" + X + " " + F("died", PName(dest)) + why); return; }
		string line = R + "☠" + X + " " + F("killed", PName(killer), PName(dest)) + why;
		bool tk = IsPlayerFriend(killer, dest);
		if(tk) line += " " + R + BOLD + T("teamkill") + X;
		Log("kill", line);
		if(tk) Log("admin", line);
	}

	void OnDeath(Player p, Corpse c)
	{
		if(p == NULL) return;
		int i = p.GetIndex();
		if(KillTick[i] > 0 && Ticks - KillTick[i] <= 20) { KillTick[i] = 0; return; } // already logged from KillPlayer
		Log("kill", D + "☠" + X + " " + F("died", PName(p)));
	}

	// from SetPlayerRole (players.as)
	void OnRole(Player p, Role@ r)
	{
		if(p == NULL || @r == null || r.roleid == 0 || p.IsBot()) return;
		Log("game", D + "↪" + X + " " + W + U(p.GetName()) + X + " → " + RoleTag(r));
	}

	void OnEscape(Player p, bool cuffed)
	{
		Log("game", G + "⇪" + X + " " + F(cuffed ? "escaped_cuffed" : "escaped", PName(p)));
	}

	void OnRoundStart()
	{
		Log("game", BOLD + Y + "══════ " + F("round_start", "" + Humans()) + " ══════" + X);
		SendStatus();
	}

	void OnRoundEnd(int cat)
	{
		string who = T(cat <= 0 ? "draw_time" : "draw");
		if(cat == CATEGORY_INMATE) who = T("w_inmate");
		else if(cat == CATEGORY_STAFF) who = T("w_staff");
		else if(cat == CATEGORY_SECURITY) who = T("w_security");
		else if(cat == CATEGORY_ANOMALY) who = T("w_anomaly");
		else if(cat == CATEGORY_GOC) who = T("w_goc");
		else if(cat > 0) { string n = CatName(cat); if(n != "") who = n; }
		Log("game", BOLD + Y + "══════ " + F("round_end", who) + " ══════" + X);
	}

	// from Round::SpawnWave (round.as): the first role of the arriving squad
	void OnWave(Role@ r)
	{
		if(@r == null) return;
		string n = RoleName(r);
		if(r.category == CATEGORY_GOC) n = T("t_goc");
		else if(r.category == CATEGORY_INMATE) n = T("t_chaos");
		else if(r.category == CATEGORY_SECURITY) n = T("t_mtf");
		Log("game", C + "⚑" + X + " " + F("wave", BOLD + n + X));
	}

	bool OnConsole(string cmd)
	{
		if(cmd.findFirst("doorcontrol") != 0) Log("admin", D + T("console") + X + " " + U(cmd));
		return true;
	}

	// ======================= commands from Discord =======================

	void Reply(string id, bool ok, string text)
	{
		Send("REPLY", L(id, ok ? "1" : "0", text), false);
	}

	string Arg(array<string>@ f, uint i) { return i < f.size() ? f[i] : ""; }

	// SteamID-bans get IP = -1 and IP-bans get SteamID = 1: these values match no real player
	// (the stock 0 in one of the fields could match bots and lift other bans on unban).
	void PushBan(string key, string reason, int minutes)
	{
		uint64 until = minutes > 0 ? datetime().time + (60 * minutes) : 0;
		if(IsIP(key)) GlobalBans.Push(uint64(1), IPToDecimal(key), reason, until);
		else GlobalBans.Push(parseUInt(key), -1, reason, until);
		GlobalBans.Save();
		for(int i = connPlayers.size() - 1; i >= 0; i--) {
			if(connPlayers[i].GetSteamID() == key || connPlayers[i].GetIP() == key) connPlayers[i].Kick(CODE_BANNED);
		}
	}

	int Unban(string key)
	{
		int removed = 0;
		bool ip = IsIP(key);
		uint64 sid = parseUInt(key);
		int dec = IPToDecimal(key);
		for(int i = int(GlobalBans.bans.size()) - 1; i >= 0; i--) {
			if((ip && GlobalBans.bans[i].bIP == dec) || (!ip && GlobalBans.bans[i].bSteamID == sid)) {
				GlobalBans.bans.removeAt(i);
				removed++;
			}
		}
		if(removed > 0) GlobalBans.Save();
		return removed;
	}

	string BanKey(BanValue@ b) { return b.bSteamID > 1 ? formatUInt(b.bSteamID) : DottedIP(b.bIP); }

	// CMD id actor level cmd args...
	void RunCmd(array<string>@ f)
	{
		string id = f[1];
		string actor = U(f[2]);
		int lvl = parseInt(f[3]);
		string cmd = f[4];
		string by = M + "[Discord] " + actor + X + ": ";

		if(cmd == "say") {
			string text = Arg(f, 5);
			chat.Send("&colr[114 137 218][Discord] &colr[240 200 80]" + actor + "&col[ffffff]: " + text);
			Log("admin", by + F("say_log", U(text)));
			Reply(id, true, T("sent"));
			return;
		}
		if(cmd == "kick") {
			string q = Arg(f, 5);
			Player t = Find(q);
			if(t == NULL) { Reply(id, false, F("not_found", q)); return; }
			if(AdminPanel::GetAdminLevel(t) >= lvl) { Reply(id, false, F("higher", t.GetName())); return; }
			string why = Arg(f, 6);
			chat.SendPlayer(t, "&colr[205 60 60]" + T("kicked_you") + (why != "" ? ": " + why : "."));
			string line = by + F("kick_log", Who(t)) + (why != "" ? " · " + U(why) : "");
			t.Kick(CODE_KICKED);
			Log("admin", line); Log("punish", line);
			Reply(id, true, F("kicked", t.GetName()));
			return;
		}
		if(cmd == "ban") {
			string q = Arg(f, 5).trim();
			Player t = Find(q);
			string key, name;
			if(t != NULL) {
				if(AdminPanel::GetAdminLevel(t) >= lvl) { Reply(id, false, F("higher", t.GetName())); return; }
				key = t.GetSteamID(); name = t.GetName();
			}
			else {
				if(!IsSteamId(q) && !IsIP(q)) { Reply(id, false, F("not_found_ban", q)); return; }
				if(IsSteamId(q) && LevelOf(parseUInt(q)) >= lvl) { Reply(id, false, F("higher", q)); return; }
				key = q;
			}
			int minutes = parseInt(Arg(f, 6));
			string why = Arg(f, 7);
			if(why == "") why = T("no_reason");
			PushBan(key, why, minutes);
			string len = minutes > 0 ? "" + minutes + " " + T("min") : T("forever");
			string who = (name != "" ? name + " " : "") + "(" + key + ")";
			string line = by + F("ban_log", W + U(who) + X, len, U(why));
			Log("admin", line); Log("punish", line);
			Reply(id, true, F("banned", who, len, why));
			return;
		}
		if(cmd == "unban") {
			string key = Arg(f, 5).trim();
			int n = Unban(key);
			if(n == 0) { Reply(id, false, F("no_bans_for", key)); return; }
			string line = by + F("unban_log", key);
			Log("admin", line); Log("punish", line);
			Reply(id, true, F("unbanned", key, "" + n));
			return;
		}
		if(cmd == "bans") {
			string s;
			uint64 now = datetime().time;
			int shown = 0;
			for(int i = int(GlobalBans.bans.size()) - 1; i >= 0 && shown < 25; i--) {
				BanValue@ b = GlobalBans.bans[i];
				if(b.bTime > 0 && b.bTime < now) continue;
				s += BanKey(b) + " · " + (b.bTime == 0 ? T("forever") : F("left_min", "" + ((b.bTime - now) / 60))) + " · " + b.bReason + "\n";
				shown++;
			}
			Reply(id, true, shown == 0 ? T("no_bans") : s);
			return;
		}
		if(cmd == "warn") {
			string q = Arg(f, 5);
			Player t = Find(q);
			if(t == NULL) { Reply(id, false, F("not_found", q)); return; }
			string why = Arg(f, 6);
			t.SendMessage(F("warn_you", why), 8.0);
			chat.SendPlayer(t, "&colr[205 60 60]" + F("warn_you", "&col[ffffff]" + why));
			string line = by + F("warn_log", Who(t), U(why));
			Log("admin", line); Log("punish", line);
			Reply(id, true, F("warned", t.GetName()));
			return;
		}
		if(cmd == "give") {
			string q = Arg(f, 5);
			Player t = Find(q);
			if(t == NULL) { Reply(id, false, F("not_found", q)); return; }
			int item = parseInt(Arg(f, 6));
			int k = ItId.find(item);
			if(k < 0) { Reply(id, false, T("no_item")); return; }
			Items it = world.CreateItem(item);
			if(it == NULL) { Reply(id, false, T("give_fail")); return; }
			it.SetPicker(t);
			Log("admin", by + F("give_log", ItemName(k), Who(t)));
			Reply(id, true, F("given", ItemName(k), t.GetName()));
			return;
		}
		if(cmd == "role") {
			string q = Arg(f, 5);
			Player t = Find(q);
			if(t == NULL) { Reply(id, false, F("not_found", q)); return; }
			int ri = parseInt(Arg(f, 6));
			if(ri < 0 || ri >= int(Roles::roles.size()) || @Roles::roles[ri] == null) { Reply(id, false, T("no_role")); return; }
			Role@ r = Roles::roles[ri];
			info_Player@ info = GetPlayerInfo(t);
			if(@info != null && info.pClass is r) @info.pClass = null;
			SetPlayerRole(t, r);
			Log("admin", by + F("role_log", RoleTag(r), Who(t)));
			Reply(id, true, F("role_set", RoleName(r), t.GetName()));
			return;
		}
		if(cmd == "wave") {
			bool any = false;
			for(uint i = 0; i < connPlayers.size(); i++) {
				info_Player@ info = GetPlayerInfo(connPlayers[i]);
				if(@info != null && @info.pClass != null && info.pClass.roleid == 0) { any = true; break; }
			}
			if(!any) { Reply(id, false, T("no_spect")); return; }
			Round::SpawnWave();
			Log("admin", by + T("wave_log"));
			Reply(id, true, T("wave_ok"));
			return;
		}
		if(cmd == "round") {
			if(Arg(f, 5) == "start") {
				if(Round::IsStarted()) { Reply(id, false, T("round_on")); return; }
				Round::Start(); Log("admin", by + T("rstart_log")); Reply(id, true, T("rstart_ok")); return;
			}
			Round::Reload(); Log("admin", by + T("rre_log")); Reply(id, true, T("rre_ok")); return;
		}
		if(cmd == "restart") {
			Log("admin", by + T("restart_log"));
			Log("tech", by + T("restart_log"));
			Reply(id, true, T("restart_ok"));
			Net_Pump(Conn); // get the reply out before the restart
			server.Restart();
			return;
		}
		if(cmd == "console") {
			string c = Arg(f, 5);
			server.Console(c);
			Log("admin", by + F("console_log", U(c)));
			Reply(id, true, F("console_ok", c));
			return;
		}
		Reply(id, false, F("unknown_cmd", cmd));
	}
}
