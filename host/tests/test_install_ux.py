"""Changing the Mini AI tier never leaves the robot without a model, and Stop and a second Download behave as the AI page says.

A tier change is the update path: every new file goes into partial/, is checked for size and SHA-256, then the files switch, the model server restarts on the new
model, one test turn must be answered, and only then do the old files go. A fake downloader and a fake model server stand in for the network and llama.cpp."""

import hashlib
import json
import threading
import time
import tomllib

import pytest

from maipai_bot_host.brain_setup import catalog, runner, updates
from maipai_bot_host.brain_setup.controller import BrainSetup
from maipai_bot_host.brain_setup.installer import Installer
from tests.test_brain_setup import _downloader, _fake_items, _tar


class FakeLlama:
    """Records what the host asks of the model server and what model files exist at each moment."""

    def __init__(self, folder):
        self.folder, self.log, self.up = folder, [], False

    def start(self, server, model, port=8081):
        self.log.append(("start", model.rsplit("/", 1)[-1]))
        self.up = True

    def stop(self):
        self.log.append(("stop",))
        self.up = False

    def running(self):
        return self.up


def _tiers(monkeypatch):
    """Small is installed; Medium is a different model file under another name (the real tiers differ the same way)."""
    by_url = _fake_items(monkeypatch)
    payload = b"medium-gguf" * 50
    small = catalog.MODELS["small"]
    medium = catalog.Item("model", "medium model", "https://example.test/medium", hashlib.sha256(payload).hexdigest(), len(payload), "file", "model/medium.gguf", "test", "example.test")
    monkeypatch.setitem(catalog.MODELS, "medium", medium)
    by_url[medium.url] = payload
    return by_url, small, medium


def _setup(tmp_path, monkeypatch, by_url, download=None):
    config = tmp_path / "robot.toml"
    config.write_text('brain = "llm"\n')
    folder = tmp_path / "stack"
    llama = FakeLlama(folder)
    asked = []

    def timer(base, model):
        asked.append(model)
        return {"model_first_word_s": 0.4, "reply": "Hello."}

    installer = Installer(folder, platform_id="linux-x64", downloader=download or _downloader(by_url), free_disk=lambda p: 10**12, memory=lambda: 16000, speech_runtime=lambda: True)
    setup = BrainSetup(config, folder, installer=installer, llama=llama, timer=timer)
    monkeypatch.setattr(runner, "wait_until_up", lambda *a, **k: True)
    monkeypatch.setattr(runner, "time_speech", lambda paths: {})
    assert installer.start("small", wait=True)["ok"] and installer.state()["state"] == "ready", installer.state()
    assert setup.current()["mode"] == "local"
    llama.log.clear()
    asked.clear()
    return setup, llama, asked


def _record(setup):
    return json.loads((setup.installer.folder / "installed.json").read_text())


def test_a_tier_change_downloads_first_and_removes_the_old_model_only_after_the_new_one_answered(tmp_path, monkeypatch):
    by_url, small, medium = _tiers(monkeypatch)
    watched = []
    old_file = tmp_path / "stack" / "model" / "m.gguf"
    base = _downloader(by_url)

    def download(url, dest, progress, stop):
        watched.append(("download", old_file.is_file()))
        base(url, dest, progress, stop)

    setup, llama, asked = _setup(tmp_path, monkeypatch, by_url, download=download)

    def answers(base, model):
        watched.append(("answered", old_file.is_file(), (tmp_path / "stack" / "model" / "medium.gguf").is_file()))
        asked.append(model)
        return {"model_first_word_s": 0.3, "reply": "Hi."}

    setup._timer = answers
    old_bytes = old_file.read_bytes()
    watched.clear()  # only what happens during the tier change counts
    assert setup.install("medium") == {"ok": True}  # the same button and the same call as a first install
    setup.installer._thread.join(20)
    state = setup.installer.state()
    assert state["state"] == "ready" and state["code"] == "update_done", state
    assert all(w[1] for w in watched if w[0] == "download") and any(w[0] == "download" for w in watched)  # the old model file was there for every byte of the download
    assert watched[-1] == ("answered", True, True)  # at the test turn both files exist
    assert asked == [catalog.MODEL_NAMES["medium"]]
    assert llama.log == [("stop",), ("start", "medium.gguf")]  # the server restarted once, after the download
    assert not old_file.exists() and (tmp_path / "stack" / "model" / "medium.gguf").read_bytes() == by_url[medium.url]
    assert _record(setup)["choice"] == "medium" and _record(setup)["components"]["model"]["sha256"] == medium.sha256 and old_bytes
    assert setup.installer.installed_choice() == "medium" and tomllib.loads(setup.config_path.read_text())["local_stack"]["choice"] == "medium"
    assert not (tmp_path / "stack" / "partial").exists()
    assert updates.mini_ai_status(setup.installer.folder, platform_id="linux-x64", kws_cache_dir=setup.installer.kws_cache_dir)["state"] == "current"


