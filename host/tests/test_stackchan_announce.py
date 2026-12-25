"""Hub announcements: the gates and the delivery, with a fake clock and a fake unit."""

from __future__ import annotations

from maipai_body.bodies.stackchan.announce import TEXT_MAX, Announcer, clean_text


def make(night=False):
    shown: list[str] = []
    said: list[str] = []
    state = {"busy": False, "night": night, "now": 0.0, "show_fails": False}

    def show(text: str) -> object:
        if state["show_fails"]:
            raise ConnectionError("no unit")
        shown.append(text)
        return True

    def say(text: str) -> bool:
        if state["busy"]:
            return False
        said.append(text)
        return True

    announcer = Announcer(
        show=show, say=say, night=lambda: state["night"], clock=lambda: state["now"]
    )
    return announcer, shown, said, state


def test_delivers_the_card_then_says_the_line():
    announcer, shown, said, _ = make()
    assert announcer.handle({"text": "Dinner is ready"}) == {"status": "delivered"}
    assert shown == ["Dinner is ready"] and said == []
    announcer.tick()
    announcer.tick()
    assert said == ["Dinner is ready"]  # once


def test_waits_while_a_turn_is_busy_then_gives_up():
    announcer, _shown, said, state = make()
    state["busy"] = True
    announcer.handle({"text": "Time to go"})
    announcer.tick()
    state["now"] = 13
    announcer.tick()
    state["busy"] = False
    announcer.tick()
    assert said == []  # too late: the moment passed


def test_night_refuses_unless_urgent():
    announcer, shown, said, state = make(night=True)
    assert announcer.handle({"text": "Dinner is ready"}) == {"status": "refused", "reason": "night"}
    assert announcer.handle({"text": "Smoke alarm", "urgent": True}) == {"status": "delivered"}
    assert shown == ["Smoke alarm"]
    announcer.tick()
    assert said == ["Smoke alarm"]


def test_muted_and_quiet_refuse_even_urgent_and_disabled_refuses_all():
    announcer, shown, *_ = make()
    announcer.apply_settings({"robot.muted": True})
    assert announcer.handle({"text": "hi", "urgent": True})["reason"] == "muted"
    announcer.apply_settings({"robot.muted": False, "robot.quiet": True})
    assert announcer.handle({"text": "hi", "urgent": True})["reason"] == "quiet"
    announcer.apply_settings({"robot.quiet": False, "robot.announce.enabled": False})
    assert announcer.handle({"text": "hi"})["reason"] == "disabled"
    announcer.apply_settings({"robot.announce.enabled": True})
    assert announcer.handle({"text": "hi"})["status"] == "delivered"
    assert shown == ["hi"]


def test_absent_or_odd_flags_mean_off():
    announcer, *_ = make()
    announcer.apply_settings({})
    announcer.apply_settings({"robot.muted": "yes", "robot.quiet": 1})
    assert announcer.handle({"text": "hi"})["status"] == "delivered"


def test_empty_and_long_text():
    announcer, *_ = make()
    refused = announcer.handle({"text": "  \n "})
    assert refused["status"] == "refused" and "had no words" in refused["error"]
    assert announcer.handle({})["reason"] == "empty"
    long = ("word " * 80).strip()
    cleaned = clean_text(long)
    assert len(cleaned) <= TEXT_MAX and not cleaned.endswith(" ") and cleaned.endswith("word")
    assert clean_text("a\x07b\n\tc") == "a b c"
    assert clean_text(None) == ""


def test_unreachable_unit_is_refused_with_a_plain_error_and_nothing_is_said():
    announcer, _shown, said, state = make()
    state["show_fails"] = True
    reply = announcer.handle({"text": "Dinner"})
    assert reply["status"] == "refused" and reply["reason"] == "unreachable"
    assert "Check that it is on" in reply["error"]
    announcer.tick()
    assert said == []


def test_the_nod_goes_with_the_words_when_a_greeting_was_just_shown():
    nods: list[int] = []
    said: list[str] = []
    state = {"now": 100.0, "greeted": 90.0}
    announcer = Announcer(
        show=lambda text: True,
        say=lambda text: said.append(text) or True,
        clock=lambda: state["now"],
        nod=lambda: nods.append(1),
        greeted_at=lambda: state["greeted"],
    )
    announcer.handle({"text": "Hello there"})
    announcer.tick()
    assert said == ["Hello there"] and nods == [1]
    announcer.handle({"text": "Again"})
    announcer.tick()
    assert nods == [1, 1]  # still inside the 30 seconds of that greeting


def test_no_nod_when_the_greeting_is_old_or_there_was_none():
    nods: list[int] = []
    state = {"now": 100.0, "greeted": 60.0}
    announcer = Announcer(
        show=lambda text: True,
        say=lambda text: True,
        clock=lambda: state["now"],
        nod=lambda: nods.append(1),
        greeted_at=lambda: state["greeted"],
    )
    announcer.handle({"text": "Dinner is ready"})
    announcer.tick()
    assert nods == []  # 40 seconds after the greeting
    state["greeted"] = None
    announcer.handle({"text": "Dinner is ready"})
    announcer.tick()
    assert nods == []


