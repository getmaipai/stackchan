# ruff: noqa: E501
"""One primary Pair now on Home, and it starts the pairing wizard directly (lane pairflow).

Home with an unpaired robot has one Pair now button, a blue primary one, in the Get started step; the hero keeps only the quiet notice line. The button opens the shared
pairing wizard (the pairing step is the same function the Away wizard uses as its step 0) without leaving Home: the six digits, Approve, tap Keep, a plain Paired summary,
then Home refreshes. Cancel says nothing was changed and puts the focus back on the button. The page tests run in headless Chrome against the settings stand-in and skip
without it. Placement: host tests."""

from __future__ import annotations

import json
import re
import time
from pathlib import Path
from typing import Any

import pytest

from maipai_body import settings_ui_p_network as network
from maipai_body import settings_ui_table as shell
from maipai_bot_host.settings_ui import wizard as wizard_ui
from maipai_bot_host.settings_server import SettingsServer
from maipai_body.settings_sim import KITCHEN, SimExchange, build
from tests.chrome_cdp import CHROME, ChromePage
from tests.wizard_kit import ERRORS, NoUsb, click_text, dlg_text, errors, phone, press, shot, step_title

needs_chrome = pytest.mark.skipif(CHROME is None, reason="Chrome is not installed")
NOTICE = "Not adopted yet. Plug it in with the USB cable."
SHOTS = Path(__file__).resolve().parents[2] / ".runs" / "shots"
SOURCE = shell.js()


# ---- one definition ----


def test_there_is_one_pairing_step_and_one_pairing_wizard_used_by_home_and_away() -> None:
    from maipai_body import settings_ui_unit as unit

    assert unit.JS.count("function pairStep(") == 1 and unit.JS.count("function pairWizard(") == 1 and "function pairStep(" not in wizard_ui.JS  # the bot's own, next to the shared dialogs
    assert "pairStep(" not in network.JS and "pairNowBox(" not in network.JS  # digit pairing is retired: the Away wizard's step 0 is a lock that says adopt first
    assert network.JS.count("'First, pair the robot'") == 0  # the title lives in pairStep only
    assert "pairWizard(" in SOURCE and SOURCE.count("function pairNowBox(") == 1


def test_the_hero_notice_has_no_button_and_no_pair_box() -> None:
    from maipai_body import settings_ui_p_home as home

    note = home.JS[home.JS.index("function pairNote(") : home.JS.index("function robotCard(")]
    assert "pairNowBox(" not in note and "h('button'" not in note and "pairWizard(" not in note and NOTICE in note


def test_the_wizard_says_nothing_was_changed_on_cancel_without_a_save() -> None:
    from maipai_body import settings_ui_unit as unit

    assert "o.nothing" in wizard_ui.JS and "Nothing was changed." in unit.JS


def test_the_new_words_are_in_every_language() -> None:
    from maipai_bot_host import i18n

    for code, words in i18n.CATALOG.items():
        for key in ("Paired", "Nothing was changed."):
            assert words.get(key), f"{code}: {key}"
    assert i18n.CATALOG["es"]["Paired"] != "Paired"


# ---- drawn and driven in Chrome ----


def _serve(tmp: Path, **kw: Any) -> tuple[SettingsServer, dict[str, Any], Any]:
    backend, units = build(tmp / "data", unit_paired=False, paired=False, **kw)
    backend.install_service = NoUsb()  # a robot on this computer's USB cable must not change a page test
    server = SettingsServer(backend, "127.0.0.1", 0)
    server.start()
    return server, units, backend


def _home(page: ChromePage, server: SettingsServer, tail: str = "#home") -> None:
    page.goto(f"http://127.0.0.1:{server.port}/settings{tail}")
    page.wait_for("document.querySelector('#view').dataset.home==='ready'")


def _focus_click(page: ChromePage, selector: str) -> None:
    """What a person does: the button takes focus, then the click."""
    page.wait_for(f"document.querySelector({json.dumps(selector)})")
    page.eval(f"(()=>{{const b=document.querySelector({json.dumps(selector)});b.focus();b.click()}})()")


PAIR_BTN = "#view .step button.pri"


