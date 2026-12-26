"""The apology line can never loop (owner request 2026-10-20)."""

from __future__ import annotations

import logging

from maipai_body.bodies.stackchan.error_line import ErrorLineBreaker


class _Clock:
    def __init__(self) -> None:
        self.now = 1000.0

    def __call__(self) -> float:
        return self.now


def test_the_apology_is_spoken_once_then_never_twice_in_a_row():
    clock = _Clock()
    breaker = ErrorLineBreaker(clock=clock)
    assert breaker.allow() is True
    clock.now += 10
    assert breaker.allow() is False  # the last thing said was the same line
    assert breaker.suppressed == 1


def test_the_cooldown_lasts_sixty_seconds_after_other_speech_intervenes():
    clock = _Clock()
    breaker = ErrorLineBreaker(clock=clock)
    assert breaker.allow() is True
    clock.now += 10
    breaker.note_speech()  # a reply played in between: not "twice in a row" any more
    clock.now += 10
    assert breaker.allow() is False  # still inside the 60 s cooldown
    clock.now += 61
    assert breaker.allow() is True


def test_never_within_three_seconds_of_any_speech_output():
    clock = _Clock()
    breaker = ErrorLineBreaker(clock=clock)
    breaker.note_speech()
    clock.now += 2
    assert breaker.allow() is False
    clock.now += 2
    assert breaker.allow() is True


def test_the_circuit_breaker_silences_it_until_a_real_transcript(caplog):
    clock = _Clock()
    breaker = ErrorLineBreaker(clock=clock)
    with caplog.at_level(logging.INFO, logger="maipai_body.bodies.stackchan.error_line"):
        results = []
        for _ in range(6):  # six requests, 20 s apart: well inside two minutes
            results.append(breaker.allow())
            clock.now += 20
    assert results == [True, False, False, False, False, False]
    warnings = [r for r in caplog.records if r.levelno == logging.WARNING]
    assert len(warnings) == 1 and "suppressed" in warnings[0].getMessage()
    assert any("error line suppressed (" in r.getMessage() for r in caplog.records)
    clock.now += 200  # even long after the cooldown, the open breaker stays silent
    assert breaker.allow() is False
    breaker.note_real_final()  # the person spoke: the breaker resets
    clock.now += 61
    assert breaker.allow() is True


def test_the_cooldown_expires_after_sixty_seconds():
    clock = _Clock()
    breaker = ErrorLineBreaker(clock=clock)
    assert breaker.allow() is True
    breaker.note_speech()
    clock.now += 59
    assert breaker.allow() is False
    clock.now += 62
    assert breaker.allow() is True

