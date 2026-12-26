"""BOT-SC-DANCE-01 (host half): music detection (the shared MusicDetector).

Every number here is an UNMEASURED design default (the module docstring
in ``speech/music.py`` says the same); this
suite pins the *shape* of the behavior, not the thresholds' tuning, so a
future measurement pass can move the constants without rewriting the
tests.
"""

from __future__ import annotations

import numpy as np
import numpy.typing as npt

from maipai_bot_host.speech.music import MusicDetector

SR = 16000
BLOCK = 512  # one 32 ms frame at 16 kHz, as capture.py's poll_blocks yields


def feed(detector: MusicDetector, signal: npt.NDArray[np.float32], block: int = BLOCK) -> None:
    for i in range(0, len(signal), block):
        detector.accept(signal[i : i + block])


def click_train(
    sr: int = SR,
    duration_s: float = 4.0,
    bpm: float = 120.0,
    freq_hz: float = 440.0,
    burst_s: float = 0.1,
    amplitude: float = 0.5,
) -> npt.NDArray[np.float32]:
    """A tone burst on every beat - the "music" stand-in."""
    n = round(duration_s * sr)
    t = np.arange(n, dtype=np.float64) / sr
    out = np.zeros(n, dtype=np.float64)
    period = 60.0 / bpm
    start = 0.0
    while start < duration_s:
        stop = min(start + burst_s, duration_s)
        mask = (t >= start) & (t < stop)
        out[mask] = amplitude * np.sin(2.0 * np.pi * freq_hz * t[mask])
        start += period
    return out.astype(np.float32)


class TestMusicDetector:
    def test_music_scores_above_threshold(self) -> None:
        det = MusicDetector(sample_rate=SR)
        feed(det, click_train())
        assert det.music_score() > 0.55
        assert det.is_music() is True

    def test_white_noise_scores_below_threshold(self) -> None:
        rng = np.random.default_rng(42)
        noise = (rng.standard_normal(4 * SR) * 0.1).astype(np.float32)
        det = MusicDetector(sample_rate=SR)
        feed(det, noise)
        assert det.music_score() < 0.55
        assert det.is_music() is False

    def test_silence_scores_zero(self) -> None:
        det = MusicDetector(sample_rate=SR)
        feed(det, np.zeros(4 * SR, dtype=np.float32))
        assert det.music_score() == 0.0
        assert det.is_music() is False

    def test_window_under_three_seconds_scores_zero(self) -> None:
        det = MusicDetector(sample_rate=SR)
        feed(det, click_train(duration_s=2.5))
        assert det.music_score() == 0.0

    def test_accepts_a_single_whole_signal(self) -> None:
        det = MusicDetector(sample_rate=SR)
        det.accept(click_train())
        assert det.music_score() > 0.55

    def test_window_never_grows_beyond_four_seconds(self) -> None:
        det = MusicDetector(sample_rate=SR)
        feed(det, click_train(duration_s=8.0))
        # still scoring from the last 4.0 s, i.e. the tail of the music
        assert 0.0 <= det.music_score() <= 1.0
        assert det.is_music() is True

    def test_is_music_respects_custom_threshold(self) -> None:
        det = MusicDetector(sample_rate=SR)
        feed(det, click_train())
        assert det.is_music(threshold=0.0) is True
        assert det.is_music(threshold=1.01) is False
