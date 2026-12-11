#!/usr/bin/env python3
"""Writes docs/design/app-map.md: every class and function of host/maipai_body/app.py with its line span, so a session opens the right 60 lines of the 5,800 line file instead of reading it.
Usage: python3 scripts/make-app-map.py           write the map
       python3 scripts/make-app-map.py --check   exit 1 when the map is stale (scripts/check.sh runs this)
Placement: repo gate helper. Upstream: none."""
from __future__ import annotations

import ast
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "host" / "maipai_body" / "app.py"
OUT = ROOT / "docs" / "design" / "app-map.md"


def first_line(node: ast.AST) -> str:
    doc = ast.get_docstring(node)  # type: ignore[arg-type]
    return (doc.strip().splitlines()[0][:100] if doc else "")


def render() -> str:
    tree = ast.parse(SRC.read_text())
    out = ["# app.py map (generated, do not edit)", "", f"Classes and functions of `host/maipai_body/app.py` ({len(SRC.read_text().splitlines())} lines) with line spans. Regenerate: `python3 scripts/make-app-map.py`.", ""]
    for node in tree.body:
        if isinstance(node, ast.ClassDef):
            out.append(f"## class `{node.name}` (lines {node.lineno}-{node.end_lineno})" + (f": {first_line(node)}" if first_line(node) else ""))
            for sub in node.body:
                if isinstance(sub, (ast.FunctionDef, ast.AsyncFunctionDef)):
                    kind = "async def" if isinstance(sub, ast.AsyncFunctionDef) else "def"
                    out.append(f"- {kind} `{sub.name}` ({sub.lineno}-{sub.end_lineno})" + (f": {first_line(sub)}" if first_line(sub) else ""))
            out.append("")
    funcs = [n for n in tree.body if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))]
    if funcs:
        out += ["## module functions", ""]
        for f in funcs:
            kind = "async def" if isinstance(f, ast.AsyncFunctionDef) else "def"
            out.append(f"- {kind} `{f.name}` ({f.lineno}-{f.end_lineno})" + (f": {first_line(f)}" if first_line(f) else ""))
        out.append("")
    return "\n".join(out)


def main(argv: list[str]) -> int:
    text = render()
    if "--check" in argv:
        if not OUT.is_file() or OUT.read_text() != text:
            print("app-map: docs/design/app-map.md is stale. Run: python3 scripts/make-app-map.py")
            return 1
        print("app-map: ok")
        return 0
    OUT.write_text(text)
    print(f"app-map: wrote {OUT.relative_to(ROOT)} ({len(text.splitlines())} lines)")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
