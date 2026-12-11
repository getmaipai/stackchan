"""The intent router (brain/intent_router.py): decision rule with a fake embedder, fallbacks, wiring and the labeled set.

Nothing here needs the embedding model or the network except the one test marked as an integration test, which is skipped unless the
GGUF and a llama-server are on this computer (MAIPAI_INTENT_MODEL, MAIPAI_LLAMA_SERVER)."""

from __future__ import annotations

import hashlib
import json
import math
import os
from datetime import datetime
from pathlib import Path
from types import SimpleNamespace

import pytest

from maipai_bot_host.brain import intent_router as ir
from maipai_bot_host.brain.local_tools import LocalTools, built_in_model_active, fast_path_intent
from maipai_bot_host.brain.web_search_gate import WebSearchGate
from maipai_body.config import LlmConfig, LocalStackConfig, RobotConfig

FIXTURE = Path(__file__).parent / "fixtures" / "intent_utterances.json"
DIM = 96


def fake_embed(texts: list[str]) -> list[list[float]]:
    """A bag-of-words embedder: each word lands in a hashed bucket, so sentences that share words are close. Unit length like the server's."""
    out = []
    for text in texts:
        vector = [0.0] * DIM
        for word in text.split():
            vector[int(hashlib.sha1(word.encode()).hexdigest(), 16) % DIM] += 1.0
        norm = math.sqrt(sum(x * x for x in vector)) or 1.0
        out.append([x / norm for x in vector])
    return out


EXAMPLES = {
    "search": ["when is the movie coming out", "who is the president of france", "what is the latest news"],
    "clock": ["what time is it", "tell me the time"],
    "date": ["what day is it today", "what is the date"],
    "math": ["what is twelve times eleven", "add five and nine"],
    "convert": ["how many meters in a mile", "convert ten pounds to kilograms"],
    "countdown": ["how many days until christmas", "countdown to the holidays"],
    "command": ["stop right now", "do a dance", "look to the left"],
    "chat": ["how are you", "tell me a joke", "I like cats", "good morning", "what is your name", "I am busy right now"],
}


def make_router(**kwargs) -> ir.IntentRouter:
    return ir.IntentRouter(fake_embed, {k: [ir.normalize(s) for s in v] for k, v in EXAMPLES.items()}, **kwargs)


# ---- the decision rule ----------------------------------------------------------------------------------------------

def test_the_top_intent_wins_when_it_clears_the_threshold_and_the_margin():
    router = make_router(threshold=0.3, margin=0.05)
    assert router.classify("when is the new movie coming out") .intent == "search"
    assert router.classify("do a dance please").intent == "command"
    assert router.classify("how many meters in a mile") .intent == "convert"


def test_a_weak_or_unclear_match_falls_back_to_chat():
    router = make_router(threshold=0.99, margin=0.05)
    result = router.classify("when is the movie coming out soon")
    assert result.intent == "chat" and result.via == "threshold"
    router = make_router(threshold=0.1, margin=0.9)  # nothing leads by that much
    assert router.classify("when is the movie coming out").intent == "chat"
    assert router.classify("").intent == "chat" and router.classify("?!").intent == "chat"


def test_one_or_two_word_sentences_need_a_higher_score():
    router = make_router(threshold=0.3, margin=0.0, short_extra=0.0)
    score = router.classify("do dance").score
    assert router.classify("do dance").intent == "command"
    assert make_router(threshold=score - 0.01, margin=0.0, short_extra=0.5).classify("do dance").intent == "chat"
    assert make_router(threshold=score - 0.01, margin=0.0, short_extra=0.5).classify("do a dance now").intent == "command"


def test_an_intent_scores_the_mean_of_its_two_best_examples():
    router = make_router()
    vector = fake_embed(["what time is it"])[0]
    clock = router.scores(vector)["clock"]
    rows = sorted((ir.dot(vector, row) for row in router.vectors["clock"]), reverse=True)
    assert clock == pytest.approx((rows[0] + rows[1]) / 2)


