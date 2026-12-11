"""WM01 miss events stay diagnostic and produce the promised host log lines."""

import re
from pathlib import Path

from maipai_body.bodies.stackchan.companion import DIAGNOSTIC_KINDS

APP = Path(__file__).resolve().parents[1] / "maipai_body" / "app.py"


def test_wake_miss_is_a_diagnostic_with_both_log_formats():
    assert "wake_miss" in DIAGNOSTIC_KINDS
    text = APP.read_text(encoding="utf-8")
    assert '"wake_miss": "unit wake missed"' in text
    assert '"unit mic mark: peak %s rms in the last minute"' in text
    assert '"unit wake missed?: speech %s ms, peak %s rms, last wake %s ms ago, aec %s"' in text


def test_wake_miss_named_event_is_not_dropped_from_diagnostics():
    text = APP.read_text(encoding="utf-8")
    block = text[text.index("label = {") : text.index("}.get(event.kind")]
    named = set(re.findall(r'"(\w+)":', block))
    assert named - set(DIAGNOSTIC_KINDS) == set()


def test_firmware_samples_every_fetched_frame_not_only_inside_the_wake_handler():
    # 2026-12-05: the minute mark never reached the host because the sampler ran only inside the wake handler (no wake_miss line ever in the live log).
    patch = (Path(__file__).resolve().parents[2] / "firmware" / "patches" / "WM01-wake-miss-ring.patch").read_text(encoding="utf-8")
    added = [line[1:] for line in patch.splitlines() if line.startswith("+")]
    call = [i for i, line in enumerate(added) if "wake_miss_sample(result" in line]
    assert call, "the fetch loop must call wake_miss_sample"
    assert "s_mp_fetched++" in patch and "HandleWakeWordResult" not in "\n".join(added[call[0] - 1 : call[0] + 1])


def test_wake_miss_extra_never_uses_the_event_kind_key():
    # 2026-12-05: the extra carried "kind":"mark", which overwrote the event's own kind, so the host saw an unknown event and logged nothing.
    root = Path(__file__).resolve().parents[2] / "firmware" / "patches"
    for name in ("WM01-wake-miss-ring.patch", "WM02-aec-reference-trace-and-feed-drops.patch"):
        for line in (root / name).read_text(encoding="utf-8").splitlines():
            if line.startswith("+") and "device_events_push" not in line and 'snprintf(extra' in line or (line.startswith("+") and '\\"kind\\"' in line):
                assert '\\"kind\\"' not in line, f"{name}: the extra must not use the key kind"
    assert 'extra.get("what")' in APP.read_text(encoding="utf-8")
