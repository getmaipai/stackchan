"""SF196: the directory scan after a store change runs inside the one big-stack task; the patch adds no task."""
from pathlib import Path

PATCH = Path(__file__).resolve().parents[2] / "firmware" / "patches" / "SF196-assets-one-stack.patch"


def added():
    return [l[1:] for l in PATCH.read_text().splitlines() if l.startswith("+") and not l.startswith("+++")]


def test_no_new_task_is_created():
    assert not any("xTaskCreate" in l for l in added())


def test_scan_plan_helper_and_flag_are_added():
    text = "\n".join(added())
    assert "mas_scan_plan(" in text and "s_on_big_stack" in text


def test_log_mem_after_commit_and_after_the_scan():
    text = "\n".join(added())
    assert 'log_mem("scan done")' in text
    whole = PATCH.read_text()
    assert whole.index('log_mem("commit end")') > whole.index("mas_commit(")