@needs_chrome
def test_chrome_home_has_exactly_one_pair_now_and_it_is_the_blue_primary_button(tmp_path: Path) -> None:
    server, _units, _b = _serve(tmp_path)
    try:
        with ChromePage(tmp_path / "profile", (1100, 1200), before=ERRORS) as page:
            _home(page, server)
            found = page.eval("[...document.querySelectorAll('#view *')].filter(n=>n.children.length===0&&n.textContent.trim()==='Pair now').map(n=>n.tagName+'.'+[...n.classList].filter(c=>c!=='pb').join('.'))")
            assert found == ["BUTTON.btn.pri"], found
            assert page.eval("document.querySelectorAll('#view .btn.pri').length") == 1  # no second primary button while the hero notice shows
            assert page.eval("document.querySelectorAll('#view .hero .pnote button, #view .hero .pnote a, #view .hero .pnote input').length") == 0
            assert page.text("#view .hero .pnote .pnl") == NOTICE
            style = page.eval(f"(()=>{{const b=document.querySelector({PAIR_BTN!r}),s=getComputedStyle(b),a=getComputedStyle(document.documentElement).getPropertyValue('--ac').trim();return{{bg:s.backgroundColor,fg:s.color,ac:a,inStep:!!b.closest('.step')}}}})()")
            assert style["inStep"] and style["bg"] != "rgba(0, 0, 0, 0)" and style["bg"] != style["fg"]
            probe = page.eval("(()=>{const p=document.createElement('i');p.style.color=getComputedStyle(document.documentElement).getPropertyValue('--ac');document.body.append(p);const c=getComputedStyle(p).color;p.remove();return c})()")
            assert style["bg"] == probe  # the accent color, the one the wizard's Next uses
            assert errors(page) == []
    finally:
        server.stop()


@needs_chrome
def test_chrome_pair_now_opens_the_pairing_wizard_after_the_start_call_and_keeps_the_hash(tmp_path: Path) -> None:
    server, units, _b = _serve(tmp_path)
    try:
        with ChromePage(tmp_path / "profile", (1100, 1200), before=ERRORS) as page:
            _home(page, server)
            assert units[KITCHEN].pair_started == 0
            _focus_click(page, PAIR_BTN)
            page.wait_for("document.querySelector('dialog[open].wz input[inputmode=numeric]')")
            assert units[KITCHEN].pair_started == 1  # the dialog showed the digit field after the robot was asked to start
            assert page.eval("location.pathname") == "/settings/home"
            assert "Pair" in page.text("dialog[open] .wzt") and step_title(page)
            assert re.search(r"Type the six digits shown on the robot\. About [56] minutes left\.", dlg_text(page))
            assert page.eval("document.querySelectorAll('dialog[open] .pnb button.btn').length") == 0 or "Approve" in dlg_text(page)
            assert errors(page) == []
    finally:
        server.stop()


@needs_chrome
def test_chrome_cancel_closes_with_the_focus_back_on_the_button_and_says_nothing_was_changed(tmp_path: Path) -> None:
    server, units, _b = _serve(tmp_path)
    try:
        with ChromePage(tmp_path / "profile", (1100, 1200), before=ERRORS) as page:
            _home(page, server)
            _focus_click(page, PAIR_BTN)
            page.wait_for("document.querySelector('dialog[open].wz input[inputmode=numeric]')")
            click_text(page, "Cancel")
            page.wait_for("!document.querySelector('dialog[open]')")
            assert page.eval("document.activeElement.textContent") == "Pair now" and page.eval("document.activeElement.classList.contains('pri')")
            assert page.eval("[...document.querySelectorAll('#toasts .toast')].map(t=>t.textContent)") == ["Nothing was changed."]
            assert page.eval("location.pathname") == "/settings/home" and units[KITCHEN].seal_k is None
            _focus_click(page, PAIR_BTN)  # a second try opens the wizard again
            page.wait_for("document.querySelector('dialog[open].wz')")
            press(page, "Escape")
            page.wait_for("!document.querySelector('dialog[open]')")
            assert errors(page) == []
    finally:
        server.stop()


