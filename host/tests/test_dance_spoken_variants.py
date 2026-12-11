"""A one-word "dance" that speech-to-text renders in a near-miss way still starts the dance (lab, 2026-11-24:
three one-word utterances went to the chat model instead). Longer sentences that merely mention dancing do not."""

import pytest

from maipai_body.bodies.stackchan.head_commands import parse_head_command


@pytest.mark.parametrize(
    "text",
    ["dance", "Dance.", "Dance!", "DANCE", " dance ", "Dances.", "Dancing.", "Danse.", "Dans.", "Dunce.", "Dance dance", "Dance, dance."],
)
def test_one_word_dance_variants_start_the_dance(text):
    command = parse_head_command(text)
    assert command is not None and command.kind == "dance", text


@pytest.mark.parametrize("text", ["Dancer.", "Dan.", "Dense.", "Chance.", "Done.", "What is a dance", "I like to dance with my sister at school", "Dance with who"])
def test_other_words_do_not(text):
    command = parse_head_command(text)
    assert command is None or command.kind != "dance", text
