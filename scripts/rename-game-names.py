#!/usr/bin/env python3
"""One-off: rewrite trademarked game names in prose files to the plain titles of schema/game-names.json.
Path-like tokens (file names, patch names) are left alone: the firmware and app tracks rename those files.
Usage: rename-game-names.py FILE..."""
import re, sys
RULES = [
 (r"Battleship[- ]lite|Battleship", "Fleet Hunt"), (r"battleship[- ]lite|battleship", "fleethunt"),
 (r"Batalla naval", "Caza de flota"),
 (r"Magic 8[- ]?[Bb]all", "Ask the Orb"), (r"magic 8[- ]?ball", "ask the orb"), (r"\b8[- ]ball", "orb"),
 (r"eightball", "askorb"),
 (r"Whack[- ]a[- ][Mm]ole", "Mole Pop"), (r"whack[- ]a[- ]mole|whackamole", "mole pop"), (r"\bwhack\b", "molepop"),
 (r"Bop[- ]It", "Do It"), (r"bop[- ]it", "do it"), (r"bopit", "doit"),
 (r"Connect (?:Four|4)", "Four in a Row"), (r"connect (?:four|4)", "four in a row"), (r"connect4", "fourrow"),
 (r"(?<!ping[- ])(?<!ping)\bPong\b", "Paddle Ball"), (r"(?<!ping[- ])\bpong\b", "paddleball"),
 (r"Flappy-style|Flappy-like", "Tap-to-flap"), (r"Flappy", "Tap-to-flap"),
 (r"Simon Says", "Copy Me"), (r"[Mm]inesweeper-like|[Mm]inesweeper", "mine finder"), (r"Buscaminas", "Detector de minas"),
 (r"Tetris-lite", "Falling Blocks-lite"),
]
PROTECT = re.compile(r"[\w./@-]*(?:\.patch|\.c|\.h|\.cc|\.json|\.py|\.png|\.svg|\.mpk|\.md|\.sh|\.mjs|\.csv)\b|`?(?:docs|firmware|host|scripts|schema)/[\w./-]+`?|\b[A-Z]{1,3}\d+[a-z]?-[a-z0-9-]+")
for path in sys.argv[1:]:
    t = open(path, encoding="utf-8").read(); keep = []
    def stash(m): keep.append(m.group(0)); return "\x00%d\x00" % (len(keep)-1)
    u = PROTECT.sub(stash, t)
    for pat, rep in RULES: u = re.sub(pat, rep, u)
    u = re.sub(r"\x00(\d+)\x00", lambda m: keep[int(m.group(1))], u)
    if u != t: open(path, "w", encoding="utf-8").write(u); print("changed", path)
