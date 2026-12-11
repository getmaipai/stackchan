# ruff: noqa: E501
"""The first-run path of a brand-new customer (settings_ui_p_addrobot.py): the full-screen Add a robot wizard (the hotspot way, behind #recovery since USB first; the welcome moved to test_usb_home.py) (lane welcome
changed the looks and the eight steps; tests/test_welcome.py holds the tests of the pictures, the radar, the ring and the fix buttons).

The page is drawn by headless Chrome when this machine has it (those tests skip otherwise). The stand-in host has no robot at the start; a fake exchange plays the
voice server: a unit "knocks" (it joins the found list), the six digits 123456 approve it, and it becomes a robot with a record. Words: every new sentence has a
translation in the six languages and a draft in the seven tier 1 languages."""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

import pytest

from maipai_bot_host import i18n, i18n_addrobot, i18n_tier1
from maipai_body import settings_ui_p_addrobot as addrobot
from maipai_body import settings_ui_p_home as home
from maipai_body import settings_ui_shell as shell
from maipai_body.bodies.stackchan.xiaozhi.link_exchange import ExchangeError
from maipai_bot_host.settings_server import SettingsServer
from maipai_body.settings_sim import KITCHEN, SIM_HOST, build
from tests.chrome_cdp import CHROME, ChromePage
from tests.wizard_kit import ERRORS, NoUsb, dlg_text, has_dialog, phone, step_title

needs_chrome = pytest.mark.skipif(CHROME is None, reason="Chrome is not installed")
JS = addrobot.JS
STEPS = ["Turn on your robot", "Join its Wi-Fi", "Open its setup page", "Type your computer's address", "Waiting for your robot", "Check the six digits", "Name your robot", "Your robot is ready"]


# ---- the source ----


def test_one_wizard_with_eight_steps_in_the_order_of_the_walkthrough() -> None:
    assert JS.count("wizard(") == 1 and "pairWizard" not in JS
    ids = re.findall(r"const (power|hotspot|setup|address|wait|pair|name|hello)=\{id:'", JS)
    assert ids == ["power", "hotspot", "setup", "address", "wait", "pair", "name", "hello"]
    assert "return[power,hotspot,setup,address,wait,pair,...brainSteps(ADDST,{skippable:true,hidden:()=>brainHidden(ADDST)}),name,hello]" in JS  # the shared brain steps sit between pair and name; they are left out when a brain is set


def test_the_wizard_uses_the_existing_routes_and_the_shared_pairing_box() -> None:
    for route in ("/api/stackchan/pairings/found", "/api/stackchan/pairings/code-entry", "/api/stackchan/settings"):
        assert route in JS, route
    assert "pairNowBox(" in JS and "unitSet(" in JS and "T('pair.approve')" in JS
    assert "nav('network','pair')" not in JS  # the quiet link of the old welcome is gone: nothing on Home opens the digits page any more


def test_the_empty_home_is_the_usb_welcome_and_the_wizard_has_no_button_on_it() -> None:
    from maipai_body import settings_ui_p_usb as usb

    assert "function emptyHome(" not in home.JS and "await emptyHome()" in home.JS
    assert "async function emptyHome(" in usb.JS and "async function emptyHome(" not in JS  # the welcome moved with USB first; this file keeps the hotspot wizard
    assert "addRobot(" not in usb.JS[usb.JS.index("async function emptyHome(") : usb.JS.index("/* Adopt, Rebuild and Set up again from scratch")]
    assert "addRobot({fresh:true})" in usb.JS[usb.JS.index("async function recoveryPage(") :]  # only the hidden recovery page opens it


def test_copy_has_a_try_catch_and_a_visible_fallback() -> None:
    body = JS[JS.index("async function copyValue(") : JS.index("/* the address card")]
    assert "navigator.clipboard.writeText" in body and "try{" in body and "catch" in body and "execCommand" in body
    assert ".select()" in JS[JS.index("function addrCard(") : JS.index("/* emptyHome(), the welcome")]


def test_no_em_dash_and_the_page_carries_the_module() -> None:
    assert "\u2014" not in JS and "\\u2014" not in JS
    assert JS in shell.js()