def test_all_examples_are_embedded_in_one_batched_call():
    calls = []

    def embed(texts):
        calls.append(len(texts))
        return fake_embed(texts)

    ir.IntentRouter(embed, {k: [ir.normalize(s) for s in v] for k, v in EXAMPLES.items()})
    assert calls == [sum(len(v) for v in EXAMPLES.values())]


def test_normalize_drops_punctuation_and_case():
    assert ir.normalize("  What's the TIME?! ") == "what's the time"
    assert ir.normalize("It\u2019s 5:30.") == "it's 5 30"


# ---- keyword rules and fast paths win first --------------------------------------------------------------------------------------

def test_the_words_search_look_up_and_google_force_a_search_before_the_model_is_asked():
    def explode(texts):
        raise AssertionError("the embedder must not be asked")

    router = ir.IntentRouter(explode, {"chat": ["hi"]}, vectors={"chat": [[1.0] + [0.0] * 3]})
    for text in ("I told it to search", "search the web for the new dune movie", "google the best pizza", "look that up", "please look it up", "look up the score of the game"):
        route = ir.route_text(router, text)
        assert (route.intent, route.via) == ("search", "keyword"), text


def test_a_bare_look_up_is_the_head_command_not_a_search():
    assert ir.keyword_intent("look up") is None
    assert ir.keyword_intent("look up at me") is None
    assert ir.keyword_intent("look up a bit") is None
    assert ir.keyword_intent("research this") is None


def test_the_precise_regexes_stay_as_fast_paths_and_weather_is_never_searched():
    router = make_router()
    cases = {"what time is it": "clock", "what's today's date": "date", "15 percent of 80": "math", "5 miles in kilometers": "convert", "days until 2026-12-31": "countdown"}
    for text, intent in cases.items():
        route = ir.route_text(router, text, fast_path_intent)
        assert (route.intent, route.via) == (intent, "regex"), text
    assert ir.route_text(router, "what is the weather today", fast_path_intent).via == "weather"
    assert ir.route_text(router, "what is the weather today", fast_path_intent).intent == "chat"


def test_the_loose_what_is_trigger_is_not_a_fast_path():
    for text in ("what is the president", "what is a black hole", "what's your name"):
        assert fast_path_intent(text) is None


# ---- fallback: never block a turn ---------------------------------------------------------------------------------------------

class _Session:
    def __init__(self, error=None, payload=None):
        self.error, self.payload = error, payload

    def post(self, url, json, timeout):
        if self.error:
            raise self.error
        rows = self.payload if self.payload is not None else [{"index": i, "embedding": [1.0] + [0.0] * (ir.EMBED_DIM - 1)} for i in range(len(json["input"]))]
        return SimpleNamespace(raise_for_status=lambda: None, json=lambda: {"data": rows})


def test_a_timeout_or_bad_answer_raises_embed_error_with_a_plain_message():
    import requests

    server = ir.EmbedServer(Path("x"), Path("y"), session=_Session(error=requests.Timeout()))
    with pytest.raises(ir.EmbedError, match="did not answer"):
        server.embed(["hi"], timeout=0.3)
    nan = [{"index": 0, "embedding": [float("nan")] * ir.EMBED_DIM}]
    with pytest.raises(ir.EmbedError, match="bad vector"):
        ir.EmbedServer(Path("x"), Path("y"), session=_Session(payload=nan)).embed(["hi"])
    short = [{"index": 0, "embedding": [1.0, 0.0]}]
    with pytest.raises(ir.EmbedError):
        ir.EmbedServer(Path("x"), Path("y"), session=_Session(payload=short)).embed(["hi"])


def _ready_service(embed):
    service = ir.IntentService(Path("unused"))
    service._router = ir.IntentRouter(embed, {k: [ir.normalize(s) for s in v] for k, v in EXAMPLES.items()})
    service._state = "ready"
    return service


