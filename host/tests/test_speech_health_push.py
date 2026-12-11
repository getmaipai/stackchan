"""The hearing and speaking icons need one fact only the host has: do the speech engines work (firmware HS01, self.speech.health). Plain words, one report per change."""

from __future__ import annotations

import urllib.error

from maipai_body.speech_health_push import REPEAT_S, SpeechHealthPush, args_for, availability, http_up


def test_a_built_in_engine_and_an_address_that_answers_count_as_working():
    calls: list[str] = []

    def probe(url: str) -> bool:
        calls.append(url)
        return url.endswith(":1")

    assert availability(None, None, probe) == (True, True), "built-in engines run inside this program"
    assert availability("http://127.0.0.1:1", None, probe) == (True, True)
    assert availability("http://127.0.0.1:2", "http://127.0.0.1:1", probe) == (False, True), "each engine is told apart"
    assert availability("", "", probe) == (True, True)
    calls.clear()
    assert availability("http://127.0.0.1:2", "http://127.0.0.1:2", probe) == (False, False)
    assert calls == ["http://127.0.0.1:2"], "one program at one address is probed once"


class _Reply:
    def __init__(self, status: int) -> None:
        self.status = status

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


def test_the_health_probe_says_down_for_every_kind_of_failure():
    assert http_up("http://127.0.0.1:18001/", opener=lambda url, timeout: _Reply(200)) is True
    seen: list[str] = []

    def ok(url, timeout):
        seen.append(url)
        return _Reply(204)

    assert http_up("http://127.0.0.1:18001/", opener=ok) is True and seen == ["http://127.0.0.1:18001/health"]
    assert http_up("http://x", opener=lambda url, timeout: _Reply(503)) is False
    assert http_up("http://x", opener=lambda url, timeout: (_ for _ in ()).throw(ConnectionRefusedError())) is False
    assert http_up("http://x", opener=lambda url, timeout: (_ for _ in ()).throw(TimeoutError())) is False
    assert http_up("http://x", opener=lambda url, timeout: (_ for _ in ()).throw(urllib.error.URLError("down"))) is False
    assert http_up("not a url") is False


def test_the_tool_arguments_are_the_two_flags():
    assert args_for(True, False) == {"stt": True, "tts": False}


class Rig:
    def __init__(self):
        self.state, self.units, self.tools, self.sent, self.now = (True, True), ["a", "b"], {"a", "b"}, [], 0.0
        self.push = SpeechHealthPush(check=lambda: self.state, units=lambda: self.units, has_tool=lambda u: u in self.tools, send=lambda u, a: self.sent.append((u, a)), clock=lambda: self.now)


def test_nothing_is_sent_while_both_engines_work():
    rig = Rig()
    rig.push.tick()
    rig.now += 600
    rig.push.tick()
    assert rig.sent == []


def test_a_problem_goes_to_every_unit_with_the_tool_repeats_and_is_cleared_once():
    rig = Rig()
    rig.tools = {"a"}  # unit b runs an older image
    rig.state = (False, True)
    rig.push.tick()
    assert rig.sent == [("a", {"stt": False, "tts": True})]
    rig.now += 60
    rig.push.tick()
    assert len(rig.sent) == 1, "not repeated inside the repeat window"
    rig.now += REPEAT_S
    rig.push.tick()
    assert len(rig.sent) == 2, "repeated before the unit forgets the report"
    rig.state = (True, True)
    rig.push.tick()
    assert rig.sent[-1] == ("a", {"stt": True, "tts": True})
    rig.push.tick()
    assert len(rig.sent) == 3, "the all-well report goes once, not again"


def test_a_change_from_one_engine_to_the_other_is_sent_at_once():
    rig = Rig()
    rig.state = (False, True)
    rig.push.tick()
    rig.state = (False, False)
    rig.push.tick()
    assert [a for _u, a in rig.sent if _u == "a"] == [{"stt": False, "tts": True}, {"stt": False, "tts": False}]


def test_a_unit_that_rejoins_while_a_problem_stands_is_told_again_and_a_failed_send_is_retried():
    rig = Rig()
    rig.state = (True, False)
    rig.push.tick()
    rig.units = ["b"]
    rig.push.tick()
    rig.units = ["a", "b"]
    before = len(rig.sent)
    rig.push.tick()
    assert len(rig.sent) == before + 1, "unit a came back and is told again"
    calls = {"n": 0}

    def flaky(unit, args):
        calls["n"] += 1
        if calls["n"] == 1:
            raise OSError("link down")

    rig2 = Rig()
    rig2.push = SpeechHealthPush(check=lambda: (False, True), units=lambda: ["a"], has_tool=lambda u: True, send=flaky, clock=lambda: rig2.now)
    rig2.push.tick()
    rig2.push.tick()
    assert calls["n"] == 2, "the failed send is asked again on the next pass"


def test_a_unit_that_joins_while_all_is_well_is_not_told_and_a_broken_probe_changes_nothing():
    rig = Rig()
    rig.push.tick()
    rig.units = ["a", "b", "c"]
    rig.tools = {"a", "b", "c"}
    rig.push.tick()
    assert rig.sent == []

    def boom():
        raise RuntimeError("probe broke")

    rig.push._check = boom
    rig.push.tick()
    assert rig.sent == [], "a probe that fails is not a report that the engines are down"


def test_every_push_and_every_change_is_logged(caplog):
    import logging

    caplog.set_level(logging.INFO, logger="maipai_body.speech_health_push")
    rig = Rig()
    rig.push.tick()
    assert "nothing to push" in caplog.text and "for a:" in caplog.text and "pushed to" not in caplog.text, "all well says why nothing was sent"
    rig.state = (False, True)
    rig.push.tick()
    text = "\n".join(r.getMessage() for r in caplog.records)
    assert "changed: stt=DOWN tts=ok" in text
    assert "pushed to a: stt=False tts=True ok" in text and "pushed to b: stt=False tts=True ok" in text
    caplog.clear()
    rig.tools = set()
    rig.state = (False, False)
    rig.push.tick()
    assert "no self.speech.health tool" in caplog.text
    caplog.clear()
    rig.tools = {"a"}

    def boom(unit, args):
        raise OSError("link down")

    rig.push._send = boom
    rig.state = (True, False)
    rig.push.tick()
    assert "push to a failed" in caplog.text and "link down" in caplog.text
