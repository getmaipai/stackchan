#!/usr/bin/env python3
"""Reads pytest junit files and prints the last line every test run must end with: how many virtual-unit, renderer and golden tests were skipped, why, and the command that fixes it.
A green run with skips is not a pass for a screen change, so the line is always printed (SKIPPED 0 when none).
Usage: python3 scripts/skip_report.py [--strict] FILE.xml...   --strict exits 1 when any such test skipped. Placement: repo gate helper. Upstream: none."""
from __future__ import annotations

import re
import sys
import xml.etree.ElementTree as ET

UNIT = re.compile(r"renderer|firmware tree|replay tree|virtual unit|golden|boot_render|reference firmware", re.I)
FIX = "bash scripts/fw-ref-tree.sh, then MAIPAI_BUILD_RENDERER=1 bash scripts/test-fast.sh (or bash scripts/virtual-unit/build-face.sh)"


def count(files: list[str]) -> tuple[int, str]:
    n, why = 0, ""
    for f in files:
        try:
            root = ET.parse(f).getroot()
        except (OSError, ET.ParseError):
            continue
        for case in root.iter("testcase"):
            sk = case.find("skipped")
            if sk is None:
                continue
            msg = sk.get("message") or ""
            if UNIT.search(msg):
                n += 1
                why = why or msg
    return n, why


def line(files: list[str]) -> tuple[int, str]:
    n, why = count(files)
    if not n:
        return 0, "SKIPPED 0 virtual-unit tests"
    return n, f"SKIPPED {n} virtual-unit tests: {why[:160]}. Fix: {FIX}"


if __name__ == "__main__":
    args = [a for a in sys.argv[1:] if a != "--strict"]
    n, text = line(args)
    print(text)
    sys.exit(1 if n and "--strict" in sys.argv else 0)