def test_the_service_returns_none_on_timeout_so_the_regexes_answer_and_restarts_after_three_failures():
    def timeout(texts):
        raise ir.EmbedError("slow")

    service = _ready_service(fake_embed)
    router = service._router
    router._embed = timeout
    assert service.route("how are you") is None and service._state == "ready"
    assert service.route("how are you today") is None
    assert service.route("how are you again") is None
    assert service._state == "failed" and service._router is None  # three in a row: the server is replaced at the next retry
    assert service.route("how are you") is None  # still no blocking while it waits to retry
    service.shutdown()


def test_a_working_service_answers_once_per_sentence_and_clears_the_failure_count():
    calls = []

    def embed(texts):
        calls.append(texts)
        return fake_embed(texts)

    service = _ready_service(embed)
    calls.clear()
    first = service.route("when is the movie coming out")
    assert first.intent == "search" and len(calls) == 1
    assert service.route("when is the movie coming out") is first and len(calls) == 1  # the clock tool and the search gate ask once between them
    service.shutdown()


def test_the_service_does_not_start_a_server_when_the_model_is_not_installed(tmp_path):
    started = []
    service = ir.IntentService(tmp_path, popen=lambda *a, **k: started.append(a))
    assert service.route("what is the news") is None and not started
    assert service.status()["installed"] is False and service.status()["state"] == "failed"
    service.shutdown()


def test_a_server_that_fails_its_self_check_never_becomes_ready(tmp_path, monkeypatch):
    folder = tmp_path
    (folder / "embed").mkdir()
    (folder / "embed" / ir.MODEL_FILE).write_bytes(b"gguf")
    (folder / "runtime").mkdir()
    (folder / "runtime" / "llama-server").write_text("#!/bin/sh\n")
    stopped = []

    class FakeServer:
        port = 0

        def __init__(self, *a, **k):
            pass

        def start(self, **k):
            pass

        def wait_until_up(self, *a, **k):
            return True

        def embed(self, texts, timeout=0.3):
            return [[1.0] + [0.0] * (ir.EMBED_DIM - 1) for _ in texts]  # everything identical: the unrelated pair is not below 0.5

        def stop(self):
            stopped.append(1)

    monkeypatch.setattr(ir, "EmbedServer", FakeServer)
    service = ir.IntentService(folder)
    service._start()
    assert service._state == "failed" and "start-up check" in service.detail and stopped
    service.shutdown()


def test_the_embedding_server_never_uses_the_chat_models_port():
    from maipai_bot_host.brain_setup import catalog

    assert all(ir._free_port() != catalog.LLAMA_PORT for _ in range(30))


def test_the_server_command_matches_the_researched_settings():
    seen = []
    server = ir.EmbedServer(Path(__file__), Path(__file__), popen=lambda command, **k: seen.append(command), cpu_only=True)
    server.start()
    command = seen[0]
    for flag in ("--embeddings", "--pooling", "mean", "-c", "512", "-ub", "-b", "--host", "127.0.0.1", "-ngl", "0"):
        assert flag in command
    assert command[command.index("--pooling") + 1] == "mean" and "8081" not in command
    seen.clear()
    server.start(flash_attn_off=True)
    assert seen[0][-2:] == ["--flash-attn", "off"]


def test_example_vectors_are_cached_by_model_and_examples_and_a_stale_cache_is_ignored(tmp_path):
    cache = tmp_path / ir.CACHE_FILE
    router = make_router()
    ir._write_cache(cache, "key-one", router.vectors)
    assert ir._read_cache(cache, "key-one") is not None
    assert ir._read_cache(cache, "key-two") is None
    assert ir._read_cache(tmp_path / "missing.json", "key-one") is None
    cache.write_text("not json")
    assert ir._read_cache(cache, "key-one") is None
    changed = {**{k: [ir.normalize(s) for s in v] for k, v in EXAMPLES.items()}, "chat": ["something new"]}
    assert ir.examples_hash(changed) != ir.examples_hash({k: [ir.normalize(s) for s in v] for k, v in EXAMPLES.items()})


