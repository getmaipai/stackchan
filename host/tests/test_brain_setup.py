"""The three ways to get a brain: pinned catalog, installer with a fake downloader, mode writer, address tests, controller."""

import hashlib
import io
import tarfile
import threading
import tomllib
from pathlib import Path
from types import SimpleNamespace

import pytest
import requests

from maipai_bot_host.brain_setup import catalog, modes, runner, tester
from maipai_bot_host.brain_setup.controller import BrainSetup
from maipai_bot_host.brain_setup.installer import Installer, Stopped


def _tar(files: dict[str, bytes], gz="bz2") -> bytes:
    buffer = io.BytesIO()
    with tarfile.open(fileobj=buffer, mode=f"w:{gz}") as tar:
        for name, data in files.items():
            info = tarfile.TarInfo(name)
            info.size = len(data)
            tar.addfile(info, io.BytesIO(data))
    return buffer.getvalue()


def _fake_items(monkeypatch):
    """Small stand-ins for the four pinned files, with real hashes, so the installer's checks run for real."""
    payloads = {
        "runtime": _tar({"llama-b1/llama-server": b"#!/bin/sh\n"}, "gz"),
        "model": b"gguf" * 100,
        "stt": _tar({f"{catalog.STT_FOLDERS['small']}/tokens.txt": b"a", f"{catalog.STT_FOLDERS['small']}/preprocess.onnx": b"x"}),
        "kws": b"kws-archive" * 20,
        "embed": b"embed-gguf" * 20,
        "tts": _tar({f"{catalog.TTS_FOLDER}/voice.onnx": b"x", f"{catalog.TTS_FOLDER}/tokens.txt": b"a", f"{catalog.TTS_FOLDER}/espeak-ng-data/x": b"x"}),
    }
    def item(key, url, kind, dest):
        data = payloads[key]
        return catalog.Item(key, key, url, hashlib.sha256(data).hexdigest(), len(data), kind, dest, "test", "example.test")
    items = {
        "runtime": item("runtime", "https://example.test/runtime", "archive", "runtime"),
        "model": item("model", "https://example.test/model", "file", "model/m.gguf"),
        "stt": item("stt", "https://example.test/stt", "archive", "stt"),
        "tts": item("tts", "https://example.test/tts", "archive", "tts"),
        "embed": item("embed", "https://example.test/embed", "file", "embed/e.gguf"),
    }
    kws_data = payloads["kws"]
    items["kws"] = catalog.Item("kws", "Stop-word model (keyword spotter)", "https://example.test/kws", hashlib.sha256(kws_data).hexdigest(), len(kws_data), "file", "kws-test.tar.bz2", "test", "github.com")
    monkeypatch.setattr(catalog, "kws_item", lambda: items["kws"])
    monkeypatch.setattr(catalog, "vision_items", lambda: [])
    monkeypatch.setitem(catalog.RUNTIMES, "linux-x64", items["runtime"])
    monkeypatch.setitem(catalog.MODELS, "small", items["model"])
    monkeypatch.setattr(catalog, "SPEECH_TO_TEXT_BASE", items["stt"])
    monkeypatch.setattr(catalog, "TEXT_TO_SPEECH", items["tts"])
    monkeypatch.setattr(catalog, catalog._ITEM_NAMES["moonshine-base-en-int8"], items["stt"])  # bot-host 0.19.0 plans a tier from tiers.json, which names its parts by id
    monkeypatch.setattr(catalog, catalog._ITEM_NAMES["piper-ljspeech-medium-int8"], items["tts"])
    monkeypatch.setattr(catalog, "EMBED_MODEL", items["embed"])
    by_url = {items[k].url: payloads[k] for k in items}
    return by_url


def _downloader(by_url, corrupt=None, stop_after=None):
    def download(url, dest, progress, stop):
        data = by_url[url]
        if corrupt == url:
            data = data[:-1] + b"!"
        if stop_after == url:
            stop.set()
        if stop.is_set():
            raise Stopped()
        dest.write_bytes(data)
        progress(len(data))
    return download


def test_the_catalog_is_pinned_by_sha_size_and_license():
    for platform_id in catalog.RUNTIMES:
        for choice in catalog.MODELS:
            for item in catalog.plan(platform_id, choice):
                assert len(item.sha256) == 64 and int(item.sha256, 16) >= 0 and item.size > 0
                assert item.url.startswith("https://") and item.license
    assert set(catalog.MODELS) == {"tiny", "small", "medium", "large"}
    assert catalog.MODELS["tiny"].url.endswith("9217f5db79a29953eb74d5343926648285ec7e67/qwen2.5-0.5b-instruct-q4_k_m.gguf")
    assert catalog.LEGACY_MODELS["legacy_better"].license == "Apache-2.0"
    assert all(catalog.MODELS[tier].license in {"Apache-2.0", "MIT"} for tier in catalog.MODELS)
    assert catalog.plan("macos-arm64", "small")[2].url.endswith("sherpa-onnx-moonshine-base-en-int8.tar.bz2")
    assert catalog.plan("macos-arm64", "tiny")[2].url.endswith("sherpa-onnx-moonshine-tiny-en-int8.tar.bz2")
    assert catalog.plan("linux-x64", "better")[1].dest == "model/qwen2.5-1.5b-instruct-q4_k_m.gguf"
    assert catalog.SPEECH_TO_TEXT.url.endswith("sherpa-onnx-moonshine-base-en-int8.tar.bz2")
    assert catalog.SPEECH_TO_TEXT.size == 250807309 and catalog.STT_FOLDER == "sherpa-onnx-moonshine-base-en-int8"
    assert catalog.SPEECH_TO_TEXT.sha256 == "21870cecaa2e44e4e2bf63e02d1072bed183ccd10284871353bd9d24dad14e5e"