def test_the_robot_names_stay_in_english_in_every_language() -> None:
    for code in ("es", "fr", "de", "pt", "it", *i18n_tier1.CODES):
        words = i18n.CATALOG[code]
        for key in ("Setup code: the six digits on the robot screen.", "Home address: paste this address.", "Leave Travel key and Home hub private address empty, then tap Save. The robot says Joining for up to 30 seconds, then Saved."):
            for name in ("Setup code", "Home address", "Travel key", "Home hub private address", "Save", "Joining", "Saved"):
                if name in key:
                    assert name in words[key], f"{code}: {name} is on the robot's own page in English: {key}"


def test_every_new_sentence_is_translated_in_all_thirteen_languages() -> None:
    asked = set(re.findall(r"T\('((?:[^'\\]|\\.)*)'\)", JS)) | set(re.findall(r'T\("([^"]*)"\)', JS)) | set(re.findall(r"'(\d\. [^']*)'", JS))
    new = {k for k in asked if k in i18n_addrobot.KEYS}
    assert len(new) >= 12
    for code in i18n.ALL_LANGUAGES:
        words = i18n.catalog(code)
        for key in i18n_addrobot.KEYS:
            assert words.get(key, "").strip(), f"{code}: no words for {key!r}"
            if code != "en" and len(key) > 12:
                assert words[key] != key, f"{code}: {key!r} is still English"
    assert all("\u2014" not in v for c in i18n_addrobot.CATALOGS.values() for v in c.values())
    for code in i18n.ALL_LANGUAGES:
        assert "{time}" in i18n.catalog(code)["About {time} left in the setup window of the robot."], code


def test_the_sentences_the_page_asks_for_are_all_in_the_word_table() -> None:
    asked = set(re.findall(r"T\('((?:[^'\\]|\\.)*)'\)", JS)) | set(re.findall(r'T\("([^"]*)"\)', JS)) | set(re.findall(r"'(\d\. [^']*)'", JS))
    en = i18n.CATALOG["en"]
    missing = sorted(k for k in asked if k not in en and f"settings.ui.{k}" not in en)
    assert not missing, f"words missing from i18n_addrobot.py: {missing[:3]}"


# ---- drawn in Chrome ----


class FakeExchange:
    """The voice server's side: a knocking unit is in ``state['found']``; the right digits turn it into a robot with a record."""

    def __init__(self, state: dict[str, Any]) -> None:
        self.state = state

    def waiting_exchanges(self) -> list[str]:
        return list(self.state["found"])

    def approve_exchange(self, device_id: str, code: str, source: str = "", reserved: bool = True) -> None:
        if device_id not in self.state["found"]:
            raise ExchangeError("No pairing is waiting for this robot. Restart pairing on the robot.")
        if code != "123456":
            raise ExchangeError("The code did not match. Nothing was paired.")
        self.state["found"].remove(device_id)
        self.state["approved"][device_id] = {}


def _open(tmp_path: Path, *, size: tuple[int, int] = (1100, 1000), host: Any = None, shorten: bool = True) -> tuple[SettingsServer, ChromePage, dict[str, Any]]:
    backend, _units = build(tmp_path / "data")
    state: dict[str, Any] = {"found": [], "approved": {}}
    backend.devices = lambda: dict(state["approved"])
    backend.found_units = lambda: [{"device_id": d, "name": ""} for d in state["found"]]
    backend.pair_exchange = FakeExchange(state)
    backend.install_service = NoUsb()
    if host is not None:
        backend.host_lookup = host
    server = SettingsServer(backend, "127.0.0.1", 0)
    server.start()
    page = ChromePage(tmp_path / "profile", size, before=ERRORS)
    page.goto(f"http://127.0.0.1:{server.port}/settings#home")
    page.wait_for("document.querySelector('#view').dataset.home==='ready'")
    if shorten:
        page.eval("ADDPOLL_MS=120;ADDHELP_S=1;ADDKEEP_S=6;0")
    return server, page, state


def _close(server: SettingsServer, page: ChromePage) -> None:
    page.close()
    server.stop()


def _texts(page: ChromePage, selector: str) -> list[str]:
    return page.eval(f"[...document.querySelectorAll({json.dumps(selector)})].map(n=>n.textContent.replace(/\\s+/g,' ').trim())")


