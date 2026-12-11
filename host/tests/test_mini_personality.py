"""The built-in model's warm tone, its identity line and the real wake phrase (docs/design/mini-personality.md)."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from maipai_bot_host.brain import mini_personality
from maipai_bot_host.brain.interface import TurnRequest
from maipai_bot_host.brain.own_llm import OwnLLMBrain
from maipai_body.config import LlmConfig


class FakeModel:
    """A fake OpenAI-style session: records every request body and answers from a list of canned replies."""

    def __init__(self, replies=("Okay.",)):
        self.requests: list[dict] = []
        self._replies = list(replies)

    def post(self, url, **kwargs):
        self.requests.append(kwargs["json"])
        text = self._replies[min(len(self.requests) - 1, len(self._replies) - 1)]
        chunk = json.dumps({"choices": [{"delta": {"content": text}}]})

        class Response:
            headers = {"Content-Type": "text/event-stream"}
            encoding = "utf-8"

            def __enter__(self):
                return self

            def __exit__(self, *args):
                return False

            def raise_for_status(self):
                pass

            def iter_lines(self, **kwargs):
                yield f"data: {chunk}"
                yield "data: [DONE]"

        return Response()

    def system(self, index: int = -1) -> str:
        return self.requests[index]["messages"][0]["content"]

    def user(self, index: int = -1) -> str:
        return self.requests[index]["messages"][-1]["content"]

    def prompt(self, index: int = -1) -> str:
        """Everything the model was told for that request: the system prompt and the person's message."""
        return self.system(index) + "\n\n" + self.user(index)


def built_in_brain(model: FakeModel, persona: str = "You are Cosmo, a helpful robot.") -> OwnLLMBrain:
    brain = OwnLLMBrain(LlmConfig(url="http://127.0.0.1:8081", model="qwen2.5-1.5b", persona=persona), session=model)
    brain.handlers = []
    brain._built_in_model_active = lambda: True
    brain.chat_memory._active = lambda: None  # these tests are about the tone, not the memory (tests/test_chat_memory.py)
    return brain


def test_the_built_in_model_gets_the_warm_tone_with_the_example_exchanges():
    model = FakeModel()
    list(built_in_brain(model).stream_turn(TurnRequest("I'm making slushies.", robot_name="Cosmo")))
    system = model.system()
    assert system.startswith("You are Cosmo, a helpful robot.")
    assert "one friendly question" in system and "plain" in system
    assert "Person: I'm making slushies.\nYou: Yummy, I love them! What kind are you making?" in system
    assert "Person: How tall is the Eiffel Tower?\nYou: It is about 330 meters tall." in system  # a fact gets a plain answer
    assert "do not ask a question back" in system
    assert "[delicious]" not in system  # no mood tags in the examples while the persona asks for none


def test_the_examples_carry_a_mood_tag_when_the_persona_asks_for_tags():
    from maipai_bot_host.reply_tags import persona_with_tags

    model = FakeModel()
    list(built_in_brain(model, persona_with_tags("You are Cosmo.")).stream_turn(TurnRequest("hi")))
    assert "You: [delicious] Yummy, I love them!" in model.system()


def test_a_custom_model_gets_no_warm_tone(monkeypatch):
    from maipai_body.config import RobotConfig

    monkeypatch.setattr("maipai_body.config.load_config", lambda: RobotConfig(llm=LlmConfig(url="https://custom.example", model="chosen")))
    model = FakeModel()
    brain = OwnLLMBrain(LlmConfig(url="https://custom.example", model="chosen", persona="Be brief"), session=model)
    brain.handlers = []
    list(brain.stream_turn(TurnRequest("hi")))
    assert model.system() == "Be brief"


def test_the_tone_text_has_one_definition():
    root = Path(mini_personality.__file__).resolve().parents[1]
    holders = [p.name for p in root.rglob("*.py") if "one friendly question about it" in p.read_text(encoding="utf-8")]
    assert holders == ["mini_personality.py"]


def test_the_model_is_told_its_name_and_the_real_wake_phrase_never_hey_maipai():
    from maipai_body.bodies.stackchan import barge

    real = " ".join(w.capitalize() for w in barge.DEFAULT_PHRASES[0].split())
    model = FakeModel()
    list(built_in_brain(model).stream_turn(TurnRequest("how do I wake you", robot_name="Cosmo")))
    system = model.system()
    assert "Your name is Cosmo." in system
    assert f"People wake you by saying '{real}'." in system
    assert "Never use the maker name as your own name or wake phrase." in system
    assert "hey maipai" not in system.lower() and "hey mai pai" not in system.lower()