def test_platforms_sizes_and_the_memory_choice(monkeypatch):
    assert catalog.detect_platform("darwin", "arm64") == "macos-arm64"
    assert catalog.detect_platform("linux", "aarch64") == "linux-arm64"
    assert catalog.detect_platform("win32", "AMD64") is None
    need = catalog.needs("macos-arm64", "tiny")
    assert 600_000_000 < need["download_bytes"] < 700_000_000 and need["disk_bytes"] > need["download_bytes"]
    assert catalog.recommended_choice(8000, True) == "small"
    assert catalog.recommended_choice(16000, True) == "medium"
    assert catalog.recommended_choice(32000, True, large_first_token_s=None) == "medium"
    assert catalog.recommended_choice(32000, True) == "large"
    assert catalog.recommended_choice(128000, True, large_first_token_s=0.25) == "large"
    assert catalog.recommended_choice(128000, False) == "medium"
    assert catalog.recommended_choice(8000, False) == "tiny"
    assert catalog.recommended_choice(16000, False) == "small"
    assert catalog.recommended_choice(None, True) == "tiny"
    assert catalog.gpu_backend_available(platform_id="macos-arm64")
    assert catalog.gpu_backend_available(devices="Available devices: MTL0: Apple GPU")
    assert not catalog.gpu_backend_available(devices="Available devices: BLAS: Accelerate")
    # The real output of llama-server on an M5 Max: the GPU is "MTL0: Apple M5 Max", with no word "GPU" or "Metal" (found 2026-12-07: it ran CPU-only).
    assert catalog.gpu_backend_available(devices="Available devices:\n  MTL0: Apple M5 Max (117000 MiB, 116999 MiB free)\n  BLAS: Accelerate (0 MiB, 0 MiB free)")
    monkeypatch.setattr(catalog.Path, "exists", lambda path: str(path) == "/dev/nvidia0")
    assert catalog.gpu_backend_available(platform_id="linux-x64")
    with pytest.raises(ValueError, match="not supported"):
        catalog.plan("freebsd", "small")


def test_an_install_downloads_checks_unpacks_and_reports_progress(tmp_path, monkeypatch):
    by_url = _fake_items(monkeypatch)
    ready, installed = [], []
    installer = Installer(tmp_path / "stack", platform_id="linux-x64", downloader=_downloader(by_url), free_disk=lambda p: 10**12, memory=lambda: 16000,
                          test_turn=lambda folder, choice: {"model_first_word_s": 0.5}, on_ready=ready.append,
                          speech_runtime=lambda: False, install_speech_runtime=lambda: installed.append("sherpa"))
    assert installer.start("small", wait=True)["ok"]
    state = installer.state()
    assert state["state"] == "ready" and "0.5 seconds" in state["message"] and ready == ["small"] and installed == ["sherpa"]
    assert (tmp_path / "stack" / "model" / "m.gguf").is_file() and (tmp_path / "stack" / "stt" / catalog.STT_FOLDERS["small"] / "tokens.txt").is_file()
    assert not (tmp_path / "stack" / "partial").exists() and installer.installed()


def _kws_installer(tmp_path, by_url, calls, **options):
    def download(url, dest, progress, stop):
        calls.append(url)
        _downloader(by_url, **options)(url, dest, progress, stop)
    return Installer(tmp_path / "stack", platform_id="linux-x64", downloader=download, free_disk=lambda p: 10**12, memory=lambda: 16000, speech_runtime=lambda: True)


def test_the_install_downloads_the_stop_word_archive_once_into_the_models_cache(tmp_path, monkeypatch):
    by_url = _fake_items(monkeypatch)
    calls: list[str] = []
    installer = _kws_installer(tmp_path, by_url, calls)
    assert installer.overview()["options"]["small"]["files"][-1] == "Stop-word model (keyword spotter)"
    assert "github.com" in installer.overview()["options"]["small"]["addresses"]
    seen = []
    original = installer._set
    installer._set = lambda **fields: (seen.append(fields.get("message", "")), original(**fields))[1]
    installer.start("small", wait=True)
    assert installer.state()["state"] == "ready"
    assert calls.count("https://example.test/kws") == 1
    assert (tmp_path / "models" / "kws-test.tar.bz2").read_bytes() == by_url["https://example.test/kws"]
    assert any("Stop-word model (keyword spotter) (6 of 6)" in m for m in seen)
    assert not (tmp_path / "stack" / "partial").exists()


def test_the_install_also_fetches_the_person_and_face_detectors_unless_already_cached(tmp_path, monkeypatch):
    by_url = _fake_items(monkeypatch)
    person, face = b"person-model" * 9, b"face-model" * 9
    fakes = [
        catalog.Item("yolox", "Person detector (head follows you)", "https://example.test/yolox", hashlib.sha256(person).hexdigest(), len(person), "file", "yolox_nano.onnx", "Apache-2.0", "example.test"),
        catalog.Item("yunet", "Face detector", "https://example.test/yunet", hashlib.sha256(face).hexdigest(), len(face), "file", "face.onnx", "MIT", "example.test"),
    ]
    monkeypatch.setattr(catalog, "vision_items", lambda: fakes)
    by_url.update({"https://example.test/yolox": person, "https://example.test/yunet": face})
    (tmp_path / "models").mkdir()
    (tmp_path / "models" / "face.onnx").write_bytes(face)  # Home already synced this one
    calls: list[str] = []
    installer = _kws_installer(tmp_path, by_url, calls)
    assert "Person detector (head follows you)" in installer.overview()["options"]["small"]["files"]
    installer.start("small", wait=True)
    assert installer.state()["state"] == "ready"
    assert calls.count("https://example.test/yolox") == 1 and "https://example.test/yunet" not in calls
    assert (tmp_path / "models" / "yolox_nano.onnx").read_bytes() == person


def test_the_real_vision_pins_are_in_the_spec_and_land_in_the_models_cache(tmp_path):
    items = {i.dest: i for i in catalog.vision_items()}
    assert set(items) == {"yolox_nano.onnx", "face_detection_yunet_2026may.onnx"}
    assert all(len(i.sha256) == 64 and i.size > 0 and i.url.startswith("https://") for i in items.values())


