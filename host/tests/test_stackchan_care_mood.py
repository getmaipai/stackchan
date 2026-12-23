"""The care mood on a StackChan: Home's rule reaches the unit, and the mood goes back with its reason.

The unit here is the virtual unit's own mood tools (the same rules the firmware keeps), so the test drives the real tool
names and answers. Two units are covered: one with the rule tool (firmware patch M02) and an older one the host steers."""

from __future__ import annotations

import json
from datetime import date, timedelta

from maipai_bot_host import care_mood

from maipai_body.bodies.stackchan.care_mood_unit import CareMoodUnit
from maipai_body.link.checkin import build_payload


class OldUnit:
    """A unit with the fixed numbers only: self.mood.get and self.mood.test, as flashed today."""

    def __init__(self, care: int = 50, pets_today: int = 0) -> None:
        self.saved, self.care, self.pets_today, self.test = care, care, pets_today, False
        self.calls: list[tuple[str, dict]] = []

    def _level(self) -> str:
        return "high" if self.care >= 70 else "low" if self.care < 30 else "ok"

    def pet(self) -> None:
        self.pets_today += 1
        self.care = min(100, self.care + 4)

    def __call__(self, name: str, args: dict) -> object:
        self.calls.append((name, dict(args)))
        if name == "self.mood.get":
            return json.dumps(
                {"ok": True, "care": self.care, "level": self._level(), "pets_today": self.pets_today, "day": 2500, "test": self.test}
            )
        if name == "self.mood.test":
            care = args["care"]
            self.test = care >= 0
            self.care = care if care >= 0 else self.saved
            return json.dumps({"ok": True, "care": self.care, "level": self._level()})
        raise RuntimeError(f"unknown tool {name}")

    def face(self) -> str:
        return {"high": "happy", "low": "sad", "ok": "plain"}[self._level()]


class RuleUnit:
    """A unit with the rule tool (patch M02): it applies the rule and counts the days itself."""

    def __init__(self, days: int = 0, level: str = "ok") -> None:
        self.days, self.level, self.rule = days, level, {"on": 1, "days": 7, "below_plain": 0}
        self.calls: list[tuple[str, dict]] = []

    def face(self) -> str:
        if not self.rule["on"]:
            return "plain"
        if self.days >= self.rule["days"]:
            return "sad"
        if self.level == "low":
            return "sad" if self.rule["below_plain"] else "plain"
        return "happy" if self.level == "high" else "plain"

    def __call__(self, name: str, args: dict) -> object:
        self.calls.append((name, dict(args)))
        if name == "self.mood.get":
            return {"ok": True, "care": 40, "level": self.level, "pets_today": 0, "day": 2500, "test": False,
                    "days_since_care": self.days, "face": self.face()}
        if name == "self.mood.rule":
            self.rule = {"on": args["on"], "days": args["days"], "below_plain": args["below_plain"]}
            return {"ok": True, **self.rule, "days_since_care": self.days, "face": self.face()}
        raise RuntimeError(f"unknown tool {name}")


class Day:
    def __init__(self) -> None:
        self.day = date(2026, 12, 1)

    def __call__(self) -> date:
        return self.day

    def pass_days(self, n: int) -> None:
        self.day += timedelta(days=n)


def test_an_older_unit_keeps_the_plain_face_until_seven_days_then_turns_sad_and_the_first_pat_clears_it(tmp_path):
    unit, day = OldUnit(care=50), Day()
    mood = CareMoodUnit(unit, tmp_path / "care-mood.json", today=day)
    assert mood.poll() == {"level": "plain", "reason": "cared_for", "sad_after_days": 7, "days_since_care": 0}
    # Three days on, the unit's own numbers say sad (care 14); the rule says plain, so the host sets the plain face.
    day.pass_days(3)
    unit.care = unit.saved = 14
    record = mood.poll()
    assert record["level"] == "plain" and record["days_since_care"] == 3
    assert unit.face() == "plain" and unit.calls[-1] == ("self.mood.test", {"care": 50})
    # Day six is still plain; day seven is sad, with the reason from the closed list.
    day.pass_days(3)
    assert mood.poll()["level"] == "plain"
    day.pass_days(1)
    record = mood.poll()
    assert record == {"level": "sad", "reason": "no_care_days", "sad_after_days": 7, "days_since_care": 7}
    assert unit.face() == "sad"
    # The first pat clears it.
    unit.pet()
    record = mood.poll()
    assert record["level"] == "plain" and record["days_since_care"] == 0 and record["reason"] == "cared_for"
    assert unit.face() == "plain"


def test_the_day_of_the_last_pat_survives_a_host_restart(tmp_path):
    unit, day = OldUnit(care=50, pets_today=1), Day()
    CareMoodUnit(unit, tmp_path / "care-mood.json", today=day).poll()
    day.pass_days(9)
    unit.pets_today = 0
    again = CareMoodUnit(unit, tmp_path / "care-mood.json", today=day)
    assert again.poll()["days_since_care"] == 9 and unit.face() == "sad"


def test_a_pushed_rule_changes_the_day_and_a_push_without_mood_keys_changes_nothing(tmp_path):
    unit, day = OldUnit(care=50), Day()
    mood = CareMoodUnit(unit, tmp_path / "care-mood.json", today=day)
    mood.poll()
    mood.apply_settings({"robot.mood.sad_after_days": 3})
    mood.apply_settings({"robot.vision": "off"})
    assert mood.rule == care_mood.Rule(sad_after_days=3)
    day.pass_days(3)
    assert mood.poll() == {"level": "sad", "reason": "no_care_days", "sad_after_days": 3, "days_since_care": 3}
    # Off: the face is plain and the report says the rule is off.
    mood.apply_settings({"robot.mood.care": False})
    assert mood.rule.sad_after_days == 3
    assert mood.poll() == {"level": "plain", "reason": "rule_off"} and unit.face() == "plain"


