"""The built-in mini AI is the only brain with tools, web search, personality and the date line.

Each route is a real robot.toml in a temp folder (never the live one) read through ``MAIPAI_ROBOT_TOML``; the model
is a fake session, so nothing touches port 8081 or any network. The Home brain route carries no host prompt at all:
Home's turn client sends the words and Home answers.
"""

from __future__ import annotations

import json
import sys

import pytest

from maipai_bot_host.brain.interface import TurnRequest
from maipai_body.config import build_brain, load_config
from maipai_body.units import UnitRegistry

BUILT_IN = """
brain = "llm"
brain_route = "custom"
[llm]
url = "http://127.0.0.1:8081"
model = "qwen2.5-1.5b-instruct"
persona = "Be brief"
[local_stack]
enabled = true
choice = "better"
"""
HOME_DOOR = """
brain = "llm"
[llm]
url = "http://192.0.2.10:3000"
model = "maipai"
api_key_env = "STACKCHAN_HOME_KEY"
persona = "Be brief"
[local_stack]
enabled = true
"""
CUSTOM_URL = """
brain = "llm"
[llm]
url = "https://model.example"
model = "chosen"
persona = "Be brief"
"""
CLOUD = """
brain = "llm"
[llm]
url = "https://api.cloud.example"
model = "big-model"
api_key_env = "CLOUD_KEY"
persona = "Be brief"
"""
HOME_BRAIN = """
brain = "home"
[home]
url = "http://192.0.2.10:3000"
"""
STOCK = BUILT_IN.replace('brain_route = "custom"', 'brain_route = "stock"')


class _Response:
    headers = {"Content-Type": "text/event-stream; charset=utf-8"}

    def __enter__(self):
        return self

    def __exit__(self, *_):
        return False

    def raise_for_status(self):
        pass

    def iter_lines(self, **_):
        yield "data: " + json.dumps({"choices": [{"delta": {"content": "A model answer."}}]})
        yield "data: [DONE]"


class _Session:
    def __init__(self):
        self.payloads: list[dict] = []

    def post(self, _url, *, json, **_kwargs):  # noqa: A002 - mirrors requests
        self.payloads.append(json)
        return _Response()


class _SearchSpy:
    calls: list[str] = []

    def __init__(self, *_, **__):
        pass

    def handle(self, text, speaker=None):
        if "search" not in text:
            return None
        type(self).calls.append(text)
        return "Search says hello."


@pytest.fixture
def route(tmp_path, monkeypatch):
    def make(toml: str):
        path = tmp_path / "robot.toml"
        path.write_text(toml, encoding="utf-8")
        monkeypatch.setenv("MAIPAI_ROBOT_TOML", str(path))
        monkeypatch.setenv("STACKCHAN_HOME_KEY", "test-key")
        monkeypatch.setenv("CLOUD_KEY", "test-key")
        config = load_config()
        session = _Session()
        brain = build_brain(config)
        brain._session = session
        return brain, session

    return make


@pytest.fixture(autouse=True)
def search_spy(monkeypatch):
    import maipai_packages.web_search as package

    _SearchSpy.calls = []
    monkeypatch.setattr(package, "WebSearch", _SearchSpy)
    # The date line reads the unit clock; keep it off the disk.
    yield _SearchSpy
    for name in tuple(sys.modules):
        if name.startswith("maipai_packages.web_search.") or name == "ddgs":
            del sys.modules[name]


def _ask(brain, text):
    return list(brain.stream_turn(TurnRequest(text, conversation_id="unit-1")))


def test_built_in_route_has_tools_search_personality_and_the_date_line(route, search_spy):
    brain, session = route(BUILT_IN)
    spoken = _ask(brain, "what is 2 plus 3")
    assert any("5" in (event.reply_text or "") for event in spoken)  # a local tool answered; no model call
    assert session.payloads == []
    _ask(brain, "search for today's news")
    assert search_spy.calls == ["search for today's news"]  # the search package was asked
    _ask(brain, "hello there")
    system = session.payloads[-1]["messages"][0]["content"]
    assert system.startswith("Be brief\n\nIt is ")  # the date line
    assert "StackChan" in system and len(system) > len("Be brief") + 100  # identity line and tone block


