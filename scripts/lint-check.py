#!/usr/bin/env python3
"""Lint gate for the host: ruff correctness rules (F, E9: unused imports and variables, undefined names, syntax errors) with a baseline of the findings that already exist.
A file may not gain a finding of any code beyond scripts/lint-baseline.json (counts per file and code), so the gate starts green and a new unused import fails.
Usage: python3 scripts/lint-check.py [--files F...]   check only those files (the pre-commit hook passes the staged ones; no argument checks all of host/)
       python3 scripts/lint-check.py --update          rewrite the baseline (only to shrink it: fix findings, then run this)
Exit 0 clean, 1 new findings. Placement: repo gate helper. Upstream: none."""
from __future__ import annotations

import json
import subprocess
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BASE = ROOT / "scripts" / "lint-baseline.json"
RUFF = ROOT / "host" / ".venv" / "bin" / "ruff"


def run_ruff(files: list[str]) -> Counter:
    exe = [str(RUFF)] if RUFF.is_file() else ["ruff"]
    targets = files or ["host"]
    try:
        p = subprocess.run([*exe, "check", "--select", "F,E9", "--no-cache", "--output-format", "json", "--force-exclude", *targets], cwd=ROOT, capture_output=True, text=True)
    except FileNotFoundError:
        print("lint: ruff is not installed. Run: cd host && uv sync, then run this again.")
        sys.exit(1)
    if p.returncode not in (0, 1):
        print(f"lint: ruff failed to run (exit {p.returncode}): {p.stderr.strip()[:300]}. Run: cd host && uv sync")
        sys.exit(1)
    found: Counter = Counter()
    for d in json.loads(p.stdout or "[]"):
        rel = str(Path(d["filename"]).resolve().relative_to(ROOT))
        found[f"{rel}::{d['code']}"] += 1
    return found


def main(argv: list[str]) -> int:
    update = "--update" in argv
    files = [f for f in argv[argv.index("--files") + 1:] if f.endswith(".py")] if "--files" in argv else []
    if "--files" in argv and not files:
        print("lint: ok (no python files)")
        return 0
    found = run_ruff(files)
    if update:
        BASE.write_text(json.dumps(dict(sorted(found.items())), indent=0) + "\n")
        print(f"lint: baseline written, {sum(found.values())} findings in {len(found)} file/code pairs")
        return 0
    base = json.loads(BASE.read_text()) if BASE.is_file() else {}
    new = [(k, n, base.get(k, 0)) for k, n in sorted(found.items()) if n > base.get(k, 0)]
    if new:
        for k, n, b in new:
            f, code = k.split("::")
            print(f"lint: {f}: {n - b} new {code} (baseline {b}). Run: host/.venv/bin/ruff check --select {code} {f}   then fix it.")
        print("lint: FAILED")
        return 1
    print(f"lint: ok ({sum(found.values())} older findings in the baseline)")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
