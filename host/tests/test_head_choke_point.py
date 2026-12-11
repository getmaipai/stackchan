"""Every head command passes the one motion limiter in the head driver (owner rule 2026-11-22).

The gate knows "are we listening" and "is a head move already running"; whoever sends the command
(app callers, the renderer, the vision bridge, the adapter's own goto) is checked by the driver's guard."""

from __future__ import annotations

import math
from types import SimpleNamespace

import pytest

from maipai_body.app import StackChanBehavior
from maipai_body.bodies.stackchan import renderer
from maipai_body.bodies.stackchan.adapter import StackChanRobotAdapter
from maipai_body.bodies.stackchan.fake import FakeStackChanDeviceClient
from maipai_body.bodies.stackchan.profile import STACKCHAN_PROFILE
from maipai_bot_host.hal.seam import HeadPose

POSE = HeadPose(yaw=math.radians(20), pitch=math.radians(30))


@pytest.fixture
def rig():
    fake = FakeStackChanDeviceClient()
    b = StackChanBehavior(StackChanRobotAdapter(fake).robot)
    b.night_active = lambda: False
    try:
        yield SimpleNamespace(b=b, fake=fake)
    finally:
        b.close()


def _lease(rig) -> None:
    if rig.b.robot.lease_holder is None:
        rig.b.robot.lease.acquire(priority="expression", holder="test-lease")


def _moves(rig) -> int:
    return sum(1 for c in rig.fake.calls if c.name == "self.robot.set_head_angles")


def _listening(rig) -> None:
    rig.b._active.set()
    rig.b._phase = "listening"


def _via_set(rig):
    _lease(rig)
    return rig.b.robot.head.set(pose=POSE, duration_s=0.5, speed=150)


def _via_goto(rig):
    _lease(rig)
    return rig.b.robot.head.goto(pose=POSE, duration_s=0.5)


def _via_lease(rig):
    return rig.b._with_lease(lambda: rig.b.robot.head.set(pose=POSE, speed=150))


def _via_renderer(rig):
    _lease(rig)
    return renderer.render("nod", SimpleNamespace(robot=rig.b.robot), STACKCHAN_PROFILE)


def _via_device_goto(rig):
    _lease(rig)
    return rig.b.robot._driver("head").expression_device.goto(pose=POSE, duration_s=0.2)


CALLERS = [_via_set, _via_goto, _via_lease, _via_renderer, _via_device_goto]


@pytest.mark.parametrize("send", CALLERS)
def test_every_direct_caller_is_denied_while_listening(rig, send) -> None:
    _listening(rig)
    send(rig)  # never raises
    assert _moves(rig) == 0
    assert "not while listening" in rig.b.head_gate.last_reason


def test_a_denied_move_returns_the_not_moved_result_without_raising(rig) -> None:
    _listening(rig)
    result = _via_set(rig)
    assert result["yaw"] is None and result["pitch"] is None
    assert "not while listening" in result["blocked"]


@pytest.mark.parametrize("send", CALLERS)
@pytest.mark.parametrize("phase", ["busy", "idle"])
def test_moves_pass_in_thinking_and_speaking(rig, send, phase) -> None:
    rig.b._active.set()
    rig.b._phase = phase  # thinking and speaking are "busy"
    send(rig)
    assert _moves(rig) == 1


def test_the_opt_in_setting_still_allows_moves_while_listening(rig) -> None:
    _listening(rig)
    rig.b.move_while_listening = True
    _via_set(rig)
    assert _moves(rig) == 1


def test_a_second_move_is_denied_while_one_is_running(rig) -> None:
    _via_set(rig)
    assert _moves(rig) == 1
    result = _via_goto(rig)
    assert _moves(rig) == 1
    assert "already running" in result["blocked"]


def test_a_return_to_center_passes_while_a_move_runs(rig) -> None:
    _via_set(rig)
    assert rig.b.head_gate.allow("test:return", essential=True)
    _lease(rig)
    rig.b.robot.head.set(pose=HeadPose(yaw=0.0, pitch=math.radians(10)), duration_s=0.2)
    assert _moves(rig) == 2


def test_an_essential_return_waits_while_listening_even_off_center(rig) -> None:
    _listening(rig)
    rig.b._head_off_center = True
    assert not rig.b.head_gate.allow("settle", essential=True)  # servo noise reaches the microphone
    rig.b._head_off_center = False
    assert not rig.b.head_gate.allow("settle", essential=True)

def test_the_units_movement_limit_stops_ordinary_moves_but_not_a_return_to_center(rig) -> None:
    rig.b._motion_hold_reason = lambda: "held or carried"
    assert not rig.b.head_gate.allow("idle")
    assert "movement limited" in rig.b.head_gate.last_reason
    assert rig.b.head_gate.allow("settle", essential=True)


def test_owner_remote_and_bench_moves_pass_while_listening(rig) -> None:
    _listening(rig)
    _lease(rig)
    with rig.b.head_gate.manual():
        _via_set(rig)
        _via_goto(rig)
    assert _moves(rig) == 2
    _via_set(rig)  # the pass is only for the thread inside the block
    assert _moves(rig) == 2


def test_the_hold_command_is_a_safety_stop_and_always_passes(rig) -> None:
    _listening(rig)
    _lease(rig)
    assert rig.b.robot.head.hold() is True


def test_an_allowed_caller_is_not_counted_twice_against_the_cap(rig) -> None:
    gate = rig.b.head_gate
    assert gate.allow("turn:thinking", response=True)
    rig.b._active.set()
    rig.b._phase = "busy"
    _via_set(rig)  # the guard sees the clearance and does not ask again
    assert len(gate._recent) == 1 and gate.allowed == 1


def test_an_unchecked_caller_is_counted_once(rig) -> None:
    _via_set(rig)
    assert len(rig.b.head_gate._recent) == 1 and rig.b.head_gate.allowed == 1


def test_the_per_minute_cap_still_stops_a_loop(rig) -> None:
    gate = rig.b.head_gate
    gate._max_moves = 2
    gate._moving = lambda: False
    rig.b._active.set()
    rig.b._phase = "busy"
    for _ in range(5):
        _via_set(rig)
    assert _moves(rig) == 2
    assert "head moves in a minute" in gate.last_reason
