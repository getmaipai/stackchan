"""MaiPai Mini AI updates: what is installed against the pinned catalog, the chip, and the update flow that never leaves the robot without a model."""

import dataclasses
import json
import shutil

from maipai_bot_host.brain_setup import catalog, updates
from maipai_bot_host.brain_setup.installer import Installer
from tests.test_brain_setup import _downloader, _fake_items


def _installed(tmp_path, monkeypatch):
    by_url = _fake_items(monkeypatch)
    installer = Installer(tmp_path / "stack", platform_id="linux-x64", downloader=_downloader(by_url), free_disk=lambda p: 10**12, memory=lambda: 16000,
                          speech_runtime=lambda: True)
    assert installer.start("small", wait=True)["ok"], installer.state()
    return installer, by_url


def _status(installer, **state):
    return updates.mini_ai_status(installer.folder, platform_id="linux-x64", install_state=state or None, kws_cache_dir=installer.kws_cache_dir)


def _by_id(status):
    return {c["id"]: c for c in status["components"]}


def _new_model(monkeypatch, by_url, payload=b"gguf-v2" * 90, **fields):
    """The catalog now pins a newer model file for Small (a new address and checksum)."""
    import hashlib

    old = catalog.MODELS["small"]
    new = dataclasses.replace(old, url="https://example.test/model-v2", sha256=hashlib.sha256(payload).hexdigest(), size=len(payload), version="v2", **fields)
    monkeypatch.setitem(catalog.MODELS, "small", new)
    by_url[new.url] = payload
    return new


def test_a_fresh_install_is_current_and_its_record_names_every_part(tmp_path, monkeypatch):
    installer, _ = _installed(tmp_path, monkeypatch)
    status = _status(installer)
    assert status["installed"] and status["tier"] == "small" and status["tier_label"] == "Small" and status["state"] == "current" and status["updates"] == 0
    assert [c["id"] for c in status["components"]] == ["runtime", "model", "stt", "tts", "kws"]
    assert {c["state"] for c in status["components"]} == {"current"} and all(c["bytes"] == 0 and c["reason"] == "Up to date" for c in status["components"])
    record = json.loads((installer.folder / "installed.json").read_text())
    assert set(record["components"]) == set(updates.COMPONENTS)
    assert record["components"]["model"]["sha256"] == catalog.MODELS["small"].sha256 and record["components"]["model"]["dest"] == "model/m.gguf"
    assert updates.mini_ai_chip(status) == {"show": True, "tier": "small", "label": "Small", "state": "current", "text": "Up to date", "percent": 0, "updates": 0}


def test_a_newer_pin_is_an_update_with_its_size_reason_and_versions(tmp_path, monkeypatch):
    installer, by_url = _installed(tmp_path, monkeypatch)
    old_version = catalog.MODELS["small"].shown_version
    new = _new_model(monkeypatch, by_url, changes="Answers are shorter and stay on topic.", released="2026-12-01")
    status = _status(installer)
    model = _by_id(status)["model"]
    assert model["state"] == "update_available" and model["bytes"] == new.size and model["installed"] == old_version and model["catalog"] == "v2"
    assert model["reason"] == "Answers are shorter and stay on topic." and model["released"] == "2026-12-01" and model["changes"]
    assert status["updates"] == 1 and status["bytes"] == new.size and status["state"] == "update_available"
    assert [c["state"] for c in status["components"] if c["id"] != "model"] == ["current"] * 4
    assert updates.mini_ai_chip(status)["state"] == "update_available" and updates.mini_ai_chip(status)["text"] == "Update available"


def test_without_a_changes_sentence_the_reason_is_the_plain_default(tmp_path, monkeypatch):
    installer, by_url = _installed(tmp_path, monkeypatch)
    _new_model(monkeypatch, by_url)
    assert _by_id(_status(installer))["model"]["reason"] == "A newer language model is available."


def test_a_part_missing_from_disk_is_missing(tmp_path, monkeypatch):
    installer, _ = _installed(tmp_path, monkeypatch)
    (installer.folder / "model" / "m.gguf").unlink()
    shutil.rmtree(installer.folder / "tts")
    parts = _by_id(_status(installer))
    assert parts["model"]["state"] == "missing" and parts["tts"]["state"] == "missing" and parts["model"]["bytes"] == catalog.MODELS["small"].size
    assert "not on this computer" in parts["model"]["reason"] and _status(installer)["updates"] == 2


