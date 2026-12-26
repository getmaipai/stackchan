# ruff: noqa: E501
"""The Voice page's list rows, routes and test sentence (a fake synthesizer, a fake robot link and a fake downloader, no network)."""

from __future__ import annotations

import base64
import hashlib
import io
import json
import tarfile
import threading
import wave
from pathlib import Path
from types import SimpleNamespace

import numpy as np
from maipai_bot_host.brain_setup import catalog
from maipai_bot_host.brain_setup.voice_install import VoiceInstaller
from maipai_bot_host.speech.engines import SpokenSegment
from maipai_bot_host.voice_picker import VoicePicker

DEFAULT = "en_US-ljspeech-medium"


def _archive(stem: str, *, with_espeak: bool = True, skip: str = "") -> bytes:
    top = f"vits-piper-{stem}-int8/"
    files = {top + f"{stem}.onnx": b"model", top + f"{stem}.onnx.json": b"{}", top + "tokens.txt": b"_ 0\n", top + "MODEL_CARD": b"* License: CC0\n"}
    if with_espeak:
        files[top + "espeak-ng-data/voices"] = b"v"
    out = io.BytesIO()
    with tarfile.open(fileobj=out, mode="w:bz2") as tar:
        for name, data in files.items():
            if skip and name.endswith(skip):
                continue
            info = tarfile.TarInfo(name)
            info.size = len(data)
            tar.addfile(info, io.BytesIO(data))
    return out.getvalue()


def _item(stem: str, data: bytes, license: str = "CC0") -> catalog.Item:
    return catalog.Item(stem, "Piper voice " + stem, "https://example.invalid/" + stem, hashlib.sha256(data).hexdigest(), len(data), "archive", "tts-voices", license, "example.invalid")


class _Net:
    """A downloader that serves the given bytes and counts its calls."""

    def __init__(self, data: bytes) -> None:
        self.data, self.calls = data, 0
        self.gate: threading.Event | None = None

    def __call__(self, url, dest, progress, stop):
        self.calls += 1
        if self.gate is not None:
            self.gate.wait(5)
            if stop.is_set():
                from maipai_bot_host.brain_setup.installer import Stopped

                raise Stopped()
        dest.write_bytes(self.data)
        progress(len(self.data))


def _folder(tmp_path: Path) -> Path:
    folder = tmp_path / "tts"
    (folder / "espeak-ng-data").mkdir(parents=True)
    (folder / f"{DEFAULT}.onnx").write_bytes(b"x")
    (folder / "tokens.txt").write_text("_ 0\n")
    return folder


def _installer(folder: Path, data: bytes, stem="en_US-joe-medium", disk=10**12):
    net = _Net(data)
    item = _item(stem, data)
    return VoiceInstaller(lambda: folder, downloader=net, free_disk=lambda _f: disk, voices={stem: item}), net


# ---- the list rows -------------------------------------------------------------------------------------------------------
def _picker(folder, *, link=None, clock=None, data=None, tts_url=None):
    installer, net = _installer(folder, data or _archive("en_US-joe-medium"))
    llm = SimpleNamespace(tts_url=tts_url, tts_model=str(folder / f"{DEFAULT}.onnx"), tts_voices_dir=None, tts_voices=[])
    return VoicePicker(llm=lambda: llm, voice_link=lambda: link, installer=installer, clock=clock or (lambda: 100.0)), net


def test_nothing_downloads_until_a_click(tmp_path) -> None:
    folder = _folder(tmp_path)
    installer, net = _installer(folder, _archive("en_US-joe-medium"))
    picker = VoicePicker(llm=lambda: SimpleNamespace(tts_url=None, tts_model=str(folder / f"{DEFAULT}.onnx"), tts_voices_dir=None), voice_link=lambda: None, installer=installer)
    for _ in range(3):
        picker.view()
    assert net.calls == 0 and installer.state()["state"] == "idle"