# ---- wiring: the switch, the backstop, the two handlers --------------------------------------------------------------------------

def _config(**packages):
    config = RobotConfig(local_stack=LocalStackConfig(enabled=True), llm=LlmConfig(url="http://127.0.0.1:8081", model="qwen3-1.7b-instruct"))
    for name, enabled in packages.items():
        getattr(config.packages, name).enabled = enabled
    return config


def test_the_switch_defaults_on_for_the_built_in_model_only_and_off_means_no_server():
    assert RobotConfig().packages.smarter_understanding.enabled is True
    assert ir.router_active(_config())
    assert not ir.router_active(_config(smarter_understanding=False))
    assert not ir.router_active(RobotConfig(llm=LlmConfig(url="https://custom.example", model="x"), local_stack=LocalStackConfig(enabled=True)))
    assert not built_in_model_active(RobotConfig(brain="home"))
    assert ir.route_for(_config(smarter_understanding=False), "search for cats") is None


def test_the_search_backstop_searches_when_the_router_says_chat_but_the_old_patterns_say_recent(monkeypatch):
    service = SimpleNamespace(route=lambda text: ir.Route("chat", 0.1, 0.0, "threshold"), _state="ready", shutdown=lambda: None)
    monkeypatch.setattr(ir, "SERVICE", service)
    pytest.importorskip("maipai_packages.web_search.search")
    assert ir.route_for(_config(), "what is the price of gold").intent == "search"  # chat -> search through the old pattern
    assert ir.route_for(_config(web_search=False), "what is the price of gold").intent == "chat"  # nothing is searched while Web search is off
    assert ir.route_for(_config(), "look up").intent == "chat"  # one or two words are never a search question
    assert ir.route_for(_config(), "tell me a story").intent == "chat"
    command = SimpleNamespace(route=lambda text: ir.Route("command", 0.9, 0.5, "router"), _state="ready", shutdown=lambda: None)
    monkeypatch.setattr(ir, "SERVICE", command)
    assert ir.route_for(_config(), "what is the price of gold").intent == "command"  # a command is never sent to a tool
    weather = SimpleNamespace(route=lambda text: ir.Route("chat", 1.0, 1.0, "weather"), _state="ready", shutdown=lambda: None)
    monkeypatch.setattr(ir, "SERVICE", weather)
    assert ir.route_for(_config(), "what is the weather today in the latest news").intent == "chat"


def _tools(intent):
    return LocalTools(now=lambda: datetime(2026, 12, 7, 9, 5), route=lambda text: ir.Route(intent, 1.0, 1.0, "router"))


@pytest.mark.parametrize("intent,text,expected", [
    ("clock", "got the time", "9:05 AM"),
    ("date", "what month is it", "December 7"),
    ("math", "what is fifteen percent of eighty", "12"),
    ("math", "what's twelve times eleven", "132"),
    ("math", "subtract 15 from 40", "25"),
    ("math", "how much is a 15 percent tip on 60 dollars", "9"),
    ("math", "what is half of 90", "45"),
    ("convert", "how many kilometers in five miles", "8.04672 kilometers"),
    ("convert", "how many ounces in a pound", "16 ounces"),
    ("convert", "convert 100 degrees fahrenheit to celsius", "37.7778 celsius"),
    ("convert", "how many minutes in a day", "1440 minutes"),
    ("countdown", "how many days until christmas", "18 days"),
    ("countdown", "how many days until december 25th", "18 days"),
    ("countdown", "how many days are left in the year", "24 days"),
])
def test_a_routed_tool_reads_its_numbers_units_and_dates_with_regexes(intent, text, expected):
    assert expected in _tools(intent).handle(text)