def test_downloading_and_failed_show_for_the_parts_being_updated(tmp_path, monkeypatch):
    installer, by_url = _installed(tmp_path, monkeypatch)
    _new_model(monkeypatch, by_url)
    busy = _status(installer, state="downloading", updating=["model"], percent=40)
    assert _by_id(busy)["model"]["state"] == "downloading" and _by_id(busy)["model"]["percent"] == 40 and busy["state"] == "downloading" and busy["percent"] == 40
    assert updates.mini_ai_chip(busy)["state"] == "downloading" and updates.mini_ai_chip(busy)["percent"] == 40
    failed = _status(installer, state="failed", updating=["model"], percent=40)
    assert _by_id(failed)["model"]["state"] == "failed" and failed["state"] == "failed" and failed["updates"] == 1 and "Your current AI still works" in _by_id(failed)["model"]["reason"]
    other = _status(installer, state="downloading", updating=["tts"], percent=10)  # a part that is current never shows as downloading
    assert _by_id(other)["tts"]["state"] == "current" and _by_id(other)["model"]["state"] == "update_available"


def test_nothing_installed_says_so_and_has_no_chip(tmp_path):
    status = updates.mini_ai_status(tmp_path / "stack", platform_id="linux-x64")
    assert status["installed"] is False and status["components"] == [] and updates.mini_ai_chip(status) == {"show": False}


def test_an_install_from_before_part_records_is_fingerprinted_from_its_files(tmp_path, monkeypatch):
    installer, by_url = _installed(tmp_path, monkeypatch)
    path = installer.folder / "installed.json"
    record = json.loads(path.read_text())
    del record["components"]
    path.write_text(json.dumps(record))
    assert _status(installer)["state"] == "current"
    _new_model(monkeypatch, by_url)  # a different size than the file on disk
    assert _by_id(_status(installer))["model"]["state"] == "update_available"
    runtime = catalog.RUNTIMES["linux-x64"]
    monkeypatch.setitem(catalog.RUNTIMES, "linux-x64", dataclasses.replace(runtime, version="b2"))  # the unpacked folder is llama-b1
    assert _by_id(_status(installer))["runtime"]["state"] == "update_available" and _by_id(_status(installer))["runtime"]["installed"] == "b1"


def test_tiny_hearing_under_a_base_tier_is_the_hearing_update(tmp_path, monkeypatch):
    installer, _ = _installed(tmp_path, monkeypatch)
    stt = installer.folder / "stt"
    shutil.rmtree(stt)
    (stt / catalog.STT_TINY_FOLDER).mkdir(parents=True)
    (stt / catalog.STT_TINY_FOLDER / "preprocess.onnx").write_bytes(b"x")
    hearing = _by_id(_status(installer))["stt"]
    assert hearing["state"] == "update_available" and hearing["reason"] == "A better hearing model is available: names are heard better."
    assert hearing["bytes"] == catalog.plan("linux-x64", "small")[2].size


# -- the update flow ------------------------------------------------------------------------------------------------------------------

class _Updater:
    """Counts the callbacks and, when asked, plays a new model that does not start."""

    def __init__(self, installer, healthy=(True,)):
        self.installer, self.calls, self.healthy, self.seen = installer, [], list(healthy), []

    def __call__(self, ids):
        self.calls.append(list(ids))
        self.seen.append((self.installer.folder / "model" / "m.gguf").read_bytes())  # what the server would load at this moment
        return self.healthy.pop(0) if self.healthy else True


def _updating_installer(tmp_path, monkeypatch, downloader=None, healthy=(True,)):
    installer, by_url = _installed(tmp_path, monkeypatch)
    _new_model(monkeypatch, by_url)
    installer._download = downloader or _downloader(by_url)
    installer._on_updated = updater = _Updater(installer, healthy)
    return installer, by_url, updater


