"""The optional Kokoro and Kitten voices: engine, voice list, config switch, catalog pins and the on-demand download, over a fake sherpa-onnx."""

from __future__ import annotations

import hashlib
import io
import json
import subprocess
import sys
import tarfile
from pathlib import Path
from types import SimpleNamespace

import pytest

from maipai_bot_host.brain_setup import catalog
from maipai_bot_host.brain_setup.installer import Installer
from maipai_body.config import LlmConfig
from maipai_bot_host.speech import kokoro_tts, voice_list
from maipai_bot_host.speech.engines import apply_character_voice, offered_voices
from maipai_bot_host.speech.sherpa_engines import EngineUnavailable

HOST = Path(__file__).resolve().parents[1]


class _FakeTts:
    made: list = []
    calls: list = []

    def __init__(self, config):
        self.config = config
        _FakeTts.made.append(config)

    def generate(self, text, sid, speed):
        _FakeTts.calls.append({"text": text, "sid": sid, "speed": speed})
        return SimpleNamespace(samples=[0.1] * 240, sample_rate=24000)


def _fake_sherpa():
    return SimpleNamespace(
        OfflineTtsKokoroModelConfig=lambda **k: ("kokoro", k),
        OfflineTtsKittenModelConfig=lambda **k: ("kitten", k),
        OfflineTtsModelConfig=lambda **k: k,
        OfflineTtsConfig=lambda **k: k,
        OfflineTts=_FakeTts,
    )


@pytest.fixture(autouse=True)
def _fake(monkeypatch):
    _FakeTts.made, _FakeTts.calls = [], []
    monkeypatch.setattr(kokoro_tts, "_sherpa", _fake_sherpa)


def _pack(root: Path, engine: str) -> Path:
    pack = root / catalog.VOICE_PACK_FOLDERS[engine]
    (pack / "espeak-ng-data").mkdir(parents=True)
    names = ["model.int8.onnx", "voices.bin", "tokens.txt"] + (["lexicon-us-en.txt"] if engine == "kokoro" else [])
    for name in names:
        (pack / name).write_bytes(b"x")
    return pack


def test_the_engine_is_chosen_by_name_and_loads_its_own_package(tmp_path):
    kokoro = kokoro_tts.build("kokoro", _pack(tmp_path / "k", "kokoro"), num_threads=3)
    kitten = kokoro_tts.build("kitten", _pack(tmp_path / "t", "kitten"))
    assert isinstance(kokoro, kokoro_tts.KokoroTts) and isinstance(kitten, kokoro_tts.KittenTts)
    first, second = _FakeTts.made
    kind, files = first["model"]["kokoro"]
    assert kind == "kokoro" and first["model"]["num_threads"] == 3 and files["lexicon"].endswith("lexicon-us-en.txt") and files["model"].endswith("model.int8.onnx")
    kind, files = second["model"]["kitten"]
    assert kind == "kitten" and second["model"]["num_threads"] == kokoro_tts.DEFAULT_THREADS and "lexicon" not in files and "kokoro" not in second["model"]
    with pytest.raises(EngineUnavailable, match="piper, kokoro or kitten"):
        kokoro_tts.build("espeak", tmp_path)


def test_one_engine_stays_loaded_and_each_sentence_is_one_segment_at_speed_one(tmp_path):
    engine = kokoro_tts.build("kokoro", _pack(tmp_path, "kokoro"))
    first = list(engine.synthesize("Hello there. How are you? Fine!"))
    list(engine.synthesize("Another one."))
    assert [s.text for s in first] == ["Hello there.", "How are you?", "Fine!"]
    assert all(s.sample_rate == 24000 and s.samples.dtype.name == "float32" for s in first)
    assert len(_FakeTts.made) == 1  # no reload per sentence or per reply
    assert {c["speed"] for c in _FakeTts.calls} == {1.0}  # speed and pitch are applied after synthesis, for every engine (speech/pitch.py)


