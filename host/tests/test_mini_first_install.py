"""First run of the built-in Mini AI in a temp folder with a mocked downloader: the suggested tier, the written config and the defaults."""

from __future__ import annotations

from types import SimpleNamespace

import pytest

from maipai_bot_host.brain.local_tools import built_in_model_active
from maipai_bot_host.brain_setup import catalog, modes, runner
from maipai_bot_host.brain_setup.controller import BrainSetup
from maipai_bot_host.brain_setup.installer import Installer
from maipai_body.config import load_config
from tests.test_brain_setup import _downloader, _fake_items

GB = 1000


@pytest.mark.parametrize("platform,gpu,memory_gb,expected", [
    ("macos-arm64", True, 4, "tiny"), ("macos-arm64", True, 8, "small"), ("macos-arm64", True, 16, "medium"),
    ("macos-arm64", True, 32, "large"), ("macos-arm64", True, 128, "large"),
    ("linux-x64", False, 4, "tiny"), ("linux-x64", False, 8, "tiny"), ("linux-x64", False, 16, "small"),
    ("linux-x64", False, 32, "medium"), ("linux-x64", False, 128, "medium"),
    ("linux-x64", True, 8, "small"), ("linux-x64", True, 16, "medium"), ("linux-x64", True, 32, "large"),
    ("linux-arm64", False, 16, "small"),
])
def test_the_picker_preselects_the_tier_for_memory_and_backend(tmp_path, monkeypatch, platform, gpu, memory_gb, expected):
    monkeypatch.setattr(catalog, "gpu_backend_available", lambda *a, **k: gpu)
    overview = Installer(tmp_path / "stack", platform_id=platform, free_disk=lambda p: 10**12, memory=lambda: memory_gb * GB).overview()
    assert overview["supported"] and overview["recommended"] == expected
    assert list(overview["options"]) == ["tiny", "small", "medium", "large"]


def _setup(tmp_path, monkeypatch, memory_mb=16000):
    by_url = _fake_items(monkeypatch)
    for tier in ("tiny", "medium", "large"):  # every tier uses the one small stand-in model file
        monkeypatch.setitem(catalog.MODELS, tier, catalog.MODELS["small"])
    monkeypatch.setattr(catalog, "SPEECH_TO_TEXT_TINY", catalog.SPEECH_TO_TEXT_BASE)
    monkeypatch.setattr(catalog, catalog._ITEM_NAMES["moonshine-tiny-en-int8"], catalog.SPEECH_TO_TEXT_BASE)
    config = tmp_path / "robot.toml"
    installer = Installer(tmp_path / "stack", platform_id="linux-x64", downloader=_downloader(by_url), free_disk=lambda p: 10**12, memory=lambda: memory_mb, speech_runtime=lambda: True)
    stopped = []
    llama = SimpleNamespace(running=lambda: False, stop=lambda: stopped.append(1), start=lambda *a, **k: None)
    setup = BrainSetup(config, tmp_path / "stack", installer=installer, llama=llama, timer=lambda base, model: {"model_first_word_s": 0.3})
    monkeypatch.setattr(runner, "wait_until_up", lambda *a, **k: True)
    monkeypatch.setattr(runner, "time_speech", lambda paths: {})
    return setup, config, stopped


@pytest.mark.parametrize("tier", ["tiny", "small", "medium", "large"])
def test_a_first_install_writes_the_tier_and_the_shipped_defaults(tmp_path, monkeypatch, tier):
    setup, config, _ = _setup(tmp_path, monkeypatch)
    assert setup.install(tier)["ok"]
    setup.installer._thread.join(10)
    assert setup.installer.state()["state"] == "ready"
    loaded = load_config(config)
    assert loaded.brain == "llm" and loaded.brain_route == "custom"
    assert loaded.llm.url == "http://127.0.0.1:8081" and loaded.llm.model == catalog.MODEL_NAMES[tier]
    assert loaded.local_stack.enabled and loaded.local_stack.choice == tier
    assert built_in_model_active(loaded)  # tools and search work for this tier
    assert loaded.packages.web_search.enabled and loaded.packages.chat_memory.enabled and not loaded.packages.recent_chats.enabled
    assert loaded.llm.history_messages == 8 and loaded.llm.persona and loaded.llm.stt_model_dir and loaded.llm.tts_model


def test_the_legacy_1_5b_install_keeps_working_and_changing_tier_downloads_first_and_keeps_it_until_the_new_one_answers(tmp_path, monkeypatch):
    setup, config, stopped = _setup(tmp_path, monkeypatch)
    stack = tmp_path / "stack"
    (stack / "model").mkdir(parents=True)
    (stack / "model" / "old.gguf").write_bytes(b"old")
    (stack / "installed.json").write_text('{"choice": "better", "platform": "linux-x64"}')
    config.write_text('brain = "llm"\nbrain_route = "custom"\n[llm]\nurl = "http://127.0.0.1:8081"\nmodel = "qwen2.5-1.5b-instruct"\n[local_stack]\nenabled = true\nchoice = "better"\n')
    loaded = load_config(config)
    assert built_in_model_active(loaded) and setup.installer.installed_choice() == "legacy_better"
    overview = setup.installer.overview()
    assert overview["installed"] and overview["recommended"] in catalog.VISIBLE_CHOICES  # the upgrade is offered as a choice
    assert (stack / "model" / "old.gguf").read_bytes() == b"old"  # nothing was downloaded or removed by looking
    legacy_model = stack / catalog.LEGACY_MODELS["better"].dest
    legacy_model.write_bytes(b"legacy")
    answered = []
    setup._timer = lambda base, model: (answered.append(legacy_model.is_file()), {"model_first_word_s": 0.3})[1]
    assert setup.install("medium")["ok"]  # the update path: download and check first, the old model stays until the new one answered
    setup.installer._thread.join(10)
    assert setup.installer.state()["state"] == "ready" and answered == [True] and not legacy_model.exists()
    loaded = load_config(config)
    assert loaded.local_stack.choice == "medium" and loaded.llm.model == catalog.MODEL_NAMES["medium"] and built_in_model_active(loaded)


def test_the_mode_writer_leaves_the_legacy_choice_loadable(tmp_path):
    config = tmp_path / "robot.toml"
    config.write_text('brain = "llm"\n')
    modes.apply_local(config, "better", {"stt_model_dir": "/x", "tts_model": "/y"})
    assert load_config(config).local_stack.choice == "better"
