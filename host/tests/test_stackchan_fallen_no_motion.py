"""A fallen, upside down, sideways or lifted unit never moves its head, whoever asks (2026-12-15).

StackChan has no torque-off command, so refusing the move is the only protection. Every path that
sends a head move is checked: the gate, the ambient primitives, the turn states, the search, the
head commander and a direct driver call."""

from __future__ import annotations

import math
from types import SimpleNamespace

import pytest

from maipai_body.app import StackChanBehavior
from maipai_body.bodies.stackchan import StackChanRobotAdapter
from maipai_body.bodies.stackchan.fake import FakeStackChanDeviceClient
from maipai_body.bodies.stackchan.head_gate import HeadMotionGate
from maipai_bot_host.hal.seam import HeadPose

DOWN_POSES = ["upside_down", "left_side", "right_side", "face_down", "on_back"]


def _moves(device) -> int:
    return sum(c.name == "self.robot.set_head_angles" for c in device.calls)


@pytest.fixture
def behavior():
    device = FakeStackChanDeviceClient()
    b = StackChanBehavior(StackChanRobotAdapter(device).robot)
    b.device = device
    b.idle_still = lambda: False
    b.orientation = _o("upright")
    yield b
    b.close()


def _o(pose, **kw):
    return SimpleNamespace(pose=pose, fallen=kw.get("fallen", False), holding=kw.get("holding", False))


def _set(behavior):
    behavior._with_lease(lambda: behavior.robot.head.set(pose=HeadPose(yaw=0.3, pitch=0.5)))


def _lay(behavior, pose):
    behavior.orientation = _o(pose)
    behavior.pose_held = lambda: behavior.orientation.pose != "upright"


@pytest.mark.parametrize("pose", DOWN_POSES)
def test_gate_refuses_every_kind_of_move_when_not_upright(behavior, pose):
    _lay(behavior, pose)
    gate = behavior.head_gate
    assert gate.allow("ambient:x") is False
    assert gate.allow("turn:listening", response=True) is False
    assert gate.allow("search:return", essential=True) is False  # a fallen unit stays as it lies


def test_gate_allows_the_same_moves_when_upright(behavior):
    gate = behavior.head_gate
    assert gate.allow("ambient:x") is True
    assert gate.allow("turn:listening", response=True) is True
    assert gate.allow("search:return", essential=True) is True


def test_the_reasons_are_named(behavior):
    _lay(behavior, "on_back")
    assert behavior.fallen_reason() == "fallen"
    assert behavior._motion_hold_reason() == "fallen"
    _lay(behavior, "left_side")
    assert behavior.fallen_reason() == "on its side"
    _lay(behavior, "upside_down")
    assert behavior.fallen_reason() == "upside down"
    _lay(behavior, "upright")
    assert behavior.fallen_reason() == ""


def test_the_units_own_not_upright_reading_counts(behavior):
    behavior.motion_limit = SimpleNamespace(
        state=lambda: SimpleNamespace(hold=False, why="", not_upright=True)
    )
    assert behavior.fallen_reason() == "not upright"
    assert behavior.head_gate.allow("ambient:x") is False


@pytest.mark.parametrize("pose", DOWN_POSES)
def test_a_direct_driver_call_is_refused_when_not_upright(behavior, pose):
    _lay(behavior, pose)
    _set(behavior)
    behavior.robot._driver("head").command("goto", pose=HeadPose(yaw=0.1, pitch=0.2))
    assert _moves(behavior.device) == 0


def test_a_direct_driver_call_moves_when_upright(behavior):
    _set(behavior)
    assert _moves(behavior.device) == 1


@pytest.mark.parametrize("pose", DOWN_POSES)
@pytest.mark.parametrize("state", ["listening", "thinking", "speaking", "settle"])
def test_turn_states_send_no_move_when_not_upright(behavior, pose, state):
    _lay(behavior, pose)
    behavior._head_off_center = True
    behavior.render_turn_state(state)
    assert _moves(behavior.device) == 0