def test_an_update_downloads_checks_switches_then_restarts_and_removes_the_old(tmp_path, monkeypatch):
    installer, by_url, updater = _updating_installer(tmp_path, monkeypatch)
    old = (installer.folder / "model" / "m.gguf").read_bytes()
    assert installer.update(wait=True) == {"ok": True}
    model = installer.folder / "model" / "m.gguf"
    assert model.read_bytes() == by_url["https://example.test/model-v2"] != old
    assert updater.calls == [["model"]] and updater.seen == [model.read_bytes()]  # restarted once, after the new file was in place
    state = installer.state()
    assert state["state"] == "ready" and "running it" in state["message"] and state["updated"] == ["model"]
    assert not (installer.folder / "partial").exists() and not list((installer.folder / "model").glob("*.new"))
    assert _status(installer)["state"] == "current" and json.loads((installer.folder / "installed.json").read_text())["components"]["model"]["version"] == "v2"


def test_a_download_that_stops_keeps_the_old_model_and_says_so(tmp_path, monkeypatch):
    def download(url, dest, progress, stop):
        dest.write_bytes(b"half")
        progress(300)
        raise OSError("connection reset")

    installer, _, updater = _updating_installer(tmp_path, monkeypatch, downloader=download)
    old = (installer.folder / "model" / "m.gguf").read_bytes()
    assert installer.update(wait=True) == {"ok": True}
    state = installer.state()
    assert state["state"] == "failed" and state["code"] == "update_stopped" and state["percent"] == int(100 * 300 / catalog.MODELS["small"].size)
    assert state["message"] == f"The download stopped at {state['percent']}%. Your current AI still works. Try again."
    assert (installer.folder / "model" / "m.gguf").read_bytes() == old and updater.calls == []  # nothing switched, the running model was never touched
    assert (installer.folder / "partial" / next(iter((installer.folder / "partial").iterdir())).name).read_bytes() == b"half"  # the part stays, a retry continues it
    failed = _by_id(_status(installer, **state))["model"]
    assert failed["state"] == "failed" and installer.update(wait=True) == {"ok": True}  # Try again is the same button


def test_a_download_with_the_wrong_checksum_is_thrown_away_and_the_old_model_stays(tmp_path, monkeypatch):
    installer, by_url = _installed(tmp_path, monkeypatch)
    _new_model(monkeypatch, by_url)
    installer._download = _downloader(by_url, corrupt="https://example.test/model-v2")
    installer._on_updated = updater = _Updater(installer)
    old = (installer.folder / "model" / "m.gguf").read_bytes()
    installer.update(wait=True)
    state = installer.state()
    assert state["state"] == "failed" and state["code"] == "update_checksum" and "pinned checksum" in state["message"] and "Your current AI still works" in state["message"]
    assert (installer.folder / "model" / "m.gguf").read_bytes() == old and updater.calls == []


def test_a_new_model_that_does_not_start_is_put_back_and_the_old_one_restarted(tmp_path, monkeypatch):
    installer, _, updater = _updating_installer(tmp_path, monkeypatch, healthy=(False, True))
    path = installer.folder / "model" / "m.gguf"
    old, record = path.read_bytes(), (installer.folder / "installed.json").read_text()
    installer.update(wait=True)
    state = installer.state()
    assert state["state"] == "failed" and state["code"] == "update_reverted" and "the old one was put back" in state["message"]
    assert path.read_bytes() == old and (installer.folder / "installed.json").read_text() == record
    assert updater.calls == [["model"], ["model"]] and updater.seen[1] == old  # the second call starts the old model again
    assert not (installer.folder / "partial").exists() and not list(path.parent.glob("*.new"))


def test_a_failure_while_switching_puts_every_old_part_back(tmp_path, monkeypatch):
    installer, by_url, updater = _updating_installer(tmp_path, monkeypatch)
    real = installer._swap_one
    calls = []

    def flaky(target, staged, switched):
        calls.append(target.name)
        if len(calls) == 2:
            raise OSError("disk went away")
        real(target, staged, switched)

    runtime = catalog.RUNTIMES["linux-x64"]
    import hashlib

    from tests.test_brain_setup import _tar

    data = _tar({"llama-b2/llama-server": b"#!/bin/sh\nnew\n"}, "gz")
    monkeypatch.setitem(catalog.RUNTIMES, "linux-x64", dataclasses.replace(runtime, url="https://example.test/runtime-b2", sha256=hashlib.sha256(data).hexdigest(), size=len(data), version="b2"))
    by_url["https://example.test/runtime-b2"] = data
    monkeypatch.setattr(installer, "_swap_one", flaky)
    old_model = (installer.folder / "model" / "m.gguf").read_bytes()
    installer.update(wait=True)
    assert installer.state()["state"] == "failed"
    assert (installer.folder / "model" / "m.gguf").read_bytes() == old_model
    assert (installer.folder / "runtime" / "llama-b1" / "llama-server").is_file() and not (installer.folder / "runtime" / "llama-b2").exists()


