# ruff: noqa: E501
"""StackChan's seams for the shared pulse: this robot's readings in the pulse shapes, and the real sender to a real route."""

from __future__ import annotations

import http.server
import json
import threading

from maipai_bot_host import capabilities
from maipai_bot_host.pulse import Pulse, PulseSender, poster

from maipai_body.link import pulse_seams


def test_power_is_source_level_or_decivolts_and_the_bodys_own_flag():
    assert pulse_seams.power({"state": "battery", "volts": 3.92, "battery_level": 0.64, "urgent_volts": 3.4}) == {"source": "battery", "level": 64, "decivolts": 39, "flag": "ok"}
    assert pulse_seams.power({"state": "low", "volts": 3.5, "urgent_volts": 3.4})["flag"] == "low"
    assert pulse_seams.power({"state": "low", "volts": 3.38, "urgent_volts": 3.4})["flag"] == "critical"
    assert pulse_seams.power({"state": "plugged", "volts": 3.3, "urgent_volts": 3.4}) == {"source": "plugged", "decivolts": 33, "flag": "ok"}
    assert pulse_seams.power({"state": "unknown"}) is None and pulse_seams.power(None) is None


def test_posture_says_on_its_side_before_held_and_never_guesses():
    assert pulse_seams.posture("upright") == "upright"
    assert pulse_seams.posture("left_side", holding=True) == "on_side"
    assert pulse_seams.posture("upside_down") == "on_side"
    assert pulse_seams.posture("upright", holding=True) == "held"
    assert pulse_seams.posture("upright", not_upright=True) == "tilted"
    assert pulse_seams.posture(None) is None


def test_activity_link_and_health():
    assert pulse_seams.activity(connected=False, resting=False, in_turn=False) is None
    assert pulse_seams.activity(connected=True, resting=True, in_turn=False) == "asleep"
    assert pulse_seams.activity(connected=True, resting=False, in_turn=True) == "talking"
    assert pulse_seams.link({"signal": "weak", "link_path": "home", "ip": "192.0.2.7"}) == {"signal": "weak", "path": "home"}
    assert pulse_seams.link({"signal": None}) is None
    assert pulse_seams.health({"state": "failed", "checks": [{"name": "motors", "state": "failed"}, {"name": "power", "state": "ok"}]}) == {"state": "fail", "failing": ["motors"]}
    assert pulse_seams.health({"state": "unknown"}) is None


def test_stackchan_declares_the_pulse_capability_and_fills_no_place():
    import maipai_body  # noqa: F401  (configures the identity)

    assert capabilities.supports("pulse")
    body = {"pose": "upright", "connected": True}
    seams = pulse_seams.build(
        power_reading=lambda: {"state": "battery", "battery_level": 0.5}, health_record=lambda: {"state": "ok", "checks": []},
        last_checkin=lambda: {"signal": "strong", "link_path": "home"}, pose=lambda: body["pose"], holding=lambda: False, fallen=lambda: False,
        not_upright=lambda: False, connected=lambda: body["connected"], resting=lambda: False, in_turn=lambda: False, conditions=lambda: {"low_battery": 0.5},
    )
    first = Pulse(seams, version="1.2.3").next()
    assert first["power"] == {"source": "battery", "level": 50, "flag": "ok"} and first["posture"] == "upright" and first["conditions"] == ["low_battery"]
    assert "place" not in first and first["link"] == {"signal": "strong", "path": "home"}
    body["connected"] = False
    quiet = Pulse(seams).next()
    assert "posture" not in quiet and "activity" not in quiet and "link" not in quiet


def test_the_shared_sender_puts_a_full_pulse_then_a_change_on_the_real_route():
    got: list[tuple[str, dict, str]] = []

    class Handler(http.server.BaseHTTPRequestHandler):
        def do_PUT(self):
            got.append((self.path, json.loads(self.rfile.read(int(self.headers["Content-Length"]))), self.headers.get("Cookie", "")))
            self.send_response(204)
            self.end_headers()

        def log_message(self, *args):
            pass

    server = http.server.HTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        body = {"pose": "upright"}
        seams = pulse_seams.build(
            power_reading=lambda: None, health_record=lambda: None, last_checkin=lambda: None, pose=lambda: body["pose"], holding=lambda: False,
            fallen=lambda: False, not_upright=lambda: False, connected=lambda: True, resting=lambda: False, in_turn=lambda: False, conditions=lambda: None,
        )
        sender = PulseSender(Pulse(seams, version="1.2.3"), poster(lambda: ("cookie-value", f"http://127.0.0.1:{server.server_port}")), threading.Event())
        assert sender.tick() is True
        assert sender.tick() is None
        body["pose"] = "left_side"
        assert sender.tick() is True
    finally:
        server.shutdown()
    assert [path for path, _, _ in got] == ["/api/devices/me/pulse", "/api/devices/me/pulse"]
    assert got[0][1]["posture"] == "upright" and got[0][1]["version"] == "1.2.3" and got[0][2] == "session=cookie-value"
    assert got[1][1]["posture"] == "on_side" and "version" not in got[1][1]