@pytest.mark.parametrize("pose", DOWN_POSES)
@pytest.mark.parametrize("primitive", ["settle", "attend", "glance", "tilt", "perk", "nod"])
def test_ambient_primitives_send_no_move_when_not_upright(behavior, pose, primitive):
    _lay(behavior, pose)
    behavior.render_primitive(primitive)
    assert _moves(behavior.device) == 0


@pytest.mark.parametrize("pose", DOWN_POSES)
def test_slow_head_moves_search_and_return_send_nothing_when_not_upright(behavior, pose):
    _lay(behavior, pose)
    behavior._move_head_slowly(HeadPose(yaw=0.4, pitch=math.radians(10)))
    behavior._move_head_slowly(HeadPose(yaw=0.0, pitch=math.radians(10)))
    assert _moves(behavior.device) == 0


def test_slow_head_move_goes_through_when_upright(behavior):
    behavior._move_head_slowly(HeadPose(yaw=0.4, pitch=math.radians(10)))
    assert _moves(behavior.device) == 1


def test_a_fallen_unit_that_is_stood_up_moves_again(behavior):
    _lay(behavior, "on_back")
    _set(behavior)
    assert _moves(behavior.device) == 0
    _lay(behavior, "upright")
    _set(behavior)
    assert _moves(behavior.device) == 1


def test_the_gate_decision_does_not_flip_while_the_pose_is_steady(behavior):
    _lay(behavior, "on_back")
    gate = HeadMotionGate(must_be_still=lambda: False, never_move=behavior.fallen_reason)
    assert [gate.allow("t", response=True) for _ in range(5)] == [False] * 5


@pytest.mark.parametrize("pitch", [-20.0, 0.0, 22.0, 45.0, 60.0])
def test_the_units_own_head_tilt_never_reads_as_a_fall(pitch):
    """The sensor sits in the head: a steady upright body at any head angle is never fallen or held."""
    import random

    from maipai_body.bodies.stackchan.orientation import OrientationReactions

    now = [100.0]
    reactions = OrientationReactions(
        face=lambda _e: None,
        say=lambda _l: True,
        rotate=lambda _d: None,
        hold_motion=lambda _h: None,
        quiet=lambda: "",
        clock=lambda: now[0],
        rng=random.Random(1),
        head_pitch_deg=lambda: pitch,
    )
    angle = math.radians(pitch)
    for _ in range(30):
        now[0] += 1.0
        reactions.on_event(
            {"axis": "+y", "gx": 0, "gy": round(1000 * math.cos(angle)), "gz": round(1000 * math.sin(angle))}
        )
        reactions.tick()
        assert reactions.pose == "upright"
        assert reactions.fallen is False
        assert reactions.holding is False


def test_no_orientation_line_over_a_listening_turn(behavior):
    from maipai_body.app import _turn_active

    assert _turn_active(behavior) is False
    behavior._active.set()
    behavior._phase = "listening"
    assert behavior.reaction_blocked() is False  # listening: the old check alone let a line through
    assert _turn_active(behavior) is True


def test_held_is_a_reason_but_a_return_to_center_still_passes(behavior):
    behavior.orientation = _o("upright", holding=True)
    assert behavior._motion_hold_reason() == "held"
    assert behavior.head_gate.allow("ambient:x") is False
    assert behavior.head_gate.allow("search:return", essential=True) is True


def test_the_handling_report_fallen_flag_alone_stops_every_move(behavior):
    behavior.orientation = _o("upright", fallen=True)
    assert behavior.fallen_reason() == "fallen"
    _set(behavior)
    assert _moves(behavior.device) == 0


def test_a_hand_move_does_not_pass_a_fallen_unit(behavior):
    _lay(behavior, "on_back")
    with behavior.head_gate.manual():
        _set(behavior)
    assert _moves(behavior.device) == 0
