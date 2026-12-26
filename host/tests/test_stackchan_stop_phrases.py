"""A spoken "stop" while listening ends the turn on the robot (owner request 2026-10-21)."""

from __future__ import annotations


import pytest

from maipai_body.bodies.stackchan.stop_phrases import is_stop_phrase


@pytest.mark.parametrize(
    "text",
    [
        "stop",
        "Stop.",
        "StackChan, stop",
        "stack chan stop please",
        "be quiet",
        "quiet",
        "never mind",
        "Cancel",
        "that's enough",
        "stop talking",
        "stop listening",
        "Okay, stop!",
        "stop dancing",
        "StackChan, stop dancing please",
        "stop the dance",
        "that's enough dancing",
    ],
)
def test_stop_phrases_are_recognized(text):
    assert is_stop_phrase(text)


@pytest.mark.parametrize(
    "text",
    [
        "",
        None,
        "stop the music in the kitchen",
        "what is the bus stop",
        "can you be quiet during the movie tonight",
        "cancel my dentist appointment",
        "turn the volume up",
    ],
)
def test_other_sentences_still_go_to_the_hub(text):
    assert not is_stop_phrase(text)