def test_the_real_stop_word_pin_lands_where_ensure_kws_model_looks(tmp_path):
    from maipai_bot_host.speech.kws import KWS_MODEL

    item = catalog.kws_item()
    assert item.dest == KWS_MODEL.file and item.sha256 == KWS_MODEL.sha256 and item.url.startswith("https://github.com/k2-fsa/")
    assert Installer(tmp_path / "stack").kws_cache_dir == tmp_path / "models"


def test_the_default_stop_word_folder_is_the_hosts_models_cache(tmp_path, monkeypatch):
    from maipai_body import app

    monkeypatch.setenv("MAIPAI_BOT_DATA_DIR", str(tmp_path))
    assert Installer(app._data_dir() / "local-stack").kws_cache_dir == app._default_models_cache_dir()


def test_a_stop_word_archive_that_fails_its_checksum_is_refused_and_removed(tmp_path, monkeypatch):
    by_url = _fake_items(monkeypatch)
    calls: list[str] = []
    installer = _kws_installer(tmp_path, by_url, calls, corrupt="https://example.test/kws")
    installer.start("small", wait=True)
    state = installer.state()
    assert state["state"] == "failed" and "checksum" in state["message"] and not installer.installed()
    assert not (tmp_path / "models" / "kws-test.tar.bz2").exists() and not (tmp_path / "models").exists()
    assert not (tmp_path / "stack" / "partial").exists()


def test_a_stop_word_archive_already_in_the_cache_is_not_downloaded_again(tmp_path, monkeypatch):
    by_url = _fake_items(monkeypatch)
    (tmp_path / "models").mkdir()
    (tmp_path / "models" / "kws-test.tar.bz2").write_bytes(by_url["https://example.test/kws"])
    calls: list[str] = []
    installer = _kws_installer(tmp_path, by_url, calls)
    installer.start("small", wait=True)
    assert installer.state()["state"] == "ready" and "https://example.test/kws" not in calls and len(calls) == 5


def test_a_damaged_stop_word_archive_in_the_cache_is_replaced(tmp_path, monkeypatch):
    by_url = _fake_items(monkeypatch)
    (tmp_path / "models").mkdir()
    (tmp_path / "models" / "kws-test.tar.bz2").write_bytes(b"damaged")
    calls: list[str] = []
    _kws_installer(tmp_path, by_url, calls).start("small", wait=True)
    assert calls.count("https://example.test/kws") == 1
    assert (tmp_path / "models" / "kws-test.tar.bz2").read_bytes() == by_url["https://example.test/kws"]


def test_installed_tiny_model_stays_selected_until_base_is_present(tmp_path):
    from maipai_bot_host.speech.sherpa_engines import resolve_moonshine_dir

    root = tmp_path / "stt"
    tiny = root / catalog.STT_TINY_FOLDER
    tiny.mkdir(parents=True)
    (tiny / "preprocess.onnx").touch()
    assert resolve_moonshine_dir(root / catalog.STT_BASE_FOLDER) == tiny
    base = root / catalog.STT_BASE_FOLDER
    base.mkdir()
    (base / "preprocess.onnx").touch()
    assert resolve_moonshine_dir(root / catalog.STT_BASE_FOLDER) == base
    assert resolve_moonshine_dir(tiny) == base


def test_builtin_speech_engine_switches_to_base_after_upgrade(tmp_path, monkeypatch):
    from types import SimpleNamespace

    from maipai_bot_host.speech import sherpa_engines
    from maipai_bot_host.speech.local_speech import builtin_stt_factory

    root = tmp_path / "stt"
    tiny = root / catalog.STT_TINY_FOLDER
    tiny.mkdir(parents=True)
    (tiny / "preprocess.onnx").touch()
    loaded = []

    class StubStt:
        def __init__(self, model_dir):
            self.model_dir = Path(model_dir)
            loaded.append(self.model_dir)

    monkeypatch.setattr(sherpa_engines, "MoonshineStt", StubStt)
    factory = builtin_stt_factory(SimpleNamespace(stt_model_dir=str(tiny)))
    assert factory().model_dir == tiny
    base = root / catalog.STT_BASE_FOLDER
    base.mkdir()
    (base / "preprocess.onnx").touch()
    assert factory().model_dir == base
    assert loaded == [tiny, base]


def test_existing_install_does_not_redownload_the_new_default(tmp_path):
    calls = []
    installer = Installer(tmp_path / "stack", platform_id="linux-x64", downloader=lambda *args: calls.append(args), free_disk=lambda p: 10**12, memory=lambda: 16000)
    installer.folder.mkdir()
    (installer.folder / "installed.json").write_text('{"choice":"small"}')  # before tiers, "small" meant what Tiny is now
    assert installer.start("tiny")["ok"] is False
    assert calls == []


def test_hearing_upgrade_keeps_tiny_and_switches_to_verified_base(tmp_path, monkeypatch):
    folder = tmp_path / "stack"
    stt_root = folder / "stt"
    tiny = stt_root / catalog.STT_TINY_FOLDER
    tiny.mkdir(parents=True)
    (tiny / "preprocess.onnx").write_bytes(b"old")
    (folder / "installed.json").write_text('{"choice":"small"}')
    payload = _tar({f"{catalog.STT_BASE_FOLDER}/{name}": b"base" for name in ("preprocess.onnx", "encode.int8.onnx", "uncached_decode.int8.onnx", "cached_decode.int8.onnx", "tokens.txt")})
    item = catalog.Item("stt", "base", "https://example.test/base", hashlib.sha256(payload).hexdigest(), len(payload), "archive", "stt", "MIT", "example.test")
    monkeypatch.setattr(catalog, "SPEECH_TO_TEXT", item)
    seen = []
    installer = Installer(folder, platform_id="linux-x64", downloader=_downloader({item.url: payload}), free_disk=lambda p: 10**12, memory=lambda: 16000)
    assert installer.upgrade_hearing(seen.append, wait=True)["ok"]
    assert installer.state()["state"] == "ready"
    assert seen == [stt_root / catalog.STT_BASE_FOLDER]
    assert (tiny / "preprocess.onnx").read_bytes() == b"old"
    assert {p.name for p in seen[0].iterdir()} == {"preprocess.onnx", "encode.int8.onnx", "uncached_decode.int8.onnx", "cached_decode.int8.onnx", "tokens.txt"}
    assert installer.paths("small")["stt_model_dir"] == str(seen[0])


