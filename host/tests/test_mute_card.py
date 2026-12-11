# ruff: noqa: E501
"""The Home robot cards explain mute and zero volume, with fixes on existing device routes."""

from __future__ import annotations

from maipai_body import settings_ui_p_home as home
from maipai_body import settings_ui_shell as shell
from maipai_bot_host.settings_server import SettingsServer
from maipai_body.settings_sim import KITCHEN, build
from tests.chrome_cdp import CHROME, ChromePage
from tests.wizard_kit import ERRORS, NoUsb

import pytest

needs_chrome = pytest.mark.skipif(CHROME is None, reason="Chrome is not installed")


def test_card_script_has_status_lines_hint_actions_and_confirmation() -> None:
    for text in (
        "Muted: the robot does not listen.",
        "(muted on the robot\\'s face)",
        "(muted from the dashboard)",
        "Unmute",
        "Volume is 0: the robot will not be heard.",
        "Raise",
        "Tap the robot\\'s face to mute or unmute.",
        "Turn the microphone on? The robot will listen again.",
    ):
        assert text in home.JS
    assert "privacy.mute===true" in home.JS
    assert "src==='face'" in home.JS
    assert "saved.volume===0" in home.JS


def test_card_actions_use_the_microphone_and_volume_device_routes_once(tmp_path) -> None:
    backend, units = build(tmp_path)
    units[KITCHEN].privacy.update(muted=True, mute_source="face")

    status, result = backend.route_post(f"/api/stackchan/unit/{KITCHEN}/device", {"mute": False}, True)
    assert status == 200 and result["ok"]
    assert units[KITCHEN].privacy["muted"] is False

    status, result = backend.route_post(f"/api/stackchan/unit/{KITCHEN}/device", {"volume": 40}, True)
    assert status == 200 and result["ok"]
    assert units[KITCHEN].device["self.audio_speaker.set_volume"]["volume"] == 40
    assert [name for name, _args in units[KITCHEN].calls if name in {"self.privacy.set", "self.audio_speaker.set_volume"}][-2:] == [
        "self.privacy.set",
        "self.audio_speaker.set_volume",
    ]


def test_mute_source_words_and_only_known_zero_volume_are_gated_in_card_builder() -> None:
    body = home.JS[home.JS.index("function cardNotices(") : home.JS.index("async function unmuteRobot(")]
    assert "src==='face'?T('(muted on the robot\\'s face)'):T('(muted from the dashboard)')" in body
    assert "if(saved.volume===0)" in body
    assert "if(!u.online)return[]" in body


def test_existing_switch_and_volume_setter_routes_are_reused() -> None:
    assert "swRow(T('Microphone off')" in shell.JS
    assert "dev({volume:x})" in shell.JS
    assert "save(unitPath(id,'device'),{mute:false},true)" in home.JS
    assert "save(unitPath(id,'device'),{volume:40},true)" in home.JS


@needs_chrome
@pytest.mark.parametrize(
    ("source", "wording"),
    [
        ("face", "(muted on the robot's face)"),
        ("dashboard", "(muted from the dashboard)"),
    ],
)
def test_chrome_home_shows_mute_and_zero_volume_fixes(tmp_path, source, wording) -> None:
    backend, _units = build(tmp_path / "data", den_online=True)
    backend.install_service = NoUsb()
    backend.store.update(KITCHEN, {"volume": 0})
    backend.device.overview = lambda _unit, _lang=None: {
        "ok": True,
        "reachable": True,
        "battery": {"percent": 78, "charging": True},
        "privacy": {"mute": True, "mute_source": source},
        "light": None,
    }
    server = SettingsServer(backend, "127.0.0.1", 0)
    server.start()
    try:
        with ChromePage(tmp_path / "profile", (1100, 1000), before=ERRORS) as page:
            page.goto(f"http://127.0.0.1:{server.port}/settings#home")
            page.wait_for("document.querySelector('.hero .cardnotice')")
            notices = page.text(".hero")
            assert "Muted: the robot does not listen." in notices
            assert wording in notices
            assert "Volume is 0: the robot will not be heard." in notices
            assert "Tap the robot's face to mute or unmute." in notices
            assert page.eval("[...document.querySelectorAll('.hero .cardaction')].some(b=>b.textContent==='Unmute')")
            assert page.eval("[...document.querySelectorAll('.hero .cardaction')].some(b=>b.textContent==='Raise')")
    finally:
        server.stop()
