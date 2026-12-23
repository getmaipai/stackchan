# ruff: noqa: E501
"""HUM-84 on StackChan: a held look to one side makes the head glance that way and back, through the shared runner.

The camera look path is the real one (the vision bridge hands its faces to the glance, the shared policy decides, the
behavior turns the head on a fake unit). Only the clock, the detector's faces and the unit are stand-ins.
"""

from __future__ import annotations

import math
from types import SimpleNamespace

import numpy as np
import pytest
from maipai_bot_host.presence import shared_look
from maipai_bot_host.presence.shared_look_runner import GLANCE_DEG, SharedLookRunner

from maipai_body.app import StackChanBehavior
from maipai_body.bodies.stackchan import shared_look_glance
from maipai_body.bodies.stackchan.adapter import StackChanRobotAdapter
from maipai_body.bodies.stackchan.fake import FakeStackChanDeviceClient
from maipai_body.bodies.stackchan.shared_look_glance import SharedLookGlance, bearing_param
from maipai_body.bodies.stackchan.vision_bridge import StackChanVisionBridge


class Sure:
    """Stands in for the policy's dice: the shortest hold and every held look counts."""

    def uniform(self, low: float, high: float) -> float:
        return low

    def random(self) -> float:
        return 0.0


def face(nose_dx: float = 0.0, cx: float = 320.0, size: float = 100.0) -> SimpleNamespace:
    return SimpleNamespace(
        bbox=(cx - size / 2, 100.0, size, size),
        right_eye=(cx - 25, 130.0),
        left_eye=(cx + 25, 130.0),
        nose=(cx + nose_dx, 155.0),
    )


class Rig:
    """A behavior on a fake unit with the shared look wired as the service wires it, and a clock the test moves."""

    def __init__(self) -> None:
        self.now = 100.0
        self.faces: list[SimpleNamespace] = [
            face(nose_dx=15)
        ]  # head turned toward the right of the picture
        self.behavior = b = StackChanBehavior(
            StackChanRobotAdapter(FakeStackChanDeviceClient()).robot
        )
        b.night_active = lambda: False
        b.head_gate.allow = lambda *a, **k: self.gate  # type: ignore[method-assign]
        self.gate = True
        self.moves: list[tuple[int, int, float]] = []
        original = b.robot.head.set

        def record(*, pose, duration_s=None, speed=None):
            self.moves.append(
                (round(math.degrees(pose.yaw)), round(math.degrees(pose.pitch)), duration_s)
            )
            return original(pose=pose, duration_s=duration_s, speed=speed)

        b.robot.head.set = record  # type: ignore[method-assign]
        self.posted: list[tuple[str, int | None]] = []
        b.vision_poster = SimpleNamespace(
            post=lambda jpeg, *, purpose, bearing_deg=None, **kw: self.posted.append(
                (purpose, bearing_deg)
            )
        )
        self.waits: list[float] = []
        self.pending: list = []
        self.bridge = bridge = StackChanVisionBridge(
            b.robot,
            detector=SimpleNamespace(detect=lambda frame: self.faces),
            embedder=None,
            gallery=None,
            decode=lambda data: np.zeros((480, 640, 3), dtype=np.uint8),
            frame_provider=lambda deadline: b"jpeg",
        )
        b._vision = bridge
        self.glance = glance = SharedLookGlance(
            pose_deg=b.shared_look_pose,
            blocked=b.shared_look_block,
            turn=b.shared_look_turn,
            picture=b.shared_look_picture,
            clock=lambda: self.now,
            spawn=self.pending.append,
            wait=lambda seconds: self.waits.append(seconds) or False,
        )
        glance._runner = SharedLookRunner(
            glance, shared_look.SharedLook(rng=Sure())
        )  # the real policy, sure dice
        bridge.shared_look = glance
        b.settings_listeners.append(glance.apply_settings)

    def look(self, seconds: float = 3.0) -> None:
        """Camera looks every quarter second, as the service makes them; the head itself may not follow the face."""
        end = self.now + seconds
        while self.now < end:
            self.bridge.track_stream_frame(may_move=lambda: False)
            self.now += 0.25

    def settings(self, values: dict) -> None:
        for listener in self.behavior.settings_listeners:
            listener(values)


@pytest.fixture
def rig():
    r = Rig()
    yield r
    r.behavior.close()


def test_off_until_home_turns_it_on(rig) -> None:
    rig.look()
    assert rig.moves == [] and rig.glance.glances == 0
    rig.settings({"robot.follow_gaze": True})
    rig.look()
    assert rig.glance.glances == 1


def test_a_held_look_glances_that_way_sends_the_tagged_picture_and_turns_back(rig) -> None:
    rig.settings({"robot.follow_gaze": True})
    rig.look()
    # Their nose toward the right of the picture is the robot's right: positive yaw on this body.
    assert [m[0] for m in rig.moves] == [GLANCE_DEG]
    assert rig.moves[0][2] == shared_look_glance.MIN_MOVE_S
    assert rig.glance.busy
    rig.pending.pop()()  # the rest of the glance: wait, picture, hold, back
    assert rig.posted == [
        ("shared_look", -30)
    ]  # Home counts the bearing positive to the robot's left
    assert [m[0] for m in rig.moves] == [GLANCE_DEG, 0]
    assert not rig.glance.busy
    assert rig.behavior._tracker.pose[0] == 0.0  # the tracker knows the head is back


def test_the_face_follow_leaves_the_head_alone_during_a_glance(rig) -> None:
    rig.settings({"robot.follow_gaze": True})
    rig.look()
    assert rig.glance.busy
    rig.behavior._last_look = float("-inf")
    assert rig.behavior.watch_for_faces(rig.now) is False


def test_no_picture_when_the_camera_setting_is_on_demand_and_nothing_when_it_is_none(rig) -> None:
    rig.settings({"robot.follow_gaze": True})
    rig.settings({"robot.vision": "on_demand"})
    rig.look()
    rig.pending.pop()()
    assert rig.glance.glances == 1 and rig.posted == []
    rig.settings({"robot.vision": "none"})
    rig.now += 3600.0
    rig.look()
    assert rig.glance.glances == 1


def test_a_running_turn_quiet_hours_or_a_closed_head_gate_move_nothing(rig) -> None:
    rig.settings({"robot.follow_gaze": True})
    rig.behavior._active.set()
    rig.look()
    rig.behavior._active.clear()
    rig.settings({"household.quiet_hours.now": True})
    rig.look()
    rig.settings({"household.quiet_hours.now": False})
    rig.gate = False
    rig.look()
    assert rig.moves == [] and rig.glance.glances == 0 and not rig.glance.busy


def test_a_touch_ends_the_glance_where_it_is(rig) -> None:
    rig.settings({"robot.follow_gaze": True})
    rig.look()
    rig.glance._wait = lambda seconds: True  # stopped while waiting
    rig.pending.pop()()
    assert [m[0] for m in rig.moves] == [GLANCE_DEG] and rig.posted == [] and not rig.glance.busy


def test_the_bearing_is_a_whole_number_home_accepts() -> None:
    assert (
        bearing_param(-29.6) == -30
        and bearing_param(400.0) == 180
        and bearing_param(-400.0) == -180
    )


def test_the_body_declares_the_shared_look() -> None:
    from maipai_bot_host import capabilities

    import maipai_body  # noqa: F401  (configures the identity)

    assert capabilities.supports("shared_look")