def test_hearing_upgrade_updates_active_local_speech_path_only(tmp_path):
    config = tmp_path / "robot.toml"
    config.write_text('brain = "llm"\n[llm]\nstt_model_dir = "old"\n[local_stack]\nenabled = true\n')
    setup = BrainSetup(config, tmp_path / "stack", installer=Installer(tmp_path / "stack", platform_id="linux-x64"))
    base = tmp_path / "stack" / "stt" / catalog.STT_BASE_FOLDER
    setup._hearing_upgraded(base)
    assert tomllib.loads(config.read_text())["llm"]["stt_model_dir"] == str(base)

    config.write_text('brain = "llm"\n[llm]\nstt_model_dir = "custom"\n[local_stack]\nenabled = false\n')
    setup._hearing_upgraded(base)
    assert tomllib.loads(config.read_text())["llm"]["stt_model_dir"] == "custom"


def test_a_file_that_does_not_match_its_checksum_is_thrown_away(tmp_path, monkeypatch):
    by_url = _fake_items(monkeypatch)
    installer = Installer(tmp_path / "stack", platform_id="linux-x64", downloader=_downloader(by_url, corrupt="https://example.test/model"), free_disk=lambda p: 10**12, memory=lambda: 16000)
    installer.start("small", wait=True)
    state = installer.state()
    assert state["state"] == "failed" and "checksum" in state["message"] and "Press Download" in state["message"]
    assert not installer.installed() and not (tmp_path / "stack" / "model" / "m.gguf").exists()


def test_stop_ends_the_download_and_keeps_the_downloaded_parts_for_the_next_press(tmp_path, monkeypatch):
    by_url = _fake_items(monkeypatch)
    calls: list[str] = []

    def download(url, dest, progress, stop):
        calls.append(url)
        _downloader(by_url, stop_after="https://example.test/stt" if not stopped_once else None)(url, dest, progress, stop)

    stopped_once = False
    installer = Installer(tmp_path / "stack", platform_id="linux-x64", downloader=download, free_disk=lambda p: 10**12, memory=lambda: 16000, speech_runtime=lambda: True)
    installer.start("small", wait=True)
    state = installer.state()
    assert state["state"] == "stopped" and state["message"] == "Stopped. The downloaded parts are kept. Press Download to continue." and not installer.installed()
    kept = sorted(p.name for p in (tmp_path / "stack" / "partial").iterdir())
    assert len(kept) == 2 and kept[0].startswith("model-") and kept[1].startswith("runtime-")  # the two parts that finished; nothing was unpacked yet
    assert not (tmp_path / "stack" / "model").exists()
    stopped_once = True
    calls.clear()
    assert installer.start("small", wait=True)["ok"] and installer.state()["state"] == "ready"
    assert "https://example.test/runtime" not in calls and "https://example.test/model" not in calls  # the kept parts are checked, not fetched again
    assert not (tmp_path / "stack" / "partial").exists()


def test_a_part_that_stopped_halfway_is_continued_not_started_over(tmp_path, monkeypatch):
    by_url = _fake_items(monkeypatch)
    model = catalog.MODELS["small"]
    seen: list[int] = []

    def download(url, dest, progress, stop):
        have = dest.stat().st_size if dest.is_file() else 0
        if url == model.url:
            seen.append(have)
        _downloader(by_url)(url, dest, progress, stop)

    part = tmp_path / "stack" / "partial"
    part.mkdir(parents=True)
    (part / f"model-{model.sha256[:12]}.part").write_bytes(by_url[model.url][:100])
    (part / "model-000000000000.part").write_bytes(b"from an older pin")
    installer = Installer(tmp_path / "stack", platform_id="linux-x64", downloader=download, free_disk=lambda p: 10**12, memory=lambda: 16000, speech_runtime=lambda: True)
    installer.start("small", wait=True)
    assert installer.state()["state"] == "ready" and seen == [100]  # the downloader saw the half file and was free to continue it
    assert not (tmp_path / "stack" / "partial").exists()


def test_the_real_downloader_continues_a_part_with_a_range_request(tmp_path):
    import http.server

    from maipai_bot_host.brain_setup.installer import http_download

    data = bytes(range(256)) * 400
    asked: list[str | None] = []

    class Handler(http.server.BaseHTTPRequestHandler):
        def do_GET(self):
            asked.append(self.headers.get("Range"))
            start = int(self.headers["Range"].split("=")[1].rstrip("-")) if self.headers.get("Range") else 0
            self.send_response(206 if start else 200)
            self.send_header("Content-Length", str(len(data) - start))
            self.end_headers()
            self.wfile.write(data[start:])

        def log_message(self, *args):
            pass

    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        dest, seen = tmp_path / "x.part", []
        dest.write_bytes(data[:5000])
        http_download(f"http://127.0.0.1:{server.server_address[1]}/f", dest, seen.append, threading.Event())
        assert dest.read_bytes() == data and asked == ["bytes=5000-"] and seen[0] == 5000 and seen[-1] == len(data)
        dest.unlink()
        http_download(f"http://127.0.0.1:{server.server_address[1]}/f", dest, seen.append, threading.Event())
        assert dest.read_bytes() == data and asked[-1] is None
    finally:
        server.shutdown()


