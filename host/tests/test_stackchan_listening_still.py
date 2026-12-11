"""The head stays still while the unit listens: the wake-from-rest pose waits, and a settle from near center does not move."""

from __future__ import annotations

import math
import time

import pytest

from maipai_body.app import StackChanBehavior
from maipai_body.bodies.stackchan.adapter import StackChanRobotAdapter
from maipai_body.bodies.stackchan.fake import FakeStackChanDeviceClient


@pytest.fixture
def behavior():
    b = StackChanBehavior(StackChanRobotAdapter(FakeStackChanDeviceClient()).robot)
    b.night_active = lambda: False
    b.moves = []
    original = b.robot.head.set

    def record(**kw):
        b.moves.append((round(math.degrees(kw["pose"].yaw)), round(math.degrees(kw["pose"].pitch))))
        return original(**kw)

    b.robot.head.set = record
    try:
        yield b
    finally:
        b.close()


def _asleep(b) -> None:
    b.rest_step(time.monotonic() + 2000.0)
    assert b._rest.stage == "asleep"
    b.moves.clear()


def test_wake_from_rest_does_not_move_the_head_at_listen_start(behavior) -> None:
    _asleep(behavior)
    behavior.render_turn_state("listening")
    assert behavior._rest.stage == "awake"
    assert behavior.moves == []


def test_the_rest_pose_runs_once_the_turn_leaves_listening(behavior) -> None:
    _asleep(behavior)
    behavior.render_turn_state("listening")
    behavior.rest_step(time.monotonic())  # the presence loop ticks while listening
    assert behavior.moves == []
    behavior.render_turn_state("thinking")
    behavior.rest_step(time.monotonic())
    assert len([m for m in behavior.moves if m[0] == 0]) >= 1
    count = len(behavior.moves)
    behavior.rest_step(time.monotonic())
    assert len(behavior.moves) == count  # the pose is set once


def test_the_opt_in_moves_while_listening_keep_the_wake_pose_at_once(behavior) -> None:
    behavior.move_while_listening = True
    behavior.look_on_wake = False
    _asleep(behavior)
    behavior.render_turn_state("listening")
    assert behavior.moves  # the old behavior


def test_settle_from_near_center_sends_no_move(behavior) -> None:
    behavior._head_off_center = True
    behavior._head_deg = (2.0, behavior.home_pose.target()[1] - 1.0)  # near home
    behavior._active.set()
    behavior.render_turn_state("settle")
    assert behavior.moves == []
    assert behavior._head_off_center is False


def test_settle_from_a_far_or_unknown_pose_still_returns(behavior) -> None:
    behavior._head_off_center = True
    behavior._head_deg = (20.0, 0.0)
    behavior.render_turn_state("settle")
    assert len(behavior.moves) == 1
    behavior._head_off_center = True
    behavior._head_deg = None
    behavior.render_turn_state("settle")
    assert len(behavior.moves) == 2


def test_wake_from_drowsy_does_not_move_the_head_at_listen_start(behavior) -> None:
    behavior.rest_step(time.monotonic() + 700.0)  # quiet 700 s: drowsy, not yet asleep
    assert behavior._rest.stage == "drowsy"
    behavior.moves.clear()
    behavior.render_turn_state("listening")
    assert behavior._rest.stage == "awake"
    assert behavior.moves == []


def test_a_listen_hint_holds_the_head_before_the_turn_state_event_arrives(behavior) -> None:
    behavior.rest_step(time.monotonic() + 700.0)  # drowsy
    behavior.moves.clear()
    behavior.note_listen_start()  # the side worker has not delivered "listening" yet
    behavior.rest_step(time.monotonic())  # the presence loop ticks in that gap
    assert behavior.moves == []
    assert not behavior.head_gate.allow("direct:set", response=True)
    behavior.render_turn_state("thinking")  # the real event ends the hint
    assert behavior._listen_hint_until == 0.0


def test_the_person_search_giving_up_returns_to_home_not_to_where_it_stopped(behavior) -> None:
    from maipai_body.bodies.stackchan.person_tracker import RETURN
    from maipai_body.bodies.stackchan.profile import CENTER_PITCH_DEG

    behavior.home_pose.note_speaker(12.0)
    behavior._tracker_apply(time.monotonic(), RETURN)
    yaw, pitch = behavior.moves[-1]
    home_yaw, home_up = behavior.home_pose.target()
    assert yaw == round(home_yaw) and pitch == round(CENTER_PITCH_DEG + home_up)
    assert behavior._tracker.pose == (home_yaw, home_up)


def test_the_first_settle_after_start_lifts_the_head_to_home_even_when_nothing_moved_it(behavior) -> None:
    from maipai_body.bodies.stackchan.home_pose import DEFAULT_PITCH_DEG
    from maipai_body.bodies.stackchan.profile import CENTER_PITCH_DEG

    behavior.render_turn_state("settle")
    assert behavior.moves and behavior.moves[-1] == (0, round(CENTER_PITCH_DEG + DEFAULT_PITCH_DEG))
    behavior.moves.clear()
    behavior.render_turn_state("settle")  # nothing left center since: the head stays quiet
    assert behavior.moves == []