def test_each_voice_has_its_speaker_id_and_an_unknown_voice_keeps_the_default(tmp_path):
    engine = kokoro_tts.build("kokoro", _pack(tmp_path, "kokoro"))
    for voice in kokoro_tts.KOKORO_VOICES:
        engine.select_voice(voice.id)
        list(engine.synthesize("Hi."))
        assert _FakeTts.calls[-1]["sid"] == voice.sid
    engine.select_voice("af_nowhere")
    list(engine.synthesize("Hi."))
    assert _FakeTts.calls[-1]["sid"] == kokoro_tts.KOKORO_VOICES[0].sid
    engine.select_voice("bm_george")
    engine.select_default()
    list(engine.synthesize("Hi."))
    assert _FakeTts.calls[-1]["sid"] == 3  # Heart
    assert apply_character_voice(engine, "am_michael") == "am_michael" and apply_character_voice(engine, "9") is None
    assert offered_voices(engine) == tuple(v.id for v in kokoro_tts.KOKORO_VOICES)


def test_the_speaker_numbers_are_those_of_the_pinned_package():
    assert {v.id: v.sid for v in kokoro_tts.KOKORO_VOICES} == {"af_heart": 3, "af_bella": 2, "af_sarah": 9, "am_michael": 16, "am_adam": 11, "bf_emma": 21, "bf_isabella": 22, "bm_george": 26}
    assert [(v.id, v.sid) for v in kokoro_tts.KITTEN_VOICES][:3] == [("expr-voice-2-m", 0), ("expr-voice-2-f", 1), ("expr-voice-3-m", 2)]
    assert len(kokoro_tts.KITTEN_VOICES) == 8 and 6 <= len(kokoro_tts.KOKORO_VOICES) <= 8
    for voice in kokoro_tts.KOKORO_VOICES:  # the id prefix says the accent and the sex
        accent, sex = {"a": "American", "b": "British"}[voice.id[0]], {"f": "female", "m": "male"}[voice.id[1]]
        assert voice.description == f"{accent} English, {sex}" and voice.name and "_" not in voice.name


@pytest.mark.parametrize("engine", ["kokoro", "kitten"])
def test_a_missing_package_says_to_open_voice_settings_and_press_download(tmp_path, engine, monkeypatch):
    monkeypatch.setattr(kokoro_tts, "_sherpa", lambda: pytest.fail("the runtime must not load before the files are checked"))
    label = {"kokoro": "Kokoro", "kitten": "Kitten"}[engine]
    with pytest.raises(EngineUnavailable) as caught:
        kokoro_tts.build(engine, tmp_path / "absent")
    assert str(caught.value) == f"The {label} voice is not installed. Open Settings, Personalize, Voice and press Download."
    pack = _pack(tmp_path / "half", engine)
    (pack / "voices.bin").unlink()
    with pytest.raises(EngineUnavailable, match="not installed"):
        kokoro_tts.build(engine, pack)


def test_the_host_factory_turns_a_missing_package_into_a_plain_runtime_error(tmp_path):
    from maipai_bot_host.speech.local_speech import builtin_tts_factory

    for llm in (SimpleNamespace(tts_engine="kokoro", tts_pack_dir=None), SimpleNamespace(tts_engine="kokoro", tts_pack_dir=str(tmp_path / "none"))):
        with pytest.raises(RuntimeError, match="The Kokoro voice is not installed. Open Settings, Personalize, Voice and press Download."):
            builtin_tts_factory(llm)()


def test_the_host_factory_builds_the_chosen_engine_once(tmp_path):
    from maipai_bot_host.speech.local_speech import builtin_tts_factory

    get = builtin_tts_factory(SimpleNamespace(tts_engine="kitten", tts_pack_dir=str(_pack(tmp_path, "kitten"))))
    assert isinstance(get(), kokoro_tts.KittenTts) and get() is get() and len(_FakeTts.made) == 1