@pytest.mark.parametrize("intent,text", [
    ("countdown", "how many days until my birthday"),
    ("convert", "how many wishes in a lamp"),
    ("math", "what is the president"),
])
def test_a_routed_tool_that_cannot_read_the_sentence_leaves_it_to_the_chat_model(intent, text):
    assert _tools(intent).handle(text) is None  # no canned "that did not work" for a sentence the tool never understood


@pytest.mark.parametrize("intent", ["search", "chat", "command"])
def test_search_chat_and_command_routes_never_reach_a_local_tool(intent):
    for text in ("what time is it", "calculate 5 plus 5", "stop"):
        assert _tools(intent).handle(text) is None


def test_with_no_route_the_old_regexes_answer_exactly_as_before():
    tools = LocalTools(now=lambda: datetime(2026, 12, 6, 9, 5), route=lambda text: None)
    assert "9:05 AM" in tools.handle("what time is it")
    assert "25 days" in tools.handle("days until 2026-12-31")
    assert tools.handle("tell me a story") is None


class _Handler:
    def __init__(self):
        self.calls = []

    def handle(self, text, speaker=None, *, forced=False):
        self.calls.append((text, forced))
        return {"tool_result": "x"}


def _gate(route, config, handler):
    gate = WebSearchGate(lambda: config, lambda: False, route)
    gate._handler = handler
    return gate


def test_the_search_gate_follows_the_router_and_forces_the_search_it_chose(monkeypatch):
    import maipai_packages.web_search as package

    handler = _Handler()
    monkeypatch.setattr(package, "WebSearch", lambda **k: handler)
    config = _config()
    assert _gate(lambda t: ir.Route("chat", 1, 1, "router"), config, handler).handle("what is the price of gold") is None
    assert _gate(lambda t: ir.Route("clock", 1, 1, "regex"), config, handler).handle("what time is it") is None
    assert not handler.calls
    assert _gate(lambda t: ir.Route("search", 1, 1, "keyword"), config, handler).handle("I told it to search") == {"tool_result": "x"}
    assert handler.calls == [("I told it to search", True)]
    handler.calls.clear()
    assert _gate(lambda t: None, config, handler).handle("search for cats") == {"tool_result": "x"}
    assert handler.calls == [("search for cats", False)]  # no route: the package's own patterns decide, as before


def test_a_forced_search_skips_the_patterns_and_an_unforced_one_keeps_them():
    from maipai_packages.web_search.search import WebSearch

    def factory(**k):
        return SimpleNamespace(text=lambda query, **kw: [{"title": "T", "body": "B", "href": "https://example.test/a"}])

    assert WebSearch(client_factory=factory).handle("find me a recipe for banana bread") is None  # the old patterns miss it
    from maipai_packages.web_search import search

    search._LAST_SEARCH = float("-inf")
    assert WebSearch(client_factory=factory).handle("find me a recipe for banana bread", forced=True) == {"tool_result": "T (example.test): B"}
    search._LAST_SEARCH = float("-inf")
    search._CACHE.clear()


# ---- the data files ---------------------------------------------------------------------------------------------------------------

def _fixture():
    return json.loads(FIXTURE.read_text(encoding="utf-8"))["items"]


def test_the_labeled_set_is_big_split_and_has_the_real_failures():
    items = _fixture()
    assert len(items) >= 150
    assert {r["label"] for r in items} == set(ir.INTENTS)
    assert {r["split"] for r in items} == {"tune", "heldout"}
    for label in ir.INTENTS:
        halves = {r["split"] for r in items if r["label"] == label}
        assert halves == {"tune", "heldout"}, label
    wanted = {
        "when is the new dune movie coming out": "search", "search the web for the new dune movie": "search", "who is the president": "search",
        "I told it to search": "search", "what time is it": "clock", "how are you": "chat", "tell me a joke": "chat", "I am busy right now": "chat",
        "what is fifteen percent of eighty": "math", "how many kilometers in five miles": "convert", "when is the new june movie coming out": "search",
    }
    labels = {r["text"]: r["label"] for r in items}
    for text, label in wanted.items():
        assert labels.get(text) == label, text
    assert len(labels) == len(items)  # no sentence twice


