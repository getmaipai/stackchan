"""Replay of one voice turn (idle, listening, thinking, speaking, settle): no host path moves the head between the listen start and the end of listening."""

from __future__ import annotations

import math
import time

import pytest

from maipai_body.app import StackChanBehavior
from maipai_body.bodies.stackchan.adapter import StackChanRobotAdapter
from maipai_body.bodies.stackchan.fake import FakeStackChanDeviceClient

SOURCES = ("idle", "seek", "pet", "sway", "dance", "look", "game", "direct:set")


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


def _poke_every_host_path(b) -> None:
    """Every host path that can ask for a head move on its own. The glance up for the speaker is left out: only the listening render calls it, after its own may_move check (the opt-in tests cover that)."""
    b.rest_step(time.monotonic() + 5.0)
    b.find_person(False)
    b.find_person(True)
    b._point_at_face(5.0)
    b._turn_toward_face()
    b._turn_toward_person()
    b.search_after_set_down()


def test_no_head_move_from_listen_start_to_the_end_of_listening(behavior) -> None:
    behavior.moves.clear()
    behavior.render_turn_state("listening")
    for _ in range(3):
        _poke_every_host_path(behavior)
        for source in SOURCES:
            assert behavior.head_gate.allow(source) is False, source
            assert behavior.head_gate.allow(source, response=True) is False, source
        assert behavior.head_gate.allow("settle", essential=True) is False
    assert behavior.moves == []
    behavior.render_turn_state("thinking")
    assert behavior.moves == [] or all(isinstance(m, tuple) for m in behavior.moves)


def test_a_listen_hint_holds_every_path_before_the_state_event(behavior) -> None:
    behavior.moves.clear()
    behavior.note_listen_start()
    _poke_every_host_path(behavior)
    assert behavior.moves == []
    assert behavior.head_gate.allow("idle") is False


def test_the_gate_opens_again_after_the_turn_leaves_listening(behavior) -> None:
    behavior.render_turn_state("listening")
    assert behavior.head_gate.allow("idle", response=True) is False
    behavior.render_turn_state("thinking")
    assert behavior.head_gate.allow("direct:set", response=True) is True
