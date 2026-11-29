#!/usr/bin/env python3
"""CB2 Discord Link: adds the discordlink.as hooks to the Breach gamemode.

Usage:  python3 patch_breach.py <path to Gamemodes/Breach>
        python patch_breach.py "C:\\SCPCB2Server\\Server\\Gamemodes\\Breach"

What it changes (each change once, running it again changes nothing):
  breach.as   #include "discordlink.as" and DiscordLink::Create();
  players.as  KillPlayer -> OnKill, SetPlayerRole -> OnRole, escapes -> OnEscape, OnChat -> OnChat (!link)
  round.as    round start -> OnRoundStart, round end -> OnRoundEnd, reinforcement wave -> OnWave
Before the first change it saves a copy of every file as <name>.bak-discordlink.
Written for the stock Breach from the cbmrserver Tools folder. On a modified Breach the hooks whose
anchors are missing are reported and skipped; add those lines by hand (see README).
"""
import os, re, shutil, sys

TAG = ' // [Discord Link]'


def rd(p):
    with open(p, encoding='utf-8', errors='surrogateescape') as f:
        return f.read()


def wr(p, s):
    with open(p, 'w', encoding='utf-8', errors='surrogateescape', newline='') as f:
        f.write(s)


def main():
    if len(sys.argv) < 2:
        print(__doc__)
        return 2
    br = sys.argv[1]
    files = {n: os.path.join(br, n) for n in ('breach.as', 'players.as', 'round.as')}
    for n, p in files.items():
        if not os.path.isfile(p):
            print('ERROR: not found ' + p)
            return 1
    if not os.path.isfile(os.path.join(br, 'discordlink.as')):
        print('WARNING: discordlink.as is not in ' + br + ' yet, copy it there before starting the server')
    src = {n: rd(p) for n, p in files.items()}
    out = dict(src)
    ok, skipped = [], []

    def hook(name, fname, marker, pattern, repl):
        s = out[fname]
        if marker in s:
            ok.append(name + ' (already there)')
            return
        s2, n = re.subn(pattern, repl, s, count=1)
        if n:
            out[fname] = s2
            ok.append(name)
        else:
            skipped.append(name + ' in ' + fname)

    # line ending of each file: keep CRLF files CRLF
    def nl(fname):
        return '\r\n' if '\r\n' in src[fname] else '\n'

    n_br, n_pl, n_rn = nl('breach.as'), nl('players.as'), nl('round.as')

    hook('include', 'breach.as', '#include "discordlink.as"',
         r'((?:^|\n)#include "[^"\n]+"[^\n]*)(?![\s\S]*\n#include)', lambda m: m.group(1) + n_br + '#include "discordlink.as"' + TAG)
    hook('Create', 'breach.as', 'DiscordLink::Create();',
         r'(\n([ \t]*)Lobby::Create\(\);[^\r\n]*)', lambda m: m.group(1) + n_br + m.group(2) + 'DiscordLink::Create();' + TAG)

    hook('kill', 'players.as', 'DiscordLink::OnKill(',
         r'(void KillPlayer\(Player dest, Player killer, string reason = ""\)\s*\{)',
         lambda m: m.group(1) + n_pl + '\tDiscordLink::OnKill(dest, killer, reason);' + TAG)
    hook('role', 'players.as', 'DiscordLink::OnRole(',
         r'(void SetPlayerRole\(Player p, Role@ targetRole, int texture = -1\)\s*\{)',
         lambda m: m.group(1) + n_pl + '\tDiscordLink::OnRole(p, targetRole);' + TAG)
    hook('escape', 'players.as', 'DiscordLink::OnEscape(p, false)',
         r'(if\(seq\.category == playerInfo\.pClass\.category\) \{[ \t]*\r?\n([ \t]*))(SetPlayerRole\(p, seq\.toAssign\);)',
         lambda m: m.group(1) + 'DiscordLink::OnEscape(p, false);' + TAG + n_pl + m.group(2) + m.group(3))
    hook('escape cuffed', 'players.as', 'DiscordLink::OnEscape(p, true)',
         r'(// If cuffed[ \t]*\r?\n([ \t]*))(SetPlayerRole\(p, seq\.toAssign\);)',
         lambda m: m.group(1) + 'DiscordLink::OnEscape(p, true);' + TAG + n_pl + m.group(2) + m.group(3))
    hook('chat', 'players.as', 'DiscordLink::OnChat(',
         r'(bool OnChat\(Player player, string message\)\s*\{)',
         lambda m: m.group(1) + n_pl + '\t\tif(DiscordLink::OnChat(player, message)) return false;' + TAG)

    hook('round start', 'round.as', 'DiscordLink::OnRoundStart(',
         r'(if\(!IsStarted\(\)\) \{[ \t]*\r?\n([ \t]*))(Roles::Assign\(connPlayers\);)',
         lambda m: m.group(1) + m.group(3) + n_rn + m.group(2) + 'DiscordLink::OnRoundStart();' + TAG)
    hook('round end', 'round.as', 'DiscordLink::OnRoundEnd(',
         r'(\n([ \t]*)isRoundEnded = true;[^\r\n]*)', lambda m: m.group(1) + n_rn + m.group(2) + 'DiscordLink::OnRoundEnd(categoryWon);' + TAG)
    hook('wave', 'round.as', 'DiscordLink::OnWave(',
         r'(\n([ \t]*)while\(halfCount > 0 && players\.size\(\) > 0\))',
         lambda m: n_rn + m.group(2) + 'if(assigners.size() > 0) DiscordLink::OnWave(assigners[0]);' + TAG + m.group(1))

    changed = [n for n in files if out[n] != src[n]]
    for n in changed:
        bak = files[n] + '.bak-discordlink'
        if not os.path.exists(bak):
            shutil.copy2(files[n], bak)
        wr(files[n], out[n])
    print('Hooks in place: ' + ', '.join(ok))
    if skipped:
        print('NOT PATCHED (anchor not found, add by hand, see README): ' + ', '.join(skipped))
    print('Changed files: ' + (', '.join(changed) if changed else 'none'))
    return 0 if not skipped else 3


if __name__ == '__main__':
    sys.exit(main())
