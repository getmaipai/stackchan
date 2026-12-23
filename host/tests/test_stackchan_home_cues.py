# ruff: noqa: E501
# Placement: host (turn path and this robot's head)
"""Home's silent body cues on StackChan: a cue line on the real turn stream reaches the head as a small move, and never costs the reply."""

from __future__ import annotations

import json
import math
from types import SimpleNamespace

import test_turn_caption_only as harness
from maipai_bot_host.presence.body_cues import CUE_GAP_S, HomeCue
from maipai_bot_host.speech.turn_client import TurnClient

from maipai_body.bodies.stackchan.home_cue_moves import MAX_YAW_DEG, MOVE_S, NOTICE_PITCH_DEG, OFFER_PITCH_DEG, HomeCueMoves


class Head:
    """Stands in for the behavior's two callbacks; ``free`` is the head gate's answer."""

    def __init__(self, yaw=5.0, pitch=2.0):
        self.pose, self.moves, self.free, self.now, self.waits, self.pending = (yaw, pitch), [], True, 100.0, [], []

    def turn(self, yaw, pitch, seconds):
        if self.free:
            self.moves.append((round(yaw, 3), round(pitch, 3), seconds))
        return self.free

    def moves_for(self, relaxed=False):
        return HomeCueMoves(
            pose_deg=lambda: self.pose,
            turn=self.turn,
            clock=lambda: self.now,
            spawn=self.pending.append,
            wait=lambda s: self.waits.append(s) or relaxed,
        )

    def finish(self):
        while self.pending:
            self.pending.pop(0)()


def test_a_notice_looks_up_and_comes_back_to_where_the_head_was() -> None:
    head = Head()
    cues = head.moves_for()
    assert cues.play(HomeCue("notice")) is None and cues.busy
    assert head.moves == [(5.0, 2.0 + NOTICE_PITCH_DEG, MOVE_S)]
    head.finish()
    assert head.moves[-1] == (5.0, 2.0, MOVE_S) and not cues.busy


def test_a_bearing_turns_the_head_toward_the_speaker_within_the_limit() -> None:
    head = Head()
    cues = head.moves_for()
    cues.play(HomeCue("offer", math.radians(20)))  # 20 degrees to the robot's left is yaw -20 on this body
    assert head.moves == [(-20.0, 2.0 + OFFER_PITCH_DEG, MOVE_S)]
    head.finish()
    head.now += CUE_GAP_S
    cues.play(HomeCue("notice", math.radians(-170)))
    assert head.moves[-1][0] == MAX_YAW_DEG


def test_cues_keep_their_gap_and_relax_ends_only_a_held_offer() -> None:
    head = Head()
    cues = head.moves_for()
    assert cues.play(HomeCue("relax")) == "nothing to relax"
    assert cues.play(HomeCue("offer")) is None
    assert cues.play(HomeCue("notice")) == "busy"
    assert cues.play(HomeCue("relax")) is None and cues._relax.is_set()
    head.finish()
    assert cues.play(HomeCue("notice")) == "too soon"
    head.now += CUE_GAP_S
    assert cues.play(HomeCue("notice")) is None
    assert cues.played == ["offer", "notice"]


def test_a_head_that_may_not_move_plays_nothing_and_does_not_start_the_gap() -> None:
    head = Head()
    head.free = False
    cues = head.moves_for()
    assert cues.play(HomeCue("notice")) == "the head may not move now"
    assert not cues.busy and head.pending == [] and cues.played == []
    head.free = True
    assert cues.play(HomeCue("notice")) is None


class _Response:
    def __init__(self, lines):
        self.status_code, self._lines = 200, lines

    def iter_lines(self, decode_unicode=True):
        return iter(json.dumps(line) for line in self._lines)

    def raise_for_status(self):
        pass

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False


def _turn_over_homes_stream(lines):
    """The real shared turn client reading Home's stream lines, as the service builds it."""
    session = SimpleNamespace(post=lambda *a, **k: _Response(lines))
    return lambda base, cookie: TurnClient(base, cookie, session=session)


def test_a_cue_line_on_the_turn_stream_moves_the_head_and_the_reply_is_unchanged(monkeypatch) -> None:
    lines = [
        {"type": "turn_meta", "conversation_id": "c1", "turn_id": "t1"},
        {"type": "cue", "cue": "thinking"},
        {"type": "cue", "cue": "notice"},
        {"type": "delta", "text": "Hello there. "},
        {"type": "delta", "text": "How are you?"},
        {"type": "done", "value": {"reply": {"text": "Hello there. How are you?"}}},
    ]
    head = Head()
    cues = head.moves_for()
    original = harness.StackChanTurnBridge

    def with_cues(*args, **kwargs):
        bridge = original(*args, **kwargs)
        bridge.body_cue = cues.play
        return bridge

    monkeypatch.setattr(harness, "StackChanTurnBridge", with_cues)
    harness.run_turn(monkeypatch, "hello", _turn_over_homes_stream(lines))
    assert cues.played == ["notice"] and head.moves[0] == (5.0, 2.0 + NOTICE_PITCH_DEG, MOVE_S)
    assert harness.Tts.spoken == ["Hello there.", "How are you?"]


def test_a_cue_that_fails_never_costs_the_reply(monkeypatch) -> None:
    lines = [{"type": "cue", "cue": "offer"}, {"type": "delta", "text": "Hi."}, {"type": "done", "value": {"reply": {"text": "Hi."}}}]
    original = harness.StackChanTurnBridge

    def with_broken_cues(*args, **kwargs):
        bridge = original(*args, **kwargs)
        bridge.body_cue = lambda cue: 1 / 0
        return bridge

    monkeypatch.setattr(harness, "StackChanTurnBridge", with_broken_cues)
    harness.run_turn(monkeypatch, "hello", _turn_over_homes_stream(lines))
    assert harness.Tts.spoken == ["Hi."]


def test_the_service_wires_the_cues_to_the_head_gate_as_a_move_that_answers_a_person() -> None:
    import inspect

    from maipai_body import app

    assert "bridge.body_cue = home_cues.play" in inspect.getsource(app)
    assert 'head_gate.allow("response:home-cue", response=True)' in inspect.getsource(app.StackChanBehavior.home_cue_turn)
