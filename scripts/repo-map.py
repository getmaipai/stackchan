#!/usr/bin/env python3
"""Writes the repo index: docs/design/INDEX.md (a short front page) and one file per area in docs/design/index/ (host, firmware, tests, docs, scripts, other).
A line is `path (lines): purpose`; purpose is the first comment, else the first line of the module docstring, else the first heading. Big families (the i18n files, the numbered
patches, the tests) are one line per family, not per file, so the host index stays under 400 lines. Dated notes moved to history/ are listed in their own section of docs.md.
Usage: python3 scripts/repo-map.py          write the files
       python3 scripts/repo-map.py --check   exit 1 when any index file is stale (scripts/check.sh runs this)
Placement: repo gate helper (zero model tokens). Upstream: none."""
from __future__ import annotations

import ast
import re
import subprocess
import sys
from collections import OrderedDict, defaultdict
from pathlib import Path, PurePosixPath

ROOT = Path(__file__).resolve().parents[1]
INDEX = ROOT / "docs" / "design" / "INDEX.md"
AREA_DIR = ROOT / "docs" / "design" / "index"
SKIP = re.compile(r"(^|/)(node_modules|\.runs|data-)|\.(png|jpg|jpeg|gif|webp|mp4|bin|gz|lock|woff2?|wav|mp3|ico|svg|mpk2|pyc)$")
COLLAPSE_MIN = 20
DATA_EXT = {".patch", ".json", ".yaml", ".yml", ".jsonl", ".txt", ".csv", ".h", ".c", ".cc"}
MAX_GROUP_MIN = 3  # a prefix shared by this many files in one folder becomes one line


def tracked() -> list[str]:
    out = subprocess.run(["git", "ls-files", "-z"], cwd=ROOT, capture_output=True, text=True).stdout.split("\0")
    skip_own = ("docs/design/INDEX.md", "docs/design/index/")
    return sorted(f for f in out if f and not SKIP.search(f) and not f.startswith(skip_own[1]) and f != skip_own[0] and (ROOT / f).is_file())


def purpose(rel: str) -> tuple[int, str]:
    p = ROOT / rel
    try:
        text = p.read_text(errors="replace")
    except OSError:
        return 0, ""
    lines = text.splitlines()
    n = len(lines)
    if rel.endswith(".py"):
        try:
            doc = ast.get_docstring(ast.parse(text))
        except (SyntaxError, ValueError):
            doc = None
        for l in lines[:10]:
            m = re.match(r"^\s*#\s*Intent:\s*(.+)$", l)
            if m:
                return n, m.group(1).strip()[:110]
        if doc:
            return n, re.sub(r"^(Intent|Purpose):\s*", "", doc.strip().splitlines()[0])[:110]
    if rel.endswith(".md"):
        for l in lines[:20]:
            if l.startswith("#"):
                return n, l.lstrip("# ").strip()[:110]
    for l in lines[:25]:
        if l.startswith("#!"):
            continue
        m = re.match(r"^\s*(?:#+|//+|/\*+|\*|--)\s*(?:Intent:|Purpose:)?\s*([A-Za-z].*)$", l)
        if m:
            return n, m.group(1).strip()[:110]
    return n, ""


def line_for(rel: str, name: str | None = None) -> str:
    n, why = purpose(rel)
    return f"- `{name or rel}` ({n}): {why or 'no header'}"


def grouped(files: list[str], collapse_all: bool = False, packages: bool = False) -> list[str]:
    """One line per file, except a prefix shared by MAX_GROUP_MIN or more files in one folder: one line for the family."""
    by_dir: "OrderedDict[str, list[str]]" = OrderedDict()
    for f in files:
        by_dir.setdefault(str(PurePosixPath(f).parent), []).append(f)
    out: list[str] = []
    for d, fs in by_dir.items():
        if packages and len(fs) >= 8 and d.count("/") >= 2 and any(PurePosixPath(f).name == "__init__.py" for f in fs):   # a subpackage: one line, its modules by name
            mods = [PurePosixPath(f).stem for f in fs if f.endswith(".py") and not f.endswith("__init__.py")]
            init = next(f for f in fs if f.endswith("__init__.py"))
            out.append(f"- `{d}/` (package, {len(fs)} files): {purpose(init)[1] or 'no header'}. Modules: {', '.join(mods[:14])}{', ...' if len(mods) > 14 else ''}")
            continue
        data = [f for f in fs if PurePosixPath(f).suffix in DATA_EXT]
        if collapse_all or (len(fs) >= COLLAPSE_MIN and (len(data) * 2 > len(fs) or "/gen/" in d)):   # a folder of data files: one line
            exts = sorted({PurePosixPath(f).suffix for f in fs})
            out.append(f"- `{d}/` ({len(fs)} files, {', '.join(exts)}): {purpose(fs[0])[1] or 'data files'} (first: `{PurePosixPath(fs[0]).name}`)")
            continue
        fam: dict[str, list[str]] = defaultdict(list)
        for f in fs:
            stem = PurePosixPath(f).name
            key = re.split(r"[_\-.]", stem, maxsplit=1)[0]
            fam[key].append(f)
        need = 2 if len(fs) >= 8 else MAX_GROUP_MIN   # a folder of 8 or more files groups pairs too
        done: set[str] = set()
        for f in fs:
            stem = PurePosixPath(f).name
            key = re.split(r"[_\-.]", stem, maxsplit=1)[0]
            if len(fam[key]) >= need:
                if key in done:
                    continue
                done.add(key)
                members = fam[key]
                ext = sorted({PurePosixPath(m).suffix for m in members})
                out.append(f"- `{d}/{key}*` ({len(members)} files, {', '.join(ext)}): {purpose(members[0])[1] or 'no header'} (first: `{PurePosixPath(members[0]).name}`)")
            else:
                out.append(line_for(f))
    return out


