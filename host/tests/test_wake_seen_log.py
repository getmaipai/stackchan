"""The unit's wake_seen events (firmware WD01) are diagnostics: logged with their fields, never a touch.

Regression: they were not in DIAGNOSTIC_KINDS, so the host never logged "unit wake seen", counted zero wakes,
and treated every wake as a touch that woke the robot and fed the reactions."""

import re
from pathlib import Path

from maipai_body.bodies.stackchan.companion import DIAGNOSTIC_KINDS

APP = Path(__file__).resolve().parents[1] / "maipai_body" / "app.py"


def test_wake_seen_is_a_diagnostic_with_a_log_label():
    assert "wake_seen" in DIAGNOSTIC_KINDS
    assert '"wake_seen": "unit wake seen"' in APP.read_text(encoding="utf-8")


def test_every_named_unit_event_is_a_diagnostic():
    text = APP.read_text(encoding="utf-8")
    block = text[text.index("label = {") : text.index("}.get(event.kind")]
    named = set(re.findall(r'"(\w+)":', block))
    assert named - set(DIAGNOSTIC_KINDS) == set(), "a named event that is not a diagnostic is never logged"