# ---- the test sentence ---------------------------------------------------------------------------------------------------
class _Link:
    def __init__(self, why="", device="aa:01"):
        self.why, self.device, self.said, self.wavs = why, device, [], []

    def reaction_state(self, unit=None):
        return (None if self.why == "not_connected" else (unit or self.device)), self.why

    def say_text(self, text, device=None, voice=None):
        self.said.append((text, device, voice))
        return True

    def voice_sample_wav(self, text, voice, unit, seconds):
        self.wavs.append((text, voice, unit, seconds))
        return b"RIFFfake"


def test_an_offline_robot_gets_a_wav_for_the_browser(tmp_path) -> None:
    link = _Link("not_connected")
    picker, _ = _picker(_folder(tmp_path), link=link)
    status, out = picker.test({"voice": DEFAULT, "text": "Hello."})
    assert status == 409 and out["error"] == "The robot is not connected. Connect it, then try again."
    assert base64.b64decode(out["preview"]["wav_b64"]) == b"RIFFfake" and link.wavs == [("Hello.", DEFAULT, None, 5.0)] and not link.said


def test_no_link_at_all_is_not_connected_with_no_preview(tmp_path) -> None:
    picker, _ = _picker(_folder(tmp_path), link=None)
    status, out = picker.test({})
    assert status == 409 and out["code"] == "not_connected" and "preview" not in out


# ---- the host side of the test sentence -----------------------------------------------------------------------------------
def _bridge(**over):
    from maipai_body.bodies.stackchan.turn import StackChanTurnBridge as StackChanVoice

    base = dict(
        server=SimpleNamespace(_sessions={"aa:01": object()}), _tasks={}, _states={}, _reaction_units=set(), muted_reason=lambda: None,
        _tts_engine=None, _unit_pitch=lambda d: 0.0, _unit_speed=lambda d: 1.0,
    )
    base.update(over)
    return StackChanVoice, SimpleNamespace(**base)


def test_reaction_state_names_why_a_line_cannot_play() -> None:
    cls, me = _bridge()
    assert cls.reaction_state(me, "aa:01") == ("aa:01", "") and cls.reaction_state(me) == ("aa:01", "")
    assert cls.reaction_state(me, "zz:99") == (None, "not_connected")
    me._states["aa:01"] = "speaking"
    assert cls.reaction_state(me, "aa:01") == ("aa:01", "busy")
    me._states.clear()
    me.muted_reason = lambda: "quiet"
    assert cls.reaction_state(me, "aa:01") == ("aa:01", "muted")
    me.server._sessions = {}
    assert cls.reaction_state(me) == (None, "not_connected")


class _FakePiper:
    def __init__(self):
        self.asked = []

    def synthesize_voice(self, text, voice):
        self.asked.append((text, voice))
        yield SpokenSegment(text=text, samples=np.full(22050 * 8, 0.1, dtype=np.float32), sample_rate=22050)  # eight seconds


def test_the_browser_sample_uses_the_chosen_voice_and_is_at_most_five_seconds() -> None:
    engine = _FakePiper()
    cls, me = _bridge(_tts_engine=lambda: engine)
    wav = cls.voice_sample_wav(me, "Hello there.", "en_US-joe-medium", "aa:01", 5.0)
    assert engine.asked == [("Hello there.", "en_US-joe-medium")]
    with wave.open(io.BytesIO(wav)) as w:
        assert w.getnchannels() == 1 and w.getsampwidth() == 2 and w.getframerate() == 22050 and w.getnframes() == 5 * 22050
    assert _bridge()[0].voice_sample_wav(_bridge()[1], "Hi.", "", None) is None  # no built-in engine: nothing to play


# ---- the routes ----------------------------------------------------------------------------------------------------------
def _backend(tmp_path, monkeypatch, link):
    from maipai_body.settings_page import SettingsBackend

    folder = _folder(tmp_path)
    toml = tmp_path / "robot.toml"
    toml.write_text(f'brain = "llm"\n[llm]\nurl = "http://127.0.0.1:8081"\nmodel = "m"\ntts_model = "{folder / (DEFAULT + ".onnx")}"\n', encoding="utf-8")
    backend = SettingsBackend(devices=lambda: {})
    backend.brain_setup = SimpleNamespace(config_path=toml)
    backend.pair_exchange = link
    installer, net = _installer(folder, _archive("en_US-joe-medium"))
    backend.voice_picker.installer = installer
    return backend, folder, net