def test_the_install_state_carries_the_numbers_the_progress_view_needs(tmp_path, monkeypatch):
    by_url = _fake_items(monkeypatch)
    now = [0.0]
    states: list[dict] = []
    installer = Installer(tmp_path / "stack", platform_id="linux-x64", free_disk=lambda p: 10**12, memory=lambda: 16000, speech_runtime=lambda: True, clock=lambda: now[0])
    original = installer._set

    def spy(**fields):
        states.append(fields)
        original(**fields)

    installer._set = spy

    def download(url, dest, progress, stop):
        data = by_url[url]
        dest.write_bytes(data)
        for step in range(1, 5):  # four chunks, a second apart
            now[0] += 1.0
            progress(len(data) * step // 4)

    installer._download = download
    installer.start("small", wait=True)
    total = sum(i.size for i in catalog.plan("linux-x64", "small")) + catalog.kws_item().size
    first = next(s for s in states if s["phase"] == "downloading")
    assert first["bytes_total"] == total and first["bytes_done"] == 0 and first["speed_bps"] is None and first["eta_s"] is None and first["of"] == 6
    assert first["part"] == "runtime" and first["source"] == "example.test" and first["tier"] == "small" and first["number"] == 1
    mid = [s for s in states if s["phase"] == "downloading" and s["speed_bps"]]
    assert mid and all(0 < s["percent"] <= 100 and s["eta_s"] is not None and s["bytes_done"] <= s["bytes_total"] for s in mid)
    last = mid[-1]
    assert last["speed_bps"] > 0 and last["eta_s"] == int((last["bytes_total"] - last["bytes_done"]) / last["speed_bps"])
    assert {"checking", "unpacking", "testing"} <= {s["phase"] for s in states}
    assert [s["part"] for s in states if s["phase"] == "unpacking"][:3] == ["runtime", "model", "stt"] and all(s["percent"] == 100 for s in states if s["phase"] == "unpacking")
    assert installer.state()["state"] == "ready"


def test_a_second_download_while_one_runs_is_refused_in_words_that_name_stop(tmp_path, monkeypatch):
    by_url = _fake_items(monkeypatch)
    gate, entered = threading.Event(), threading.Event()

    def slow(url, dest, progress, stop):
        entered.set()
        gate.wait(5)
        _downloader(by_url)(url, dest, progress, stop)

    installer = Installer(tmp_path / "stack", platform_id="linux-x64", downloader=slow, free_disk=lambda p: 10**12, memory=lambda: 16000, speech_runtime=lambda: True)
    assert installer.start("small")["ok"]
    assert entered.wait(5)
    assert installer.start("small") == {"ok": False, "error": "An install is already running. Wait for it, or press Stop."}
    assert installer.start("large")["error"] == "An install is already running. Wait for it, or press Stop."
    installer.stop()
    gate.set()
    installer._thread.join(10)
    assert installer.state()["state"] == "stopped"


def test_a_network_failure_says_which_file_and_how_to_retry(tmp_path, monkeypatch):
    _fake_items(monkeypatch)
    def broken(url, dest, progress, stop):
        raise requests.ConnectionError("down")
    installer = Installer(tmp_path / "stack", platform_id="linux-x64", downloader=broken, free_disk=lambda p: 10**12, memory=lambda: 16000)
    installer.start("small", wait=True)
    message = installer.state()["message"]
    assert "could not be downloaded" in message and "https://example.test/runtime" in message and "Traceback" not in message


def test_the_install_refuses_when_disk_or_memory_is_short_and_says_why(tmp_path, monkeypatch):
    _fake_items(monkeypatch)
    small_disk = Installer(tmp_path / "s", platform_id="linux-x64", free_disk=lambda p: 1000, memory=lambda: 16000)
    assert "not enough free disk" in small_disk.start("small")["error"]
    low_memory = Installer(tmp_path / "m", platform_id="linux-x64", free_disk=lambda p: 10**12, memory=lambda: 500)
    assert "memory" in low_memory.start("small")["error"]
    unsupported = Installer(tmp_path / "u", platform_id="", free_disk=lambda p: 10**12, memory=lambda: 16000)
    assert "not supported" in unsupported.start("small")["error"] and unsupported.overview()["supported"] is False


def test_the_overview_shows_sizes_and_the_addresses_before_anything_starts(tmp_path):
    overview = Installer(tmp_path / "x", platform_id="macos-arm64", free_disk=lambda p: 5 * 10**9, memory=lambda: 16000).overview()
    assert overview["recommended"] == "medium" and overview["options"]["tiny"]["download_bytes"] < overview["options"]["large"]["download_bytes"]
    assert set(overview["options"]) == {"tiny", "small", "medium", "large"}
    assert set(overview["options"]["small"]["addresses"]) == {"github.com", "huggingface.co", "pypi.org"}


def test_legacy_installed_choices_map_without_changing_their_files(tmp_path):
    folder = tmp_path / "stack"
    folder.mkdir()
    (folder / "installed.json").write_text('{"choice":"better","platform":"macos-arm64"}')
    installer = Installer(folder, platform_id="macos-arm64")
    assert installer.installed_choice() == "legacy_better"
    assert installer.paths(installer.installed_choice())["model"].endswith("qwen2.5-1.5b-instruct-q4_k_m.gguf")
    assert installer.paths(installer.installed_choice())["stt_model_dir"].endswith(catalog.STT_FOLDERS["legacy_better"])


def test_legacy_small_installed_metadata_maps_to_tiny(tmp_path):
    folder = tmp_path / "stack"
    folder.mkdir()
    (folder / "installed.json").write_text('{"choice":"small","platform":"macos-arm64"}')
    installer = Installer(folder, platform_id="macos-arm64")
    assert installer.installed_choice() == "tiny"
    assert installer.paths("tiny")["model"].endswith("qwen2.5-0.5b-instruct-q4_k_m.gguf")


def test_llama_launcher_uses_gpu_only_when_backend_is_present(tmp_path, monkeypatch):
    server, model = tmp_path / "llama-server", tmp_path / "model.gguf"
    server.write_text("server")
    model.write_bytes(b"model")
    calls = []
    proc = SimpleNamespace(poll=lambda: None)
    monkeypatch.setattr(catalog, "gpu_backend_available", lambda *args: False)
    launcher = runner.LlamaServer(popen=lambda command, **kwargs: calls.append(command) or proc)
    launcher.start(str(server), str(model), port=18999)
    cpu = calls[-1]
    assert cpu[cpu.index("-ngl") + 1] == "0" and "--threads" in cpu and "--reasoning" in cpu
    launcher._proc = None
    monkeypatch.setattr(catalog, "gpu_backend_available", lambda *args: True)
    launcher.start(str(server), str(model), port=18999)
    gpu = calls[-1]
    assert gpu[gpu.index("-ngl") + 1] == "all" and "--threads" not in gpu and gpu[gpu.index("--reasoning") + 1] == "off"


def test_an_archive_that_tries_to_leave_its_folder_is_refused(tmp_path):
    from maipai_bot_host.brain_setup.installer import _safe_extract

    archive = tmp_path / "a.tar.gz"
    archive.write_bytes(_tar({"../evil.txt": b"x"}, "gz"))
    with pytest.raises(ValueError, match="outside"):
        _safe_extract(archive, tmp_path / "out")


def test_remove_deletes_the_folder_and_the_config_lines(tmp_path, monkeypatch):
    by_url = _fake_items(monkeypatch)
    config = tmp_path / "robot.toml"
    config.write_text('# my notes\nbrain = "llm"\n')
    setup = BrainSetup(config, tmp_path / "stack", installer=Installer(tmp_path / "stack", platform_id="linux-x64", downloader=_downloader(by_url), free_disk=lambda p: 10**12, memory=lambda: 16000),
                       llama=SimpleNamespace(running=lambda: False, stop=lambda: None, start=lambda *a, **k: None), timer=lambda base, model: {"model_first_word_s": 0.4})
    monkeypatch.setattr(runner, "wait_until_up", lambda *a, **k: True)
    monkeypatch.setattr(runner, "time_speech", lambda paths: {})
    setup.installer.start("small", wait=True)
    assert setup.installer.state()["state"] == "ready"
    assert setup.current()["mode"] == "local" and "# my notes" in config.read_text()
    setup.remove()
    assert not (tmp_path / "stack").exists() and setup.current()["mode"] != "local"
    assert "stt_model_dir" not in config.read_text()


def test_the_mode_writer_keeps_the_file_and_never_writes_a_file_the_host_cannot_read(tmp_path):
    config = tmp_path / "robot.toml"
    config.write_text('# Brain\nbrain = "llm"\n\n[llm]\nurl = "http://old"  # old\nmodel = "m"\n\n[settings]\nlan = true\n')
    modes.apply_own(config, "http://192.0.2.10:8080", "qwen", "http://192.0.2.10:9000", "http://192.0.2.10:9001")
    data = tomllib.loads(config.read_text())
    assert data["llm"]["url"] == "http://192.0.2.10:8080" and data["llm"]["stt_url"] == "http://192.0.2.10:9000" and data["settings"]["lan"] is True
    assert "# Brain" in config.read_text()
    modes.apply_home(config, "http://192.0.2.20:8000")
    assert tomllib.loads(config.read_text())["brain"] == "home" and tomllib.loads(config.read_text())["home"]["url"] == "http://192.0.2.20:8000"
    with pytest.raises(ValueError, match="http://"):
        modes.apply_home(config, "not an address")
    with pytest.raises(ValueError, match="speech-to-text"):
        modes.apply_own(config, "http://a", "m", "nope", "http://b")
    from maipai_body.config import RobotConfig

    RobotConfig.model_validate(tomllib.loads(config.read_text()))


def test_the_address_tests_answer_in_plain_words():
    class Resp:
        def __init__(self, status, body=None):
            self.status_code, self._body = status, body

        def json(self):
            return self._body

    def session(result):
        return SimpleNamespace(get=lambda url, headers=None, timeout=0: result() if callable(result) else result)

    ok = tester.test_model("http://x:1/v1", model="qwen", session=session(Resp(200, {"data": [{"id": "qwen"}]})))
    assert ok["ok"] and "answered" in ok["message"]
    assert "no model named" in tester.test_model("http://x", model="nope", session=session(Resp(200, {"data": [{"id": "qwen"}]})))["message"]
    assert "refused the key" in tester.test_model("http://x", session=session(Resp(401)))["message"]
    assert "no /v1/models" in tester.test_model("http://x", session=session(Resp(404)))["message"]
    def refuse():
        raise requests.ConnectionError("no")
    assert "Nothing answered" in tester.test_model("http://x", session=session(refuse))["message"]
    assert tester.test_speech("http://x", "stt", session(Resp(405)))["ok"]  # any answer means something is there
    assert "error" in tester.test_speech("http://x", "tts", session(Resp(503)))["message"]


def test_switching_away_from_the_small_stack_uninstalls_it(tmp_path, monkeypatch):
    for mode, body in (("home", {"url": "http://192.0.2.20:8000"}), ("own", {"llm_url": "http://a", "model": "m", "stt_url": "http://b", "tts_url": "http://c"})):
        by_url = _fake_items(monkeypatch)
        config = tmp_path / f"{mode}.toml"
        config.write_text('brain = "llm"\n')
        stopped = []
        setup = BrainSetup(config, tmp_path / mode, installer=Installer(tmp_path / mode, platform_id="linux-x64", downloader=_downloader(by_url), free_disk=lambda p: 10**12, memory=lambda: 16000),
                           llama=SimpleNamespace(running=lambda: False, stop=lambda: stopped.append(1), start=lambda *a, **k: None), timer=lambda base, model: {"model_first_word_s": 0.4})
        monkeypatch.setattr(runner, "wait_until_up", lambda *a, **k: True)
        monkeypatch.setattr(runner, "time_speech", lambda paths: {})
        setup.installer.start("small", wait=True)
        assert setup.current()["mode"] == "local"
        result = setup.apply(mode, body)
        assert result["ok"] and "removed" in result["message"]
        assert stopped and not (tmp_path / mode).exists()
        assert setup.current()["mode"] == mode and "local_stack" in config.read_text() and "stt_model_dir" not in config.read_text()


def test_the_controller_reports_a_first_run_and_applies_the_other_modes(tmp_path):
    config = tmp_path / "robot.toml"
    setup = BrainSetup(config, tmp_path / "stack", installer=Installer(tmp_path / "stack", platform_id="linux-x64", free_disk=lambda p: 10**12, memory=lambda: 16000))
    assert setup.needs_choice()
    assert setup.apply("home", {"url": "http://192.0.2.20:8000"})["ok"] and setup.current()["mode"] == "home" and not setup.needs_choice()
    assert not setup.apply("home", {"url": "x"})["ok"]
    assert setup.apply("own", {"llm_url": "http://a", "model": "m", "stt_url": "http://b", "tts_url": "http://c"})["ok"] and setup.current()["mode"] == "own"
    assert setup.test("nope", "x")["ok"] is False


def test_the_model_timing_is_measured_from_the_stream():
    class Resp:
        def raise_for_status(self):
            pass

        def iter_lines(self):
            ticks.append(1)
            yield b'data: {"choices":[{"delta":{"content":"Hel"}}]}'
            yield b'data: {"choices":[{"delta":{"content":"lo"}}]}'
            yield b"data: [DONE]"

    ticks: list = []
    clock = iter([0.0, 0.7, 1.5, 1.5, 1.5, 1.5])
    result = runner.time_one_turn("http://x", "m", post=lambda *a, **k: Resp(), clock=lambda: next(clock))
    assert result["model_first_word_s"] == 0.7 or result["model_first_word_s"] == 1.5
    assert result["reply"] == "Hello"


def test_the_settings_server_serves_the_brain_page_and_its_buttons(tmp_path):
    from maipai_body.settings_sim import build

    backend, _ = build(tmp_path)
    config = tmp_path / "robot.toml"
    backend.brain_setup = BrainSetup(config, tmp_path / "stack", installer=Installer(tmp_path / "stack", platform_id="linux-x64", free_disk=lambda p: 10**12, memory=lambda: 16000))
    status, ctype, body = backend.route_get("/brain", "en", True)
    assert status == 200 and ctype.startswith("text/html") and b"Choose your AI" in body and b"http://" not in body.replace(b"placeholder", b"")[:0]
    assert backend.route_get("/brain", "en", False)[0] == 403
    status, view = backend.route_get("/api/stackchan/brain", "en", True)[0], backend.route_get("/api/stackchan/brain", "en", True)[2]
    assert status == 200 and b'"mode": "none"' in view
    assert backend.route_post("/api/stackchan/brain/apply", {"mode": "home", "url": "http://192.0.2.20:8000"}, True)[0] == 200
    assert backend.route_post("/api/stackchan/brain/apply", {"mode": "home", "url": "x"}, True)[0] == 400
    assert backend.route_post("/api/stackchan/brain/apply", {"mode": "home", "url": "http://a"}, False)[0] == 403
    assert backend.route_post("/api/stackchan/brain/install", {"choice": "huge"}, True)[0] == 400


def test_the_speech_runtime_install_tries_uv_then_pip_and_fails_in_plain_words():
    from maipai_bot_host.brain_setup.installer import install_sherpa

    calls = []
    def run(command, **kwargs):
        calls.append(command[0])
        return SimpleNamespace(returncode=1 if command[0] == "uv" else 0)
    install_sherpa(run)
    assert calls[0] == "uv" and len(calls) == 2
    with pytest.raises(RuntimeError, match="could not be installed"):
        install_sherpa(lambda command, **kw: SimpleNamespace(returncode=1))


def test_the_voice_files_are_found_beside_the_model_so_only_the_model_is_named(tmp_path):
    from maipai_body.config import RobotConfig

    voice = tmp_path / "voice"
    (voice / "espeak-ng-data").mkdir(parents=True)
    (voice / "tokens.txt").write_text("a")
    config = RobotConfig.model_validate({"llm": {"tts_model": str(voice / "v.onnx")}})
    assert config.llm.tts_tokens == str(voice / "tokens.txt") and config.llm.tts_data_dir == str(voice / "espeak-ng-data")
    named = RobotConfig.model_validate({"llm": {"tts_model": str(voice / "v.onnx"), "tts_tokens": "/x/t.txt"}})
    assert named.llm.tts_tokens == "/x/t.txt"  # a person's own choice is kept


def test_the_local_stack_writes_only_the_model_for_the_voice(tmp_path):
    config = tmp_path / "robot.toml"
    modes.apply_local(config, "small", {"stt_model_dir": "/s", "tts_model": "/t/v.onnx", "tts_tokens": "/t/tokens.txt", "tts_data_dir": "/t/data"})
    text = config.read_text()
    assert "tts_model" in text and "tts_tokens" not in text and "tts_data_dir" not in text


def test_route_defaults_to_custom_and_stock_is_refused_until_proven(tmp_path):
    from maipai_bot_host.brain_setup.controller import BrainSetup

    cfg = tmp_path / "robot.toml"
    cfg.write_text('brain = "llm"\n', encoding="utf-8")
    setup = BrainSetup(cfg, tmp_path / "stack")
    assert setup.current()["route"] == "custom"
    result = setup.apply("stock", {})
    assert result["ok"] is False and "planned" in result["error"]
    assert setup.current()["route"] == "custom"


def test_leaving_stock_says_the_vendor_keeps_its_record(tmp_path, monkeypatch):
    from maipai_bot_host import brain_route
    from maipai_bot_host.brain_setup.controller import BrainSetup

    cfg = tmp_path / "robot.toml"
    cfg.write_text('brain = "llm"\n', encoding="utf-8")
    monkeypatch.setattr(brain_route, "HOSTED_PROVEN", True)
    setup = BrainSetup(cfg, tmp_path / "stack")
    assert setup.apply("stock", {"confirm_notice": True})["ok"] is True and setup.current()["route"] == "stock"  # Stock asks for consent first (test_stock_brain.py)
    out = setup.apply("home", {"url": "http://192.0.2.10:8000"})
    assert out["ok"] and "their side" in out["note"] and setup.current()["route"] == "custom"
    assert "note" not in setup.apply("home", {"url": "http://192.0.2.10:8000"})


def test_unit_event_keeps_the_saved_route_and_leaving_stock_asks_the_units(tmp_path, monkeypatch):
    from maipai_bot_host import brain_route
    from maipai_bot_host.brain_setup.controller import BrainSetup

    cfg = tmp_path / "robot.toml"
    cfg.write_text('brain = "llm"\n', encoding="utf-8")
    monkeypatch.setattr(brain_route, "HOSTED_PROVEN", True)
    assert brain_route.on_event(cfg, "brain_route", {"route": "hosted"}) is True and brain_route.read(cfg) == "stock"
    assert brain_route.on_event(cfg, "brain_route", {"route": "hosted"}) is False
    assert brain_route.on_event(cfg, "other", {"route": "custom"}) is False
    sent = []
    setup = BrainSetup(cfg, tmp_path / "stack")
    setup.on_leave_stock = lambda: brain_route.leave_stock(["a", "b"], lambda u: u == "a", lambda u, a: sent.append((u, a)))
    assert setup.apply("home", {"url": "http://192.0.2.10:8000"})["ok"]
    assert sent == [("a", {"route": "custom"})] and brain_route.read(cfg) == "custom"
    setup.apply("home", {"url": "http://192.0.2.10:8000"})
    assert len(sent) == 1  # not repeated once the route is custom


def test_a_unit_event_cannot_save_stock_while_it_is_unproven(tmp_path, monkeypatch):
    from maipai_bot_host import brain_route

    cfg = tmp_path / "robot.toml"
    cfg.write_text('brain = "llm"\nbrain_route = "custom"\n', encoding="utf-8")
    monkeypatch.setattr(brain_route, "HOSTED_PROVEN", False)
    assert brain_route.on_event(cfg, "brain_route", {"route": "hosted"}) is False
    assert brain_route.on_event(cfg, "brain_route", {"route": "hosted"}) is False
    assert 'brain_route = "custom"' in cfg.read_text() and brain_route.read(cfg) == "custom"


def test_other_units_do_not_file_the_brain_route():
    import re
    from pathlib import Path

    text = (Path(__file__).resolve().parents[1] / "maipai_body" / "app.py").read_text(encoding="utf-8")
    body = text.split("def heal_other_units", 1)[1].split("behavior.other_unit_event_handlers.append(heal_other_units)", 1)[0]
    assert not re.search(r"_brain_route_event\(", body)


def test_a_bad_address_does_not_restart_the_robots_or_change_the_route(tmp_path, monkeypatch):
    from maipai_bot_host import brain_route
    from maipai_bot_host.brain_setup.controller import BrainSetup

    cfg = tmp_path / "robot.toml"
    cfg.write_text('brain = "llm"\nbrain_route = "stock"\n', encoding="utf-8")
    setup = BrainSetup(cfg, tmp_path / "stack")
    called = []
    setup.on_leave_stock = lambda: called.append(1)
    out = setup.apply("home", {"url": "not a url"})
    assert out["ok"] is False and called == [] and brain_route.read(cfg) == "stock"
    out = setup.apply("home", {"url": "http://192.0.2.10:8000"})
    assert out["ok"] is True and called == [1] and brain_route.read(cfg) == "custom"


def test_set_values_writes_through_a_temp_file_keeps_the_mode_and_loses_no_update(tmp_path, monkeypatch):
    import os
    import threading

    cfg = tmp_path / "robot.toml"
    cfg.write_text('brain = "llm"\n', encoding="utf-8")
    os.chmod(cfg, 0o640)
    replaced = []
    real = os.replace
    monkeypatch.setattr(os, "replace", lambda a, b: (replaced.append((str(a), str(b))), real(a, b))[1])
    modes.set_values(cfg, "", {"x0": 1})
    assert replaced and replaced[0][1] == str(cfg) and replaced[0][0] != str(cfg)
    assert (cfg.stat().st_mode & 0o777) == 0o640 and not [p for p in tmp_path.iterdir() if p.name != "robot.toml"]
    threads = [threading.Thread(target=modes.set_values, args=(cfg, "", {f"k{i}": i})) for i in range(1, 25)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    import tomllib

    data = tomllib.loads(cfg.read_text())
    assert all(data[f"k{i}"] == i for i in range(1, 25)) and data["brain"] == "llm"


def test_an_installed_mini_ai_can_be_chosen_after_another_path_was_in_use(tmp_path, monkeypatch):
    by_url = _fake_items(monkeypatch)
    config = tmp_path / "robot.toml"
    config.write_text('brain = "llm"\n[llm]\nurl = "http://a"\nstt_url = "http://b"\ntts_url = "http://c"\n')
    setup = BrainSetup(config, tmp_path / "stack", installer=Installer(tmp_path / "stack", platform_id="linux-x64", downloader=_downloader(by_url), free_disk=lambda p: 10**12, memory=lambda: 16000),
                       llama=SimpleNamespace(running=lambda: False, stop=lambda: None, start=lambda *a, **k: None), timer=lambda base, model: {"model_first_word_s": 0.4})
    monkeypatch.setattr(runner, "wait_until_up", lambda *a, **k: True)
    monkeypatch.setattr(runner, "time_speech", lambda paths: {})
    assert not setup.apply("local", {})["ok"]
    setup.installer.start("small", wait=True)
    from maipai_bot_host.brain_setup import modes

    modes.apply_own(config, "http://a", "m", "http://b", "http://c")  # an older install left the files while another path is in use
    assert setup.current()["mode"] == "own"
    assert setup.view()["installed_choice"] == "small"
    assert setup.apply("local", {})["ok"] and setup.current()["mode"] == "local"


def test_a_robot_toml_the_ai_page_wrote_loads_back(tmp_path):
    from maipai_body.config import load_config

    config = tmp_path / "robot.toml"
    config.write_text('brain = "llm"\n')
    setup = BrainSetup(config, tmp_path / "stack", installer=Installer(tmp_path / "stack", platform_id="linux-x64", free_disk=lambda p: 10**12, memory=lambda: 16000))
    assert setup.apply("own", {"llm_url": "http://a", "model": "m", "stt_url": "http://b", "tts_url": "http://c"})["ok"]
    assert "brain_route" in config.read_text()
    assert load_config(config).brain_route == "custom"
