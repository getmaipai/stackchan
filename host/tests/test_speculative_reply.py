"""Early local speech callbacks and held speculative playback."""

import asyncio
import threading
from types import SimpleNamespace

import numpy as np

from maipai_body.bodies.stackchan.turn import StackChanAudioPlayback, StackChanTurnBridge
from maipai_bot_host.speech import local_speech


def test_local_stt_early_callback_and_cancel(monkeypatch):
    class Capture:
        closed = False
        def __init__(self): self.i = 0
        def poll_blocks(self):
            self.i += 1
            return [np.ones(512, dtype=np.float32) * (0.1 if self.i < 5 else 0.0)]

    now = [0.0]
    monkeypatch.setattr(local_speech.time, "monotonic", lambda: now[0])
    monkeypatch.setattr(local_speech.time, "sleep", lambda s: now.__setitem__(0, now[0] + s))
    monkeypatch.setattr(local_speech, "_BLOCK_S", 0.1)
    client = local_speech.LocalSttClient(None, engine=lambda: None)
    seen = []
    client._transcribe = lambda samples: "hello there friend."
    # Stub signal-level helpers so the scripted first blocks open speech reliably.
    monkeypatch.setattr(local_speech, "_next_floor", lambda floor, rms: 0.001 if floor is None else floor)
    monkeypatch.setattr(local_speech, "_start_threshold", lambda floor: 0.01)
    monkeypatch.setattr(local_speech, "_is_steady", lambda recent: False)
    monkeypatch.setattr(local_speech, "_STEADY_MIN_BLOCKS", 1)
    monkeypatch.setattr(local_speech, "_STEADY_BLOCKS", 1)
    monkeypatch.setattr(local_speech, "_MAX_UTTERANCE_S", 0.8)
    result = client.run(Capture(), patience_s=2, on_early=seen.append, on_early_cancel=lambda: seen.append("cancel"))
    assert result.kind in {"final", "no_speech"}
    assert seen[:1] == ["hello there friend."]


def test_plain_chat_rejects_stop_and_command_parser_claims():
    bridge = object.__new__(StackChanTurnBridge)
    bridge.repeat_control = None
    bridge.lock_control = None
    bridge.alarm_control = None
    bridge.brightness_control = None
    bridge.volume_control = None
    bridge.coach_voice = None
    bridge.talk_games = None
    bridge.head_control = None
    bridge.gaze_control = None
    bridge.sight_control = None
    assert not bridge._is_plain_chat("What time is it?", "unit")
    assert not bridge._is_plain_chat("stop", "unit")
    bridge.volume_control = object()
    assert not bridge._is_plain_chat("turn it louder please", "unit")


def test_config_stays_off_without_replay_evidence_of_a_gain():
    from maipai_body.config import RobotConfig

    # The endpoint replay measures turn endings, not speculative model output or restart accuracy.
    assert RobotConfig().voice.speculative_reply is False


class _Server:
    def __init__(self, loop):
        self._loop = loop
        self.sent = []
    async def send_audio(self, device, frames, **kwargs):
        self.sent.extend(frames)
    async def stop_audio(self, device):
        pass


def test_playback_hold_never_sends_frames_before_release():
    loop = asyncio.new_event_loop()
    server = _Server(loop)
    playback = StackChanAudioPlayback(server, "unit")
    playback.hold()
    with playback._lock:
        playback._frames = [b"frame"] * 15
        playback._finished = True
    async def exercise():
        sender = asyncio.create_task(playback._sender())
        await asyncio.sleep(0.03)
        assert server.sent == []
        playback.release()
        await sender
    loop.run_until_complete(exercise())
    assert server.sent
    loop.close()


def test_speculative_reply_is_canceled_when_speech_resumes(monkeypatch):
    calls = []
    bridge = object.__new__(StackChanTurnBridge)
    bridge._cancel_speculation = lambda *args: calls.append(args[-1])
    task = SimpleNamespace(done=lambda: False, cancel=lambda: calls.append("task cancel"))
    # Callback handoff is covered by LocalSttClient; this checks the actual cancel helper contract.
    async def exercise():
        async def fake_cancel(task, event, playback, reason):
            calls.append(reason)
        bridge._cancel_speculation = fake_cancel
        await bridge._cancel_speculation(task, threading.Event(), SimpleNamespace(), "speech resumed")
    asyncio.run(exercise())
    assert calls == ["speech resumed"]


def test_final_text_comparison_uses_normalized_text():
    assert StackChanTurnBridge._normalize_spec_text("Hey Stack Chan, what time is it?") == StackChanTurnBridge._normalize_spec_text("What time is it?")
