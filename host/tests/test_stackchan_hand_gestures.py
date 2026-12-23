# ruff: noqa: E501
"""HUM-95 on StackChan: a wave greets back and an open palm holds the head still, through the shared hand feed.

The path is the real one: frames the unit streamed reach the avatar server, the shared feed sends each new one to a
stand-in for Home's hands route, the shared detector reads the answer and the behavior reacts on a fake unit.
"""

from __future__ import annotations

from types import SimpleNamespace

import pytest
from maipai_bot_host.presence import hand_feed

from maipai_body.app import StackChanBehavior
from maipai_body.bodies.stackchan.adapter import StackChanRobotAdapter
from maipai_body.bodies.stackchan.avatar.server import AvatarServer
from maipai_body.bodies.stackchan.fake import FakeStackChanDeviceClient
from maipai_body.bodies.stackchan.hand_watch import HOLD_STILL_S, HandWatch
from maipai_body.bodies.stackchan.xiaozhi.pairing import PairingStore


def palm(x: float = 0.5) -> list[list[float]]:
    """21 hand points of an open hand, fingers up, centered at x."""
    points = [[x, 0.9], [x - 0.06, 0.8], [x - 0.09, 0.7], [x - 0.11, 0.6], [x - 0.13, 0.5]]
    for dx in (-0.04, 0.0, 0.04, 0.08):
        points += [[x + dx, 0.7], [x + dx, 0.6], [x + dx, 0.5], [x + dx, 0.4]]
    return points


class Rig:
    def __init__(self) -> None:
        self.now = 50.0
        self.behavior = b = StackChanBehavior(
            StackChanRobotAdapter(FakeStackChanDeviceClient()).robot
        )
        b.night_active = lambda: False
        self.faces_in_view = 1
        b._vision = SimpleNamespace(
            latest_look=lambda max_age_s, take=False: (b"jpeg", self.faces_in_view, 0.5, None),
            shared_look=SimpleNamespace(stop=lambda: self.stopped.append("glance")),
        )
        self.stopped: list[str] = []
        self.shown: list[str] = []
        b.show_face = lambda face, **kw: self.shown.append(face)  # type: ignore[method-assign]
        self.nods: list[str] = []
        b.render_primitive = lambda name: self.nods.append(name) or True  # type: ignore[method-assign]
        self.server = AvatarServer(PairingStore())
        self.sent: list[tuple[str, str, bytes]] = []
        self.answer: tuple[int, dict] = (200, {"hands": []})
        self.cookie = "abc"
        self.hands = HandWatch(
            grab=lambda: self.server.newest_camera_frame("unit-1", max_age_s=1e9),
            credentials=lambda: (self.cookie, "https://hub.example.com"),
            eligible=b.hand_eligible,
            on_wave=b.hand_wave,
            on_palm=lambda: b.hand_hold_still(HOLD_STILL_S),
            keep_frames=self.server.set_keep_newest_frame,
            post=lambda base, cookie, jpeg: self.sent.append((base, cookie, jpeg)) or self.answer,
            clock=lambda: self.now,
        )
        b.settings_listeners.append(self.hands.apply_settings)

    def settings(self, values: dict) -> None:
        for listener in self.behavior.settings_listeners:
            listener(values)

    def frame(self, hands: list | None = None, seconds: float = 0.25) -> None:
        """The unit streams one frame; a quarter second later the feed ticks."""
        self.now += seconds
        if self.server.keep_newest_frame:
            self.server._newest_frames["unit-1"] = (b"jpeg-%d" % int(self.now * 100), self.now)
        self.answer = (200, {"hands": [{"points": h, "score": 0.9} for h in (hands or [])]})
        self.hands.step()


@pytest.fixture
def rig():
    r = Rig()
    yield r
    r.behavior.close()


def test_off_by_default_no_frame_is_kept_or_sent(rig) -> None:
    for _ in range(4):
        rig.frame([palm()])
    assert (
        rig.sent == [] and rig.server._newest_frames == {} and rig.server.keep_newest_frame is False
    )


def test_an_open_palm_held_still_holds_the_head_still_for_ten_seconds(rig) -> None:
    rig.settings({"robot.hand_gestures": True})
    assert rig.server.keep_newest_frame is True
    for _ in range(6):
        rig.frame([palm()])
    assert rig.sent[0][:2] == ("https://hub.example.com", "session=abc")
    assert rig.hands.gestures == 1 and rig.behavior.hand_holding()
    assert "glance" in rig.stopped
    gate = rig.behavior.head_gate
    assert gate.allow("ambient:track") is False and "open palm" in gate.last_reason
    rig.behavior._hand_still_until -= HOLD_STILL_S + 1.0
    assert not rig.behavior.hand_holding()


def test_a_wave_gets_the_greeting_face_and_a_nod(rig) -> None:
    rig.settings({"robot.hand_gestures": True})
    for i in range(12):
        rig.frame([palm(0.35 if i % 2 else 0.65)])
    assert rig.behavior.hand_waves == 1
    assert rig.shown and rig.nods == ["nod"]


def test_the_same_frame_is_never_sent_twice_and_nothing_goes_with_nobody_in_view(rig) -> None:
    rig.settings({"robot.hand_gestures": True})
    rig.frame()
    rig.now += 0.25
    rig.hands.step()  # no new frame from the unit
    assert len(rig.sent) == 1
    rig.faces_in_view = 0
    rig.frame()
    assert len(rig.sent) == 1


def test_a_turn_or_an_unpaired_robot_sends_nothing(rig) -> None:
    rig.settings({"robot.hand_gestures": True})
    rig.behavior._active.set()
    rig.frame()
    rig.behavior._active.clear()
    rig.cookie = ""
    rig.frame()
    assert rig.sent == []


def test_the_camera_setting_none_turns_it_off_and_drops_the_kept_frame(rig) -> None:
    rig.settings({"robot.hand_gestures": True})
    rig.frame()
    rig.settings({"robot.vision": "none"})
    assert rig.server.keep_newest_frame is False and rig.server._newest_frames == {}
    rig.frame([palm()])
    assert len(rig.sent) == 1


def test_home_saying_no_stops_the_frames_for_a_minute(rig) -> None:
    rig.settings({"robot.hand_gestures": True})
    rig.hands._post = lambda base, cookie, jpeg: rig.sent.append((base, cookie, jpeg)) or (403, {})
    rig.frame()
    rig.frame()
    assert len(rig.sent) == 1
    rig.frame(seconds=hand_feed.OFF_S)
    assert len(rig.sent) == 2


def test_the_body_declares_hand_gestures() -> None:
    from maipai_bot_host import capabilities

    import maipai_body  # noqa: F401  (configures the identity)

    assert capabilities.supports("hand_gestures")
