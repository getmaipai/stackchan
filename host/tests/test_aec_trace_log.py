"""WM02 AFE trace events stay diagnostic and produce one host log line."""

from pathlib import Path

from maipai_body.bodies.stackchan.companion import DIAGNOSTIC_KINDS

APP = Path(__file__).resolve().parents[1] / "maipai_body" / "app.py"


def test_aec_trace_event_logs_the_reference_and_feed_drops():
    assert "aec_trace" in DIAGNOSTIC_KINDS
    text = APP.read_text(encoding="utf-8")
    assert 'if event.kind == "aec_trace":' in text
    assert '"unit aec trace: mic %s, ref %s, out %s (rms), feed drops %s, feed return %s"' in text
    assert "extra.get(\"mic_rms\")" in text
    assert "extra.get(\"ref_rms\")" in text
    assert "extra.get(\"out_rms\")" in text
    assert "extra.get(\"feed_drops\")" in text
