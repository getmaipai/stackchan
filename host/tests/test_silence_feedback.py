"""No-answer feedback stays short, visible, silent, and private."""

from types import SimpleNamespace

import pytest

from maipai_bot_host.brain.own_llm import NOT_INSTALLED
from maipai_body.bodies.stackchan.turn import StackChanTurnBridge
from maipai_bot_host.speech.stt_stream import SttStreamResult


class _Server:
    def __init__(self):
        self.messages = []
        self.stops = []

    async def send_audio(self, device, frames, **kwargs):
        self.messages.append((device, frames, kwargs))

    async def stop_audio(self, device):
        self.stops.append(device)


class _Playback:
    def __init__(self):
        self.ended = False

    def end(self):
        self.ended = True


@pytest.mark.parametrize("reason", ["no_speech", "dropped_short"])
def test_no_answer_shows_once_and_returns_thinking_to_neutral(monkeypatch, reason, caplog):
    import asyncio

    server = _Server()
    expressions = []
    sleeps = []
    async def fake_sleep(seconds):
        sleeps.append(seconds)
    monkeypatch.setattr(asyncio, "sleep", fake_sleep)
    bridge = SimpleNamespace(
        _no_answer_feedback_sessions=set(),
        _caption_expiry_tasks={},
        muted_reason=lambda: None,
        _noise_level=lambda _device: "medium",
        server=server,
        _emit_expression=expressions.append,
    )
    async def run():
        await StackChanTurnBridge._no_answer(
            bridge,
            "session",
            "device",
            _Playback(),
            SimpleNamespace(rms=0.02),
            SttStreamResult(kind="no_speech", speech_s=0.1, audio=[0] * 16000),
            reason,
        )
        await asyncio.gather(*bridge._caption_expiry_tasks.values())
    caplog.set_level("INFO")
    asyncio.run(run())
    assert len(server.messages) == 2
    assert server.messages[0][2]["caption"] == "I didn't catch that. Try again after Hi, Stack Chan."
    assert server.messages[1][2]["caption"] == "\u200b", "after 3 s a zero-width caption clears the line (firmware to confirm the marker)"
    assert expressions == ["thinking", "neutral"]
    assert sleeps == [1.0, 2.0]
    assert "StackChan voice: no answer (" + reason + ")" in caplog.text


def test_muted_no_answer_has_no_feedback(monkeypatch):
    import asyncio

    server = _Server()
    expressions = []
    bridge = SimpleNamespace(
        _no_answer_feedback_sessions=set(),
        _caption_expiry_tasks={},
        muted_reason=lambda: "muted",
        _noise_level=lambda _device: "medium",
        server=server,
        _emit_expression=expressions.append,
    )
    asyncio.run(StackChanTurnBridge._no_answer(
        bridge, "session", "device", _Playback(), SimpleNamespace(rms=0), None, "no_speech"
    ))
    assert server.messages == [] and expressions == []


def test_model_failure_line_has_no_address_or_config_filename():
    assert NOT_INSTALLED == "I could not reach my AI model. Check the AI settings."
    assert "robot.toml" not in NOT_INSTALLED
    assert not __import__("re").search(r"\d+\.\d+", NOT_INSTALLED)


def test_tts_failure_caption_uses_speech_settings_text(monkeypatch):
    import asyncio

    server = _Server()
    bridge = SimpleNamespace(
        _no_answer_feedback_sessions=set(),
        _caption_expiry_tasks={},
        muted_reason=lambda: None,
        _noise_level=lambda _device: "low",
        server=server,
        _emit_expression=lambda _cue: None,
    )
    async def fake_sleep(_seconds):
        return None
    monkeypatch.setattr(asyncio, "sleep", fake_sleep)
    async def run():
        await StackChanTurnBridge._no_answer(
            bridge, "session", "device", _Playback(), SimpleNamespace(rms=0), None, "tts_failed"
        )
        await asyncio.gather(*bridge._caption_expiry_tasks.values())
    asyncio.run(run())
    assert server.messages[0][2]["caption"] == "I could not speak. Check the speech settings."



def test_the_neutral_face_after_a_settled_turn_does_not_mark_a_turn_as_on():
    import threading
    from maipai_body.app import StackChanBehavior

    faces = []
    behavior = SimpleNamespace(
        _active=threading.Event(),
        _with_lease=lambda callback: callback(),
        _expression=SimpleNamespace(render_turn_state=lambda state, **kw: faces.append(state)),
        _unit_firmware_version=lambda: None,
    )
    StackChanBehavior.render_turn_state(behavior, "neutral")
    assert faces == ["speaking"] and not behavior._active.is_set(), "the plain face shows and no turn is marked on"
    behavior._active.set()  # a new turn began since: the plain face yields to it
    StackChanBehavior.render_turn_state(behavior, "neutral")
    assert faces == ["speaking"]