def tests_section(files: list[str]) -> list[str]:
    fam: "OrderedDict[str, list[str]]" = OrderedDict()
    for f in files:
        name = PurePosixPath(f).name
        if name.startswith("test_") and name.endswith(".py"):
            toks = name[5:-3].split("_")
            fam.setdefault(toks[0], []).append(f)
        else:
            fam.setdefault("(support)", []).append(f)
    out = []
    for key, fs in sorted(fam.items()):
        names = ", ".join(PurePosixPath(f).name for f in fs[:3]) + (f", and {len(fs) - 3} more" if len(fs) > 3 else "")
        out.append(f"- `host/tests/test_{key}*` ({len(fs)} files): {purpose(fs[0])[1] or 'no header'} ({names})" if key != "(support)" else f"- support files under `host/tests/` ({len(fs)}): fixtures, goldens and helpers ({', '.join(PurePosixPath(f).name for f in fs[:4])}, ...)")
    return out


def patches_section(files: list[str]) -> list[str]:
    buckets: "OrderedDict[str, list[str]]" = OrderedDict()
    for f in files:
        name = PurePosixPath(f).name
        m = re.match(r"^(\d{3})-(.*)\.patch$", name)
        key = (m.group(1)[:2] + "x") if m else "other"
        buckets.setdefault(key, []).append(m.group(2) if m else name)
    return [f"- `firmware/patches/{k.replace('x', '0')}-` to `{k.replace('x', '9')}-` ({len(v)} patches): {', '.join(v)}" if k != "other" else f"- other files in `firmware/patches/` ({len(v)}): {', '.join(v)}" for k, v in buckets.items()]


def build() -> dict[str, str]:
    files = tracked()
    host_tests = [f for f in files if f.startswith("host/tests/")]
    host = [f for f in files if f.startswith("host/") and not f.startswith("host/tests/")]
    patches = [f for f in files if f.startswith("firmware/patches/") and f.endswith(".patch")]
    fw_rest = [f for f in files if f.startswith("firmware/") and f not in set(patches)]
    scripts = [f for f in files if f.startswith("scripts/")]
    hist = [f for f in files if f.startswith(("docs/design/history/", "docs/dev/history/"))]
    docs = [f for f in files if f.startswith("docs/") and f not in set(hist)]
    other = [f for f in files if f not in set(host_tests) | set(host) | set(patches) | set(fw_rest) | set(scripts) | set(hist) | set(docs)]
    head = lambda title, note: [f"# {title} (generated, do not edit)", "", f"{note} Regenerate: `python3 scripts/repo-map.py`.", ""]
    out: dict[str, str] = {}
    out["host.md"] = "\n".join(head("Host index", "Modules and subpackages of `host/`, one line per file (families of five or more files with a shared prefix are one line).") + grouped(host, packages=True)) + "\n"
    out["tests.md"] = "\n".join(head("Tests index", "Host tests by family (the first two words after `test_`).") + tests_section(host_tests)) + "\n"
    out["firmware.md"] = "\n".join(head("Firmware index", "Patches in tens by number, then the other firmware files.") + patches_section(patches) + ["", "## Other firmware files", ""] + grouped(fw_rest)) + "\n"
    out["scripts.md"] = "\n".join(head("Scripts index", "The purpose of every script is in `scripts/INDEX.md` (generated from each script's `# Intent:` line). Files below `scripts/` folders:") + ["- [scripts/INDEX.md](../../../scripts/INDEX.md)"] + grouped([f for f in scripts if f.count("/") >= 2], collapse_all=True)) + "\n"
    out["docs.md"] = "\n".join(head("Docs index", "Every page under `docs/`; dated notes that were retired live in the history section.") + grouped(docs) + ["", "## History (dated notes, kept for the record)", ""] + [line_for(f) for f in hist]) + "\n"
    out["other.md"] = "\n".join(head("Other files index", "Files outside `host/`, `firmware/`, `scripts/` and `docs/`.") + grouped(other)) + "\n"
    front = ["# Repo index (generated, do not edit)", "", "Read the one area file you need; each line is `path (lines): purpose`. Regenerate: `python3 scripts/repo-map.py`.", ""]
    for name, label in (("host", "host program: modules and subpackages"), ("tests", "host tests by family"), ("firmware", "firmware patches by number, other firmware files"), ("docs", "docs, with the history section"), ("scripts", "scripts (and `scripts/INDEX.md`, one line per script)"), ("other", "everything else")):
        front.append(f"- [{name}](index/{name}.md): {label} ({len(out[name + '.md'].splitlines())} lines)")
    out["../INDEX.md"] = "\n".join(front) + "\n"
    return out


def main(argv: list[str]) -> int:
    if "--check" not in argv:  # the how-it-works pages are generated too, and the index below lists them: write them first (check.sh checks them on its own line)
        subprocess.run([sys.executable, str(ROOT / "scripts" / "gen-how-it-works.py")], check=False)
    built = build()
    stale = []
    for name, text in built.items():
        path = (AREA_DIR / name).resolve()
        if "--check" in argv:
            if not path.is_file() or path.read_text() != text:
                stale.append(str(path.relative_to(ROOT)))
        else:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(text)
    if "--check" in argv:
        if stale:
            print("repo-map: stale index files: " + ", ".join(stale) + ". Run: bash scripts/repo-map.sh")
            return 1
        print("repo-map: ok")
        return 0
    print("repo-map: wrote " + ", ".join(f"{n.replace('../', '')} ({len(t.splitlines())})" for n, t in built.items()))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
