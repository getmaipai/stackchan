from __future__ import annotations

import json
import threading
import time
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import numpy as np
import pytest

from maipai_bot_host.brain.interface import BrainFeature, TurnRequest
from maipai_bot_host.brain.own_llm import OwnLLMBrain
from maipai_body.config import LlmConfig


class ModelHandler(BaseHTTPRequestHandler):
    def do_POST(self):
        if self.path.endswith("chat/completions"):
            size = int(self.headers.get("Content-Length", "0"))
            self.server.payload = json.loads(self.rfile.read(size))
            self.server.auth = self.headers.get("Authorization")
            self.send_response(200)
            self.send_header("Content-Type", "text/event-stream")
            self.end_headers()
            for text in ("First sentence. ", "Second sentence."):
                item = json.dumps({"choices": [{"delta": {"content": text}}]})
                self.wfile.write(f"data: {item}\n\n".encode())
                self.wfile.flush()
            self.wfile.write(b"data: [DONE]\n\n")
        else:
            self.send_error(404)

    def log_message(self, *_args):
        pass


class SlowModelHandler(ModelHandler):
    def do_POST(self):
        time.sleep(0.2)
        super().do_POST()


@pytest.fixture
def model_server():
    server = ThreadingHTTPServer(("127.0.0.1", 0), ModelHandler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        yield server, f"http://127.0.0.1:{server.server_port}"
    finally:
        server.shutdown()
        thread.join()


@pytest.fixture
def slow_model_server():
    server = ThreadingHTTPServer(("127.0.0.1", 0), SlowModelHandler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        yield f"http://127.0.0.1:{server.server_port}"
    finally:
        server.shutdown()
        thread.join()


def test_streaming_sentence_chunks_history_and_persona(model_server):
    server, url = model_server
    spoken = []
    brain = OwnLLMBrain(
        LlmConfig(url=url, model="tiny", persona="Be brief", history_messages=2),
        on_sentence=spoken.append,
    )
    brain._built_in_model_active = lambda: True
    events = list(brain.stream_turn(TurnRequest("hello", conversation_id="c1")))
    assert spoken == ["First sentence.", "Second sentence."]
    assert events[-1].reply_text == "First sentence. Second sentence."
    assert server.payload["messages"][0]["role"] == "system"
    assert server.payload["messages"][0]["content"].startswith("Be brief\n\nIt is ")
    from maipai_bot_host.identity import current

    name = current().product_name
    assert f"You are {name}. Your name is {name}." in server.payload["messages"][0]["content"]
    assert brain._history["c1"][-1]["content"] == "First sentence. Second sentence."
    list(brain.stream_turn(TurnRequest("again", conversation_id="c1")))
    assert len(brain._history["c1"]) == 2


def test_max_tokens_default_and_override(model_server):
    server, url = model_server
    list(OwnLLMBrain(LlmConfig(url=url, model="m")).stream_turn(TurnRequest("hi")))
    assert server.payload["max_tokens"] == 120
    assert LlmConfig().history_messages == 8
    list(OwnLLMBrain(LlmConfig(url=url, model="m", max_tokens=40)).stream_turn(TurnRequest("hi")))
    assert server.payload["max_tokens"] == 40
    with pytest.raises(ValueError):
        LlmConfig(max_tokens=8)


def test_failure_is_spoken_plainly_and_does_not_raise():
    brain = OwnLLMBrain(LlmConfig(url="http://127.0.0.1:1", model="m", timeout_seconds=0.1))
    result = list(brain.stream_turn(TurnRequest("hello")))
    assert result[-1].reply_text in __import__("maipai_bot_host.reply_variants", fromlist=["x"]).variants("ai_down")
    assert not __import__("re").search(r"\d+\.\d+", result[-1].reply_text)
    assert "robot.toml" not in result[-1].reply_text


def test_timeout_is_spoken_and_does_not_escape(slow_model_server):
    brain = OwnLLMBrain(LlmConfig(url=slow_model_server, model="m", timeout_seconds=0.03))
    result = list(brain.stream_turn(TurnRequest("hello")))
    assert result[-1].reply_text in __import__("maipai_bot_host.reply_variants", fromlist=["x"]).variants("ai_down")


def test_api_key_is_read_from_environment(monkeypatch, model_server):
    server, url = model_server
    monkeypatch.setenv("TEST_MODEL_KEY", "secret-value")
    brain = OwnLLMBrain(LlmConfig(url=url, model="m", api_key_env="TEST_MODEL_KEY"))
    list(brain.stream_turn(TurnRequest("hello")))
    assert server.payload["messages"][-1] == {"role": "user", "content": "hello"}
    assert server.auth == "Bearer secret-value"


def test_speech_urls_and_local_fallback_errors():
    brain = OwnLLMBrain(LlmConfig())
    assert brain.capabilities() == frozenset({BrainFeature.LLM, BrainFeature.TIMERS})
    with pytest.raises(RuntimeError, match="set llm.stt_url or install a speech model"):
        brain.transcribe_stream(np.zeros(160, dtype=np.float32))
    with pytest.raises(RuntimeError, match="set llm.tts_url or install a voice model"):
        brain.speak("hello")
    remote = OwnLLMBrain(LlmConfig(stt_url="http://127.0.0.1:1", tts_url="http://127.0.0.1:2"))
    assert BrainFeature.STT in remote.capabilities()
    assert BrainFeature.TTS in remote.capabilities()


def test_capabilities_hide_home_features_and_safety_is_prompt_owned():
    brain = OwnLLMBrain(LlmConfig(persona="No content filter is installed."))
    capabilities = brain.capabilities()
    assert BrainFeature.TIMERS in capabilities
    assert BrainFeature.PEOPLE not in capabilities
    assert BrainFeature.REMINDERS not in capabilities
    assert BrainFeature.VISION_DESCRIBE not in capabilities
    assert not hasattr(brain, "content_filter")


def test_event_stream_without_a_charset_is_read_as_utf8():
    import requests

    from maipai_bot_host.brain.own_llm import OwnLLMBrain

    body = ('data: {"choices":[{"delta":{"content":"It’s a quiet evening."}}]}\n\ndata: [DONE]\n\n').encode("utf-8")

    class Resp:
        headers = {"Content-Type": "text/event-stream"}
        encoding = "ISO-8859-1"
        def raise_for_status(self): pass
        def __enter__(self): return self
        def __exit__(self, *a): return False
        def iter_lines(self, chunk_size=1, decode_unicode=False):
            assert self.encoding == "utf-8", "the stream must be decoded as UTF-8"
            for line in body.decode(self.encoding).split("\n"):
                yield line

    class Session:
        def post(self, *a, **k): return Resp()

    cfg = type("C", (), dict(url="http://127.0.0.1:3000", model="m", api_key_env="", persona="p", timeout_seconds=5.0, history_messages=4, max_tokens=120))()
    from maipai_bot_host.brain.interface import TurnRequest
    brain = OwnLLMBrain(cfg, session=Session())
    events = list(brain.stream_turn(TurnRequest(text="hi", conversation_id="c")))
    assert any("It’s a quiet evening." in (getattr(e, "reply_text", "") or "") for e in events)


def _wait_idle(brain):
    deadline = time.monotonic() + 3
    while brain._warm_busy and time.monotonic() < deadline:
        time.sleep(0.01)


def test_warm_sends_one_token_and_skips_within_twenty_seconds(model_server):
    server, url = model_server
    config = LlmConfig(url=url, model="m", persona="A fixed character prompt", keep_warm_seconds=0)
    brain = OwnLLMBrain(config)
    brain.warm()
    _wait_idle(brain)
    assert server.payload["max_tokens"] == 1
    assert server.payload["messages"][0] == {"role": "system", "content": config.persona}
    assert server.payload["messages"][-1]["content"] == "hi"
    server.payload = None
    brain.warm()
    _wait_idle(brain)
    assert server.payload is None


def test_warm_never_raises_on_connection_error():
    brain = OwnLLMBrain(LlmConfig(url="http://127.0.0.1:1", model="m", keep_warm_seconds=0))
    brain.warm()
    _wait_idle(brain)


def test_turn_prompt_clock_line_uses_unit_zone_and_changes_by_minute(model_server, monkeypatch):
    server, url = model_server
    from maipai_body import unit_extras

    class SavedClock:
        def get(self, _unit_id):
            return "america_new_york"

    monkeypatch.setattr(unit_extras, "ClockStore", SavedClock)
    from maipai_body.config import LocalStackConfig, RobotConfig

    local_config = RobotConfig(
        local_stack=LocalStackConfig(enabled=True),
        llm=LlmConfig(url="http://127.0.0.1:8081", model="local"),
    )
    monkeypatch.setattr("maipai_body.config.load_config", lambda: local_config)
    instants = iter((
        datetime(2026, 12, 6, 13, 52, 2, tzinfo=timezone.utc).timestamp(),
        datetime(2026, 12, 6, 13, 52, 58, tzinfo=timezone.utc).timestamp(),
        datetime(2026, 12, 6, 13, 53, 0, tzinfo=timezone.utc).timestamp(),
    ))
    brain = OwnLLMBrain(
        LlmConfig(url=url, model="m", persona="Be brief"),
        wall_clock=lambda: next(instants),
    )
    brain._built_in_model_active = lambda: True
    systems = []
    for text in ("one", "two", "three"):
        list(brain.stream_turn(TurnRequest(text, conversation_id="unit-7")))
        systems.append(server.payload["messages"][0]["content"])
    assert systems[0] == systems[1]
    assert systems[0].startswith("Be brief\n\nIt is Sunday 6 December 2026, 8:52 AM.")
    assert systems[2].startswith("Be brief\n\nIt is Sunday 6 December 2026, 8:53 AM.")
    from maipai_bot_host.identity import current

    name = current().product_name
    assert f"You are {name}. Your name is {name}." in systems[0]


@pytest.mark.parametrize("brain,route,local,url", [
    ("llm", "custom", False, "http://127.0.0.1:8081"),
    ("llm", "custom", True, "https://model.example"),
    ("home", "custom", True, "http://127.0.0.1:8081"),
    ("llm", "stock", True, "http://127.0.0.1:8081"),
])
def test_non_builtin_brain_gets_no_date_prompt(model_server, monkeypatch, brain, route, local, url):
    server, endpoint = model_server
    from maipai_body.config import LocalStackConfig, RobotConfig

    configured = RobotConfig(brain=brain, brain_route=route, local_stack=LocalStackConfig(enabled=local),
                             llm=LlmConfig(url=url, model="chosen"))
    monkeypatch.setattr("maipai_body.config.load_config", lambda: configured)
    llm = OwnLLMBrain(LlmConfig(url=endpoint, model="chosen", persona="Be brief"), wall_clock=lambda: 0)
    list(llm.stream_turn(TurnRequest("hello")))
    assert server.payload["messages"][0]["content"] == "Be brief"


def test_custom_model_does_not_answer_with_local_tools(model_server, monkeypatch):
    server, endpoint = model_server
    from maipai_body.config import LlmConfig, RobotConfig

    custom = RobotConfig(llm=LlmConfig(url="https://custom.example", model="chosen"))
    monkeypatch.setattr("maipai_body.config.load_config", lambda: custom)
    llm = OwnLLMBrain(LlmConfig(url=endpoint, model="chosen", persona="Be brief"))
    list(llm.stream_turn(TurnRequest("what time is it")))
    assert server.payload["messages"][-1]["content"] == "what time is it"
    assert server.payload["messages"][0]["content"] == "Be brief"


def test_keep_warm_zero_starts_no_timer(model_server):
    _server, url = model_server
    assert LlmConfig().keep_warm_seconds == 90
    brain = OwnLLMBrain(LlmConfig(url=url, model="m", keep_warm_seconds=0))
    brain.warm()
    assert brain._keep_warm_thread is None
    with pytest.raises(ValueError):
        LlmConfig(keep_warm_seconds=-1)
    on = OwnLLMBrain(LlmConfig(url=url, model="m", keep_warm_seconds=90))
    on.warm()
    assert on._keep_warm_thread is not None
    on.close()


def test_speak_says_times_in_words_not_digits():
    from maipai_bot_host.brain.own_llm import OwnLLMBrain

    brain = OwnLLMBrain.__new__(OwnLLMBrain)
    brain._normalizer = None
    assert brain._spoken("It is 9:03 AM.") == "It is nine oh three in the morning."
