#!/usr/bin/env python3
"""Run only the host tests a change can affect: tests that name the changed module (import scan, cached in .runs/test-imports.json), same-name tests, and a small hand map for the giant modules.
Changed files are those differing from origin/main plus the working tree; pass paths to choose instead. A changed test file runs itself. When nothing maps, falls back to scripts/test-fast.sh.
Usage: python3 scripts/test-changed.py [--list] [paths...]   --list prints the selected tests and runs nothing.
Prints one line: `test-changed: <passed|FAILED> N tests in M files (S s)`; exit code is pytest's. The full suite (scripts/test-all.sh) still runs before landing. Placement: repo gate helper. Upstream: none."""
from __future__ import annotations

import ast
import json
import re
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
HOST = ROOT / "host"
TESTS = HOST / "tests"
CACHE = ROOT / ".runs" / "test-imports.json"
JUNIT = ROOT / ".runs" / "test-changed.xml"
# The giants: modules so central that the import scan picks most of the suite. Each runs its own tests only (the full suite runs before landing).
GIANTS = {
    "host/maipai_body/app.py": ["test_app*.py"],
    "host/maipai_body/bodies/stackchan/turn.py": ["test_turn*.py"],
    "host/maipai_body/bodies/stackchan/xiaozhi/server.py": ["test_xiaozhi*.py"],
    "host/maipai_body/settings_page.py": ["test_settings*.py"],
}
DOTTED = re.compile(r"\bmaipai_\w+(?:\.\w+)*")


def sh(*cmd: str) -> list[str]:
    p = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True)
    return [x for x in p.stdout.splitlines() if x]


def changed_files() -> list[str]:
    out = set(sh("git", "diff", "--name-only", "origin/main...HEAD")) | set(sh("git", "diff", "--name-only", "HEAD")) | set(sh("git", "ls-files", "-o", "--exclude-standard"))
    return sorted(out)


def refs_of(path: Path, cache: dict) -> set[str]:
    key = str(path.name)
    mt = path.stat().st_mtime
    hit = cache.get(key)
    if hit and hit[0] == mt:
        return set(hit[1])
    text = path.read_text(errors="replace")
    refs = set(DOTTED.findall(text))
    try:
        for n in ast.walk(ast.parse(text)):
            if isinstance(n, ast.ImportFrom) and n.module and n.level == 0:
                refs.add(n.module)
                refs.update(f"{n.module}.{a.name}" for a in n.names)
    except SyntaxError:
        pass
    cache[key] = [mt, sorted(refs)]
    return refs


def module_of(rel: str) -> str | None:
    p = Path(rel)
    if p.suffix != ".py" or p.parts[:1] != ("host",) or p.parts[:2] == ("host", "tests"):
        return None
    parts = list(p.with_suffix("").parts[1:])
    if parts and parts[-1] == "__init__":
        parts.pop()
    return ".".join(parts) or None


def select(files: list[str]) -> tuple[list[str], bool]:
    """Returns (test file names, whether any host file was involved)."""
    cache = json.loads(CACHE.read_text()) if CACHE.is_file() else {}
    all_tests = sorted(TESTS.glob("test_*.py"))
    picked: set[str] = set()
    touched = False
    for rel in files:
        if not rel.startswith("host/"):
            continue
        touched = True
        p = Path(rel)
        if p.parent == Path("host/tests") and p.name.startswith("test_") and (ROOT / rel).is_file():
            picked.add(p.name)
            continue
        if rel in GIANTS:
            for pat in GIANTS[rel]:
                picked.update(t.name for t in TESTS.glob(pat))
            continue
        mod = module_of(rel)
        stem = p.stem
        picked.update(t.name for t in TESTS.glob(f"test_{stem}*.py"))
        if mod:
            for t in all_tests:
                if any(r == mod or r.startswith(mod + ".") for r in refs_of(t, cache)):
                    picked.add(t.name)
    CACHE.parent.mkdir(exist_ok=True)
    CACHE.write_text(json.dumps(cache))
    return sorted(picked), touched


def main(argv: list[str]) -> int:
    listing = "--list" in argv
    paths = [a for a in argv if not a.startswith("--")]
    if paths:
        paths = [str(Path(a).resolve().relative_to(ROOT)) if Path(a).is_absolute() else a for a in paths]
    tests, touched = select(paths or changed_files())
    if not touched:
        print("test-changed: no host files changed, no host tests to run")
        return 0
    if not tests:
        print("test-changed: nothing maps to the changed host files, running the fast suite")
        if listing:
            return 0
        return subprocess.call(["bash", str(ROOT / "scripts" / "test-fast.sh")])
    if listing:
        print("\n".join(tests))
        return 0
    py = HOST / ".venv" / "bin" / "python"
    cmd = [str(py), "-m", "pytest", "-q", "-p", "no:cacheprovider", f"--junitxml={JUNIT}", "-m", "not slow", *[f"tests/{t}" for t in tests]] if py.is_file() else ["uv", "run", "pytest", "-q", "-p", "no:cacheprovider", f"--junitxml={JUNIT}", "-m", "not slow", *[f"tests/{t}" for t in tests]]
    began = time.time()
    p = subprocess.run(cmd, cwd=HOST, capture_output=True, text=True, env={**__import__("os").environ, "MAIPAI_BUILD_RENDERER": "0"})
    secs = time.time() - began
    lines = p.stdout.strip().splitlines()
    summary = lines[-1] if lines else p.stderr.strip()[-200:]
    if p.returncode not in (0, 5):
        print("\n".join(x for x in lines if x.startswith(("FAILED", "ERROR")))[:2000])
    print(f"test-changed: {'passed' if p.returncode in (0, 5) else 'FAILED'} in {len(tests)} files ({secs:.0f} s): {summary}")
    sys.stdout.flush()
    subprocess.run([sys.executable, str(ROOT / "scripts" / "skip_report.py"), str(JUNIT)])
    return 0 if p.returncode in (0, 5) else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
