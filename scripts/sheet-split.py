#!/usr/bin/env python3
"""Splits one big generated review sheet into small self-contained parts (each about 300 KB once picture data is made line-safe), so a preview
pane that refuses large files can open them. Each part repeats the head and the script and starts with links to the other parts. The Animations section
is cut between its figures (div class="pair"). Usage: python3 scripts/sheet-split.py FULL.html OUTDIR PREFIX   (writes OUTDIR/PREFIX-1.html ...)
then run scripts/sheet-line-safe.py on each part. Placement: host-side development tool; no firmware change. Upstream: none."""
import re
import sys
from pathlib import Path

LIMIT = 200_000          # raw bytes of content per part; line-safe breaking adds about half again, so a part stays near 300 KB (the preview pane refused 470 KB and opened 370 KB)

full, outdir, prefix = Path(sys.argv[1]), Path(sys.argv[2]), sys.argv[3]
t = full.read_text()
first_h2 = t.index("<h2")
script_at = t.rindex("<script")
head, body, tail = t[:first_h2], t[first_h2:script_at], t[script_at:]
units = []                                   # (title, html)
for sec in re.split(r"(?=<h2>)", body):
    if not sec.strip():
        continue
    title = re.search(r"<h2>([^<]*)", sec).group(1)
    if len(sec) > LIMIT:
        pieces = re.split(r'(?=<div class="pair">)', sec)
        buf = pieces[0]
        n = 1
        for p in pieces[1:]:
            if len(buf) + len(p) > LIMIT and buf.strip():
                units.append((f"{title} ({n})", buf))
                buf, n = "", n + 1
            buf += p
        units.append((f"{title} ({n})", buf))
    else:
        units.append((title, sec))
parts, cur, size = [], [], 0
for title, html in units:
    if cur and size + len(html) > LIMIT:
        parts.append(cur)
        cur, size = [], 0
    cur.append((title, html))
    size += len(html)
if cur:
    parts.append(cur)
outdir.mkdir(parents=True, exist_ok=True)
names = [f"{prefix}-{i + 1}.html" for i in range(len(parts))]
for i, part in enumerate(parts):
    nav = '<p class="partnav"><strong>Part %d of %d.</strong> %s</p>\n' % (i + 1, len(parts), " ".join(
        f'<a href="{n}">{j + 1}: {", ".join(x[0] for x in parts[j])[:60]}</a>' if j != i else f"<em>{j + 1}</em>" for j, n in enumerate(names)))
    (outdir / names[i]).write_text(head + nav + "".join(h for _, h in part) + tail)
    print(names[i], sum(len(h) for _, h in part), [x[0] for x in part])