def _btn(page: ChromePage, label: str) -> None:
    ok = page.eval(f"(()=>{{const b=[...document.querySelectorAll('dialog[open] button')].find(x=>x.textContent.trim()==={label!r}&&!x.disabled&&x.getClientRects().length);if(!b)return false;b.click();return true}})()")
    assert ok, f"no enabled button {label!r}: {dlg_text(page)[:300]!r}"


def _next(page: ChromePage, title: str) -> None:
    _btn(page, "Next")
    page.wait_for(f"(document.querySelector('dialog[open] .wzs')||{{}}).textContent==={title!r}")


def _type(page: ChromePage, selector: str, value: str) -> None:
    page.eval(f"(()=>{{const i=document.querySelector({selector!r});i.value={value!r};i.dispatchEvent(new Event('input',{{bubbles:true}}));i.focus()}})()")


@needs_chrome
def test_chrome_a_computer_with_no_network_address_says_so_plainly_in_the_address_step(tmp_path: Path) -> None:
    server, page, _state = _open(tmp_path, host=lambda: {"host_lan_address": "", "host_name": ""})
    try:
        page.eval("ADDST.at='address';addRobot();0")
        page.wait_for("(document.querySelector('dialog[open] .wzs')||{}).textContent==='Type your computer\\'s address'")
        assert "This computer has no network address. Connect it to your home network, then reload." in dlg_text(page)
        assert page.eval("document.querySelectorAll('dialog[open] .addrline').length") == 0
    finally:
        _close(server, page)


@needs_chrome
def test_chrome_the_wizard_walks_from_power_on_to_a_named_robot_and_home_shows_get_started(tmp_path: Path) -> None:
    server, page, state = _open(tmp_path)
    try:
        page.eval("addRobot({fresh:true});0")
        page.wait_for("!!document.querySelector('dialog[open] .wzs')")
        assert step_title(page) == STEPS[0] and "Step 1/8" in dlg_text(page)
        _next(page, STEPS[1])
        assert "stackchan" in dlg_text(page)
        _next(page, STEPS[2])
        text = dlg_text(page)
        for field in ("Setup code", "Network", "Password", "Home address"):
            assert field in text, field
        _next(page, STEPS[3])
        assert SIM_HOST["host_lan_address"] in page.eval("[...document.querySelectorAll('dialog[open] .addrv')].map(i=>i.value).join(' ')")
        assert page.eval("[...document.querySelectorAll('dialog[open] .addrv')].every(i=>i.readOnly)") and "Copy" in _texts(page, "dialog[open] .addr button")
        _next(page, STEPS[4])
        assert "Looking for your robot" in dlg_text(page) and "left in the setup window" in dlg_text(page)
        page.wait_for("document.querySelector('dialog[open] .wzhelp:not([hidden])')")
        _btn(page, "Next")  # nothing found yet: the wizard says what to do and stays here
        assert step_title(page) == STEPS[4] and "has not shown up" in page.text("dialog[open] .wzerr")
        state["found"].append(KITCHEN)
        page.wait_for("document.querySelector('dialog[open] .radar.found')")
        assert page.eval("document.querySelectorAll('dialog[open] .wzhelp:not([hidden])').length") == 0
        _next(page, STEPS[5])
        assert "six digits" in dlg_text(page)
        _btn(page, "Next")  # not paired yet
        assert step_title(page) == STEPS[5] and "Not paired yet" in page.text("dialog[open] .wzerr")
        _type(page, "dialog[open] input.wzbig", "000000")
        _btn(page, "Approve")
        page.wait_for("document.querySelector('dialog[open]').innerText.includes('did not match')")
        _type(page, "dialog[open] input.wzbig", "123456")
        _btn(page, "Approve")
        page.wait_for(f"(document.querySelector('dialog[open] .wzs')||{{}}).textContent==={STEPS[6]!r}")
        assert state["approved"] and KITCHEN in state["approved"]
        _type(page, "dialog[open] input.wzbig", "Kitchen buddy")
        _next(page, STEPS[7])
        assert "Hello, I am Kitchen buddy." in dlg_text(page)
        _btn(page, "Done")
        page.wait_for("!document.querySelector('dialog[open]')&&document.querySelector('#view .hero')")
        view = page.eval("document.querySelector('#view').innerText")
        assert "Kitchen buddy" in view and "get started" in view.lower() and "Let's set up your StackChan" not in view and "@@bot@@" not in view
        assert page.eval("window.__errs").__len__() == 0
        assert not page.eval("ADDST.dev") and page.eval("ADDST.at") is None  # a finished wizard starts clean next time
    finally:
        _close(server, page)