@pytest.mark.parametrize("ask,hinted", [
    ("how do I wake you", True), ("What is your wake word?", True), ("what do I say to get you to listen", True),
    ("how do I get your attention", True), ("what is the weather", False), ("I woke up early today", False),
])
def test_a_question_about_waking_it_points_the_model_at_the_real_phrase(ask, hinted):
    from maipai_body.bodies.stackchan import barge

    real = " ".join(w.capitalize() for w in barge.DEFAULT_PHRASES[0].split())
    model = FakeModel()
    list(built_in_brain(model).stream_turn(TurnRequest(ask, robot_name="Cosmo")))
    assert (f"The person is asking how to wake you. Tell them to say '{real}'." in model.system()) is hinted


def test_the_wake_phrase_is_not_written_a_second_time_in_the_prompt_code():
    own = Path(mini_personality.__file__).read_text(encoding="utf-8")
    assert "stack chan" not in own.lower()  # it is read from bodies/stackchan/barge.py


@pytest.mark.parametrize("name", ["", None, " Nova "])
def test_the_name_comes_from_the_robot_name_setting(name):
    from maipai_bot_host.identity import current

    expected = "Nova" if name == " Nova " else current().product_name
    assert f"Your name is {expected}." in mini_personality.identity_line(name)


# ---- memory inside the chat: one visit keeps its history, a new visit starts clean ----------------------

class Clock:
    def __init__(self):
        self.now = 1000.0

    def __call__(self):
        return self.now


def visit_brain(model, clock, **config):
    brain = OwnLLMBrain(
        LlmConfig(url="http://127.0.0.1:8081", model="qwen2.5-1.5b", persona="Be brief", **config), session=model, visit_clock=clock
    )
    brain.handlers = []
    brain._built_in_model_active = lambda: True
    brain.chat_memory._active = lambda: None  # these tests are about the history, not the memory (tests/test_chat_memory.py)
    return brain


def roles(model, index):
    return [m["content"] for m in model.requests[index]["messages"][1:]]


def test_follow_ups_and_idle_gaps_inside_one_visit_keep_the_history():
    model, clock = FakeModel(["Yummy! What kind?", "Cherry is the best!", "Maybe she would enjoy one."]), Clock()
    brain = visit_brain(model, clock)
    list(brain.stream_turn(TurnRequest("I'm making slushies", conversation_id="unit-1")))
    clock.now += 8  # a follow-up window, no wake word
    list(brain.stream_turn(TurnRequest("cherry", conversation_id="unit-1")))
    clock.now += 10 * 60  # ten quiet minutes, then the wake phrase again
    list(brain.stream_turn(TurnRequest("my wife is home", conversation_id="unit-1")))
    assert roles(model, 2) == ["I'm making slushies", "Yummy! What kind?", "cherry", "Cherry is the best!", "my wife is home"]


def test_a_new_visit_after_a_long_gap_starts_with_a_clean_history():
    from maipai_bot_host.brain.own_llm import VISIT_GAP_S

    model, clock = FakeModel(["One.", "Two."]), Clock()
    brain = visit_brain(model, clock)
    list(brain.stream_turn(TurnRequest("first", conversation_id="unit-1")))
    clock.now += VISIT_GAP_S + 1
    list(brain.stream_turn(TurnRequest("second", conversation_id="unit-1")))
    assert roles(model, 1) == ["second"]


def test_a_long_reply_does_not_count_as_idle_time():
    from maipai_bot_host.brain.own_llm import VISIT_GAP_S

    model, clock = FakeModel(["One.", "Two."]), Clock()
    brain = visit_brain(model, clock)
    original_post = model.post

    def slow_post(url, **kwargs):
        clock.now += VISIT_GAP_S - 5  # the model took nearly the whole gap
        return original_post(url, **kwargs)

    model.post = slow_post
    list(brain.stream_turn(TurnRequest("first", conversation_id="unit-1")))
    clock.now += 60
    list(brain.stream_turn(TurnRequest("second", conversation_id="unit-1")))
    assert roles(model, 1) == ["first", "One.", "second"]


def test_end_visit_clears_one_conversation_only():
    model, clock = FakeModel(["One."]), Clock()
    brain = visit_brain(model, clock)
    list(brain.stream_turn(TurnRequest("kitchen", conversation_id="unit-1")))
    list(brain.stream_turn(TurnRequest("garage", conversation_id="unit-2")))
    brain.end_visit("unit-1")
    list(brain.stream_turn(TurnRequest("again", conversation_id="unit-1")))
    list(brain.stream_turn(TurnRequest("again", conversation_id="unit-2")))
    assert roles(model, 2) == ["again"]
    assert roles(model, 3) == ["garage", "One.", "again"]
