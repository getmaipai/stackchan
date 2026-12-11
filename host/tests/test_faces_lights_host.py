"""Host-side raisers for the faces-and-lights plan: getting data, AI down, face seen, and the varied spoken lines
(docs/design/faces-and-lights-status.md). Each test fails without the piece it names."""

from __future__ import annotations

import pytest
from maipai_body import brain_state_push
from maipai_body.bodies.stackchan.face_seen import FaceSeenSignal
from maipai_body.brain_state_push import BrainStatePush
from maipai_body.config import LlmConfig
from maipai_bot_host import reply_variants, services
from maipai_bot_host.brain.interface import TurnRequest
from maipai_bot_host.brain.own_llm import OwnLLMBrain
from maipai_bot_host.hal.seam import Palette
from maipai_bot_host.indicator import looks
from maipai_bot_host.indicator.settings import IndicatorSettings
from maipai_bot_host.presence.funnel import FunnelState
from test_stackchan_light_service import _service


class Rig:
    def __init__(self):
        self.sent: list[dict] = []
        self.heard: list[tuple[str, str]] = []
        self.now = 100.0
        self.push = BrainStatePush(
            units=lambda: ["u1"],
            has_tool=lambda unit: True,
            send=lambda unit, args: self.sent.append(args),
            clock=lambda: self.now,
            spawn=lambda fn: fn(),
        )
        self.push.subscribe(lambda unit, state: self.heard.append((unit, state)))


@pytest.fixture
def rig(monkeypatch):
    r = Rig()
    monkeypatch.setattr(brain_state_push, "ACTIVE", r.push)
    return r


def test_a_tool_or_memory_call_raises_data_then_returns_to_thinking(rig):
    rig.push.note_turn("thinking", "u1")
    with brain_state_push.data_scope("u1"):
        rig.push.note_turn("thinking", "u1")  # a repeat of the turn cue must not drop the data state
    assert [s["state"] for s in rig.sent] == ["thinking", "data", "thinking"]


def test_nested_fetches_end_data_only_when_the_last_one_ends(rig):
    with brain_state_push.data_scope("u1"):
        with brain_state_push.data_scope("u1"):
            pass
        assert rig.heard[-1] == ("u1", "data")
    assert rig.heard[-1] == ("u1", "thinking")


def test_an_unreachable_ai_raises_down_and_the_turns_idle_does_not_wipe_it(rig):
    assert brain_state_push.ai_failed(ConnectionError("refused"), "u1") is True
    rig.push.note_turn("speaking", "u1")  # the spoken failure line
    rig.push.note_turn("settle", "u1")
    assert [s["state"] for s in rig.sent] == ["down"]
    brain_state_push.ai_ok("u1")
    assert rig.sent[-1] == {"state": "idle"}


def test_down_lapses_after_its_hold_and_an_ordinary_error_does_not_raise_it(rig):
    assert brain_state_push.ai_failed(ValueError("bad json"), "u1") is False
    brain_state_push.ai_failed(ConnectionError("x"), "u1")
    rig.now += brain_state_push.DOWN_HOLD_S + 1
    rig.push.tick()
    assert rig.sent[-1] == {"state": "idle"}


class _Resp:
    status_code = 503


def test_a_503_counts_as_unreachable_a_404_does_not():
    err = Exception("x")
    err.response = _Resp()
    assert brain_state_push.is_unreachable(err)
    _Resp.status_code = 404
    try:
        assert not brain_state_push.is_unreachable(err)
    finally:
        _Resp.status_code = 503


def test_the_own_llm_brain_raises_down_when_the_model_is_unreachable_and_speaks_a_varied_line(rig):
    brain = OwnLLMBrain(LlmConfig(url="http://127.0.0.1:1", model="m", timeout_seconds=0.1), push_state=services.get("push_state"))
    result = list(brain.stream_turn(TurnRequest("hello", conversation_id="c")))
    assert result[-1].reply_text in reply_variants.variants("ai_down")
    assert {"state": "down"} in rig.sent


def test_memory_lookup_in_a_turn_shows_getting_data(rig):
    class Memory:
        def context(self, speaker):
            return ""

    brain = OwnLLMBrain(LlmConfig(url="http://127.0.0.1:1", model="m", timeout_seconds=0.1), push_state=services.get("push_state"))
    brain.memory = Memory()
    list(brain.stream_turn(TurnRequest("hello", conversation_id="c")))
    assert ("u1", "data") in rig.heard or {"state": "data"} in rig.sent


def test_the_ring_shows_violet_for_getting_data_and_the_one_amber_for_ai_down():
    service, ring, _, _ = _service()
    service.follow_brain("data")
    assert ring.current.color is Palette.VIOLET
    service.follow_brain("down")
    assert ring.current.color is Palette.AMBER and ring.current.brightness == looks.LOOKS[looks.LookKey.ATTENTION][1]
    service.follow_brain("idle")
    assert ring.current is None


def test_ai_down_stays_dark_at_night_like_the_other_amber_causes():
    service, ring, _, _ = _service(minute=23 * 60)
    service.follow_brain("down")
    assert ring.current is None


def test_a_found_face_lights_the_ring_yellow_for_three_seconds_when_idle():
    service, ring, clock, _ = _service(funnel=FunnelState.IDLE)
    service.cue_face_seen()
    assert ring.current.color is Palette.YELLOW
    clock.now += 2.0
    service.tick()
    assert ring.current is not None
    clock.now += 1.5
    service.tick()
    assert ring.current is None


def test_a_face_does_not_override_a_turn_in_progress():
    service, ring, _, _ = _service(funnel=FunnelState.SPEAKING)
    service.cue_face_seen()
    assert ring.current.color is Palette.CYAN


def test_the_face_signal_calls_the_ring_cue_on_every_face_even_when_the_unit_report_is_rate_limited():
    seen = []
    signal = FaceSeenSignal(lambda n, a: None, clock=lambda: 1.0, spawn=lambda fn: None, on_seen=lambda: seen.append(1))
    signal.note()
    signal.note()
    assert len(seen) == 2


def test_a_broken_ring_cue_never_fails_the_look_path():
    def boom():
        raise RuntimeError("ring")

    signal = FaceSeenSignal(lambda n, a: None, clock=lambda: 1.0, spawn=lambda fn: None, on_seen=boom)
    assert signal.note() in (True, False)


def test_the_new_pools_are_varied_and_say_what_to_do():
    reply_variants.seed(2)
    picks = {reply_variants.pick("ai_down") for _ in range(40)}
    assert len(picks) >= 3 and all("Check" in p for p in picks)
    assert len({reply_variants.pick("back_online") for _ in range(40)}) >= 3


def test_settings_default_is_enabled():
    assert IndicatorSettings().enabled
