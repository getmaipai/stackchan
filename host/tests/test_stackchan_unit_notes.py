"""The unit's own notes on the host: asleep by itself (patch SL01) and why it made a sound (patch SR01).

The unit here is the virtual unit's tools, so the test drives the real tool names and answers."""

from __future__ import annotations

import logging
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts" / "virtual-unit"))
from tools.pages_filler_mood import rest_activity, rest_quiet  # noqa: E402
from vunit import VirtualUnit  # noqa: E402

from maipai_body.bodies.stackchan.unit_notes import UnitNotes  # noqa: E402
from maipai_bot_host.link.state_frame import build_frame  # noqa: E402


class Clock:
    def __init__(self) -> None:
        self.now = 1_800_000_000.0

    def __call__(self) -> float:
        return self.now


def _notes(unit: VirtualUnit, clock: Clock) -> UnitNotes:
    return UnitNotes(lambda name, args: unit.call(name, args), clock=clock)


def test_a_unit_that_fell_asleep_by_itself_is_reported_asleep_and_awake_again():
    unit, clock = VirtualUnit(), Clock()
    notes = _notes(unit, clock)
    assert notes.asleep is False and notes.rest() is None  # nothing read yet
    notes.poll()
    assert notes.asleep is False and notes.rest()["after_s"] == 300
    rest_quiet(unit, 300)
    notes.poll()
    assert notes.asleep is True and notes.rest()["by"] == "unit"
    # The frame Home gets says sleeping, though the host's own rest routine did nothing.
    frame = build_frame(connected=True, resting=False or notes.asleep, in_turn=False, turn_state=None, muted=False, tracking=False)
    assert frame["activity"] == "sleeping"
    rest_activity(unit)
    notes.poll()
    assert notes.asleep is False


def test_an_older_unit_with_neither_tool_leaves_everything_unknown():
    def old_unit(name: str, args: dict) -> object:
        return {"isError": True, "text": f"Unknown tool: {name}"}

    notes = UnitNotes(old_unit)
    notes.poll()
    assert notes.asleep is False and notes.rest() is None and notes.last_sounds() == []

    def broken(name: str, args: dict) -> object:
        raise RuntimeError("the unit is away")

    notes = UnitNotes(broken)
    notes.poll()  # never raises
    assert notes.asleep is False


def test_each_sound_is_kept_once_with_its_reason_and_an_unasked_one_is_logged(caplog):
    unit, clock = VirtualUnit(), Clock()
    notes = _notes(unit, clock)
    notes.poll()
    assert notes.last_sounds() == []
    audio = unit.state["audio"]
    audio["last_sounds"] = [{"name": "charged", "why": "battery_full", "result": "played", "ago_s": 20, "at": 0}]
    with caplog.at_level(logging.INFO, logger="maipai_body.bodies.stackchan.activity"):
        notes.poll()
    assert notes.last_sounds() == [{"name": "charged", "why": "battery_full", "result": "played", "at": 1_799_999_980}]
    assert "robot activity: unit sound charged played (why: battery_full)" in caplog.text
    # A minute later the unit still lists it (40 s older now) and one new sound a person asked for.
    clock.now += 60
    audio["last_sounds"] = [
        {"name": "success", "why": "tool", "result": "played", "ago_s": 5, "at": 0},
        {"name": "charged", "why": "battery_full", "result": "played", "ago_s": 80, "at": 0},
    ]
    caplog.clear()
    with caplog.at_level(logging.INFO, logger="maipai_body.bodies.stackchan.activity"):
        notes.poll()
        notes.poll()  # reading the same list twice adds nothing
    kept = notes.last_sounds()
    assert [(s["name"], s["why"]) for s in kept] == [("success", "tool"), ("charged", "battery_full")]
    assert caplog.text == ""  # a sound asked for by name is kept, not logged
    # A sound the unit held back says so.
    clock.now += 30
    audio["last_sounds"].insert(0, {"name": "plug_in", "why": "plugged_in", "result": "night", "ago_s": 1, "at": 0})
    with caplog.at_level(logging.INFO, logger="maipai_body.bodies.stackchan.activity"):
        notes.poll()
    assert notes.last_sounds()[0]["result"] == "night" and "robot activity: unit sound plug_in held back (why: plugged_in)" in caplog.text


def test_a_restarted_unit_starts_its_list_again():
    unit, clock = VirtualUnit(), Clock()
    notes = _notes(unit, clock)
    unit.call("self.audio.play_sound", {"name": "success", "test": True})
    notes.poll()
    assert len(notes.last_sounds()) == 1
    notes.unit_connected()
    unit.state["audio"]["last_sounds"] = [{"name": "popup", "why": "listening", "result": "played", "ago_s": 3, "at": 0}]
    notes.poll()
    assert [s["name"] for s in notes.last_sounds()] == ["popup", "success"]
