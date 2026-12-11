"""A unit that refuses a dance step (muted, full quiet, music features off) ends the dance with its reason; the host no longer ignores it."""

from __future__ import annotations

import json

from maipai_body.bodies.stackchan.dance_ladder import (
    LadderDirector,
    LadderFeed,
    LadderHooks,
    UnitSessionPlan,
    refusal_reason,
)


def _hooks(reply):
    return LadderHooks(
        set_stage=lambda stage: reply,
        show_face=lambda e: None,
        notes=lambda n: None,
        overlay=lambda a, b, c: None,
        overlay_clear=lambda: None,
    )


def test_refusal_reason_reads_ok_false_in_a_json_string_and_a_dict() -> None:
    assert refusal_reason(json.dumps({"ok": False, "error": "muted"})) == "muted"
    assert refusal_reason({"ok": False}) == "the unit said no"
    assert refusal_reason({"ok": True, "stage": 1}) == ""
    assert refusal_reason({"ok": False, "error": "unknown tool self.music.stage"}) == ""
    assert refusal_reason(None) == ""


def test_director_ends_with_the_unit_reason_on_a_refused_step() -> None:
    feed = LadderFeed(bpm=120, tc=80, level=50, music=True, at=0.0, energy=50)
    d = LadderDirector(_hooks({"ok": False, "error": "the music features are off: turn them on with self.music.set first"}), feed)
    d.on_tick(0, 0.0)
    assert d.refused_reason.startswith("the music features are off")
    assert d.finished() and d.stage == 0


def test_director_keeps_going_on_an_accepted_step() -> None:
    feed = LadderFeed(bpm=120, tc=80, level=50, music=True, at=0.0, energy=50)
    d = LadderDirector(_hooks({"ok": True, "stage": 1, "beat": True}), feed)
    d.on_tick(0, 0.0)
    assert not d.refused_reason and not d.finished()


def test_unit_session_refusal_ends_the_plan_at_once_with_the_reason() -> None:
    plan = UnitSessionPlan(lambda a: {"ok": False, "error": "full quiet"}, lambda: None, "happy", 4, None)
    plan.on_tick(0, 0.0)
    assert plan.mode == "none" and plan.refused_reason == "full quiet" and plan.finished()