def test_the_routes_are_for_the_local_administrator_only(tmp_path, monkeypatch) -> None:
    backend, _, net = _backend(tmp_path, monkeypatch, _Link())
    assert backend.route_get("/api/stackchan/voices", "en", False)[0] == 403
    for path in ("/api/stackchan/voices/download", "/api/stackchan/voices/stop", "/api/stackchan/voice/test"):
        assert backend.route_post(path, {"id": "en_US-joe-medium"}, False)[0] == 403
    assert net.calls == 0


def test_the_routes_list_download_and_test(tmp_path, monkeypatch) -> None:
    link = _Link()
    backend, folder, net = _backend(tmp_path, monkeypatch, link)
    status, _, payload = backend.route_get("/api/stackchan/voices", "en", True)
    view = json.loads(payload)
    assert status == 200 and view["kind"] == "built_in" and view["default"] == DEFAULT and net.calls == 0
    assert backend.route_post("/api/stackchan/voices/download", {"id": "nope"}, True)[0] == 400
    assert backend.route_post("/api/stackchan/voices/download", {"id": "en_US-joe-medium"}, True) == (200, {"ok": True})
    backend.voice_picker.installer._thread.join(5)
    assert json.loads(backend.route_get("/api/stackchan/voices", "en", True)[2])["download"]["state"] == "ready" and (folder / "en_US-joe-medium.onnx").is_file()
    status, out = backend.route_post("/api/stackchan/voice/test", {"voice": "en_US-joe-medium"}, True)
    assert status == 200 and link.said[0][2] == "en_US-joe-medium"
    assert backend.route_post("/api/stackchan/voices/stop", {}, True) == (200, {"ok": True})


def _shared_voice_js() -> str:
    """The shared Voice frame (commons settings_ui/p_voice.py) as this robot's page draws it: the list and the wake word maker."""
    from maipai_bot_host import settings_ui

    return settings_ui.shared("voice")[0].JS.replace("__API__", "/api/stackchan")


# ---- the page ------------------------------------------------------------------------------------------------------------
def _asked() -> list[str]:
    import re


    shared = _shared_voice_js()
    block = shared[shared.index("async function voiceList") : shared.index("function wakeMakerView")]
    return sorted(set(re.findall(r"\bT\('((?:[^'\\]|\\.)+)'\)", block)) - {"net_error"})


def test_the_page_lists_radio_rows_with_test_play_and_download_buttons() -> None:
    from maipai_body import settings_ui_p_voice

    js = settings_ui_p_voice.JS + _shared_voice_js()
    for needle in ("type:'radio'", "/api/stackchan/voices", "/api/stackchan/voices/download", "/api/stackchan/voices/stop", "/api/stackchan/voice/test", "T('Test voice')", "T('Play')", "T('In use')", "T('Download {size}')", "vpplay", "vptest", "'audio'"):
        assert needle in js, needle
    assert "Short built-in phrases such as connection messages keep the original voice." in js
    assert "Preview" not in js  # the old single Preview button is gone


def test_every_new_sentence_is_translated_in_all_thirteen_languages() -> None:
    from maipai_bot_host import i18n, i18n_tier1
    from maipai_bot_host.brain_setup.voice_install import MESSAGES as install_messages

    sentences = set(_asked()) | set(install_messages.values())
    assert len(sentences) > 20
    for code in i18n.SUPPORTED:
        for text in sentences:
            assert text in i18n.CATALOG[code], (code, text)
    for code in i18n_tier1.CODES:
        drafted = i18n_tier1.load(code)
        for text in sentences:
            assert drafted.get(text), (code, text)
            assert "\u2014" not in drafted[text]
    for text in sentences:
        assert "\u2014" not in text


def test_the_keep_voice_line_is_in_the_user_docs() -> None:
    from pathlib import Path

    docs = Path(__file__).resolve().parents[2] / "docs" / "user"
    hits = [p for p in docs.glob("*.md") if "keep the original voice" in p.read_text(encoding="utf-8")]
    assert hits, "say the one-character-voice rule on a docs/user page"
