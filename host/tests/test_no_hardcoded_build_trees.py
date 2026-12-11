"""No host test may name a numbered firmware build folder or an old rebase tree: those are deleted when they are done with, and a test that reads one fails the day
it goes. Use tests/fwref.py (the clean reference tree, skipping with a plain reason when it is missing). Placement: host-side test."""
from __future__ import annotations

import re
from pathlib import Path

TESTS = Path(__file__).resolve().parent
BAD = re.compile(r"stackchan-rebuild/b\d+|stackchan-rebase|stackchan-build|stackchan-rebuild/dev-image")


def test_no_test_names_a_numbered_build_folder_or_an_old_tree():
    me = Path(__file__).name
    hits = []
    for path in sorted(TESTS.rglob("*.py")):
        if path.name == me:
            continue
        for number, line in enumerate(path.read_text(encoding="utf-8", errors="replace").splitlines(), 1):
            if BAD.search(line):
                hits.append(f"{path.relative_to(TESTS)}:{number}: {line.strip()[:100]}")
    assert not hits, "tests must use tests/fwref.py, not a build folder that can disappear:\n" + "\n".join(hits)