def test_only_the_parts_that_differ_between_tiers_are_downloaded(tmp_path, monkeypatch):
    by_url, small, medium = _tiers(monkeypatch)
    fetched = []
    base = _downloader(by_url)
    setup, _, _ = _setup(tmp_path, monkeypatch, by_url, download=lambda url, dest, progress, stop: (fetched.append(url), base(url, dest, progress, stop)))
    fetched.clear()
    setup.install("medium")
    setup.installer._thread.join(20)
    assert fetched == [medium.url]


def test_a_new_model_that_never_answers_puts_the_old_one_back_and_running(tmp_path, monkeypatch):
    by_url, small, medium = _tiers(monkeypatch)
    calls = []

    def answers(base, model):
        calls.append(model)
        if len(calls) == 1:
            raise RuntimeError("the server did not answer")
        return {"model_first_word_s": 0.4, "reply": "Hello."}

    setup, llama, _ = _setup(tmp_path, monkeypatch, by_url)
    setup._timer = answers
    old_file = tmp_path / "stack" / "model" / "m.gguf"
    old_bytes, record = old_file.read_bytes(), _record(setup)
    setup.install("medium")
    setup.installer._thread.join(20)
    state = setup.installer.state()
    assert state["state"] == "failed" and state["code"] == "update_reverted" and "Your current AI still works" in state["message"]
    assert old_file.read_bytes() == old_bytes and not (tmp_path / "stack" / "model" / "medium.gguf").exists() and _record(setup) == record
    assert llama.log == [("stop",), ("start", "medium.gguf"), ("stop",), ("start", "m.gguf")] and llama.up  # the old model runs again
    assert tomllib.loads(setup.config_path.read_text())["local_stack"]["choice"] == "small"


def test_an_empty_test_answer_counts_as_no_answer(tmp_path, monkeypatch):
    by_url, small, medium = _tiers(monkeypatch)
    replies = iter(["", "Hello."])
    setup, llama, _ = _setup(tmp_path, monkeypatch, by_url)
    setup._timer = lambda base, model: {"model_first_word_s": 0.4, "reply": next(replies)}
    setup.install("medium")
    setup.installer._thread.join(20)
    assert setup.installer.state()["code"] == "update_reverted" and (tmp_path / "stack" / "model" / "m.gguf").is_file()


def test_a_failed_download_leaves_the_old_model_running_untouched(tmp_path, monkeypatch):
    by_url, small, medium = _tiers(monkeypatch)
    setup, llama, asked = _setup(tmp_path, monkeypatch, by_url)
    old_file = tmp_path / "stack" / "model" / "m.gguf"
    old_bytes, record = old_file.read_bytes(), _record(setup)

    def broken(url, dest, progress, stop):
        dest.write_bytes(b"half")
        progress(4)
        raise OSError("connection reset")

    setup.installer._download = broken
    setup.install("medium")
    setup.installer._thread.join(20)
    state = setup.installer.state()
    assert state["state"] == "failed" and "Your current AI still works" in state["message"]
    assert old_file.read_bytes() == old_bytes and _record(setup) == record and llama.log == [] and asked == []  # the model server was never touched
    assert tomllib.loads(setup.config_path.read_text())["local_stack"]["choice"] == "small"


def test_a_download_that_fails_its_checksum_leaves_the_old_model_running(tmp_path, monkeypatch):
    by_url, small, medium = _tiers(monkeypatch)
    setup, llama, _ = _setup(tmp_path, monkeypatch, by_url)
    setup.installer._download = _downloader(by_url, corrupt=medium.url)
    old_file = tmp_path / "stack" / "model" / "m.gguf"
    old_bytes = old_file.read_bytes()
    setup.install("medium")
    setup.installer._thread.join(20)
    assert setup.installer.state()["code"] == "update_checksum" and old_file.read_bytes() == old_bytes and llama.log == []