@pytest.mark.parametrize("name,toml", [
    ("home door (OpenAI style url)", HOME_DOOR),
    ("custom llm url", CUSTOM_URL),
    ("cloud llm url", CLOUD),
    ("stock route with the built-in model address", STOCK),
])
def test_every_other_llm_route_has_no_tools_no_search_no_personality_no_date(route, search_spy, name, toml):
    brain, session = route(toml)
    _ask(brain, "what is 2 plus 3")
    assert session.payloads[-1]["messages"][-1]["content"] == "what is 2 plus 3"  # the model got it: no local tool
    _ask(brain, "search for today's news")
    assert search_spy.calls == [], name
    _ask(brain, "hello there")
    assert session.payloads[-1]["messages"][0]["content"] == "Be brief", name  # persona only: no date, no identity, no tone


def test_home_brain_route_has_no_host_prompt_and_no_handlers(monkeypatch, tmp_path):
    path = tmp_path / "robot.toml"
    path.write_text(HOME_BRAIN, encoding="utf-8")
    monkeypatch.setenv("MAIPAI_ROBOT_TOML", str(path))
    config = load_config()
    assert config.brain == "home"
    brain = build_brain(config)
    assert not hasattr(brain, "handlers") and not hasattr(brain, "_built_in_model_active")
    sent: list[tuple] = []

    class Hub:
        def stream(self, text, **kwargs):
            sent.append((text, kwargs))
            return iter(())

    brain.turn_client = Hub()
    list(brain.stream_turn(TurnRequest("what time is it", conversation_id="unit-1")))
    assert sent[0][0] == "what time is it"  # the words go to Home as they are; Home owns tools, search and personality
    assert set(sent[0][1]) <= {"speaker_evidence", "present", "conversation_id", "ask_answer"}  # no prompt, no date field


def test_unit_choice_follows_the_route(tmp_path, monkeypatch):
    from maipai_body.unit_settings import UnitSettingsStore

    def registry(toml):
        path = tmp_path / "robot.toml"
        path.write_text(toml, encoding="utf-8")
        monkeypatch.setenv("MAIPAI_ROBOT_TOML", str(path))
        return UnitRegistry(load_config(), UnitSettingsStore(tmp_path / "units.json"))

    assert registry(HOME_BRAIN).has_own_llm("AA:BB:CC:DD:EE:01") is False  # the Home turn client answers
    for toml in (BUILT_IN, HOME_DOOR, CUSTOM_URL, CLOUD):
        assert registry(toml).has_own_llm("AA:BB:CC:DD:EE:01") is True  # the own-LLM brain answers
    own = registry(HOME_BRAIN)
    own.store.update("AA:BB:CC:DD:EE:01", {"llm": {"url": "https://model.example", "model": "chosen"}})
    assert own.has_own_llm("AA:BB:CC:DD:EE:01") is True  # a unit that chose its own model leaves Home


@pytest.mark.parametrize("failure", ["TurnLinkLost", "TurnAuthFailed"])
def test_home_unreachable_or_refusing_says_the_offline_line_and_never_falls_to_the_mini_model(monkeypatch, failure):
    """A paired Home that cannot be reached (or refuses the session) gets the canned unreachable line; the
    built-in model is a choice the owner makes in settings, never a silent fallback."""
    from maipai_bot_host.speech import turn_client
    from test_reply_streaming import run_bridge

    def broken(_bridge):
        raise getattr(turn_client, failure)("Home did not answer")
        yield  # pragma: no cover - makes this a generator like the real stream

    run = run_bridge(monkeypatch, broken)
    assert run.plain == ["offline"]  # the offline line, not the plain apology and not a second brain