def test_early_sad_face_hands_the_face_back_to_the_units_own_care(tmp_path):
    unit, day = OldUnit(care=20), Day()
    mood = CareMoodUnit(unit, tmp_path / "care-mood.json", today=day)
    assert mood.poll()["level"] == "plain" and unit.test is True
    mood.apply_settings({"robot.mood.neglect_below_plain": True})
    # The rule changed, so the host hands the face back and judges the unit's own care: low care may now show.
    record = mood.poll()
    assert record == {"level": "sad", "reason": "care_low", "sad_after_days": 7, "days_since_care": 0}
    assert unit.test is False and unit.face() == "sad"
    # Back to the usual rule: the plain face is held again.
    mood.apply_settings({"robot.mood.neglect_below_plain": False})
    assert mood.poll()["level"] == "plain" and unit.test is True and unit.face() == "plain"


def test_a_unit_with_the_rule_tool_gets_the_rule_once_and_again_after_it_reconnects():
    unit = RuleUnit(days=2, level="low")
    mood = CareMoodUnit(unit)
    assert mood.poll() == {"level": "plain", "reason": "unknown", "sad_after_days": 7, "days_since_care": 2}
    assert ("self.mood.rule", {"on": 1, "days": 7, "below_plain": 0}) in unit.calls
    mood.poll()
    assert [name for name, _ in unit.calls].count("self.mood.rule") == 1
    assert not any(name == "self.mood.test" for name, _ in unit.calls)
    mood.apply_settings({"robot.mood.sad_after_days": 2})
    assert mood.poll()["level"] == "sad" and unit.rule["days"] == 2 and unit.face() == "sad"
    mood.unit_connected()
    mood.poll()
    assert [name for name, _ in unit.calls].count("self.mood.rule") == 3


def test_a_unit_that_does_not_answer_gives_no_record():
    mood = CareMoodUnit(lambda name, args: "not json")
    assert mood.poll() is None and mood.record() is None


def test_the_check_in_carries_the_mood_only_when_there_is_one():
    base = dict(device_id="unit-1", address="192.0.2.7", connected_since=None, facts={}, status=None, bot_version="1", now=0.0)
    assert "mood" not in build_payload(**base)
    sad = care_mood.state(care_mood.Rule(), 8)
    assert build_payload(**base, mood=sad)["mood"] == {
        "level": "sad", "reason": "no_care_days", "sad_after_days": 7, "days_since_care": 8,
    }


def test_the_body_declares_the_care_mood():
    from maipai_bot_host import capabilities

    import maipai_body  # noqa: F401  (registers the identity)

    assert capabilities.supports("care_mood")


def test_a_unit_that_did_not_answer_its_status_is_not_asked_for_its_mood_too() -> None:
    """Regression (2026-12-22): sixty sessions that never answer each cost a second tool call per check-in, and the host's
    threads did not come back (scripts/virtual-unit/e2e.py hostile_paired_peer)."""
    import inspect

    from maipai_body import app

    assert "if device_id is not None and status:" in inspect.getsource(app._start_robot_checkin)


def test_a_unit_that_counts_a_conversation_gets_the_talk_value_and_the_record_says_which_care_was_last():
    """Firmware patch MC01, against the virtual unit's own mood tools (the same tool names and answers)."""
    import sys
    from pathlib import Path

    sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts" / "virtual-unit"))
    from tools.pages_filler_mood import talk_counts_as_care
    from vunit import VirtualUnit

    unit = VirtualUnit()
    calls: list[tuple[str, dict]] = []

    def call(name: str, args: dict) -> object:
        calls.append((name, dict(args)))
        return unit.call(name, args)

    mood = CareMoodUnit(call)
    assert mood.poll() == {"level": "plain", "reason": "cared_for", "sad_after_days": 7, "last_care": "none", "days_since_care": 0}
    assert ("self.mood.rule", {"on": 1, "days": 7, "below_plain": 0, "talk": 1}) in calls
    # Nine days with no pat: sad. Then the family talks to it once.
    unit.state["pages_filler_mood"]["days_no_care"] = 9
    assert mood.poll()["level"] == "sad"
    assert talk_counts_as_care(unit) is True
    assert mood.poll() == {"level": "plain", "reason": "cared_for", "sad_after_days": 7, "last_care": "talk", "days_since_care": 0}
    # Home turns it off: the unit is told, and a conversation no longer counts.
    mood.apply_settings({"robot.mood.care_from_talk": False})
    mood.poll()
    assert calls[-1] == ("self.mood.rule", {"on": 1, "days": 7, "below_plain": 0, "talk": 0}) or ("self.mood.rule", {"on": 1, "days": 7, "below_plain": 0, "talk": 0}) in calls
    assert unit.call("self.mood.rule", {})["talk"] == 0
    assert talk_counts_as_care(unit) is False


def test_a_unit_from_before_the_talk_patch_is_never_sent_the_talk_value():
    unit = RuleUnit(days=2, level="ok")
    mood = CareMoodUnit(unit)
    mood.apply_settings({"robot.mood.care_from_talk": False})
    record = mood.poll()
    assert "last_care" not in record
    assert all("talk" not in args for name, args in unit.calls if name == "self.mood.rule")
