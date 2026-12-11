"""Adaptive speech delivery: buffered when the computer is slow or busy, back to streaming only after calm replies."""

from __future__ import annotations

import numpy as np

from maipai_bot_host import settings_keys as keys
from maipai_bot_host.speech import delivery_mode
from maipai_bot_host.speech.delivery_mode import BUFFERED, STREAMING, DeliveryMode
from maipai_bot_host.speech.local_speech import LocalTtsClient
from maipai_body.speech_health_push import SpeechHealthPush, args_for


def make(load=0.1, values=None):
    box = {"load": load}
    return DeliveryMode(lambda: values or {}, load=lambda: box["load"]), box


def test_slow_synthesis_flips_to_buffered_once_the_average_is_high():
    d, _ = make()
    for _ in range(5):
        d.record(0.3, 1.0)
    assert d.mode == STREAMING
    for _ in range(5):
        d.record(1.0, 1.0)
    assert d.mode == BUFFERED


def test_one_slow_reply_never_flips_it():
    d, _ = make()
    for _ in range(4):
        d.record(0.3, 1.0)
    d.record(1.2, 1.0)  # average 0.48
    assert d.mode == STREAMING


def test_high_load_flips_to_buffered_even_with_fast_synthesis():
    d, box = make()
    box["load"] = 0.9
    assert d.should_buffer() is True and d.mode == BUFFERED


def test_it_returns_to_streaming_only_after_three_calm_replies_in_a_row():
    d, box = make()
    box["load"] = 0.9
    d.record(0.2, 1.0)
    assert d.mode == BUFFERED
    box["load"] = 0.1
    d.record(0.2, 1.0)  # calm 1
    d.record(0.2, 1.0)  # calm 2
    assert d.mode == BUFFERED
    box["load"] = 0.7  # between the marks: holds the mode and restarts the count
    d.record(0.2, 1.0)
    box["load"] = 0.1
    d.record(0.2, 1.0)
    d.record(0.2, 1.0)
    assert d.mode == BUFFERED
    d.record(0.2, 1.0)
    assert d.mode == STREAMING


def test_settings_keys_override_defaults_and_bad_values_fall_back():
    cfg = keys.speech_delivery_settings({keys.SPEECH_RTF_HIGH_KEY: 0.3, keys.SPEECH_LOAD_HIGH_KEY: "x"})
    assert cfg[keys.SPEECH_RTF_HIGH_KEY] == 0.3 and cfg[keys.SPEECH_LOAD_HIGH_KEY] == 0.8
    d, _ = make(values={keys.SPEECH_RTF_HIGH_KEY: 0.3})
    d.record(0.4, 1.0)
    assert d.mode == BUFFERED


class Seg:
    def __init__(self, n):
        self.samples, self.sample_rate = np.ones(n, dtype=np.float32), 16000


class Engine:
    def __init__(self, order):
        self.order = order

    def synthesize(self, text):
        for i in range(2):
            self.order.append(f"synth{i}")
            yield Seg(1600)


class Playback:
    generation = 0

    def __init__(self, order):
        self.order, self.pushed = order, []

    def output_samplerate(self):
        return 16000

    def push(self, audio, generation=None):
        self.order.append("push")
        self.pushed.append(len(audio))
        return True


def test_buffered_delivery_synthesizes_everything_before_the_first_push_with_preroll(monkeypatch):
    order: list[str] = []
    d, box = make(values={keys.SPEECH_ADAPTIVE_KEY: True})
    box["load"] = 0.9
    monkeypatch.setattr(delivery_mode, "ACTIVE", d)
    pb = Playback(order)
    LocalTtsClient(None, pb, engine=lambda: Engine(order)).speak("hi")
    assert order == ["synth0", "synth1", "push", "push", "push"]
    assert pb.pushed[0] == 2400  # 150 ms of silence at 16 kHz


def test_streaming_delivery_pushes_as_it_goes_and_off_changes_nothing(monkeypatch):
    order: list[str] = []
    d, _ = make(values={keys.SPEECH_ADAPTIVE_KEY: True})
    monkeypatch.setattr(delivery_mode, "ACTIVE", d)
    LocalTtsClient(None, Playback(order), engine=lambda: Engine(order)).speak("hi")
    assert order == ["synth0", "push", "synth1", "push"]
    off, _ = make(values={keys.SPEECH_ADAPTIVE_KEY: False})
    monkeypatch.setattr(delivery_mode, "ACTIVE", off)
    assert delivery_mode.current_mode() is None
    order.clear()
    LocalTtsClient(None, Playback(order), engine=lambda: Engine(order)).speak("hi")
    assert order == ["synth0", "push", "synth1", "push"]


def test_the_mode_rides_the_speech_health_push_and_a_change_is_resent():
    sent, mode = [], {"m": STREAMING}
    push = SpeechHealthPush(check=lambda: (True, True), units=lambda: ["a"], has_tool=lambda u: True, send=lambda u, a: sent.append(a), delivery=lambda: mode["m"], clock=lambda: 0.0)
    push.tick()
    push.tick()
    assert sent == [{"stt": True, "tts": True, "delivery": STREAMING}]
    mode["m"] = BUFFERED
    push.tick()
    assert sent[-1]["delivery"] == BUFFERED and len(sent) == 2
    assert args_for(True, True) == {"stt": True, "tts": True}, "no field while the feature is off"