def test_examples_are_data_cover_every_intent_and_never_copy_a_labeled_sentence():
    examples = ir.load_examples()
    assert set(examples) == set(ir.INTENTS)
    for name, sentences in examples.items():
        assert len(sentences) >= 8, name
        assert len(set(sentences)) == len(sentences), name
    assert len(examples["chat"]) >= 20  # an explicit chat class beside the threshold
    labeled = {ir.normalize(r["text"]) for r in _fixture()}
    copied = [s for sentences in examples.values() for s in sentences if s in labeled]
    assert not copied, f"Exemplars must not repeat labeled sentences (they would inflate the measured accuracy): {copied}"


# ---- the catalog and the switch's page route -----------------------------------------------------------------------------------------

def test_the_small_model_is_pinned_in_every_tier_with_size_and_memory():
    from maipai_bot_host.brain_setup import catalog

    item = catalog.EMBED_MODEL
    assert item.size == 25008064 and len(item.sha256) == 64 and item.license == "Apache-2.0" and item.url.endswith("all-MiniLM-L6-v2-Q8_0.gguf")
    assert item.dest == f"embed/{ir.MODEL_FILE}"
    for tier in catalog.MODELS:
        assert catalog.EMBED_MODEL in catalog.plan("macos-arm64", tier)
        base = catalog.MODEL_MEMORY_MB[tier] + catalog.SPEECH_MEMORY_MB
        assert catalog.needs("macos-arm64", tier)["memory_mb"] == base + catalog.EMBED_MEMORY_MB


def test_an_install_made_before_the_small_model_downloads_it_only_when_asked(tmp_path, monkeypatch):
    from tests.test_brain_setup import _downloader, _fake_items
    from maipai_bot_host.brain_setup import catalog
    from maipai_bot_host.brain_setup.installer import Installer

    by_url = _fake_items(monkeypatch)
    calls = []

    def download(url, dest, progress, stop):
        calls.append(url)
        _downloader(by_url)(url, dest, progress, stop)

    stack = tmp_path / "stack"
    stack.mkdir()
    (stack / "installed.json").write_text('{"catalog_version": 1, "choice": "small"}')
    installer = Installer(stack, platform_id="linux-x64", downloader=download, free_disk=lambda p: 10**12, memory=lambda: 16000, speech_runtime=lambda: True)
    assert not installer.embed_present() and installer.overview()["smarter"]["installed"] is False
    assert not calls  # looking at the page downloads nothing
    assert installer.add_embed_model(wait=True)["ok"]
    assert calls == [catalog.EMBED_MODEL.url] and installer.embed_present() and installer.embed_state()["state"] == "ready"
    assert not installer.add_embed_model()["ok"]  # already there


def test_the_switch_route_round_trips_and_refuses_without_the_built_in_model(tmp_path, monkeypatch):
    from maipai_body.settings_page import SettingsBackend

    toml = tmp_path / "robot.toml"
    toml.write_text('brain = "llm"\nbrain_route = "custom"\n[llm]\nurl = "http://127.0.0.1:8081"\nmodel = "qwen3-1.7b-instruct"\n[local_stack]\nenabled = true\nchoice = "small"\n', encoding="utf-8")
    monkeypatch.setenv("MAIPAI_ROBOT_TOML", str(toml))
    backend = SettingsBackend(devices=lambda: {})
    status, _, payload = backend.route_get("/api/stackchan/smarter-understanding", "en", True)
    view = json.loads(payload)
    assert status == 200 and view["active"] is True and view["available"] is True and view["download_bytes"] == 25008064
    assert backend.route_get("/api/stackchan/smarter-understanding", "en", False)[0] == 403
    assert backend.route_post("/api/stackchan/smarter-understanding/set", {"enabled": False}, True) == (200, {"enabled": True, "active": False})
    assert json.loads(backend.route_get("/api/stackchan/smarter-understanding", "en", True)[2])["active"] is False
    assert backend.route_post("/api/stackchan/smarter-understanding/set", {"enabled": "yes"}, True)[0] == 400
    assert backend.route_post("/api/stackchan/smarter-understanding/set", {"enabled": True}, False)[0] == 403
    toml.write_text('brain = "llm"\n[llm]\nurl = "https://model.example"\nmodel = "chosen"\n', encoding="utf-8")
    status, body = backend.route_post("/api/stackchan/smarter-understanding/set", {"enabled": True}, True)
    assert status == 400 and "MaiPai Mini AI" in body["error"]


