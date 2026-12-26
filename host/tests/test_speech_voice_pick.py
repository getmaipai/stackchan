"""Pick a voice: the speech_voice setting, the voice list, and the voice reaching the speech engine or server."""

from __future__ import annotations

from types import SimpleNamespace

import numpy as np
import pytest

from maipai_body import settings_ui_p_voice


def _shared_voice_js() -> str:
    """The shared Voice frame (commons settings_ui/p_voice.py) as this robot's page draws it: the list and the wake word maker."""
    from maipai_bot_host import settings_ui

    return settings_ui.shared("voice")[0].JS.replace("__API__", "/api/stackchan")
from maipai_bot_host.speech import voice_list
from maipai_bot_host.speech.engines import SpokenSegment, apply_character_voice
from maipai_bot_host.speech.local_speech import LocalTtsClient
from maipai_body.unit_settings import SettingsError, UnitSettingsStore

KITCHEN = "aa:bb:cc:dd:ee:01"


def test_speech_voice_is_stored_per_unit_and_checked(tmp_path):
    store = UnitSettingsStore(tmp_path / "units.json")
    store.update(KITCHEN, {"speech_voice": "nova"})
    assert store.get(KITCHEN)["speech_voice"] == "nova"
    store.update(KITCHEN, {"speech_voice": ""})
    assert store.get(KITCHEN)["speech_voice"] == ""
    for bad in (7, "x" * 41, "a\nb"):
        with pytest.raises(SettingsError, match="Pick a voice from the list"):
            store.update(KITCHEN, {"speech_voice": bad})


class _Reply:
    def __init__(self, payload=None, fail=False):
        self._payload, self._fail = payload, fail

    def raise_for_status(self):
        if self._fail:
            import requests

            raise requests.ConnectionError("down")

    def json(self):
        return self._payload


class _Http:
    def __init__(self, reply):
        self.reply, self.calls = reply, []

    def get(self, url, timeout):
        self.calls.append(url)
        return self.reply


def test_the_server_list_is_read_cleaned_and_cached():
    voice_list._cache.clear()
    http = _Http(_Reply({"voices": ["alloy", {"id": "nova"}, "", "x" * 50, "alloy"]}))
    got = voice_list.server_voices("http://192.0.2.10:9001", session=http)
    assert [v["id"] for v in got] == ["alloy", "nova"]
    assert got[0] == {"id": "alloy", "name": "Alloy", "description": ""}
    assert http.calls == ["http://192.0.2.10:9001/v1/audio/voices"]
    voice_list.server_voices("http://192.0.2.10:9001", session=http)
    assert len(http.calls) == 1, "second ask comes from the cache"


def test_the_configured_list_is_the_fallback_and_built_in_uses_it():
    voice_list._cache.clear()
    down = _Http(_Reply(fail=True))
    llm = SimpleNamespace(tts_url="http://192.0.2.10:9001/v1", tts_voices=["amy", "ryan"])
    assert [v["id"] for v in voice_list.voices_for(llm, session=down)] == ["amy", "ryan"]
    assert down.calls == ["http://192.0.2.10:9001/v1/audio/voices"]
    built_in = SimpleNamespace(tts_url=None, tts_voices=["0", "1"])
    assert [v["name"] for v in voice_list.voices_for(built_in)] == ["Voice 1", "Voice 2"]
    assert voice_list.voices_for(SimpleNamespace(tts_url=None, tts_voices=[])) == ()


class _Playback:
    generation = 0

    def output_samplerate(self):
        return 16000

    def push(self, audio, generation=None):
        return True


def test_a_chosen_voice_goes_to_the_speech_server_and_none_adds_nothing():
    posted = []

    class Http:
        def post(self, url, json, timeout):
            posted.append(json)
            raise RuntimeError("stop here")

    for chosen, expect in (("nova", "nova"), ("", None)):
        posted.clear()
        client = LocalTtsClient("http://192.0.2.10:9001", _Playback(), session=Http(), voice=lambda c=chosen: c)
        with pytest.raises(RuntimeError):
            client.speak("hi")
        assert posted[0].get("voice") == expect
        assert ("voice" in posted[0]) == (expect is not None)


class _Multi:
    voice_id = "local"
    voice_ids = ("0", "1", "2")

    def __init__(self):
        self.sid = "0"

    def select_voice(self, v):
        self.sid = v

    def synthesize(self, text):
        yield SpokenSegment(text=text, samples=np.zeros(160, dtype=np.float32), sample_rate=16000)