@needs_chrome
def test_chrome_the_whole_pairing_ends_in_a_paired_summary_and_home_loses_get_started_pair(tmp_path: Path) -> None:
    server, units, backend = _serve(tmp_path)
    backend.pair_exchange = SimExchange(units, keep=True)
    try:
        with ChromePage(tmp_path / "profile", (1100, 1200), before=ERRORS) as page:
            _home(page, server)
            assert page.eval("document.querySelector('#view .hero .ring').getAttribute('aria-label')") == "Get started 1/4"
            _focus_click(page, PAIR_BTN)
            page.wait_for("document.querySelector('dialog[open].wz input[inputmode=numeric]')")
            page.eval(f"(()=>{{const i=document.querySelector('dialog[open] input[inputmode=numeric]');i.value={SimExchange.DIGITS!r}}})()")
            click_text(page, "Approve")
            page.wait_for("document.querySelector('dialog[open]').innerText.includes('Waiting for you to tap Keep on the robot')", timeout=10)
            units[KITCHEN].tap_keep()  # the owner taps Keep on the robot
            page.wait_for("document.querySelector('dialog[open] .wzs')&&document.querySelector('dialog[open] .wzs').textContent==='Paired'", timeout=15)
            assert "The robot is paired." in dlg_text(page)
            click_text(page, "Done")
            page.wait_for("!document.querySelector('dialog[open]')")
            page.wait_for("document.querySelector('#view').dataset.home==='ready'&&document.querySelector('#view .hero .ring').getAttribute('aria-label')==='Get started 2/4'", timeout=10)
            assert page.eval("document.querySelectorAll('#view .hero .pnote').length") == 0
            assert page.eval("[...document.querySelectorAll('#view .step.done .rl')].map(n=>n.textContent).includes('Pair your robot')") and page.eval("document.querySelectorAll('#view .btn.pri').length") == 0
            assert page.eval("location.pathname") == "/settings/home" and errors(page) == []
    finally:
        server.stop()


@needs_chrome
def test_chrome_a_refusal_from_the_robot_is_said_in_the_dialog_with_a_way_to_try_again(tmp_path: Path) -> None:
    server, units, _b = _serve(tmp_path)
    units[KITCHEN].link_pair_error = "the unit is locked: unlock it first"
    try:
        with ChromePage(tmp_path / "profile", (1100, 1200), before=ERRORS) as page:
            _home(page, server)
            _focus_click(page, PAIR_BTN)
            page.wait_for("document.querySelector('dialog[open].wz')&&document.querySelector('dialog[open]').innerText.includes('The robot is locked')")
            assert "The robot is locked. Unlock it, then press Pair now." in dlg_text(page)
            assert page.eval("[...document.querySelectorAll('dialog[open] .pnb button')].some(b=>b.textContent==='Pair now')")
            units[KITCHEN].link_pair_error = ""
            click_text(page, "Pair now")
            page.wait_for("document.querySelector('dialog[open] input[inputmode=numeric]')")
    finally:
        server.stop()


@needs_chrome
def test_chrome_the_network_pair_page_button_also_opens_the_wizard(tmp_path: Path) -> None:
    server, units, _b = _serve(tmp_path)
    try:
        with ChromePage(tmp_path / "profile", (1100, 1200), before=ERRORS) as page:
            page.goto(f"http://127.0.0.1:{server.port}/settings/network/pair")
            page.wait_for("document.querySelector('#view .pnb button.btn')")
            _focus_click(page, "#view .pnb button.btn")
            page.wait_for("document.querySelector('dialog[open].wz input[inputmode=numeric]')")
            assert units[KITCHEN].pair_started == 1 and page.eval("location.pathname") == "/settings/network/pair"
            click_text(page, "Cancel")
            page.wait_for("!document.querySelector('dialog[open]')")
            assert errors(page) == []
    finally:
        server.stop()


@needs_chrome
def test_chrome_screenshots_on_desktop_and_phone(tmp_path: Path) -> None:
    server, _units, _b = _serve(tmp_path)
    try:
        for name, size in (("desktop", (1100, 900)), ("phone", (390, 800))):
            with ChromePage(tmp_path / f"profile-{name}", size, before=ERRORS) as page:
                if name == "phone":
                    phone(page)
                _home(page, server)
                shot(page, SHOTS / f"pairflow-home-{name}.png")
                _focus_click(page, PAIR_BTN)
                page.wait_for("document.querySelector('dialog[open].wz input[inputmode=numeric]')")
                time.sleep(0.6)  # the phone sheet slides up first
                shot(page, SHOTS / f"pairflow-dialog-{name}.png")
                assert page.eval("(()=>{const d=document.querySelector('dialog[open]').getBoundingClientRect();return d.right<=innerWidth+1&&d.bottom<=innerHeight+1})()")
    finally:
        server.stop()