def test_nothing_of_the_new_voices_loads_while_piper_is_selected():
    code = (
        "import sys\n"
        "from types import SimpleNamespace\n"
        "import maipai_bot_host.speech.local_speech, maipai_bot_host.speech.voice_list as vl\n"
        "from maipai_body.config import LlmConfig\n"
        "assert LlmConfig().tts_engine == 'piper'\n"
        "vl.voices_for(LlmConfig())\n"
        "bad = [m for m in ('maipai_bot_host.speech.kokoro_tts', 'sherpa_onnx') if m in sys.modules]\n"
        "assert not bad, bad\n"
        "vl.voices_for(LlmConfig(tts_engine='kokoro'))\n"
        "assert 'sherpa_onnx' not in sys.modules\n"
    )
    done = subprocess.run([sys.executable, "-c", code], cwd=HOST, capture_output=True, text=True)
    assert done.returncode == 0, done.stderr


def test_the_voice_list_names_the_engine_voices_without_loading_a_model():
    got = voice_list.voices_for(LlmConfig(tts_engine="kokoro"))
    assert [v["id"] for v in got][:2] == ["af_heart", "af_bella"] and got[0] == {"id": "af_heart", "name": "Heart", "description": "American English, female"}
    assert len(voice_list.voices_for(LlmConfig(tts_engine="kitten"))) == 8
    assert voice_list.voices_for(LlmConfig(tts_url="http://192.0.2.10:9001", tts_engine="kokoro", tts_voices=["amy"]))[0]["id"] == "amy"  # a speech server keeps its own list


def test_the_config_switch_defaults_to_piper_and_finds_the_package_beside_the_stack(tmp_path):
    assert LlmConfig().tts_engine == "piper" and LlmConfig().tts_pack_dir is None
    with pytest.raises(ValueError):
        LlmConfig(tts_engine="festival")
    model = tmp_path / "stack" / "tts" / catalog.TTS_FOLDER / "en.onnx"
    cfg = LlmConfig(tts_model=str(model), tts_engine="kokoro")
    assert cfg.tts_pack_dir == str(catalog.voice_pack_dir(tmp_path / "stack", "kokoro"))
    assert LlmConfig(tts_model=str(model)).tts_pack_dir is None
    assert LlmConfig(tts_model=str(model), tts_engine="kitten", tts_pack_dir="/x/y").tts_pack_dir == "/x/y"


def test_the_pins_are_well_formed_and_piper_stays_the_bundled_voice():
    assert set(catalog.VOICE_PACKS) == set(kokoro_tts.VOICES) == set(catalog.VOICE_PACK_FOLDERS)
    for engine, item in catalog.VOICE_PACKS.items():
        assert len(item.sha256) == 64 and int(item.sha256, 16) >= 0 and item.size > 0
        assert item.url.startswith("https://github.com/k2-fsa/sherpa-onnx/releases/download/tts-models/") and item.url.endswith(".tar.bz2")
        assert item.kind == "archive" and item.license.startswith("Apache-2.0") and item.dest == f"tts-{engine}" and item.source == "github.com"
        assert catalog.VOICE_PACK_LANGUAGES[engine] and catalog.VOICE_PACK_MEMORY_MB[engine] > 0
        assert item.url.rsplit("/", 1)[1] == catalog.VOICE_PACK_FOLDERS[engine] + ".tar.bz2"
    assert (catalog.VOICE_PACKS["kokoro"].size, catalog.VOICE_PACKS["kitten"].size) == (132353410, 31220690)
    for tier in catalog.MODELS:  # default for new installs: unchanged (docs/design/voices.md says why)
        plan = catalog.plan("macos-arm64", tier)
        assert catalog.TEXT_TO_SPEECH in plan and not set(catalog.VOICE_PACKS.values()) & set(plan)
    assert catalog.TEXT_TO_SPEECH.url.endswith("vits-piper-en_US-ljspeech-medium-int8.tar.bz2")


def _tar(files: dict[str, bytes]) -> bytes:
    buf = io.BytesIO()
    with tarfile.open(fileobj=buf, mode="w:bz2") as tar:
        for name, data in files.items():
            info = tarfile.TarInfo(name)
            info.size = len(data)
            tar.addfile(info, io.BytesIO(data))
    return buf.getvalue()


