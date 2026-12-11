#!/usr/bin/env python3
"""Fail when a file, or a file name, uses a trademarked game name (list: scripts/banned-game-names.txt).
Usage: banned-names-check.py [--debt] [--no-allow] FILE...   (--no-allow ignores the allow list, used by the test that the debt list only shrinks)   (--debt prints the failing paths only, to build the allow list).
Exempt by path: scripts/banned-game-names-allow.txt (globs). Path-like tokens in text (a name ending .patch, .c, .md ...) are not
scanned as text: the file itself is checked as a path. Exit 0 ok, 1 hits."""
import fnmatch, os, re, sys
here = os.path.dirname(os.path.abspath(__file__))
def lines(p): return [l.split("  #")[0].strip() for l in open(p, encoding="utf-8") if l.strip() and not l.lstrip().startswith("#")]
pats = [re.compile(p, re.I) for p in lines(os.path.join(here, "banned-game-names.txt"))]
allow = lines(os.path.join(here, "banned-game-names-allow.txt"))
TOKEN = re.compile(r"[A-Za-z0-9_./@-]+\.(?:patch|c|cc|h|json|py|png|svg|mpk|md|sh|mjs|csv|html|txt)\b")
SKIP = (".png", ".jpg", ".webp", ".mp4", ".bin", ".gz", ".woff", ".woff2", ".ico", ".mpk", ".lock")
args = sys.argv[1:]; debt = "--debt" in args; files = [a for a in args if a != "--debt"]
if "--no-allow" in args: allow = []; files = [a for a in files if a != "--no-allow"]
bad = []; out = []
for f in files:
    if not os.path.isfile(f) or any(fnmatch.fnmatch(f, g) for g in allow): continue
    if f.startswith(("docs-site/vendor/", "flasher/vendor/", "host/spec-vendor/")): continue
    hit = None
    for p in pats:
        if p.search(f): hit = "file name"; break
    if not hit and not f.endswith(SKIP):
        try: text = open(f, encoding="utf-8").read()
        except Exception: continue
        for n, line in enumerate(text.split("\n"), 1):
            l = TOKEN.sub("PATHTOKEN", line)
            if any(p.search(l) for p in pats): hit = "%d: %s" % (n, line.strip()[:110]); break
    if hit: bad.append(f); out.append("  trademarked game name in %s (%s)" % (f, hit))
if debt: print("\n".join(bad)); sys.exit(0)
if not bad: print("banned-names: ok"); sys.exit(0)
print("banned-names: FAIL (use the plain titles of schema/game-names.json; the rule is in docs/design/game-names.md)"); print("\n".join(out)); sys.exit(1)
