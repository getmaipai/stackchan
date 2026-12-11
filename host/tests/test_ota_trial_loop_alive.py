"""SF219: the over-the-air trial's main-loop proof must not depend on a caller that patch 097 removed."""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
PATCH = (ROOT / "firmware/patches/SF219-ota-trial-loop-alive.patch").read_text()
P097 = (ROOT / "firmware/patches/097-remove-mooncake-apps.patch").read_text()


def test_the_only_caller_of_the_old_proof_was_removed_by_097():
    assert "-            GetHAL().updateHeapStatusLog();" in P097


def test_the_trial_timer_schedules_a_main_loop_job_that_refreshes_the_proof():
    added = "\n".join(l[1:] for l in PATCH.splitlines() if l.startswith("+") and not l.startswith("+++"))
    assert "Application::GetInstance().Schedule([]() { s_loop_us = esp_timer_get_time(); });" in added
