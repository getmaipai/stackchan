from __future__ import annotations

import asyncio
import sys
import threading

import numpy as np
import pytest

from maipai_body.bodies.stackchan.turn import StackChanTurnBridge
from maipai_bot_host.speech.kws import STOP_WORD_PHRASES, StopWordsDetector, render_stop_keywords
from maipai_body.unit_settings import SettingsError, UnitSettingsStore


class FakeEngine:
    def __init__(self, tags=()):
        self.tags = list(tags)
        self.begins = 0

    def begin(self):
        self.begins += 1

    def accept(self, _block):
        return self.tags.pop(0) if self.tags else None

    def finish(self):
        return None


def test_stop_words_detector_matches_only_the_closed_phrase_list():
    detector = StopWordsDetector(FakeEngine(["@not_stop", "@stop_it", "@stop"]))
    assert detector.accept(None) is None
    assert detector.accept(None) == "stop it"
    assert detector.accept(None) == "stop"  # also accepts “stop” inside “stop by the shop”


def test_stop_keyword_file_is_rendered_from_the_single_phrase_list(tmp_path, monkeypatch):
    class FakeSentencePiece:
        def __init__(self, model_file):
            assert model_file == str(tmp_path / "bpe.model")

        def encode(self, phrase, out_type):
            assert out_type is str
            return [phrase]

    fake_module = type("SP", (), {"SentencePieceProcessor": FakeSentencePiece})
    monkeypatch.setitem(sys.modules, "sentencepiece", fake_module)
    output = render_stop_keywords(tmp_path / "bpe.model")
    assert [line.split(" @", 1)[1] for line in output.splitlines()] == [
        phrase.replace(" ", "_") for phrase in STOP_WORD_PHRASES
    ]
    assert "stop" in STOP_WORD_PHRASES


class FakePlayback:
    def __init__(self):
        self.flushed = []

    def flush(self, *, send_stop=True):
        self.flushed.append(send_stop)
        return None


class FakeCapture:
    peak = 0.0

    def __init__(self):
        self.frames = []

    def feed_opus(self, data):
        self.frames.append(data)

    def abort(self):
        pass


class FakeServer:
    _session_ids = {"robot": "session"}

    def __init__(self):
        self.idle = []

    async def send_idle(self, device):
        self.idle.append(device)


def bridge_for(monkeypatch, phrase):
    import maipai_body.bodies.stackchan.turn as turn_module

    bridge = object.__new__(StackChanTurnBridge)
    bridge._audio_stats = {"session": [0, 0]}
    bridge._states = {"session": "speaking"}
    bridge._followup = {"session": True}
    bridge._aec = {"session": True}
    bridge._captures = {"session": FakeCapture()}
    bridge._playbacks = {"session": FakePlayback()}
    bridge._cancel_events = {"session": threading.Event()}
    bridge._tasks = {}
    bridge._quiet_idle = set()
    bridge._speech_ended = {}
    bridge._speaking_since = {}
    bridge._settled_sessions = set()
    bridge._clock = lambda: 10.0
    bridge._emit_expression = lambda _state: None
    bridge.server = FakeServer()
    bridge._uplink_dropped = bridge._uplink_live = 0
    bridge._unit_aec = False
    bridge._record_uplink = lambda *args, **kwargs: None
    bridge._stop_audio = {}
    bridge._stop_shared = None
    bridge._stop_owner = None
    bridge._stop_lock = threading.Lock()
    bridge._stop_load_lock = threading.Lock()
    bridge._stop_unavailable = set()
    bridge._stop_stats = {}
    bridge._stop_reset_pending = set()
    bridge.cache_dir = None
    bridge.prefs_for = None
    tag = f"@{phrase.replace(' ', '_')}" if phrase else None
    bridge.stop_engine_factory = lambda: FakeEngine([tag])
    bridge._note_speaking("session")
    monkeypatch.setattr(
        turn_module.PlaybackStopAudio,
        "feed",
        lambda self, _data, detector: detector.accept(np.zeros(512, dtype=np.float32)),
    )
    return bridge


def test_stop_hit_cancels_playback_goes_idle_and_does_not_open_a_turn(monkeypatch, caplog):
    bridge = bridge_for(monkeypatch, "stop it")
    with caplog.at_level("INFO", logger="maipai_body.bodies.stackchan.turn"):
        asyncio.run(bridge.on_audio("session", b"uplink"))
    assert bridge._playbacks["session"].flushed == [True]
    assert bridge._states["session"] == "idle"
    assert bridge._quiet_idle == {"session"}
    assert bridge.server.idle == ["robot"]
    assert "stop word heard: stop it" in caplog.text
    assert bridge._tasks == {}
    assert bridge._captures == {}


