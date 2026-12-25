"""The app's real boot path: hold neutral until paired, log state
changes, stop within a second while waiting, then run the real
conversation loop once G4's hub link reports paired."""

from __future__ import annotations

import importlib.metadata
import json
import os
import signal
import threading
import types
from dataclasses import dataclass
from pathlib import Path
from unittest.mock import patch

import pytest
from maipai_body.app import (
    _app_version,
    _hub_credentials_reader,
    _sigint_handler,
    _stackchan_selected,
)
from maipai_bot_host.link.store import HubPairing


def test_stackchan_is_the_body_this_program_serves():
    assert _stackchan_selected({})
    assert _stackchan_selected({"MAIPAI_BODY": "StackChan"})


def test_stackchan_service_binds_loopback_by_default_and_honors_host_override(monkeypatch):
    import maipai_body.app as app_module

    started = []

    async def fake_serve(stop_event, host, port, avatar_host, avatar_port):
        started.append((host, port, avatar_host, avatar_port))
        stop_event.set()

    monkeypatch.setattr(app_module, "_serve_stackchan_channels", fake_serve)
    monkeypatch.delenv("MAIPAI_XIAOZHI_HOST", raising=False)
    monkeypatch.delenv("MAIPAI_XIAOZHI_PORT", raising=False)
    monkeypatch.delenv("MAIPAI_STACKCHAN_AVATAR_HOST", raising=False)
    monkeypatch.delenv("MAIPAI_STACKCHAN_AVATAR_PORT", raising=False)
    app_module._run_stackchan_service(threading.Event())
    monkeypatch.setenv("MAIPAI_XIAOZHI_HOST", "192.0.2.12")
    app_module._run_stackchan_service(threading.Event())

    assert started == [
        ("127.0.0.1", 8765, "127.0.0.1", 8766),
        ("192.0.2.12", 8765, "192.0.2.12", 8766),
    ]


@dataclass
class _FakeLinkState:
    paired: bool


class _FakePairingStore:
    def __init__(self, pairing: HubPairing | None) -> None:
        self._pairing = pairing

    def load(self) -> HubPairing | None:
        return self._pairing


class _FakeHubClient:
    def __init__(self, session_cookie: str | None) -> None:
        self.session_cookie = session_cookie




def _fake_pairing() -> HubPairing:
    return HubPairing(
        base_url="https://hub.example.test",
        device_token="dev-token",
        hub_instance_id="hub-1",
    )


class _FakeLink:
    """Duck-types the app's own `link` surface
    (`state`, `pairing_store`, `hub_client`) without a real
    `LinkLifecycle`, `HubLinkClient` or on-disk pairing file - the same
    scripted-stand-in style `test_run_loop.py` already uses for every
    network-facing dependency."""

    def __init__(
        self,
        *,
        paired: bool = False,
        pairing: HubPairing | None = None,
        session_cookie: str | None = "cookie-value",
    ) -> None:
        self._paired = paired
        self.pairing_store = _FakePairingStore(pairing)
        self.hub_client = _FakeHubClient(session_cookie)

    @property
    def state(self) -> _FakeLinkState:
        return _FakeLinkState(paired=self._paired)

    def set_paired(self, paired: bool) -> None:
        self._paired = paired


def test_hub_credentials_reader_retains_latest_successful_pairing_url():
    class RotatingStore:
        calls = 0

        def load(self):
            self.calls += 1
            if self.calls == 1:
                return HubPairing(
                    base_url="https://new-hub.example.test",
                    device_token="dev-token",
                    hub_instance_id="hub-1",
                )
            raise OSError("transient read failure")

    link = _FakeLink(pairing=_fake_pairing(), session_cookie="rotated-cookie")
    link.pairing_store = RotatingStore()
    read_credentials = _hub_credentials_reader(link, "https://original-hub.example.test")

    assert read_credentials() == ("rotated-cookie", "https://new-hub.example.test")
    assert read_credentials() == ("rotated-cookie", "https://new-hub.example.test")


