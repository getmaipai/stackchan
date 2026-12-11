#!/usr/bin/env python3
"""Writes scripts/INDEX.md: one line per top-level entry of scripts/ (file or folder) with its purpose, so a session reads one page instead of opening scripts.
Purpose comes from the `# Intent:` header (first 12 lines), else the first docstring line of a .py file, else the first comment line; a folder takes its README.md, else its own
`# Intent:` in the first file named INDEX-INTENT or the file list. An entry with no purpose is listed as `NO PURPOSE` and fails --check, so every new script says what it is for.
Usage: python3 scripts/make-script-index.py           write scripts/INDEX.md
       python3 scripts/make-script-index.py --check   exit 1 when the file is stale or an entry has no purpose
Placement: repo gate helper. Upstream: none."""
from __future__ import annotations

import ast
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "scripts"
OUT = SCRIPTS / "INDEX.md"


def clean(t: str) -> str:
    return re.sub(r"\s+", " ", t).strip().strip('"').strip()[:140]


def purpose_of_file(p: Path) -> str:
    try:
        text = p.read_text(errors="replace")
    except OSError:
        return ""
    head = text.splitlines()[:12]
    for line in head:
        m = re.match(r"^\s*(?:#|//)\s*Intent:\s*(.+)$", line)
        if m:
            return clean(m.group(1))
    if p.suffix == ".py":
        try:
            doc = ast.get_docstring(ast.parse(text))
        except SyntaxError:
            doc = None
        if doc:
            first = re.sub(r"^Intent:\s*", "", doc.strip().splitlines()[0])
            return clean(first)
    for line in head:
        if line.startswith("#!"):
            continue
        m = re.match(r"^\s*(?:#|//|/\*+|\*)\s*([A-Za-z].+)$", line)
        if m:
            return clean(re.sub(r"^(Intent|Purpose):\s*", "", m.group(1)))
    return ""


DATA = {  # entries that cannot carry a comment line (data files and a folder of train definitions)
    "launchd": "folder; the launchd job template that keeps the local speech server running (docs/dev/speech-server-supervision.md).",
    "bench-trains": "folder; JSON train definitions for bench runs (scripts/bench-train.py reads them).",
    "exposure-allowed.json": "ports the host may listen on by default (scripts/exposure-test.py reads it).",
    "leak-sweep-allow.txt": "allowed matches for scripts/leak-sweep.sh.",
    "lint-baseline.json": "existing lint findings per file and code that scripts/lint-check.py tolerates; it may only shrink.",
}


def purpose_of_dir(d: Path) -> str:
    r = d / "README.md"
    if r.is_file():
        for line in r.read_text(errors="replace").splitlines():
            if line.strip() and not line.startswith("#"):
                return clean(line)
        for line in r.read_text(errors="replace").splitlines():
            if line.startswith("#"):
                return clean(line.lstrip("# "))
    for f in sorted(d.iterdir()):
        if f.is_file() and (got := purpose_of_file(f)):
            return clean(f"folder; {f.name}: {got}")
    return ""


def tracked_entries() -> list[str]:
    out = subprocess.run(["git", "ls-files", "scripts"], cwd=ROOT, capture_output=True, text=True).stdout.splitlines()
    names = {l.split("/")[1] for l in out if l.count("/") >= 1}
    return sorted(n for n in names if n != "INDEX.md")


def render() -> tuple[str, list[str]]:
    lines = ["# Scripts index (generated, do not edit)", "", "One line per entry of `scripts/`: name, purpose (from its `# Intent:` header). Regenerate: `python3 scripts/make-script-index.py`.", ""]
    missing = []
    for n in tracked_entries():
        p = SCRIPTS / n
        if not p.exists():
            continue
        why = DATA.get(n) or (purpose_of_dir(p) if p.is_dir() else purpose_of_file(p))
        if not why:
            missing.append(n)
            why = "NO PURPOSE: add a `# Intent:` line in the first 12 lines"
        lines.append(f"- `scripts/{n}{'/' if p.is_dir() else ''}`: {why}")
    return "\n".join(lines) + "\n", missing


def main(argv: list[str]) -> int:
    text, missing = render()
    if "--check" in argv:
        if missing:
            print("script-index: no purpose line for: " + ", ".join(missing) + ". Add a `# Intent: <what it is for>` line near the top of each.")
            return 1
        if not OUT.is_file() or OUT.read_text() != text:
            print("script-index: scripts/INDEX.md is stale. Run: python3 scripts/make-script-index.py")
            return 1
        print("script-index: ok")
        return 0
    OUT.write_text(text)
    print(f"script-index: wrote {OUT.relative_to(ROOT)} ({len(text.splitlines())} lines, {len(missing)} without a purpose)")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
