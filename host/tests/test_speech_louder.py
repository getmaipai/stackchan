"""Every spoken voice is lifted by one fixed gain at the unit audio player, with a soft limiter (owner request 2026-12-03)."""

from __future__ import annotations

import inspect

import numpy as np

from maipai_body.bodies.stackchan import turn
from maipai_bot_host.speech.loudness import SPEECH_CEILING, SPEECH_GAIN, louder_speech


def test_a_quiet_voice_gets_the_full_gain():
    wave = (np.sin(np.linspace(0, 200, 4000)) * 0.4).astype(np.float32)
    assert np.allclose(louder_speech(wave), wave * SPEECH_GAIN, atol=1e-5)


def test_a_loud_voice_is_rounded_never_past_the_ceiling():
    wave = (np.sin(np.linspace(0, 200, 4000)) * 1.0).astype(np.float32)
    assert float(np.max(np.abs(louder_speech(wave)))) <= SPEECH_CEILING + 1e-6


def test_gain_is_fixed_so_chunks_do_not_pump():
    a, b = np.full(100, 0.1, dtype=np.float32), np.full(100, 0.5, dtype=np.float32)
    assert np.allclose(louder_speech(b) / louder_speech(a), 5.0, atol=1e-4)


def test_silence_and_empty_pass_through():
    assert not louder_speech(np.zeros(100, dtype=np.float32)).any()
    assert louder_speech(np.zeros(0, dtype=np.float32)).size == 0


def test_every_voice_goes_through_the_one_player_step():
    assert "louder_speech(data)" in inspect.getsource(turn.StackChanAudioPlayback._frame_locked)