def test_stop_keeps_the_old_model_and_the_downloaded_parts_and_the_next_press_continues(tmp_path, monkeypatch):
    by_url, small, medium = _tiers(monkeypatch)
    setup, llama, _ = _setup(tmp_path, monkeypatch, by_url)
    old_file = tmp_path / "stack" / "model" / "m.gguf"
    old_bytes = old_file.read_bytes()
    setup.installer._download = _downloader(by_url, stop_after=medium.url)
    setup.install("medium")
    setup.installer._thread.join(20)
    state = setup.installer.state()
    assert state["state"] == "stopped" and state["message"] == "Stopped. The downloaded parts are kept. Press Download to continue." and state["code"] == "stopped_kept"
    assert old_file.read_bytes() == old_bytes and llama.log == []  # the running model was not restarted
    assert setup.installer.installed_choice() == "small"
    seen = []
    base = _downloader(by_url)
    (tmp_path / "stack" / "partial").mkdir(exist_ok=True)
    (tmp_path / "stack" / "partial" / f"model-{medium.sha256[:12]}.part").write_bytes(by_url[medium.url][:50])  # what a real stopped download leaves
    setup.installer._download = lambda url, dest, progress, stop: (seen.append(dest.stat().st_size if dest.is_file() else 0), base(url, dest, progress, stop))
    assert setup.install("medium") == {"ok": True}
    setup.installer._thread.join(20)
    assert seen == [50] and setup.installer.state()["state"] == "ready" and setup.installer.installed_choice() == "medium"


def test_the_download_click_while_a_tier_change_runs_is_refused_in_words_that_name_stop(tmp_path, monkeypatch):
    by_url, small, medium = _tiers(monkeypatch)
    gate, entered = threading.Event(), threading.Event()
    base = _downloader(by_url)

    def slow(url, dest, progress, stop):
        entered.set()
        gate.wait(5)
        base(url, dest, progress, stop)

    setup, _, _ = _setup(tmp_path, monkeypatch, by_url)
    setup.installer._download = slow
    assert setup.install("medium")["ok"]
    assert entered.wait(5)
    again = setup.install("medium")
    assert again == {"ok": False, "error": "An install is already running. Wait for it, or press Stop."}
    live = setup.installer.state()
    assert live["state"] == "downloading" and live["tier"] == "medium" and live["phase"] == "downloading"
    chip = updates.mini_ai_chip(setup.mini_ai_status())
    assert chip["state"] == "downloading" and chip["text"] == "Updating"  # the Home chip and the AI card see it too
    setup.installer.stop()
    gate.set()
    setup.installer._thread.join(20)
    assert setup.installer.state()["state"] == "stopped"


def test_the_light_route_carries_the_install_state_the_page_polls(tmp_path, monkeypatch):
    by_url, small, medium = _tiers(monkeypatch)
    setup, _, _ = _setup(tmp_path, monkeypatch, by_url)
    answer = setup.mini_ai()
    assert set(answer) == {"status", "chip", "install"} and answer["install"]["state"] == "ready"


def test_a_tier_change_over_a_legacy_install_downloads_first_too(tmp_path, monkeypatch):
    by_url, small, medium = _tiers(monkeypatch)
    setup, llama, _ = _setup(tmp_path, monkeypatch, by_url)
    (tmp_path / "stack" / "installed.json").write_text(json.dumps({"choice": "better", "platform": "linux-x64"}))  # an install from before tiers
    legacy = tmp_path / "stack" / catalog.LEGACY_MODELS["better"].dest
    legacy.write_bytes(b"legacy-model")
    seen = []

    def answers(base, model):
        seen.append(legacy.is_file())
        return {"model_first_word_s": 0.3, "reply": "Hi."}

    setup._timer = answers
    assert setup.install("medium") == {"ok": True}
    setup.installer._thread.join(20)
    assert setup.installer.state()["state"] == "ready", setup.installer.state()
    assert seen == [True] and not legacy.exists() and setup.installer.installed_choice() == "medium"


def test_a_tier_that_needs_more_memory_than_this_computer_has_is_refused_before_any_download(tmp_path, monkeypatch):
    by_url, small, medium = _tiers(monkeypatch)
    setup, llama, _ = _setup(tmp_path, monkeypatch, by_url)
    setup.installer._memory = lambda: 1000
    result = setup.install("medium")
    assert result["ok"] is False and "memory" in result["error"] and "Your current AI still works" in result["error"] and llama.log == []
    assert setup.install("huge")["ok"] is False