def test_a_newer_runtime_replaces_the_old_folder_so_only_one_llama_server_is_left(tmp_path, monkeypatch):
    import hashlib

    from tests.test_brain_setup import _tar

    installer, by_url = _installed(tmp_path, monkeypatch)
    data = _tar({"llama-b2/llama-server": b"#!/bin/sh\nnew\n"}, "gz")
    runtime = catalog.RUNTIMES["linux-x64"]
    monkeypatch.setitem(catalog.RUNTIMES, "linux-x64", dataclasses.replace(runtime, url="https://example.test/runtime-b2", sha256=hashlib.sha256(data).hexdigest(), size=len(data), version="b2"))
    by_url["https://example.test/runtime-b2"] = data
    installer._download = _downloader(by_url)
    installer._on_updated = updater = _Updater(installer)
    assert _by_id(_status(installer))["runtime"]["state"] == "update_available"
    installer.update(["runtime"], wait=True)
    assert installer.state()["state"] == "ready" and updater.calls == [["runtime"]]
    assert sorted(p.name for p in (installer.folder / "runtime").iterdir()) == ["llama-b2"]
    assert installer.paths("small")["server"].endswith("llama-b2/llama-server") and _status(installer)["state"] == "current"


def test_a_missing_part_is_downloaded_again_by_update(tmp_path, monkeypatch):
    installer, by_url = _installed(tmp_path, monkeypatch)
    (installer.folder / "model" / "m.gguf").unlink()
    installer._download = _downloader(by_url)
    assert installer.update(["model"], wait=True) == {"ok": True}
    assert (installer.folder / "model" / "m.gguf").is_file() and _status(installer)["state"] == "current"


def test_update_refuses_in_plain_words_when_there_is_nothing_to_do(tmp_path, monkeypatch):
    installer, _ = _installed(tmp_path, monkeypatch)
    assert "up to date" in installer.update()["error"]
    assert "is not one of them" in installer.update(["nope"])["error"]
    assert "not installed" in Installer(tmp_path / "empty", platform_id="linux-x64").update()["error"]


def test_update_checks_free_disk_before_downloading(tmp_path, monkeypatch):
    installer, by_url = _installed(tmp_path, monkeypatch)
    _new_model(monkeypatch, by_url)
    installer._free_disk = lambda p: 10
    result = installer.update()
    assert result["ok"] is False and "not enough free disk space" in result["error"] and "Your current AI still works" in result["error"]


# -- the controller and the routes ----------------------------------------------------------------------------------------------------

class _Llama:
    def __init__(self):
        self.log = []

    def start(self, server, model, *a):
        self.log.append(("start", model))

    def stop(self):
        self.log.append(("stop",))

    def running(self):
        return True


def _setup(tmp_path, monkeypatch, up=True):
    from maipai_bot_host.brain_setup import runner
    from maipai_bot_host.brain_setup.controller import BrainSetup

    by_url = _fake_items(monkeypatch)
    answers = [True]  # the install's own test turn needs the server to answer; the test flips it afterwards
    monkeypatch.setattr(runner, "wait_until_up", lambda url, **k: answers[0])
    installer = Installer(tmp_path / "stack", platform_id="linux-x64", downloader=_downloader(by_url), free_disk=lambda p: 10**12, memory=lambda: 16000, speech_runtime=lambda: True)
    # The test turn must never reach a model server that happens to run on this computer (the tests passed
    # only while a real host was up): the timing call is a stand-in here.
    timer = lambda base, model: {"reply": "ok", "first_word_seconds": 0.1, "seconds": 0.2}  # noqa: E731
    setup = BrainSetup(tmp_path / "robot.toml", tmp_path / "stack", installer=installer, llama=_Llama(), timer=timer)
    installer.start("small", wait=True)
    assert setup.apply("local", {})["ok"]
    setup.llama.log.clear()
    answers[0] = up
    return setup, by_url