def _installer(tmp_path, monkeypatch, *, stop_first=False):
    folder = catalog.VOICE_PACK_FOLDERS["kokoro"]
    data = _tar({f"{folder}/{n}": b"x" for n in ("model.int8.onnx", "voices.bin", "tokens.txt", "lexicon-us-en.txt")})
    item = catalog.Item("tts-kokoro", "Voice (Kokoro, test)", "https://example.test/k.tar.bz2", hashlib.sha256(data).hexdigest(), len(data), "archive", "tts-kokoro", "Apache-2.0", "example.test")
    monkeypatch.setitem(catalog.VOICE_PACKS, "kokoro", item)
    calls = []

    def download(url, dest, progress, stop):
        calls.append(url)
        if stop_first:
            stop.set()
        if stop.is_set():
            from maipai_bot_host.brain_setup.installer import Stopped

            raise Stopped()
        dest.write_bytes(data)
        progress(len(data))

    stack = tmp_path / "stack"
    stack.mkdir(parents=True)
    return Installer(stack, platform_id="linux-x64", downloader=download, free_disk=lambda p: 10**12, memory=lambda: 16000, speech_runtime=lambda: True), calls, item


def test_a_voice_downloads_only_when_asked_and_lands_where_the_engine_looks(tmp_path, monkeypatch):
    installer, calls, item = _installer(tmp_path, monkeypatch)
    overview = {o["engine"]: o for o in installer.voice_pack_overview()}
    assert overview["kokoro"]["installed"] is False and overview["kokoro"]["download_bytes"] == item.size and overview["kokoro"]["license"] == "Apache-2.0"
    assert not calls and installer.state()["state"] == "idle"  # looking downloads nothing
    assert installer.add_voice_pack("kokoro", wait=True)["ok"]
    assert calls == [item.url] and installer.voice_pack_present("kokoro") and installer.voice_state()["state"] == "ready"
    assert installer.state()["state"] == "idle"  # the stack install page is not disturbed
    assert (catalog.voice_pack_dir(installer.folder, "kokoro") / "tokens.txt").is_file()
    assert not (installer.folder / "partial").exists()
    assert not installer.add_voice_pack("kokoro")["ok"] and len(calls) == 1  # already there
    assert "Pick Kokoro or Kitten" in installer.add_voice_pack("piper")["error"]


def test_stop_ends_the_voice_download_and_a_wrong_checksum_installs_nothing(tmp_path, monkeypatch):
    installer, _, _ = _installer(tmp_path, monkeypatch, stop_first=True)
    assert installer.add_voice_pack("kokoro", wait=True)["ok"]
    assert installer.voice_state()["state"] == "stopped" and not installer.voice_pack_present("kokoro") and not (installer.folder / "partial").exists()
    installer, _, item = _installer(tmp_path / "second", monkeypatch)
    monkeypatch.setitem(catalog.VOICE_PACKS, "kokoro", catalog.Item(**{**item.__dict__, "sha256": "0" * 64}))
    installer.add_voice_pack("kokoro", wait=True)
    state = installer.voice_state()
    assert state["state"] == "failed" and "checksum" in state["message"] and not installer.voice_pack_present("kokoro")


def test_too_little_disk_refuses_before_downloading(tmp_path, monkeypatch):
    installer, calls, _ = _installer(tmp_path, monkeypatch)
    installer._free_disk = lambda p: 1000
    result = installer.add_voice_pack("kokoro")
    assert result["ok"] is False and "not enough free disk space" in result["error"] and not calls


def test_the_measurement_script_help_runs_without_a_model():
    done = subprocess.run([sys.executable, str(HOST / "scripts" / "measure_voices.py"), "--help"], capture_output=True, text=True)
    assert done.returncode == 0 and "kokoro" in done.stdout
    json.dumps(kokoro_tts.voice_entries("kokoro"))