def test_tiny_to_small_removes_the_old_hearing_folder_only_after_the_switch(tmp_path, monkeypatch):
    by_url = _fake_items(monkeypatch)
    model, stt = b"tiny-gguf" * 40, _tar({f"{catalog.STT_TINY_FOLDER}/tokens.txt": b"t", f"{catalog.STT_TINY_FOLDER}/preprocess.onnx": b"t"})
    tiny_model = catalog.Item("model", "tiny", "https://example.test/tiny", hashlib.sha256(model).hexdigest(), len(model), "file", "model/tiny.gguf", "test", "example.test")
    tiny_stt = catalog.Item("stt", "tiny stt", "https://example.test/tiny-stt", hashlib.sha256(stt).hexdigest(), len(stt), "archive", "stt", "test", "example.test")
    monkeypatch.setitem(catalog.MODELS, "tiny", tiny_model)
    monkeypatch.setattr(catalog, "SPEECH_TO_TEXT_TINY", tiny_stt)
    monkeypatch.setattr(catalog, catalog._ITEM_NAMES["moonshine-tiny-en-int8"], tiny_stt)
    by_url.update({tiny_model.url: model, tiny_stt.url: stt})
    setup, llama, _ = _setup(tmp_path, monkeypatch, by_url)  # installs small first
    setup.installer.remove()
    assert setup.installer.start("tiny", wait=True)["ok"] and setup.installer.installed_choice() == "tiny"
    stt_root = tmp_path / "stack" / "stt"
    assert (stt_root / catalog.STT_TINY_FOLDER / "preprocess.onnx").is_file()
    assert setup.install("small") == {"ok": True}
    setup.installer._thread.join(20)
    assert setup.installer.state()["state"] == "ready", setup.installer.state()
    assert (stt_root / catalog.STT_FOLDERS["small"] / "preprocess.onnx").is_file() and not (stt_root / catalog.STT_TINY_FOLDER).exists()
    assert not (tmp_path / "stack" / "model" / "tiny.gguf").exists() and (tmp_path / "stack" / "model" / "m.gguf").is_file()
    assert setup.installer.state()["restart"] is True  # the host loads its hearing model at start


def test_a_tier_change_while_another_brain_is_in_use_tests_the_new_model_and_stops_it_again(tmp_path, monkeypatch):
    by_url, small, medium = _tiers(monkeypatch)
    setup, llama, asked = _setup(tmp_path, monkeypatch, by_url)
    setup.config_path.write_text('brain = "llm"\n[llm]\nurl = "http://192.0.2.10:8080"\n')  # Your own model is the brain now; the Mini AI is only installed
    llama.up = False
    setup.install("medium")
    setup.installer._thread.join(20)
    assert setup.installer.state()["state"] == "ready" and asked == [catalog.MODEL_NAMES["medium"]]
    assert llama.log == [("stop",), ("start", "medium.gguf"), ("stop",)] and llama.up is False
    assert setup.current()["mode"] == "own" and "local_stack" not in setup.config_path.read_text()


# -- the AI page: what a person sees and can press ----------------------------------------------------------------------------------------

def test_click_to_feedback_the_host_reports_a_running_install_before_the_first_byte(tmp_path, monkeypatch):
    by_url = _fake_items(monkeypatch)
    gate = threading.Event()

    def slow(url, dest, progress, stop):
        gate.wait(5)
        _downloader(by_url)(url, dest, progress, stop)

    installer = Installer(tmp_path / "stack", platform_id="linux-x64", downloader=slow, free_disk=lambda p: 10**12, memory=lambda: 16000, speech_runtime=lambda: True)
    assert installer.start("small") == {"ok": True}
    state = installer.state()  # what a page polling right now would see: running, from the first moment
    assert state["state"] == "downloading" and state["phase"] in ("starting", "downloading") and state["tier"] == "small" and state["percent"] == 0
    assert installer.start("small")["error"] == "An install is already running. Wait for it, or press Stop."
    gate.set()
    installer._thread.join(10)
    assert installer.state()["state"] == "ready"


def test_the_page_scripts_say_stop_everywhere_and_never_the_old_cancel_words():
    from maipai_body import settings_ui_p_aipaths as aipaths
    from maipai_body import settings_ui_p_brainwiz as brainwiz

    for js in (aipaths.JS, brainwiz.JS):
        assert "Cancel install" not in js and "Cancel update" not in js and "removes the old" not in js
    assert "T('Stop')" in brainwiz.JS and "brwProgress(" in brainwiz.JS and "brwProgress(" in aipaths.JS
    assert "role:'progressbar'" in brainwiz.JS and "'aria-valuenow'" in brainwiz.JS and "'/api/stackchan/brain/mini-ai'" in brainwiz.JS
    assert "/api/stackchan/brain/remove" in aipaths.JS  # the Remove button is still there; a tier change just never calls it first
    swap = aipaths.JS[aipaths.JS.index("const swapBtn="):aipaths.JS.index("const btns=")]
    assert "/brain/remove" not in swap and "This downloads the new AI first. Your current AI keeps working until it is ready." in swap
    assert "An install is already running. Wait for it, or press Stop." in __import__("inspect").getsource(Installer.start)