def test_the_model_server_restarts_only_after_a_pressed_update_has_verified_the_new_file(tmp_path, monkeypatch):
    setup, by_url = _setup(tmp_path, monkeypatch)
    assert setup.check_updates()["found"] == 0 and setup.llama.log == []  # a check never touches the running model
    _new_model(monkeypatch, by_url)
    assert setup.check_updates()["found"] == 1 and setup.llama.log == []
    assert setup.mini_ai()["chip"]["state"] == "update_available" and setup.llama.log == []
    setup.installer._download = _downloader({**by_url, "https://example.test/model-v2": b"wrong"})
    setup.update(["model"])
    setup.installer._thread.join()
    assert setup.installer.state()["state"] == "failed" and setup.llama.log == []  # a failed download never restarts it
    setup.installer._download = _downloader(by_url)
    setup.update()
    setup.installer._thread.join()
    assert setup.installer.state()["state"] == "ready"
    assert [entry[0] for entry in setup.llama.log] == ["stop", "start"] and setup.llama.log[1][1].endswith("m.gguf")


def test_a_new_model_that_never_answers_leaves_the_old_one_running(tmp_path, monkeypatch):
    setup, by_url = _setup(tmp_path, monkeypatch, up=False)
    old = (tmp_path / "stack" / "model" / "m.gguf").read_bytes()
    _new_model(monkeypatch, by_url)
    setup.installer._download = _downloader(by_url)
    setup.update()
    setup.installer._thread.join()
    assert setup.installer.state()["code"] == "update_reverted" and (tmp_path / "stack" / "model" / "m.gguf").read_bytes() == old
    assert [entry[0] for entry in setup.llama.log] == ["stop", "start", "stop", "start"]  # the second pair brings the old model back


def test_check_for_updates_says_where_updates_come_from(tmp_path, monkeypatch):
    setup, by_url = _setup(tmp_path, monkeypatch)
    nothing = setup.check_updates()
    assert nothing["ok"] and nothing["found"] == 0 and nothing["message"] == "Updates come with host updates; this host's catalog has nothing newer."
    _new_model(monkeypatch, by_url)
    assert "Update all" in setup.check_updates()["message"]
    from maipai_bot_host.brain_setup.controller import BrainSetup

    empty = BrainSetup(tmp_path / "x.toml", tmp_path / "none", installer=Installer(tmp_path / "none", platform_id="linux-x64"))
    assert empty.check_updates()["ok"] is False and empty.mini_ai()["chip"] == {"show": False}


def test_the_view_and_the_routes_carry_the_update_state(tmp_path, monkeypatch):
    from maipai_body.settings_sim import build

    setup, by_url = _setup(tmp_path, monkeypatch)
    _new_model(monkeypatch, by_url)
    assert setup.view()["updates"]["state"] == "update_available" and setup.view()["chip"]["state"] == "update_available"
    backend, _ = build(tmp_path / "b")
    backend.brain_setup = setup
    status, _, body = backend.route_get("/api/stackchan/brain/mini-ai", "en", True)
    payload = json.loads(body)
    assert status == 200 and payload["chip"]["state"] == "update_available" and payload["chip"]["label"] == "Small" and payload["status"]["updates"] == 1
    assert backend.route_get("/api/stackchan/brain/mini-ai", "en", False)[0] == 403
    assert backend.route_post("/api/stackchan/brain/check-updates", {}, False)[0] == 403
    assert backend.route_post("/api/stackchan/brain/update", {}, False)[0] == 403
    assert backend.route_post("/api/stackchan/brain/check-updates", {}, True)[1]["found"] == 1
    assert backend.route_post("/api/stackchan/brain/update", {"components": ["nope"]}, True)[0] == 400
    assert backend.route_post("/api/stackchan/brain/update", {"components": ["model"]}, True)[0] == 200
    setup.installer._thread.join()
    assert setup.installer.state()["state"] == "ready"


