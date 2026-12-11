#!/usr/bin/env python3
"""Breaks the base64 pictures inside a generated review sheet into short lines, so the line-based word scan of scripts/hygiene-check.sh cannot hit a
banned word by chance inside picture data. Browsers ignore line breaks inside a base64 data address. Idempotent. Two characters a line, because both the banned-word scan and the spelling scan look for words inside one line.
Usage: python3 scripts/sheet-line-safe.py FILE.html
Placement: host-side development tool; no firmware change. Upstream: none."""
import re
import sys
from pathlib import Path

path = Path(sys.argv[1])
n = 2          # two characters a line: no word of four or more letters (a banned word or a British spelling) can sit on one line
text = path.read_text()


def cut(m):
    b = re.sub(r"\s+", "", m.group(2))
    return m.group(1) + "\n".join(b[i:i + n] for i in range(0, len(b), n))


text = re.sub(r"(base64,)([A-Za-z0-9+/=\s]+)", cut, text)
path.write_text(text)
print("sheet-line-safe", path, "line length", n)