def _new_sentences():
    import re

    from maipai_body import settings_ui_p_aipaths as aipaths
    from maipai_body import settings_ui_p_brainwiz as brainwiz

    asked = set()
    for js in (aipaths.JS, brainwiz.JS):
        asked |= {k.replace("\\'", "'") for k in re.findall(r"T\('((?:[^'\\]|\\.)*)'\)", js)}
    return asked, {"Stopped. The downloaded parts are kept. Press Download to continue.", "Stopped. The downloaded parts are kept. Press Update to continue.", "An install is already running. Wait for it, or press Stop."}


def test_every_new_install_sentence_is_translated_in_every_language():
    import re

    from maipai_bot_host import i18n, i18n_literals, i18n_tier1

    asked, server = _new_sentences()
    ours = set(i18n_literals._INSTALL_UX)
    assert {"Stop", "Starting", "Stopping", "Downloading from {site}", "Checking the file", "{part}, file {n} of {of}", "{done} of {total}", "{speed} per second", "About {minutes} minutes left",
            "Installing {percent}%", "This downloads the new AI first. Your current AI keeps working until it is ready."} <= ours and server <= ours
    en = i18n.catalog("en")  # the shared English words plus this bot's overlay (Stock and its confirm step live in maipai_body/i18n_overlay.json)
    for key in asked:
        assert key in en or f"settings.ui.{key}" in en or key == "net_error", f"{key!r} has no entry in i18n_literals.py or the overlay"
    for code in i18n.ALL_LANGUAGES:
        words = i18n.catalog(code)
        for key in sorted(ours):
            text = words.get(key) or words.get(f"settings.ui.{key}", "")
            assert text.strip(), f"{code}: no words for {key!r}"
            assert sorted(re.findall(r"\{[^{}]*\}", text)) == sorted(re.findall(r"\{[^{}]*\}", key)), f"{code}: placeholders of {key!r}"
            assert "\u2014" not in text
            if code != "en" and len(key) > 12:
                assert text != key, f"{code}: {key!r} is still English"
    for code in i18n_tier1.CODES:
        data = json.loads((i18n_tier1.DIR / f"{code}_install_ux.json").read_text(encoding="utf-8"))
        assert data["lang"] == code and sorted(data["strings"]) == sorted(ours) and all(v.strip() and "\u2014" not in v for v in data["strings"].values()), code
    assert i18n.catalog("de")["Stop"] == "Stopp" and i18n.catalog("nl")["An install is already running. Wait for it, or press Stop."].endswith("druk op Stop.")


