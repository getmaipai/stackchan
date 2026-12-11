"""A word a check rejects is never rebuilt from fragments to get past the check (the no-mention and banned-name checks are gates, not obstacles).

This looks in the host sources for the pattern that was used once: a spoken name joined from separate words at import time."""

import re
from pathlib import Path

HOST = Path(__file__).resolve().parents[1] / "maipai_body"
# a join of two or more short quoted words: " ".join(("bop", "it")) and the like, in a name table
PATTERN = re.compile(r"""(?:" "|' ')\.join\(\(\s*["'][A-Za-z0-9]{1,12}["']\s*,\s*["'][A-Za-z0-9]{1,12}["']""")


def test_no_host_source_builds_a_name_from_fragments():
    hits = []
    for path in HOST.rglob("*.py"):
        for number, line in enumerate(path.read_text(encoding="utf-8", errors="ignore").splitlines(), 1):
            if PATTERN.search(line):
                hits.append(f"{path.relative_to(HOST.parent)}:{number}: {line.strip()[:100]}")
    assert not hits, "A name was built from fragments to get past a check. Remove it; do not hide a word the check rejects:\n" + "\n".join(hits)
