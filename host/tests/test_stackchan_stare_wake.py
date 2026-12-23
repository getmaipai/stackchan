# ruff: noqa: E501
"""Look to wake on StackChan: the shared runner decides, the unit opens its microphone (firmware patch LW01)."""
import logging
import sys
from dataclasses import dataclass
from pathlib import Path

from maipai_body.bodies.stackchan.stare_wake_unit import StareWakeUnit

WIDTH = 480.0
ON = {"robot.wake.stare": True}


@dataclass
class Face:
    bbox: tuple
    left_eye: tuple
    right_eye: tuple
    nose: tuple


def face(nose_dx=0.0):
    return Face((192.0, 150.0, 96.0, 96.0), (220.8, 200.0), (259.2, 200.0), (240.0 + nose_dx, 221.0))


class Clock:
    def __init__(self):
        self.t = 100.0

    def __call__(self):
        return self.t


def make(call, blocked=lambda: ""):
    clock = Clock()
    unit = StareWakeUnit(call, blocked=blocked, clock=clock, spawn=lambda run: run())
    return unit, clock


def look(unit, clock, faces, seconds, step=0.2):
    hits = 0
    for _ in range(int(seconds / step)):
        hits += bool(unit.see(faces, WIDTH))
        clock.t += step
    return hits


def test_it_is_off_until_home_turns_it_on_and_never_asks_the_unit_before():
    calls = []
    unit, clock = make(lambda name, args: calls.append(name) or {"ok": True, "state": "listening"})
    assert look(unit, clock, [face()], 3.0) == 0 and calls == []
    unit.apply_settings({"robot.idle.level": 2})
    assert unit.on is False
    unit.apply_settings(ON)
    assert look(unit, clock, [face()], 3.0) == 1 and calls == ["self.audio.listen"] and unit.wakes == 1
    unit.apply_settings({"robot.wake.stare": False})
    clock.t += 30
    assert look(unit, clock, [face()], 3.0) == 0 and calls == ["self.audio.listen"]


def test_a_held_look_opens_the_microphone_of_the_virtual_unit_and_a_turned_head_does_not():
    sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts" / "virtual-unit"))
    from vunit import VirtualUnit

    vu = VirtualUnit()
    unit, clock = make(vu.call)
    unit.apply_settings(ON)
    assert look(unit, clock, [face(nose_dx=12.0)], 3.0) == 0 and unit.wakes == 0
    clock.t += 5
    assert look(unit, clock, [face()], 3.0) == 1 and unit.wakes == 1 and unit.last_refusal == ""
    assert vu.call("self.audio.last_sounds", {})["sounds"][0]["why"] == "listening"


def test_a_muted_unit_refuses_with_its_reason_and_the_host_keeps_it(caplog):
    sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts" / "virtual-unit"))
    from vunit import VirtualUnit

    vu = VirtualUnit()
    assert vu.call("self.privacy.set", {"mute": 1})["muted"] == 1
    unit, clock = make(vu.call)
    unit.apply_settings(ON)
    with caplog.at_level(logging.INFO):
        look(unit, clock, [face()], 3.0)
    assert unit.wakes == 0 and unit.last_refusal == "muted"
    assert "did not open the microphone (muted)" in caplog.text


def test_the_host_does_not_ask_while_a_turn_runs_or_the_microphone_is_off():
    calls = []
    why = ["a turn is running"]
    unit, clock = make(lambda name, args: calls.append(name) or {"ok": True}, blocked=lambda: why[0])
    unit.apply_settings(ON)
    assert look(unit, clock, [face()], 3.0) == 0 and calls == []
    why[0] = ""
    # the same look goes on: it was spent while the robot was busy, so it does not fire the moment the turn ends
    assert look(unit, clock, [face()], 3.0) == 0 and calls == []
    clock.t += 12  # they look away, then back after the gate's ten quiet seconds
    assert look(unit, clock, [face()], 3.0) == 1


def test_a_unit_with_no_listen_tool_is_asked_three_times_then_left_alone_until_it_reconnects(caplog):
    calls = []

    def old_unit(name, args):
        calls.append(name)
        raise RuntimeError("unknown tool")

    unit, clock = make(old_unit)
    unit.apply_settings(ON)
    with caplog.at_level(logging.WARNING):
        for _ in range(5):
            look(unit, clock, [face()], 3.0)
            clock.t += 15
    assert len(calls) == 3 and "update it on the Firmware page" in caplog.text
    unit.unit_connected()
    look(unit, clock, [face()], 3.0)
    assert len(calls) == 4


def test_a_camera_too_slow_for_the_gate_says_so_once(caplog):
    unit, clock = make(lambda name, args: {"ok": True})
    unit.apply_settings(ON)
    with caplog.at_level(logging.WARNING):
        assert look(unit, clock, [face()], 20.0, step=0.8) == 0
    assert caplog.text.count("look to wake cannot fire") == 1
