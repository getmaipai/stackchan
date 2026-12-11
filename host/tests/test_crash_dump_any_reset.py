"""SF218: a valid core dump is reported whatever the reset reason says (a bootloader rollback after a crash reads "software")."""
from pathlib import Path

PATCH = (Path(__file__).resolve().parents[2] / "firmware/patches/SF218-report-dump-any-reset.patch").read_text()
ADDED = "\n".join(l[1:] for l in PATCH.splitlines() if l.startswith("+") and not l.startswith("+++"))


def test_other_reset_reasons_map_to_dump_and_a_missing_dump_reports_nothing():
    assert 'default: return "DUMP"' in ADDED
    assert 'if (dump_only) return;' in ADDED
    assert 'if (word == nullptr) return;' in PATCH  # the old early return is what the patch removes
