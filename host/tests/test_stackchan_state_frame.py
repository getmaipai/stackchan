# ruff: noqa: E501
"""The robot state frame StackChan sends to Home: the shared RobotState shape, through the shared reporter to the real route."""

from __future__ import annotations

import http.server
import json
import threading
from pathlib import Path

import pytest
from maipai_bot_host import seams
from maipai_bot_host.link.state import StateReporter

from maipai_body.bodies.stackchan import power_source
from maipai_bot_host.link.state_frame import activity, build_frame

NOW = 1_800_000_000.0


@pytest.fixture(autouse=True)
def _power():
    import maipai_body  # noqa: F401  (configures the identity and the power seam)

    power_source.clear()
    yield
    power_source.clear()


def frame(**kw):
    base = {
        "connected": True,
        "resting": False,
        "in_turn": False,
        "turn_state": None,
        "muted": False,
        "tracking": False,
    }
    return build_frame(**{**base, **kw}, now=NOW)


def test_activity_follows_the_unit_the_turn_and_rest() -> None:
    assert activity(connected=False, resting=False, in_turn=False, turn_state=None) == "starting"
    assert (
        activity(connected=True, resting=True, in_turn=False, turn_state="speaking") == "sleeping"
    )
    assert (
        activity(connected=True, resting=False, in_turn=False, turn_state="speaking") == "idle"
    )  # an old turn's word
    for word in ("listening", "thinking", "speaking"):
        assert activity(connected=True, resting=True, in_turn=True, turn_state=word) == word
    assert activity(connected=True, resting=False, in_turn=True, turn_state="settle") == "idle"


def test_power_comes_from_the_units_battery_reading_and_the_flat_fields_follow_it() -> None:
    assert (
        frame()["power"] == {"state": "unknown"}
        and frame()["on_battery"] is None
        and frame()["battery_level"] is None
    )
    power_source.note(42, False, False, now=NOW)
    sent = frame()
    assert sent["power"]["state"] == "battery" and sent["power"]["battery_level"] == 0.42
    assert sent["on_battery"] is True and sent["battery_level"] == 0.42
    assert sent["health"]["power"] == sent["power"]
    power_source.note(9, False, True, now=NOW)
    assert frame()["power"]["state"] == "low"
    power_source.note(80, True, False, now=NOW)
    assert frame()["on_battery"] is False


def test_only_known_things_are_sent() -> None:
    plain = frame()
    assert "mood" not in plain and "watch_level" not in plain and "app_version" not in plain
    full = frame(
        mood={"level": "sad", "days_since_care": 8, "reason": "no_care_days"},
        watch_level="presence",
        app_version="1.2.3",
        muted=True,
        tracking=True,
    )
    assert (
        full["mood"]["level"] == "sad"
        and full["watch_level"] == "presence"
        and full["app_version"] == "1.2.3"
    )
    assert full["muted"] is True and full["tracking"] is True
    assert "watch_level" not in frame(
        watch_level="always"
    )  # a word Home's record does not have is left out


def test_the_frame_fits_the_shared_robot_state_record() -> None:
    """Every key and every enum word is one the vendored spec record has (host/spec-vendor)."""
    schema = json.loads(
        (
            Path(__file__).resolve().parents[1]
            / "spec-vendor"
            / "spec"
            / "schemas"
            / "robot-state.schema.json"
        ).read_text()
    )
    power_source.note(42, False, False, now=NOW)
    sent = frame(
        mood={"level": "plain", "reason": "cared_for"}, watch_level="identify", app_version="1.2.3"
    )
    props = schema["properties"]
    assert set(sent) <= set(props)
    assert set(schema["required"]) <= set(sent)
    assert sent["activity"] in props["activity"]["enum"]
    assert set(sent["power"]) <= set(schema["$defs"]["power"]["properties"])
    assert (
        set(schema["$defs"]["health"]["required"])
        <= set(sent["health"])
        <= set(schema["$defs"]["health"]["properties"])
    )


def test_the_shared_reporter_puts_the_frame_on_homes_state_route() -> None:
    got: dict = {}
    stop = threading.Event()

    class Handler(http.server.BaseHTTPRequestHandler):
        def do_PUT(self):
            got.update(path=self.path, cookie=self.headers["Cookie"])
            got["body"] = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
            self.send_response(204)
            self.end_headers()
            stop.set()

        def log_message(self, *args):
            pass

    server = http.server.HTTPServer(("127.0.0.1", 0), Handler)
    serving = threading.Thread(target=server.handle_request, daemon=True)
    serving.start()
    power_source.note(55, False, False)
    reporter = StateReporter(
        lambda: ("abc", f"http://127.0.0.1:{server.server_port}"),
        stop,
        lambda: build_frame(
            connected=True,
            resting=False,
            in_turn=True,
            turn_state="listening",
            muted=False,
            tracking=True,
        ),
        threading.Event(),
    )
    thread = threading.Thread(target=reporter.run, daemon=True)
    thread.start()
    try:
        serving.join(5)
        thread.join(5)
    finally:
        stop.set()
        server.server_close()
    assert got["path"] == "/api/devices/me/state" and got["cookie"] == "session=abc"
    assert got["body"]["activity"] == "listening" and got["body"]["tracking"] is True
    assert got["body"]["power"]["battery_level"] == 0.55


def test_the_service_starts_the_state_reporter_with_the_check_in() -> None:
    import inspect

    from maipai_body import app

    source = inspect.getsource(app._start_robot_checkin)
    assert "StateReporter(" in source and "build_frame(" in source
    assert seams.power_source is not None


def test_the_frame_the_host_sends_carries_the_declared_capabilities():
    """Home adds a body block to the companion prompt only when the robot sends its capabilities (RobotState.capabilities)."""
    from maipai_body.app import _declared_capabilities

    names = _declared_capabilities()
    assert names == sorted(names) and "motion" in names and "camera" in names
    frame = build_frame(connected=True, resting=False, in_turn=False, turn_state=None, muted=False, tracking=False, capabilities=names)
    assert frame["capabilities"] == names
    source = (Path(__file__).resolve().parent.parent / "maipai_body" / "app.py").read_text()
    wire = source.split("def state_frame()")[1].split("StateReporter(")[0]
    assert "capabilities=_declared_capabilities()" in wire