def test_missing_stop_word_model_without_a_hub_says_to_finish_the_mini_ai_setup(monkeypatch, tmp_path, caplog):
    from maipai_bot_host import model_assets
    bridge = bridge_for(monkeypatch, "stop it")
    bridge.stop_engine_factory = None
    bridge.cache_dir = tmp_path
    monkeypatch.setattr(model_assets, "_hub_fetcher", None)
    with caplog.at_level("WARNING", logger="maipai_body.bodies.stackchan.turn"):
        asyncio.run(bridge._spot_stop_word("session", b"uplink"))
    assert "Finish the Mini AI setup on the AI page to download the stop-word model." in caplog.text
    assert "session" in bridge._stop_unavailable
    assert bridge._stop_shared is None


def test_no_hit_does_not_cancel_playback(monkeypatch):
    bridge = bridge_for(monkeypatch, None)
    asyncio.run(bridge.on_audio("session", b"uplink"))
    assert bridge._playbacks["session"].flushed == []
    assert bridge._states["session"] == "speaking"
    assert bridge.server.idle == []
    assert bridge._captures["session"].frames == []


def test_silent_robot_does_not_import_kws(monkeypatch):
    bridge = bridge_for(monkeypatch, None)
    bridge._states["session"] = "idle"
    bridge._aec["session"] = False
    bridge._quiet_idle.add("session")
    bridge._captures.clear()
    bridge.prefs_for = lambda _device: {"stop_words": False}
    monkeypatch.delitem(sys.modules, "maipai_bot_host.speech.kws", raising=False)
    monkeypatch.delitem(sys.modules, "sherpa_onnx", raising=False)  # another test module may have imported it
    asyncio.run(bridge.on_audio("session", b"uplink"))
    assert "maipai_bot_host.speech.kws" not in sys.modules
    assert "sherpa_onnx" not in sys.modules


def test_setting_off_during_speech_does_not_import_kws(monkeypatch):
    bridge = bridge_for(monkeypatch, None)
    bridge.prefs_for = lambda _device: {"stop_words": False}
    monkeypatch.delitem(sys.modules, "maipai_bot_host.speech.kws", raising=False)
    monkeypatch.delitem(sys.modules, "sherpa_onnx", raising=False)  # another test module may have imported it
    asyncio.run(bridge.on_audio("session", b"uplink"))
    assert "maipai_bot_host.speech.kws" not in sys.modules
    assert "sherpa_onnx" not in sys.modules
    assert bridge._captures["session"].frames == []


def test_aec_off_keeps_dropping_playback_audio(monkeypatch):
    bridge = bridge_for(monkeypatch, None)
    bridge._aec["session"] = False
    asyncio.run(bridge.on_audio("session", b"uplink"))
    assert bridge._uplink_dropped == 1
    assert bridge._playbacks["session"].flushed == []


def test_unit_reported_aec_enables_stop_spotting_without_a_hello_flag(monkeypatch):
    bridge = bridge_for(monkeypatch, "stop")
    bridge._aec["session"] = False
    bridge.note_unit_aec(True)
    asyncio.run(bridge.on_audio("session", b"uplink"))
    assert bridge._playbacks["session"].flushed == [True]
    assert bridge._uplink_dropped == 0


def test_hello_aec_capability_is_carried_into_the_session():
    bridge = object.__new__(StackChanTurnBridge)
    bridge._aec = {}
    bridge.session_features("session", {"aec": True})
    assert bridge._aec == {"session": True}
    bridge.session_features("older", {"aec": False})
    assert bridge._aec["older"] is False


def test_stop_words_setting_round_trip_and_validation(tmp_path):
    store = UnitSettingsStore(tmp_path / "units.json")
    assert store.get("AA:BB:CC").get("stop_words", True) is True
    assert store.update("AA:BB:CC", {"stop_words": False})["stop_words"] is False
    assert store.get("AA:BB:CC")["stop_words"] is False
    with pytest.raises(SettingsError, match="Stop words"):
        store.update("AA:BB:CC", {"stop_words": "off"})


def _reply_end(bridge, session="session"):
    """What the end of a spoken reply does to the stop-word state."""
    bridge._stop_summary(session)
    bridge._stop_audio.pop(session, None)
    bridge._stop_unavailable.discard(session)