def test_the_page_script_has_the_switch_and_its_help_in_six_languages():
    import maipai_body.settings_ui_shell as shell
    from maipai_bot_host import i18n

    js = shell.js()
    for words in ("Smarter understanding", "Uses a small extra model to understand you. Stays on this computer.", "/api/stackchan/smarter-understanding/set"):
        assert words in js
    for words in ("Smarter understanding", "Uses a small extra model to understand you. Stays on this computer."):
        assert all(i18n.CATALOG[code].get(words) for code in ("en", "es", "fr", "de", "pt", "it")), words


# ---- the real model (skipped unless it is on this computer) -----------------------------------------------------------------------------

_MODEL = Path(os.environ.get("MAIPAI_INTENT_MODEL", str(Path.home() / "scratch/maipai-weights/intent-router/all-MiniLM-L6-v2-Q8_0.gguf")))
_F16 = _MODEL.with_name("all-MiniLM-L6-v2-f16.gguf")
_SERVER = Path(os.environ.get("MAIPAI_LLAMA_SERVER", str(Path.home() / "stackchan-models/hostdata/local-stack/runtime/llama-b12503/llama-server")))


@pytest.mark.skipif(not (_MODEL.is_file() and _SERVER.is_file()), reason="needs the all-MiniLM-L6-v2 GGUF and a llama-server on this computer")
def test_the_real_model_passes_its_self_check_and_routes_the_held_out_sentences():
    server = ir.EmbedServer(_SERVER, _MODEL, cpu_only=True)
    server.start()
    try:
        assert server.wait_until_up(60)
        ir.self_check(lambda texts: server.embed(texts, 5.0))
        router = ir.IntentRouter(lambda texts: server.embed(texts, 30.0), ir.load_examples())
        router._embed = lambda texts: server.embed(texts, 5.0)
        items = [r for r in _fixture() if r["split"] == "heldout"]
        right = sum(ir.route_text(router, r["text"], fast_path_intent).intent == r["label"] for r in items)
        assert right / len(items) >= 0.85, f"{right} of {len(items)} held-out sentences routed right"
        for text, label in {"when is the new june movie coming out": "search", "how are you": "chat", "tell me a joke": "chat", "who is the president": "search"}.items():
            assert ir.route_text(router, text, fast_path_intent).intent == label, text
    finally:
        server.stop()


@pytest.mark.skipif(not (_MODEL.is_file() and _F16.is_file() and _SERVER.is_file()), reason="needs the Q8_0 and F16 GGUF files and a llama-server")
def test_q8_0_matches_f16_at_cosine_099_or_better():
    q8, f16 = ir.EmbedServer(_SERVER, _MODEL, cpu_only=True), ir.EmbedServer(_SERVER, _F16, cpu_only=True)
    q8.start()
    f16.start()
    try:
        assert q8.wait_until_up(60) and f16.wait_until_up(60)
        sentences = [ir.normalize(r["text"]) for r in _fixture()][:80]
        for a, b in zip(q8.embed(sentences, 30.0), f16.embed(sentences, 30.0)):
            assert ir.dot(a, b) >= 0.99
    finally:
        q8.stop()
        f16.stop()
