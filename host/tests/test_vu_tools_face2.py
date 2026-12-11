import importlib.util
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location("vunit", ROOT / "scripts" / "virtual-unit" / "vunit.py")
vunit = importlib.util.module_from_spec(spec)
spec.loader.exec_module(vunit)


def unit():
    u = vunit.VirtualUnit()
    u.now_ms = 500
    return u






def test_clock_refusal_display_and_clear():
    u = unit()
    assert "not set yet" in u.call("self.face.show_clock", {"seconds": 30})["error"]
    u.state.setdefault("face2", {})["time_set"] = True
    assert u.call("self.face.show_clock", {"seconds": 3}) == {"ok": True}
    assert u.state["face2"]["clock_until_ms"] == 3500
    assert u.call("self.face.show_clock", {"seconds": 0}) == {"ok": True}
    assert u.state["face2"]["clock_until_ms"] == 0


def test_thinking_state_and_timeout():
    u = unit()
    assert u.call("self.face.thinking", {"on": True}) == {"ok": True}
    assert u.state["face2"]["thinking"] is True
    assert u.state["face2"]["thinking_until_ms"] == 45500
    u.call("self.face.thinking", {"on": False})
    assert u.state["face2"]["thinking"] is False
    assert u.state["face2"]["thinking_until_ms"] == 0


RECIPE_STYLES = ["classic", "eyes_only", "round", "cat", "robot", "sleepy", "retro_pixel", "heart_eyes", "hose", "neon", "cartoon"]




def test_a_caption_only_reply_shows_for_the_row_time():
    """tts start, a caption, no audio, tts stop: the row keeps the words for its minimum time, then they go."""
    u = unit()
    assert u.call("sim.caption", {"action": "say", "text": "Hello there"})["showing"] is True
    assert u.call("sim.caption", {"action": "end"})["showing"] is True   # the stop came at once: the words stay
    u.now_ms += 1400
    assert u.call("sim.caption", {"action": "state"})["text"] == "Hello there"
    u.now_ms += 200
    assert u.call("sim.caption", {"action": "state"})["showing"] is False   # MB_MIN_MS (1.5 s) passed
    u.call("sim.caption", {"action": "say", "text": "A longer sentence that is still on screen"})
    u.now_ms += 1600
    assert u.call("sim.caption", {"action": "end"})["showing"] is False   # stopped after the minimum time: it goes now
    assert u.call("sim.caption", {"action": "say", "text": ""})["ok"] is False
