# Placement: host (speech path)
"""The canned lines the robot says when its speech engines are down."""

from __future__ import annotations

import asyncio
import wave
from types import SimpleNamespace

import numpy as np
import pytest

from maipai_bot_host.speech.fallback_lines import LINES, FallbackLines, fallback_dir
from maipai_bot_host.speech.stt_stream import SttStreamError


def _write_wav(path, n=2400, rate=24000):
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(rate)
        w.writeframes((np.ones(n, dtype="<i2") * 1000).tobytes())


class Playback:
    def __init__(self):
        self.pushed = []

    def output_samplerate(self):
        return 16000

    def push(self, chunk):
        self.pushed.append(chunk)


def test_lines_load_and_play_through_the_playback_path(tmp_path):
    for stem in LINES:
        _write_wav(tmp_path / f"{stem}.wav")
    lines = FallbackLines.load(tmp_path)
    assert lines
    playback = Playback()
    text = lines.say(playback, "stt-down-1")
    assert text == LINES["stt-down-1"] and len(playback.pushed) == 1
    assert len(playback.pushed[0]) == 1600  # 2400 samples at 24 kHz, resampled to 16 kHz


def test_missing_and_corrupt_files_are_skipped_and_an_empty_folder_is_falsy(tmp_path, caplog):
    (tmp_path / "stt-down-1.wav").write_bytes(b"not a wav")
    _write_wav(tmp_path / "stt-down-2.wav")
    lines = FallbackLines.load(tmp_path)
    assert lines.choose() == "stt-down-2"
    assert "render-fallback-lines.sh" in caplog.text
    empty = FallbackLines.load(tmp_path / "nothing")
    assert not empty and empty.say(Playback()) is None


def test_the_texts_are_plain_and_say_to_try_again():
    for text in LINES.values():
        assert chr(0x2014) not in text and "!" not in text and "again" in text


def test_the_folder_follows_the_env(monkeypatch, tmp_path):
    monkeypatch.delenv("MAIPAI_FALLBACK_LINES_DIR", raising=False)
    monkeypatch.setenv("MAIPAI_BOT_DATA_DIR", str(tmp_path))
    assert fallback_dir() == tmp_path / "fallback-lines"
    monkeypatch.setenv("MAIPAI_FALLBACK_LINES_DIR", str(tmp_path / "x"))
    assert fallback_dir() == tmp_path / "x"


def _bridge(monkeypatch, tmp_path, *, render):
    from maipai_body.bodies.stackchan.turn import StackChanTurnBridge
    from test_stackchan_turn import FakeServer, InlineExecutor, Link, Offline

    folder = tmp_path / "fallback-lines"
    folder.mkdir()
    if render:
        for stem in LINES:
            _write_wav(folder / f"{stem}.wav")
    monkeypatch.setenv("MAIPAI_FALLBACK_LINES_DIR", str(folder))

    class DeadStt:
        def __init__(self, base, cookie):
            pass

        def run(self, capture, patience_s=None):
            raise SttStreamError("local speech-to-text failed: connection refused")

    return StackChanTurnBridge(
        FakeServer(), Link(), Offline(), stt_factory=DeadStt, side_executor=InlineExecutor()
    )


def test_a_dead_stt_link_plays_a_canned_line_with_a_sad_face(monkeypatch, tmp_path):
    from test_stackchan_turn import FakeCapture

    bridge = _bridge(monkeypatch, tmp_path, render=True)
    playback = Playback()
    faces = []
    bridge._emit_expression = lambda state, mood=None: faces.append((state, mood))
    captions = []
    playback.caption = captions.append
    playback.stop = playback.end = lambda: None
    monkeypatch.setattr(
        "maipai_body.bodies.stackchan.turn.StackChanAudioPlayback", lambda server, device: playback
    )
    bridge._current_session = "s"
    # the stream error escapes _recognize once the wake window is spent
    with pytest.raises(SttStreamError):
        asyncio.run(bridge._recognize("b", "c", FakeCapture(), bridge._clock() - 10.0))
    assert bridge._fallback_line(playback) is True
    assert len(playback.pushed) == 1 and captions and captions[0] in LINES.values()
    assert ("reply_mood", "sad") in faces


def test_without_rendered_lines_nothing_plays_and_the_old_path_runs(monkeypatch, tmp_path):
    bridge = _bridge(monkeypatch, tmp_path, render=False)
    playback = Playback()
    assert bridge._fallback_line(playback) is False and playback.pushed == []


def test_a_failed_tts_apology_falls_back_to_the_canned_line(monkeypatch, tmp_path):
    bridge = _bridge(monkeypatch, tmp_path, render=True)
    pushed = []
    playback = Playback()
    playback.stop = playback.end = lambda: None
    playback.push = pushed.append

    class DeadTts:
        def __init__(self, *a):
            pass

        def speak(self, text):
            raise RuntimeError("tts down")

    bridge.backend = SimpleNamespace(tts=lambda base, cookie, pb: DeadTts())
    bridge._speak_plain_error(playback, "b", "c")
    assert len(pushed) == 1


def test_speech_health_says_down_in_one_line_with_the_fix(tmp_path):
    import os
    import subprocess
    import sys
    from pathlib import Path

    script = Path(__file__).resolve().parents[2] / "scripts" / "speech-health.sh"
    (tmp_path / "venv" / "bin").mkdir(parents=True)
    (tmp_path / "venv" / "bin" / "python").symlink_to(sys.executable)
    env = {**os.environ, "MAIPAI_SPEECH_DIR": str(tmp_path), "MAIPAI_SPEECH_PORT": "18999"}
    done = subprocess.run(["bash", str(script)], env=env, capture_output=True, text=True, timeout=60)
    assert done.returncode == 1
    lines = done.stdout.strip().splitlines()
    assert len(lines) == 1 and lines[0].startswith("speech server: DOWN") and "--fix" in lines[0]


def test_the_launch_job_uses_the_venv_python_and_keeps_alive():
    from pathlib import Path

    text = (Path(__file__).resolve().parents[2] / "scripts" / "launchd" / "com.maipai.stackchan-speech.plist.template").read_text()
    assert "__DIR__/venv/bin/python" in text and "<key>KeepAlive</key><true/>" in text and "<key>RunAtLoad</key><true/>" in text