def _chrome(tmp_path, monkeypatch, size=(1400, 900)):
    from maipai_bot_host.settings_server import SettingsServer
    from maipai_body.settings_sim import build
    from tests.chrome_cdp import CHROME, ChromePage

    if CHROME is None:
        pytest.skip("Chrome is not installed")
    by_url = _fake_items(monkeypatch)
    started, release = threading.Event(), threading.Event()

    def slow(url, dest, progress, stop):
        data = by_url[url]
        half = max(1, len(data) // 2)
        dest.write_bytes(data[:half])
        progress(half)
        started.set()
        while not release.is_set():
            if stop.is_set():
                raise Stopped()
            time.sleep(0.02)
        _downloader(by_url)(url, dest, progress, stop)

    from maipai_bot_host.brain_setup.installer import Stopped

    config = tmp_path / "robot.toml"
    folder = tmp_path / "stack"
    installer = Installer(folder, platform_id="linux-x64", downloader=slow, free_disk=lambda p: 10**12, memory=lambda: 16000, speech_runtime=lambda: True)
    setup = BrainSetup(config, folder, installer=installer, llama=FakeLlama(folder), timer=lambda base, model: {"model_first_word_s": 0.4, "reply": "Hello."})
    monkeypatch.setattr(runner, "wait_until_up", lambda *a, **k: True)
    monkeypatch.setattr(runner, "time_speech", lambda paths: {})
    assert setup.apply("home", {"url": "http://192.0.2.20:8000"})["ok"]  # Home is the AI in use, so the page opens on Home
    backend, _ = build(tmp_path / "b")
    backend.brain_setup = setup
    server = SettingsServer(backend, "127.0.0.1", 0)
    server.start()
    return setup, server, started, release, ChromePage(tmp_path / "chrome", size)


def test_chrome_download_gives_feedback_at_once_shows_progress_and_a_stop_that_keeps_the_parts(tmp_path, monkeypatch):
    setup, server, started, release, page = _chrome(tmp_path, monkeypatch)
    try:
        with page:
            page.goto(f"http://127.0.0.1:{server.port}/settings#ai")
            page.wait_for("document.querySelectorAll('#view .aipp').length===4")
            assert page.eval("document.querySelector('#view .aipp.sel').dataset.path") == "home"
            page.eval("document.querySelector('#view .aipp[data-path=setup]').click()")
            page.wait_for("!!document.querySelector('#view .aipsz [data-choice=small]')")
            page.click("#view .aipsz [data-choice=small]")
            page.wait_for("document.querySelector('#view .brdl')&&document.querySelector('#view .brdl').dataset.choice==='small'")
            page.eval("(()=>{const b=document.querySelector('#view .brdl');window.__first=b;b.click();window.__after=[b.disabled,b.textContent,!!document.querySelector('#view .brprog')]})()")
            now = page.eval("JSON.stringify(window.__after)")
            assert json.loads(now)[0] is True and json.loads(now)[1].startswith("Starting")  # the same tick: disabled and saying Starting...
            page.wait_for("document.querySelector('#view .brprog .brphase')&&document.querySelector('#view .brprog .brphase').innerText.startsWith('Downloading from')", timeout=20)
            assert started.wait(10)
            page.wait_for("document.querySelector('#view .brprog .brpct').innerText!=='0%'", timeout=20)
            view = page.eval("JSON.stringify({bar:document.querySelector('#view .brprog [role=progressbar]').getAttribute('aria-valuenow'),file:document.querySelector('#view .brprog .brfile').innerText,stop:document.querySelector('#view .brstop').innerText,dl:!!document.querySelector('#view .brdl'),sizes:document.querySelectorAll('#view .aipsz [data-choice]').length,badge:document.querySelector('#view .aipp[data-path=setup] i.aipbusy').innerText,home:document.querySelector('#view .aipp[data-path=home]').innerText.includes('In use now'),sel:document.querySelector('#view .aipp.sel').dataset.path})")
            seen = json.loads(view)
            assert int(seen["bar"]) > 0 and seen["file"].startswith("AI runtime, file 1 of 6") and seen["stop"] == "Stop" and seen["dl"] is False
            assert seen["sizes"] == 1 and seen["badge"].startswith("Installing") and seen["home"] is True and seen["sel"] == "setup"
            assert page.eval("document.querySelector('#view .brcancel')===document.querySelector('#view .brstop')") is True and "Cancel install" not in page.text("#view")
            # somebody else opens the page: it opens on the install, not on Home
            page.goto(f"http://127.0.0.1:{server.port}/settings#ai")
            page.wait_for("!!document.querySelector('#view .brprog')", timeout=20)
            assert page.eval("document.querySelector('#view .aipp.sel').dataset.path") == "setup" and page.eval("document.querySelector('#view .aipp[data-path=home]').innerText.includes('In use now')") is True
            # a click on another card keeps working while it runs, and the install is not forgotten
            page.eval("document.querySelector('#view .aipp[data-path=own]').click()")
            page.wait_for("document.querySelector('#view .aipp.sel').dataset.path==='own'")
            assert page.eval("!!document.querySelector('#view .aipp[data-path=setup] i.aipbusy')") is True
            page.eval("document.querySelector('#view .aipp[data-path=setup]').click()")
            page.wait_for("!!document.querySelector('#view .brstop')")
            # a second Download press on the host is refused in words that name the Stop button on this page
            assert setup.install("small")["error"] == "An install is already running. Wait for it, or press Stop."
            page.click("#view .brstop")
            page.wait_for("document.querySelector('#view .wzres.bad')&&document.querySelector('#view .wzres.bad').innerText.startsWith('Stopped.')", timeout=20)
            assert "The downloaded parts are kept. Press Download to continue." in page.text("#view .aipr")
            assert page.eval("!!document.querySelector('#view .brdl')") is True and any((setup.installer.folder / "partial").glob("*.part"))
            assert not setup.installer.installed()
    finally:
        release.set()
        server.stop()
