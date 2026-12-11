from __future__ import annotations

from datetime import datetime, timezone
from zoneinfo import ZoneInfo

from maipai_bot_host import reply_variants
from maipai_body.bodies.stackchan.turn import StackChanTurnBridge, _clock_reply


STAMP = datetime(2026, 12, 6, 13, 52, tzinfo=timezone.utc).timestamp()
QUESTIONS = (
    ("what time is it", "time"),
    ("what's the time", "time"),
    ("what is the date", "date"),
    ("what day is it", "date"),
    ("what's today's date", "date"),
)


def test_clock_questions_route_locally_and_answer_from_the_injected_clock(monkeypatch):
    from maipai_body import unit_extras

    class SavedClock:
        def get(self, _unit_id):
            return "america_new_york"

    monkeypatch.setattr(unit_extras, "ClockStore", SavedClock)
    bridge = StackChanTurnBridge.__new__(StackChanTurnBridge)
    local = datetime.fromtimestamp(STAMP, ZoneInfo("America/New_York"))
    for question, kind in QUESTIONS:
        assert bridge._route_of(question, "speech", "unit")[0] == "local command"
        reply = _clock_reply(question, lambda: STAMP, "unit")
        if kind == "time":
            assert local.strftime("%I:%M %p").lstrip("0") in reply
        else:
            assert local.strftime("%A") in reply
            assert local.strftime("%B") in reply
            assert str(local.day) in reply
        assert "\u2014" not in reply
        assert len(reply.split()) <= 8


def test_clock_questions_allow_trailing_words_and_variants_change_in_a_row(monkeypatch):
    from maipai_body import unit_extras

    class SavedClock:
        def get(self, _unit_id):
            return "america_new_york"

    monkeypatch.setattr(unit_extras, "ClockStore", SavedClock)
    bridge = StackChanTurnBridge.__new__(StackChanTurnBridge)
    assert bridge._route_of("what time is it now", "speech", "unit")[0] == "local command"
    assert bridge._route_of("what is the date today please", "speech", "unit")[0] == "local command"
    reply_variants.seed(43)
    first = _clock_reply("what time is it", lambda: STAMP, "unit")
    second = _clock_reply("what time is it", lambda: STAMP, "unit")
    assert first != second