def test_orientation_wiring_reasserts_pose_after_reconnect_without_resetting_it():
    import maipai_body.app as app_module

    class Voice:
        _sessions = {"unit": object()}
        session_listeners = []
        robot = type("Robot", (), {"client": object()})()

    class Behavior:
        _rest = type("Rest", (), {"stage": "awake"})()
        orientation_tick = None

        def pose_held(self):
            return False

        def reaction_blocked(self):
            return False

        def head_moved_ago(self):
            return None

        _tracker = types.SimpleNamespace(pose=(0.0, 0.0))  # the head pose the orientation reads

        def show_face(self, expression, while_listening=True):
            return None

    class Bridge:
        def speak_reaction(self, text):
            return True

    class Night:
        night = False
        sensors_blocked = None

    class Power:
        def set_orientation_hold(self, hold):
            return None

    behavior, bridge = Behavior(), Bridge()
    app_module._wire_orientation(Voice, behavior, bridge, Night(), Power())
    orientation = behavior.orientation
    orientation.on_event({"axis": "-x"})
    Voice.session_listeners[-1]("unit")
    assert orientation.pose == "left_side"
    assert behavior.pose_held()


def _wired_behavior(call):
    import maipai_body.app as app_module

    class Client:
        def _call(self, name, arguments):
            return call(name, arguments)

    class Voice:
        _sessions = {"unit": object()}
        session_listeners = []
        robot = type("Robot", (), {"client": Client()})()

    class Behavior:
        _rest = type("Rest", (), {"stage": "awake"})()
        orientation_tick = None
        keep_awake_tick = None

        def pose_held(self):
            return False

        def reaction_blocked(self):
            return False

        def head_moved_ago(self):
            return None

        _tracker = types.SimpleNamespace(pose=(0.0, 0.0))  # the head pose the orientation reads

        def show_face(self, expression, while_listening=True):
            return None

    class Bridge:
        def speak_reaction(self, text):
            return True

    class Night:
        night = False
        sensors_blocked = None

    class Power:
        def set_orientation_hold(self, hold):
            return None

    behavior = Behavior()
    app_module._wire_orientation(Voice, behavior, Bridge(), Night(), Power())
    return behavior, Voice


def test_keep_awake_is_sent_once_a_minute_while_the_hub_link_is_up(monkeypatch):
    import maipai_body.app as app_module

    calls = []
    behavior, voice = _wired_behavior(lambda name, args: calls.append(name))
    clock = [1000.0]
    monkeypatch.setattr(app_module.time, "monotonic", lambda: clock[0])
    behavior.keep_awake_tick()
    behavior.keep_awake_tick()
    clock[0] += 61
    behavior.keep_awake_tick()
    assert calls == ["self.power.keep_awake", "self.power.keep_awake"]
    voice._sessions = {}
    clock[0] += 61
    behavior.keep_awake_tick()
    assert len(calls) == 2  # no link, nothing to say


def test_keep_awake_stops_asking_a_firmware_that_does_not_have_the_tool(monkeypatch):
    import maipai_body.app as app_module
    from maipai_bot_host.hal.errors import NotSupported

    calls = []

    def call(name, args):
        calls.append(name)
        raise NotSupported("no such tool", part="power", capability="keep_awake", fix="flash")

    behavior, _voice = _wired_behavior(call)
    clock = [1000.0]
    monkeypatch.setattr(app_module.time, "monotonic", lambda: clock[0])
    behavior.keep_awake_tick()
    clock[0] += 61
    behavior.keep_awake_tick()
    assert len(calls) == 1
















def test_app_version_is_none_when_the_package_is_not_installed():
    with patch(
        "maipai_body.app.importlib.metadata.version",
        side_effect=importlib.metadata.PackageNotFoundError("maipai-bot"),
    ):
        assert _app_version() is None


_SCHEMA_ENV = "MAIPAI_ROBOT_STATE_SCHEMA"




@pytest.mark.skipif(
    not os.environ.get(_SCHEMA_ENV),
    reason=f"set {_SCHEMA_ENV} to commons' spec/schemas/robot-state.schema.json "
    "(spec-v0.1.73 or later)",
)
def test_published_robot_state_schema_carries_the_ladder_activities():
    schema = json.loads(Path(os.environ[_SCHEMA_ENV]).read_text())

    activity = json.dumps(schema["properties"]["activity"])

    assert '"reconnecting"' in activity
    assert '"sleeping"' in activity










def test_sigint_handler_sets_the_stop_event():
    stop_event = threading.Event()
    handler = _sigint_handler(stop_event)

    handler(signal.SIGINT, None)

    assert stop_event.is_set()
