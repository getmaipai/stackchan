"""The unit's heap_mark events are diagnostics: logged with their fields, never a touch (they must not wake the robot or trigger a reaction)."""

from pathlib import Path

from maipai_body.bodies.stackchan.companion import DIAGNOSTIC_KINDS


def test_heap_mark_is_a_diagnostic_and_has_a_log_label():
    assert "heap_mark" in DIAGNOSTIC_KINDS
    source = (Path(__file__).resolve().parents[1] / "maipai_body" / "app.py").read_text(encoding="utf-8")
    assert '"heap_mark": "unit heap"' in source