# -- the Home chip and the AI page block in a real browser --------------------------------------------------------------------------------

def test_the_home_hero_script_has_the_chip_and_its_four_dots() -> None:
    from tests import engine_js

    aipaths = engine_js.module("aipaths")
    from maipai_body import settings_ui_p_home as home

    chip = engine_js.module("minichip")  # the chip is the shared module now
    assert "miniChip(c.x.b)" in home.JS and "AIP.focus='updates'" in chip.JS and "/api/stackchan/brain/mini-ai" in chip.JS.replace("__API__", "/api/stackchan")
    for state in ("update_available", "downloading", "failed"):
        assert f".mchip.{state} .dotl" in chip.CSS
    assert "id:'aipupdates'" in aipaths.JS and "'/api/stackchan/brain/update'" in aipaths.JS and "'/api/stackchan/brain/check-updates'" in aipaths.JS
    assert "Update all" in aipaths.JS and "Check for updates" in aipaths.JS


def _chrome_page(tmp_path, monkeypatch, size=(1400, 900)):
    import pytest

    from tests.chrome_cdp import CHROME, ChromePage

    if CHROME is None:
        pytest.skip("Chrome is not installed")
    from maipai_bot_host.settings_server import SettingsServer
    from maipai_body.settings_sim import build

    setup, by_url = _setup(tmp_path / "s", monkeypatch)
    backend, _ = build(tmp_path / "b")
    backend.brain_setup = setup
    server = SettingsServer(backend, "127.0.0.1", 0)
    server.start()
    return setup, by_url, server, ChromePage(tmp_path / "chrome", size)


def test_chrome_the_home_chip_shows_the_tier_and_one_dot_per_state_and_opens_the_updates_block(tmp_path, monkeypatch):
    setup, by_url, server, page = _chrome_page(tmp_path, monkeypatch, (390, 844))
    try:
        with page:
            def chip():
                page.goto(f"http://127.0.0.1:{server.port}/settings/home")
                page.wait_for("!!document.querySelector('.mchip')")
                return page.eval("JSON.stringify({s:document.querySelector('.mchip').dataset.state,t:document.querySelector('.mchip').innerText.replace(/\\n/g,' '),dot:getComputedStyle(document.querySelector('.mchip .dotl')).backgroundColor})")

            current = json.loads(chip())
            assert current["s"] == "current" and current["t"] == "Mini AI \u00b7 Small Up to date"
            _new_model(monkeypatch, by_url)
            amber = json.loads(chip())
            assert amber["s"] == "update_available" and amber["t"].endswith("Update available") and amber["dot"] != current["dot"]
            setup.installer._set(state="downloading", updating=["model"], percent=40)
            blue = json.loads(chip())
            assert blue["s"] == "downloading" and blue["t"].endswith("Updating 40%") and blue["dot"] not in (current["dot"], amber["dot"])
            setup.installer._set(state="failed", updating=["model"], percent=40, code="update_stopped", message="x")
            red = json.loads(chip())
            assert red["s"] == "failed" and red["t"].endswith("Update failed") and red["dot"] not in (current["dot"], amber["dot"], blue["dot"])
            page.click(".mchip")
            page.wait_for("!!document.getElementById('aipupdates')")
            page.wait_for("document.activeElement&&document.activeElement.id==='aipupdates'")
            assert page.eval("location.pathname") == "/settings/ai" and 0 <= page.eval("document.getElementById('aipupdates').getBoundingClientRect().top") < 844
            assert "The download stopped at 40%. Your current AI still works. Try again." in page.eval("document.getElementById('aipupdates').innerText")
    finally:
        server.stop()