@needs_chrome
def test_chrome_cancel_keeps_the_place_and_back_and_the_progress_line_go_back(tmp_path: Path) -> None:
    server, page, _state = _open(tmp_path)
    try:
        page.eval("addRobot({fresh:true});0")
        page.wait_for("!!document.querySelector('dialog[open] .wzs')")
        _next(page, STEPS[1])
        _btn(page, "Cancel")
        page.wait_for("!document.querySelector('dialog[open]')")
        assert page.eval("ADDST.at") == "hotspot"
        page.eval("addRobot();0")
        page.wait_for(f"(document.querySelector('dialog[open] .wzs')||{{}}).textContent==={STEPS[1]!r}")
        assert page.eval("document.querySelector('dialog[open] .wzprog').getAttribute('aria-valuenow')") == "2"
        _btn(page, "Back")
        page.wait_for(f"(document.querySelector('dialog[open] .wzs')||{{}}).textContent==={STEPS[0]!r}")
        assert not page.eval("[...document.querySelectorAll('dialog[open] button')].some(b=>b.textContent.trim()==='Back'&&b.getClientRects().length)")
    finally:
        _close(server, page)


@needs_chrome
def test_chrome_a_robot_that_is_already_found_opens_the_wizard_at_the_six_digits(tmp_path: Path) -> None:
    server, page, state = _open(tmp_path)
    try:
        state["found"].append(KITCHEN)
        page.eval(f"addRobot({{found:{{device_id:{KITCHEN!r},short:'4f:2a',name:''}}}});0")
        page.wait_for(f"(document.querySelector('dialog[open] .wzs')||{{}}).textContent==={STEPS[5]!r}")
        assert "Step 6/8" in dlg_text(page)
        _btn(page, "Back")
        page.wait_for(f"(document.querySelector('dialog[open] .wzs')||{{}}).textContent==={STEPS[4]!r}")
        assert "Found your robot" in dlg_text(page)
    finally:
        _close(server, page)


@needs_chrome
def test_chrome_a_robot_the_host_already_knows_skips_pairing_and_goes_to_its_name(tmp_path: Path) -> None:
    server, page, state = _open(tmp_path)
    try:
        page.eval("addRobot({fresh:true});0")
        page.wait_for("!!document.querySelector('dialog[open] .wzs')")
        for title in STEPS[1:5]:
            _next(page, title)
        state["approved"][KITCHEN] = {}  # it connects and already has a record
        page.wait_for("document.querySelector('dialog[open]').innerText.includes('already paired')")
        _next(page, STEPS[6])
        assert "Step 6/7" in dlg_text(page)
    finally:
        _close(server, page)


@needs_chrome
def test_chrome_the_phone_shows_the_wizard_full_screen_and_it_fits(tmp_path: Path) -> None:
    server, page, _state = _open(tmp_path, size=(390, 800))
    try:
        phone(page)
        page.eval("addRobot({fresh:true});0")
        page.wait_for("!!document.querySelector('dialog[open] .wzs')")
        for title in STEPS[1:4]:
            _next(page, title)
        assert has_dialog(page) and page.eval("(()=>{const d=document.querySelector('dialog[open]').getBoundingClientRect();return d.left>=0&&d.right<=innerWidth+1&&d.top<=1})()")
        assert page.eval("(()=>{const i=document.querySelector('dialog[open] .addr').getBoundingClientRect();return i.right<=innerWidth})()")
        assert page.eval("(()=>{const b=document.querySelector('dialog[open] .wzf .btn.pri').getBoundingClientRect();return b.bottom<=innerHeight&&b.height>=52})()")
    finally:
        _close(server, page)
