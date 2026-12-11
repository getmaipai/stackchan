# ruff: noqa: E501
"""Personalize > Volume says so when the saved volume is 0 or the robot is saved as muted (2026-11-20: a robot heard its wake word and answered at volume 0, so nobody heard it).
Placement: host tests."""

from __future__ import annotations

from pathlib import Path

import pytest

from maipai_bot_host.settings_server import SettingsServer
from maipai_body.settings_sim import DEN, KITCHEN, build
from tests.chrome_cdp import CHROME, ChromePage
from tests.wizard_kit import ERRORS, NoUsb

needs_chrome = pytest.mark.skipif(CHROME is None, reason="Chrome is not installed")


def _page(tmp_path: Path, saved: dict) -> tuple[SettingsServer, ChromePage]:
    backend, _units = build(tmp_path / "data", den_online=True, batteries={KITCHEN: 82, DEN: 41}, faces={KITCHEN: {"color": "mint"}, DEN: {"color": "rose"}})
    backend.install_service = NoUsb()
    backend.store.update(KITCHEN, saved)
    server = SettingsServer(backend, "127.0.0.1", 0)
    server.start()
    page = ChromePage(tmp_path / "profile", (1100, 1000), before=ERRORS)
    page.goto(f"http://127.0.0.1:{server.port}/settings#personalize")
    page.wait_for("document.querySelector('.vrow')")
    return server, page


@needs_chrome
def test_chrome_a_saved_volume_of_zero_is_said_in_plain_words_and_clears_when_raised(tmp_path: Path) -> None:
    server, page = _page(tmp_path, {"volume": 0})
    try:
        assert page.eval("document.querySelector('.volhint').hidden") is False
        assert page.text(".volhint") == "Volume is 0: the robot will not be heard."
        page.eval("(()=>{const i=document.querySelector('.vrow input[type=range]');i.value=40;i.dispatchEvent(new Event('input',{bubbles:true}))})()")
        assert page.eval("document.querySelector('.volhint').hidden") is True
        assert not page.eval("window.__errs").__len__()
    finally:
        page.close()
        server.stop()


@needs_chrome
def test_chrome_a_normal_volume_shows_no_hint(tmp_path: Path) -> None:
    server, page = _page(tmp_path, {"volume": 60})
    try:
        assert page.eval("document.querySelector('.volhint').hidden") is True
    finally:
        page.close()
        server.stop()