def test_the_built_in_engine_switches_to_the_chosen_speaker_and_back_to_the_first():
    engine = _Multi()
    for chosen, want in (("2", "2"), ("", "0")):
        client = LocalTtsClient(None, _Playback(), engine=lambda: engine, voice=lambda c=chosen: c)
        client.speak("hi")
        assert engine.sid == want
    assert apply_character_voice(engine, "9") is None


def test_piper_offers_one_voice_per_speaker_and_selects_by_speaker_id(monkeypatch, tmp_path):
    from maipai_bot_host.speech import sherpa_engines as se

    made = {}

    class Tts:
        num_speakers = 3

        def __init__(self, config):
            pass

        def generate(self, text, sid, speed):
            made["sid"] = sid
            return SimpleNamespace(samples=[0.0] * 10, sample_rate=16000)

    fake = SimpleNamespace(OfflineTtsVitsModelConfig=lambda **k: k, OfflineTtsModelConfig=lambda **k: k, OfflineTtsConfig=lambda **k: k, OfflineTts=Tts)
    monkeypatch.setattr(se, "_sherpa", lambda: fake)
    monkeypatch.setattr(se, "_need", lambda p, what: str(p))
    engine = se.PiperTts("local", tmp_path / "m.onnx", tmp_path / "t.txt", tmp_path)
    assert engine.voice_ids == ("0", "1", "2")
    engine.select_voice("2")
    list(engine.synthesize("Hello."))
    assert made["sid"] == 2


def test_the_voice_page_is_a_pick_list_with_a_preview_and_no_typed_name():
    js = settings_ui_p_voice.JS + _shared_voice_js()
    assert "T('Voice name')" not in js and "speech_voice" in js and "T('Test voice')" in js
    from maipai_body import settings_ui_p_characters as ch

    assert "T('Voice name')" not in ch.JS


def test_robot_toml_takes_tts_voices_under_llm():
    from maipai_body.config import RobotConfig

    cfg = RobotConfig.model_validate({"llm": {"tts_voices": ["amy", "ryan"]}})
    assert cfg.llm.tts_voices == ["amy", "ryan"]
    assert RobotConfig.model_validate({}).llm.tts_voices == []


@pytest.mark.parametrize(
    ("raw", "name", "description"),
    [
        ("dave_american_128k_male", "Dave", "American English, male"),
        ("amy_british_medium", "Amy", "British English"),
        ("0", "Voice 1", ""),
        ("3", "Voice 4", ""),
        ("alloy", "Alloy", ""),
        ("en_US-lessac-medium", "Lessac", "American English"),
        ("kristin_female", "Kristin", "Female voice"),
        ("x_low_bob", "Bob", ""),
    ],
)
def test_a_raw_id_gets_a_proper_name_and_a_short_description(raw, name, description):
    assert voice_list.describe(raw) == (name, description)
    assert voice_list.entry(raw) == {"id": raw, "name": name, "description": description}


def test_objects_keep_their_own_name_and_description_and_the_id_is_still_what_is_saved():
    got = voice_list._clean([{"id": "dave_american_128k_male", "name": "Dave the Narrator", "description": "Warm and slow"}, {"voice_id": "amy_british_medium"}, {"id": "p_q", "name": "bad_name"}])
    assert got[0] == {"id": "dave_american_128k_male", "name": "Dave the Narrator", "description": "Warm and slow"}
    assert got[1]["id"] == "amy_british_medium" and got[1]["name"] == "Amy"
    assert got[2]["name"] == "P Q", "a supplied name with an underscore is not shown as is"


def test_no_raw_underscore_reaches_the_select_text():
    for raw in ("dave_american_128k_male", "amy_british_medium", "some_odd_voice_x_low", "en_GB-alan-low"):
        e = voice_list.entry(raw)
        assert "_" not in e["name"] and "_" not in e["description"]
        assert "_" not in e["name"] + " - " + e["description"]


def test_the_page_shows_name_dash_description_and_saves_the_id():
    js = settings_ui_p_voice.JS + _shared_voice_js()
    assert "function voiceLabel(v)" in js and "v.name+' - '+v.description" in js
    assert "h('b',{}" in js and "h('span',{class:'vpd'},x.description)" in js and "value:x.id" in js  # the list rows show name and description apart and save the id
    from maipai_body import settings_ui_p_characters as ch

    assert "[x.id,voiceLabel(x)]" in ch.JS


def _package(folder, stem):
    (folder / f"{stem}.onnx").write_bytes(b"x")
    (folder / f"{stem}.onnx.json").write_text("{}")
    (folder / f"{stem}.tokens.txt").write_text("_ 0\n")