def test_one_spotter_serves_every_reply_and_is_only_reset(monkeypatch):
    bridge = bridge_for(monkeypatch, None)
    built = []
    engines = []

    def factory():
        built.append(1)
        engines.append(FakeEngine())
        return engines[-1]

    bridge.stop_engine_factory = factory
    for _ in range(3):
        bridge._note_speaking("session")
        asyncio.run(bridge._spot_stop_word("session", b"uplink"))
        asyncio.run(bridge._spot_stop_word("session", b"uplink"))
        _reply_end(bridge)
    assert built == [1]  # loaded once
    # the constructor opens one stream, then one reset per reply
    assert engines[0].begins == 1 + 3


def test_summary_line_has_every_field_and_no_words(monkeypatch, caplog):
    bridge = bridge_for(monkeypatch, "stop it")
    now = [10.0]
    bridge._clock = lambda: now[0]
    bridge._note_speaking("session")
    now[0] = 14.25
    stats = bridge._stop_stats["session"]
    stats.add_samples(np.full(960, 0.1, dtype=np.float32))
    stats.add_samples(np.full(960, 0.3, dtype=np.float32))
    stats.add_samples(np.full(960, -0.5, dtype=np.float32))
    with caplog.at_level("INFO", logger="maipai_body.bodies.stackchan.turn"):
        asyncio.run(bridge.on_audio("session", b"uplink"))
    assert stats.packets == 1 and stats.spotted == 1
    line = next(r.getMessage() for r in caplog.records if r.getMessage().startswith("stop-word summary:"))
    assert line == (
        "stop-word summary: packets 1 (spotted 1), uplink rms median 0.3000 peak 0.500, "
        "spotter hypotheses seen: [none], hit: stop it, detector reused no, speaking seconds 4.2"
    )


def test_summary_reports_reuse_and_the_probe_near_misses(monkeypatch, caplog):
    from maipai_bot_host.speech.kws import StopWordsDetector

    bridge = bridge_for(monkeypatch, None)
    detector = StopWordsDetector(FakeEngine(), FakeEngine(["@quiet"]))
    bridge._stop_shared = detector
    bridge._note_speaking("session")
    assert bridge._stop_stats["session"].reused is True
    asyncio.run(bridge._spot_stop_word("session", b"uplink"))
    with caplog.at_level("INFO", logger="maipai_body.bodies.stackchan.turn"):
        bridge._stop_summary("session")
    line = next(r.getMessage() for r in caplog.records if r.getMessage().startswith("stop-word summary:"))
    assert "detector reused yes" in line and "hit: none" in line
    assert "spotter hypotheses seen: [quiet@0.03s]" in line


def test_no_summary_when_the_unit_switch_is_off(monkeypatch, caplog):
    bridge = bridge_for(monkeypatch, None)
    bridge.prefs_for = lambda _device: {"stop_words": False}
    with caplog.at_level("INFO", logger="maipai_body.bodies.stackchan.turn"):
        bridge._stop_summary("session")
    assert "stop-word summary" not in caplog.text


def test_warm_does_nothing_and_imports_nothing_while_off_or_without_a_model(monkeypatch, tmp_path):
    bridge = bridge_for(monkeypatch, None)
    bridge.stop_engine_factory = None
    bridge.cache_dir = tmp_path
    monkeypatch.delitem(sys.modules, "maipai_bot_host.speech.kws", raising=False)
    monkeypatch.delitem(sys.modules, "sherpa_onnx", raising=False)
    assert bridge.warm_stop_words(lambda: False) is False  # no unit wants it
    assert bridge.warm_stop_words(lambda: True) is False  # no model on disk: never downloads
    assert "maipai_bot_host.speech.kws" not in sys.modules
    assert "sherpa_onnx" not in sys.modules
    assert bridge._stop_shared is None


def test_warm_loads_the_spotter_once_before_the_first_reply(monkeypatch):
    bridge = bridge_for(monkeypatch, None)
    built = []
    bridge.stop_engine_factory = lambda: built.append(1) or FakeEngine()
    assert bridge.warm_stop_words(lambda: True) is True
    assert bridge.warm_stop_words(lambda: True) is True
    assert built == [1]
    asyncio.run(bridge._spot_stop_word("session", b"uplink"))
    assert built == [1]
    assert bridge._stop_stats["session"].reused is False  # stats were opened before the warm-up in this test


