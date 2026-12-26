"""Home's notify_gesture on a StackChan: the shared rule with this unit's facts (bodies/stackchan/notify_gesture.py)."""

from __future__ import annotations

import inspect

import pytest

from maipai_body.bodies.stackchan import notify_gesture

FREE = {"asleep": False, "handled": False, "faulted": False, "quiet_hours": False}


def run(payload, played, render_ok=True, **facts):
    def render(cue):
        played.append(cue)
        return render_ok

    return notify_gesture.handle(payload, render=render, **{**FREE, **facts})


@pytest.mark.parametrize(("gesture", "cue"), [("arrival", "nod"), ("nod", "nod"), ("perk", "perk")])
def test_homes_gesture_plays_the_cue_the_shared_rule_picks(gesture, cue):
    played = []
    assert run({"gesture": gesture}, played) == {"result": "ran"}
    assert played == [cue]


@pytest.mark.parametrize(
    ("fact", "why"),
    [("asleep", "asleep"), ("handled", "being handled"), ("faulted", "stuck or fallen"), ("quiet_hours", "quiet hours")],
)
def test_the_head_holds_still_and_says_why(fact, why):
    played = []
    assert run({"gesture": "perk"}, played, **{fact: True}) == {"result": f"held:{why}"}
    assert played == []


def test_an_unknown_gesture_moves_nothing():
    played = []
    assert run({"gesture": "backflip"}, played) == {"result": "held:unknown gesture"}
    assert run("not a payload", played) == {"result": "held:unknown gesture"}
    assert played == []


def test_a_busy_head_is_reported_as_held():
    assert run({"gesture": "nod"}, [], render_ok=False) == {"result": "held:the head is busy"}


def test_a_head_that_fails_never_raises_into_the_channel():
    def broken(cue):
        raise RuntimeError("another part of the robot is using the head")

    assert notify_gesture.handle({"gesture": "nod"}, render=broken, **FREE) == {"result": "held:the head could not move"}


def test_the_unit_can_play_every_cue_the_shared_rule_names():
    from maipai_body.bodies.stackchan import expression_map

    source = inspect.getsource(expression_map)
    for cue in set(notify_gesture.CUES.values()):
        assert f'"{cue}": BodyAction(' in source


def test_the_host_answers_homes_command_with_the_units_own_facts():
    from maipai_body import app

    command = inspect.getsource(app.StackChanBehavior.notify_gesture_command)
    for fact in ('self._rest.stage != "awake"', "self.hand_holding()", "self.fallen_reason()", "self.night_active()", "self.render_primitive"):
        assert fact in command
    assert '"notify_gesture": lambda payload: behavior.notify_gesture_command(payload)' in inspect.getsource(app._start_stackchan_night)