def test_chrome_the_updates_block_updates_from_the_button_and_says_nothing_to_do_when_current(tmp_path, monkeypatch):
    setup, by_url, server, page = _chrome_page(tmp_path, monkeypatch)
    try:
        with page:
            page.goto(f"http://127.0.0.1:{server.port}/settings/ai")
            page.wait_for("!!document.getElementById('aipupdates')")
            assert "Everything is up to date." in page.eval("document.getElementById('aipupdates').innerText") and page.eval("!document.querySelector('.aipupone')")
            page.click(".aipcheck")
            page.wait_for("document.getElementById('aipupdates').innerText.includes('has nothing newer')")
            assert "Updates come with host updates; this host's catalog has nothing newer." in page.eval("document.getElementById('aipupdates').innerText")
            _new_model(monkeypatch, by_url)
            page.goto(f"http://127.0.0.1:{server.port}/settings/ai")
            page.wait_for("!!document.querySelector('.aipupone[data-part=model]')")
            assert page.eval("!document.querySelector('.aipupall')")  # one part: no Update all
            old = (setup.installer.folder / "model" / "m.gguf").read_bytes()
            page.click(".aipupone[data-part=model]")
            page.wait_for("document.getElementById('aipupdates').innerText.includes('The update is installed and your AI is running it.')", timeout=30)
            assert (setup.installer.folder / "model" / "m.gguf").read_bytes() != old and "Everything is up to date." in page.eval("document.getElementById('aipupdates').innerText")
    finally:
        server.stop()


# -- translations --------------------------------------------------------------------------------------------------------------------------

def _new_sentences():
    """Every sentence the Updates block, the Home chip and the status words can show."""
    import re

    from tests import engine_js

    aipaths = engine_js.module("aipaths")
    from maipai_body import settings_ui_p_home as home
    from maipai_bot_host.brain_setup import installer

    asked = set()
    for js in (aipaths.JS, home.JS):
        asked |= {k.replace("\\'", "'") for k in re.findall(r"T\('((?:[^'\\]|\\.)*)'\)", js)} | set(re.findall(r'T\("([^"]*)"\)', js))
    server = set(updates.REASONS.values()) | set(updates.NAMES.values()) | set(updates.CHIP_TEXT.values()) | set(updates.TIER_LABELS.values())
    server |= {"An install or update is already running. Wait for it, or press Stop.", "MaiPai Mini AI is not installed. Install it before updating.", "Everything is up to date. No download was started."}
    source = (__import__("inspect").getsource(installer.Installer._run_update))
    server |= {m.replace("\\'", "'") for m in re.findall(r'"((?:The download|A downloaded|The new version|The update|Update stopped)[^"{]*)"', source)}
    server.discard("The download stopped at {percent}%. Your current AI still works. Try again.")
    from maipai_bot_host import i18n_literals

    return asked, server | {"The download stopped at {percent}%. Your current AI still works. Try again."} | set(i18n_literals._MINI_UPDATES)


def test_every_new_mini_ai_update_sentence_is_translated_in_every_language():
    import re

    from maipai_bot_host import i18n

    asked, sentences = _new_sentences()
    assert len(sentences) > 35
    en = i18n.catalog("en")
    missing = sorted(k for k in asked | sentences if k not in en and f"settings.ui.{k}" not in en and k != "net_error")
    assert not missing, f"words missing from i18n_literals.py: {missing[:3]}"
    proper = {"Mini AI", "Tiny", "Small", "Medium", "Large", "Hearing", "Legacy", "Updating", "Update", "Updates", "Voice"}
    for code in i18n.ALL_LANGUAGES:
        words = i18n.catalog(code)
        for key in sorted(sentences):
            if key == "net_error":
                continue
            text = words.get(key) or words.get(f"settings.ui.{key}", "")
            assert text.strip(), f"{code}: no words for {key!r}"
            assert sorted(re.findall(r"\{[^{}]*\}", text)) == sorted(re.findall(r"\{[^{}]*\}", key)), f"{code}: placeholders of {key!r}"
            assert "\u2014" not in text
            if code != "en" and key not in proper and not key.startswith(("Qwen", "Moonshine", "Piper")) and len(key) > 12:
                assert text != key, f"{code}: {key!r} is still English"


def test_the_tier_one_drafts_of_the_update_words_exist_for_all_seven_languages():
    import json

    from maipai_bot_host import i18n_literals, i18n_tier1

    keys = sorted(i18n_literals._MINI_UPDATES)
    for code in i18n_tier1.CODES:
        data = json.loads((i18n_tier1.DIR / f"{code}_mini_updates.json").read_text(encoding="utf-8"))
        assert data["lang"] == code and sorted(data["strings"]) == keys and all(v.strip() for v in data["strings"].values())
