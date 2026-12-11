"""A follow-up waits for onset, then lets normal endpointing finish the utterance."""

import numpy as np

from maipai_body.bodies.stackchan.turn import FOLLOW_UP_S, FOLLOW_UP_MAX_S, StackChanAudioCapture
from maipai_bot_host.speech.capture import BLOCK_SAMPLES


def _block(amplitude: float) -> np.ndarray:
    phase = np.arange(BLOCK_SAMPLES, dtype=np.float32)
    return amplitude * np.sin(2 * np.pi * 180 * phase / 16000)


def _stream(*, speech_at: float | None, speech_for: float = 0.0, blip_at: float | None = None):
    """Replay 32 ms fake microphone blocks against the capture's real onset detector."""
    capture = StackChanAudioCapture()
    capture.follow_up_window(0.0)
    now = 0.0
    transcribed_voice_blocks = 0
    while True:
        deadline = capture.follow_up_deadline(now)
        if deadline is not None and now >= deadline:
            return now, transcribed_voice_blocks, capture
        if speech_at is not None and speech_at <= now < speech_at + speech_for:
            # Alternating levels keep the voiced run bursty, like speech rather than a held tone.
            amplitude = 0.04 if transcribed_voice_blocks % 2 else 0.08
            capture._track_follow_up_speech(_block(amplitude))
            transcribed_voice_blocks += 1
        elif blip_at is not None and blip_at <= now < blip_at + 0.032:
            capture._track_follow_up_speech(_block(0.08))
        else:
            capture._track_follow_up_speech(_block(0.001))
        next_time = now + 0.032
        updated_deadline = capture.follow_up_deadline(now)
        now = round(min(next_time, updated_deadline) if updated_deadline is not None else next_time, 6)
        if now >= FOLLOW_UP_MAX_S:
            return FOLLOW_UP_MAX_S, transcribed_voice_blocks, capture


def test_follow_up_waits_for_speech_start_and_keeps_the_full_utterance():
    closed_at, voice_blocks, capture = _stream(speech_at=4.9, speech_for=2.0)
    assert capture._follow_up_speech_started
    assert voice_blocks == int(2.0 / 0.032)
    assert closed_at > 6.0


def test_follow_up_silence_closes_at_six_seconds():
    closed_at, _, capture = _stream(speech_at=None)
    assert not capture._follow_up_speech_started
    assert closed_at == FOLLOW_UP_S


def test_follow_up_speech_is_bounded_by_twelve_seconds_total():
    closed_at, _, capture = _stream(speech_at=4.9, speech_for=20.0)
    assert capture._follow_up_speech_started
    assert closed_at == FOLLOW_UP_MAX_S


def test_a_short_noise_blip_does_not_extend_follow_up_listening():
    closed_at, _, capture = _stream(speech_at=None, blip_at=5.9)
    assert not capture._follow_up_speech_started
    assert FOLLOW_UP_S <= closed_at <= 6.5
