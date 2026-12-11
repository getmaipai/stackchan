"""The listening gate: a high noise floor never hides speech, and a burst that is not words does not end the turn."""
from __future__ import annotations

import wave
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pytest

from maipai_bot_host.speech import local_speech as ls
from maipai_bot_host.speech.local_speech import LocalSttClient

RATE = 16000
BLOCK = 512


class Capture:
    def __init__(self, samples):
        self.blocks = [samples[i : i + BLOCK] for i in range(0, len(samples) - BLOCK + 1, BLOCK)]
        self.closed = False

    def poll_blocks(self):
        if not self.blocks:
            self.closed = True
            return [np.zeros(BLOCK, dtype=np.float32)]
        out, self.blocks = self.blocks[:8], self.blocks[8:]
        return out


def tone(seconds, rms, hz=180.0):
    """A voice-like signal: a tone whose loudness rises and falls about four times a second (speech is never steady)."""
    t = np.arange(int(RATE * seconds)) / RATE
    envelope = 0.65 + 0.35 * np.sin(2 * np.pi * 4.0 * t)
    carrier = np.sin(2 * np.pi * hz * t)
    scale = rms / float(np.sqrt(np.mean((envelope * carrier) ** 2)))
    return (scale * envelope * carrier).astype(np.float32)


def noise(seconds, rms, seed=1):
    return (np.random.default_rng(seed).standard_normal(int(RATE * seconds)) * rms).astype(np.float32)


def listen(samples, answers, patience=20.0):
    """Run one listening window. `answers` are the transcripts the engine gives one after another."""
    texts = list(answers)
    engine = SimpleNamespace(transcribe=lambda s, rate: texts.pop(0) if texts else "")
    client = LocalSttClient(None, engine=lambda: engine, wait=lambda: "quick")
    return client.run(Capture(samples), patience_s=patience)


def test_floor_ignores_loud_blocks_and_decays():
    floor = ls._next_floor(None, 0.2)
    assert floor <= ls._FLOOR_START_MAX, "a loud first block (our beep or reply) does not set the floor"
    floor = 0.02
    for _ in range(100):
        floor = ls._next_floor(floor, 0.08)  # speech: loud blocks never raise it
    assert floor < 0.02
    assert ls._start_threshold(0.5) == ls._START_RMS_MAX
    assert ls._start_threshold(0.0) == ls._START_RMS
    assert ls._start_threshold(0.01) == pytest.approx(0.02)  # two times the floor (the bot-host speech package)


@pytest.mark.parametrize("speech_rms", [0.05, 0.08])
def test_speech_after_loud_room_noise_is_heard(speech_rms):
    samples = np.concatenate((noise(1.5, 0.03), tone(1.5, speech_rms), np.zeros(RATE)))
    assert listen(samples, ["what time is it"]).text == "what time is it"


@pytest.mark.parametrize("speech_rms", [0.05, 0.08])
def test_speech_after_our_own_reply_bleeding_back_is_heard(speech_rms):
    bleed = np.concatenate((tone(0.6, 0.06, 300.0), noise(0.6, 0.02, 2)))
    samples = np.concatenate((bleed, np.zeros(int(RATE * 0.4)), tone(1.5, speech_rms), np.zeros(RATE)))
    assert listen(samples, ["", "tell me a joke"]).text == "tell me a joke"


def test_a_burst_that_is_not_words_does_not_end_the_turn():
    samples = np.concatenate((np.zeros(RATE // 2), tone(0.8, 0.05), np.zeros(RATE), tone(1.5, 0.07), np.zeros(RATE)))
    result = listen(samples, ["", "and another thing"])
    assert result.kind == "final" and result.text == "and another thing"


def test_pure_silence_still_ends_with_no_speech():
    assert listen(np.zeros(RATE * 3), [], patience=1.0).kind == "no_speech"


def test_stats_report_gate_numbers():
    samples = np.concatenate((noise(0.5, 0.01), tone(1.0, 0.06), np.zeros(RATE)))
    stats = {}
    engine = SimpleNamespace(transcribe=lambda s, rate: "hello")
    client = LocalSttClient(None, engine=lambda: engine, wait=lambda: "quick")
    result = client.run(Capture(samples), patience_s=5.0, stats=stats)
    assert result.text == "hello"
    assert stats["speech_found"] is True
    assert stats["voiced_s"] > 0
    assert 0.012 <= stats["threshold"] <= 0.045
    assert stats["floor"] <= 0.015
    assert stats["start_offset_s"] > 0
    assert stats["audio_s"] > 0


KEPT = Path.home() / "stackchan-models/hostdata-lab/audio-debug/keep"


@pytest.mark.skipif(not (KEPT / "turn-20261120-221136.wav").exists(), reason="the captured lab wav is not on this computer")
def test_the_captured_first_turn_wav_is_still_heard():
    with wave.open(str(KEPT / "turn-20261120-221136.wav"), "rb") as w:
        pcm = np.frombuffer(w.readframes(w.getnframes()), dtype="<i2").astype(np.float32) / 32768.0
    assert listen(np.concatenate((pcm, np.zeros(RATE))), ["What's happening?"]).kind == "final"