def _opus_tone(seconds=0.6, amplitude=0.2):
    import av

    encoder = av.CodecContext.create("libopus", "w")
    encoder.sample_rate = 16000
    encoder.layout = "mono"
    encoder.format = "s16"
    encoder.open()
    t = np.arange(int(16000 * seconds)) / 16000
    pcm = (amplitude * 32767 * np.sin(2 * np.pi * 440 * t)).astype("<i2")
    packets = []
    for i in range(0, len(pcm) - 959, 960):
        frame = av.AudioFrame.from_ndarray(pcm[i : i + 960].reshape(1, -1), format="s16", layout="mono")
        frame.sample_rate = 16000
        frame.pts = i
        packets.extend(bytes(p) for p in encoder.encode(frame))
    return packets


def test_playback_audio_counts_loudness_without_keeping_samples():
    from maipai_body.bodies.stackchan.turn import PlaybackStopAudio, StopReplyStats

    stats = StopReplyStats(reused=True, started=0.0)
    audio = PlaybackStopAudio(stats)
    detector = StopWordsDetector(FakeEngine())
    for packet in _opus_tone():
        audio.feed(packet, detector)
    assert stats.rms_median > 0.1 and stats.peak > 0.15  # a tone, not silence
    assert 0.9 < stats.rms_median * 2**0.5 / stats.peak < 1.1  # for a sine, rms is peak / sqrt 2
    assert stats._clips is None  # no audio kept unless debugging


def test_debug_folder_keeps_only_the_last_five_clips_with_a_sidecar(monkeypatch, tmp_path, caplog):
    import json
    import wave

    bridge = bridge_for(monkeypatch, None)
    monkeypatch.setenv("MAIPAI_STOP_DEBUG_DIR", str(tmp_path / "dbg"))
    for n in range(7):
        bridge._note_speaking("session")
        stats = bridge._stop_stats["session"]
        stats.packets = n + 1
        stats.add_samples(np.full(1600, 0.1 * (n + 1) / 7, dtype=np.float32))
        _reply_end(bridge)
    clips = sorted((tmp_path / "dbg").glob("stop-*.wav"))
    assert len(clips) == 5
    assert len(list((tmp_path / "dbg").glob("stop-*.json"))) == 5
    with wave.open(str(clips[-1])) as f:
        assert (f.getframerate(), f.getnchannels(), f.getsampwidth(), f.getnframes()) == (16000, 1, 2, 1600)
    side = json.loads(clips[-1].with_suffix(".json").read_text())
    assert side["packets"] == 7 and side["summary"].startswith("stop-word summary:")


def test_debug_folder_unset_records_nothing(monkeypatch, tmp_path):
    bridge = bridge_for(monkeypatch, None)
    monkeypatch.delenv("MAIPAI_STOP_DEBUG_DIR", raising=False)
    bridge._note_speaking("session")
    assert bridge._stop_stats["session"]._clips is None


def test_probe_records_near_misses_the_main_spotter_did_not_accept():
    probe = FakeEngine([None, "@quiet", "@stop"])
    detector = StopWordsDetector(FakeEngine([None, None, "@stop"]), probe)
    block = np.zeros(512, dtype=np.float32)
    assert [detector.accept(block) for _ in range(3)] == [None, None, "stop"]
    assert detector.take_hypotheses() == ["quiet@0.06s"]  # "stop" was accepted, so only "quiet" is a near miss
    assert detector.take_hypotheses() == []  # taking clears them


def test_staggered_streams_start_later_and_share_one_model():
    from maipai_bot_host.speech.kws import SherpaKeywordEngine

    class Stream:
        def __init__(self):
            self.fed = 0

        def accept_waveform(self, _rate, block):
            self.fed += len(block)

    class Spotter:
        created = 0

        def create_stream(self):
            Spotter.created += 1
            return Stream()

        def is_ready(self, _s):
            return False

    engine = object.__new__(SherpaKeywordEngine)
    engine._spotter = Spotter()
    engine._phases, engine._phase_samples = 3, 1000  # an explicit spacing
    engine.begin()
    for _ in range(4):
        engine.accept(np.zeros(512, dtype=np.float32))
    assert [s.fed for s in engine._streams] == [2048, 1048, 48]


def test_the_decoder_counts_into_this_replys_numbers_even_if_it_was_made_before_them(monkeypatch):
    import maipai_body.bodies.stackchan.turn as turn_module

    bridge = bridge_for(monkeypatch, None)
    seen = []
    monkeypatch.setattr(
        turn_module.PlaybackStopAudio,
        "feed",
        lambda self, _data, detector: seen.append(self._stats) or None,
    )
    old = turn_module.PlaybackStopAudio(None)  # made before the reply's counters existed
    bridge._stop_audio["session"] = old
    asyncio.run(bridge._spot_stop_word("session", b"uplink"))
    assert seen == [bridge._stop_stats["session"]]
