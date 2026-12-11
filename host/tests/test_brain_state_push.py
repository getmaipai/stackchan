"""The brain icon's host half: tell each robot what the AI is doing (firmware patch HS05, self.brain.state)."""

from __future__ import annotations

import logging

import pytest

from maipai_body import brain_state_push
from maipai_body.brain_state_push import BrainStatePush


class Rig:
    def __init__(self, units=("u1",), has=True):
        self.sent: list[tuple[str, dict]] = []
        self.now = 100.0
        self.push = BrainStatePush(
            units=lambda: list(units),
            has_tool=lambda unit: has,
            send=lambda unit, args: self.sent.append((unit, args)),
            clock=lambda: self.now,
            spawn=lambda fn: fn(),  # run inline: the real one uses a short thread
        )


def test_a_turn_makes_the_brain_think_and_the_answer_clears_it():
    rig = Rig()
    rig.push.note_turn("listening", "u1")
    rig.push.note_turn("thinking", "u1")
    rig.push.note_turn("speaking", "u1")
    rig.push.note_turn("settle", "u1")
    assert rig.sent == [("u1", {"state": "idle"}), ("u1", {"state": "thinking"}), ("u1", {"state": "idle"})]


def test_a_repeat_of_the_same_state_sends_nothing_and_an_unknown_state_is_ignored():
    rig = Rig()
    rig.push.note("thinking", "u1")
    rig.push.note("thinking", "u1")
    rig.push.note("confused", "u1")
    rig.push.note_turn("dancing", "u1")
    assert rig.sent == [("u1", {"state": "thinking"})]


def test_a_standing_state_is_repeated_before_the_unit_forgets_it_and_idle_is_not():
    rig = Rig()
    rig.push.note("data", "u1")
    rig.sent.clear()
    rig.now += brain_state_push.REPEAT_S - 1
    rig.push.tick()
    assert rig.sent == []
    rig.now += 2
    rig.push.tick()
    assert rig.sent == [("u1", {"state": "data"})]
    rig.push.note("idle", "u1")
    rig.sent.clear()
    rig.now += 100
    rig.push.tick()
    assert rig.sent == []


def test_a_robot_without_the_tool_is_never_sent_anything_and_a_failing_send_never_raises(caplog):
    rig = Rig(has=False)
    rig.push.note("thinking")
    assert rig.sent == []
    bad = BrainStatePush(units=lambda: ["u1"], has_tool=lambda u: True, send=lambda u, a: (_ for _ in ()).throw(OSError("link lost")), spawn=lambda fn: fn())
    with caplog.at_level(logging.INFO, logger="maipai_body.brain_state_push"):
        bad.note("down")
    assert "brain state not sent to u1: link lost" in caplog.text


def test_every_change_is_logged_in_one_line(caplog):
    rig = Rig()
    with caplog.at_level(logging.INFO, logger="maipai_body.brain_state_push"):
        rig.push.note("thinking", "u1")
    assert "brain state changed: thinking" in caplog.text and "brain state pushed to u1: thinking ok" in caplog.text


def test_the_turn_sink_hook_reaches_the_running_push_and_is_silent_without_one(monkeypatch):
    brain_state_push.note_turn("thinking", "u1")  # no instance: nothing happens
    rig = Rig()
    monkeypatch.setattr(brain_state_push, "ACTIVE", rig.push)
    brain_state_push.note_turn("thinking", "u1")
    assert rig.sent == [("u1", {"state": "thinking"})]


@pytest.mark.parametrize("state", brain_state_push.STATES)
def test_every_state_is_one_the_unit_knows(state):
    assert state in ("idle", "thinking", "data", "down")