def test_a_kind_gives_the_card_its_own_label_and_the_voice_stays_plain():
    announcer, shown, said, _ = make()
    announcer.handle({"text": "A coastal flood warning is in effect here.", "kind": "weather_alert"})
    announcer.tick()
    assert shown == ["Weather alert: A coastal flood warning is in effect here."]
    assert said == ["A coastal flood warning is in effect here."]


def test_card_kind_from_the_spec_titles_the_card_and_wins_over_the_old_kind_field():
    announcer, shown, _, _ = make()
    announcer.handle({"text": "A coastal flood warning is in effect here.", "card_kind": "weather_alert"})
    announcer.tick()
    assert shown == ["Weather alert: A coastal flood warning is in effect here."]
    other, shown2, _, _ = make()
    other.handle({"text": "Dinner is ready", "card_kind": "notice", "kind": "weather_alert"})
    other.tick()
    assert shown2 == ["Notice: Dinner is ready"]


def test_an_unknown_kind_adds_no_label():
    announcer, shown, _, _ = make()
    announcer.handle({"text": "Dinner is ready", "kind": "something_new"})
    assert shown == ["Dinner is ready"]


def test_the_same_line_is_not_put_on_the_screen_twice_in_ten_minutes():
    announcer, shown, said, state = make()
    announcer.handle({"text": "Dinner is ready"})
    state["now"] = 300.0
    assert announcer.handle({"text": "Dinner is ready"}) == {"status": "delivered"}
    assert shown == ["Dinner is ready"]
    state["now"] = 700.0
    announcer.handle({"text": "Dinner is ready"})
    assert len(shown) == 2


def test_cards_do_not_pile_up_but_an_urgent_one_always_shows():
    # The unit stacks one card per reminder and OK removes only the top one, so a burst looks like OK does nothing.
    announcer, shown, said, state = make()
    announcer.handle({"text": "First"})
    state["now"] = 5.0
    announcer.handle({"text": "Second"})
    assert shown == ["First"]
    state["now"] = 6.0
    announcer.handle({"text": "Third", "urgent": True})
    assert shown == ["First", "Third"]
    state["now"] = 200.0
    announcer.handle({"text": "Fourth"})
    assert shown == ["First", "Third", "Fourth"]


class StandInUnit:
    """A unit that draws a card per reminder like firmware 0.3.1 (cards stack, OK removes the top one) or, with
    ``replaces``, like the card patch (a new card replaces the old one, self.card.clear removes it)."""

    def __init__(self, *, replaces: bool):
        self.cards: list[str] = []
        self.replaces = replaces
        self.clear_calls = 0

    def show(self, text: str) -> object:
        if self.replaces:
            self.cards.clear()
        self.cards.append(text)
        return True

    def ok(self) -> None:
        if self.cards:
            self.cards.pop()

    def clear(self) -> object:
        self.clear_calls += 1
        if not self.replaces:
            raise ConnectionError("unknown tool self.card.clear")
        self.cards.clear()
        return True


def _announcer(unit: StandInUnit, state: dict):
    return Announcer(
        show=unit.show, say=lambda _t: True, clock=lambda: state["now"], clear=unit.clear
    )


def test_two_alerts_and_one_ok_leave_no_card_on_a_unit_that_stacks():
    unit, state = StandInUnit(replaces=False), {"now": 0.0}
    announcer = _announcer(unit, state)
    announcer.handle({"text": "Coastal flood warning", "kind": "weather_alert"})
    state["now"] = 4.0
    announcer.handle({"text": "Flood watch until seven"})
    unit.ok()
    assert unit.cards == []


def test_two_alerts_and_one_ok_leave_no_card_on_a_unit_that_replaces():
    unit, state = StandInUnit(replaces=True), {"now": 0.0}
    announcer = _announcer(unit, state)
    announcer.handle({"text": "Coastal flood warning", "urgent": True})
    state["now"] = 4.0
    announcer.handle({"text": "Flood watch until seven", "urgent": True})
    assert len(unit.cards) == 1
    unit.ok()
    assert unit.cards == []


def test_a_card_nobody_answered_is_cleared_after_a_while_and_only_once():
    unit, state = StandInUnit(replaces=True), {"now": 0.0}
    announcer = _announcer(unit, state)
    announcer.handle({"text": "Dinner is ready"})
    state["now"] = 100.0
    announcer.tick()
    assert unit.cards != [] and unit.clear_calls == 0
    state["now"] = 400.0
    announcer.tick()
    announcer.tick()
    assert unit.cards == [] and unit.clear_calls == 1


def test_a_unit_without_the_clear_tool_is_asked_once_and_never_again():
    unit, state = StandInUnit(replaces=False), {"now": 0.0}
    announcer = _announcer(unit, state)
    announcer.handle({"text": "Dinner is ready"})
    state["now"] = 400.0
    announcer.tick()
    state["now"] = 1000.0
    announcer.handle({"text": "Another"})
    state["now"] = 1500.0
    announcer.tick()
    assert unit.clear_calls == 1