def test_the_scanner_lists_installed_packages_with_nice_names(tmp_path):
    from maipai_bot_host.speech import piper_voices

    (tmp_path / "espeak-ng-data").mkdir()
    for stem in ("en_US-ryan-high", "en_GB-jenny_dioco-medium", "en_US-amy-medium"):
        _package(tmp_path, stem)
    (tmp_path / "en_US-broken-medium.onnx").write_bytes(b"x")  # no tokens: not offered
    got = {v.id: (v.name, v.description) for v in piper_voices.scan(tmp_path)}
    assert got == {
        "en_US-ryan-high": ("Ryan", "American English, male, high quality"),
        "en_GB-jenny_dioco-medium": ("Jenny", "British English, female, medium quality"),
        "en_US-amy-medium": ("Amy", "American English, female, medium quality"),
    }
    assert [v.name for v in piper_voices.scan(tmp_path)] == ["Amy", "Jenny", "Ryan"]
    assert piper_voices.scan(tmp_path / "nope") == () and piper_voices.scan(None) == ()


def test_the_voice_list_comes_from_the_voices_folder(tmp_path):
    (tmp_path / "espeak-ng-data").mkdir()
    for stem in ("en_US-ryan-medium", "en_US-amy-medium"):
        _package(tmp_path, stem)
    llm = SimpleNamespace(tts_url=None, tts_voices=[], tts_voices_dir=None, tts_model=str(tmp_path / "en_US-amy-medium.onnx"))
    assert [v["name"] for v in voice_list.voices_for(llm)] == ["Amy", "Ryan"]
    llm.tts_voices_dir = str(tmp_path / "empty")
    assert voice_list.voices_for(llm) == ()


def _fake_sherpa(monkeypatch, se, spoken):
    class Tts:
        num_speakers = 1

        def __init__(self, config):
            self.model = config["model"]

        def generate(self, text, sid, speed):
            spoken.append(self.model)
            return SimpleNamespace(samples=[0.0] * 10, sample_rate=16000)

    fake = SimpleNamespace(
        OfflineTtsVitsModelConfig=lambda **k: k, OfflineTtsModelConfig=lambda **k: {"model": k["vits"]["model"]}, OfflineTtsConfig=lambda **k: k["model"], OfflineTts=Tts
    )
    monkeypatch.setattr(se, "_sherpa", lambda: fake)


def _engine(se, folder):
    (folder / "espeak-ng-data").mkdir()
    for stem in ("en_US-amy-medium", "en_US-ryan-medium", "en_GB-alan-medium"):
        _package(folder, stem)
    return se.PiperTts("local", folder / "en_US-amy-medium.onnx", folder / "en_US-amy-medium.tokens.txt", folder / "espeak-ng-data", folder)


def test_piper_switches_between_packages_keeps_two_in_memory_and_falls_back(monkeypatch, tmp_path):
    from maipai_bot_host.speech import sherpa_engines as se

    spoken: list[str] = []
    _fake_sherpa(monkeypatch, se, spoken)
    engine = _engine(se, tmp_path)
    assert set(engine.voice_ids) == {"en_US-amy-medium", "en_US-ryan-medium", "en_GB-alan-medium"}
    for chosen in ("en_US-ryan-medium", "en_GB-alan-medium", "en_US-ryan-medium"):
        engine.select_voice(chosen)
        list(engine.synthesize("Hello."))
        assert spoken[-1].endswith(chosen + ".onnx")
    assert len(engine._models) == 2
    engine.select_voice("en_US-nobody-high")  # unknown: default voice, no crash
    list(engine.synthesize("Hello."))
    assert spoken[-1].endswith("en_US-amy-medium.onnx")
    engine.select_voice("en_US-ryan-medium")
    assert apply_character_voice(engine, "gone") is None  # a pick that is gone resets to the default
    list(engine.synthesize("Hello."))
    assert spoken[-1].endswith("en_US-amy-medium.onnx")


def test_piper_falls_back_when_a_package_fails_to_load(monkeypatch, tmp_path):
    from maipai_bot_host.speech import sherpa_engines as se

    spoken: list[str] = []
    _fake_sherpa(monkeypatch, se, spoken)
    engine = _engine(se, tmp_path)
    (tmp_path / "en_GB-alan-medium.onnx").unlink()
    engine.select_voice("en_GB-alan-medium")
    list(engine.synthesize("Hello."))
    assert spoken[-1].endswith("en_US-amy-medium.onnx")
