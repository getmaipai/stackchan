# ruff: noqa: E501
"""The left column of the dashboard (lane leftcol, owner request 2026-11-20): logo, robot selector, search, the six nav items, language and sponsors, top to bottom.

The robot selector is a dropdown under the logo (face thumbnail from the robot's own style and color, name, "<id tail> . <address>", an online dot); the search field is
full column width with Cmd+K or Ctrl+K; the top bar of the main pane is gone; on a phone both sit at the top of the page above the content. Rule tests read the page code;
the Chrome tests draw it against the settings stand-in (0, 1 and 3 robots) and use real key events. Chrome tests skip when this machine has no Chrome. Placement: host tests."""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

import pytest

from maipai_bot_host import i18n, i18n_tier1
from maipai_body import settings_ui_p_leftcol as lc
from maipai_body import settings_ui_table as shell
from maipai_bot_host.settings_server import SettingsServer
from maipai_body.settings_sim import ATTIC, DEN, FOUND, KITCHEN, build
from tests.chrome_cdp import CHROME, ChromePage
from tests.wizard_kit import NoUsb

needs_chrome = pytest.mark.skipif(CHROME is None, reason="Chrome is not installed")
NEW_WORDS = ("No robot yet", "Not connected", "Plug in another robot")
USB_CHIP = "aa:bb:cc:dd:ee:77"


# ---- the page code ----


def test_the_main_pane_has_no_top_bar_and_no_robot_chip_or_search_in_it() -> None:
    page_js = shell.js()
    body = page_js[page_js.index("function shell()") : page_js.index("function applyLocks")]  # the engine's chrome
    assert "class:'bar'" not in body and "id:'pick'" not in body and "id:'menu'" not in body and "id:'q'" not in body
    assert "findBlock()" in body and body.index("class:'brand'") < body.index("findBlock()") < body.index("class:'nv'")
    assert "HOOKS.leftTop()" in page_js[page_js.index("function findBlock()") :] and "leftTop:()=>lcSelector()" in page_js  # the robot selector goes on top of the search field
    assert ".bar .pick" not in shell.css() and ".bar .menu" not in shell.css()


def test_the_selector_is_a_listbox_button_with_the_right_roles() -> None:
    assert "'aria-haspopup':'listbox'" in lc.JS and "'aria-expanded'" in lc.JS and "role:'listbox'" in lc.JS and "role:'option'" in lc.JS
    assert "ArrowDown" in lc.JS and "ArrowUp" in lc.JS and "Escape" in lc.JS and re.search(r"function lcClose\([^)]*\)\{[^\n]*\.focus\(\)", lc.JS)


def test_the_selector_follows_the_page_through_the_existing_pick() -> None:
    assert "pick(o.u.device_id)" in lc.JS
    assert "function pickMenu(){lcToggle()}" in shell.js() and "function drawPick(){applyLocks()}" in shell.js()


def test_the_selector_never_opens_the_old_wizards() -> None:
    assert "addRobot(" not in lc.JS and "nav('network','pair')" not in lc.JS and "pairWizard(" not in lc.JS


def test_the_search_takes_cmd_k_and_the_panel_floats_over_the_pane_without_shifting_the_page() -> None:
    assert "e.metaKey||e.ctrlKey" in shell.js() and "'k'" in shell.js()  # the search is the engine's
    css = shell.css()
    assert re.search(r"\.hits\{[^}]*position:fixed", css) and "100dvh" in css
    assert re.search(r"\.rsl\{[^}]*position:fixed", lc.CSS)


def test_the_column_css_and_js_are_part_of_the_page() -> None:
    assert lc.CSS in shell.css() and lc.JS in shell.js()


def test_every_new_word_is_translated_in_all_thirteen_languages() -> None:
    asked = set(re.findall(r"\bT\('((?:[^'\\]|\\.)*)'\)", lc.JS))
    assert set(NEW_WORDS) <= asked
    missing = sorted(k for k in asked if k not in i18n.CATALOG["en"] and f"settings.ui.{k}" not in i18n.CATALOG["en"])
    assert not missing, f"words missing from the word tables: {missing}"
    assert set(i18n_tier1.CODES) <= set(i18n.ALL_LANGUAGES)
    for code in i18n.ALL_LANGUAGES:
        words = i18n.catalog(code)
        for key in NEW_WORDS:
            assert words.get(key, "").strip(), f"{code}: no words for {key!r}"
            assert "\u2014" not in words[key]
            if code != "en":
                assert words[key] != key, f"{code}: {key!r} is still English"


# ---- drawn in Chrome ----


class FakeInstall:
    """A scripted USB watch answer; counts how often the page asked."""

    def __init__(self, watch: dict[str, Any] | None = None) -> None:
        self.watch = watch or {"state": "none"}
        self.asked = 0

    def handle(self, method: str, rest: str, body: dict[str, Any]) -> tuple[int, dict[str, Any]]:
        if rest == "watch":
            self.asked += 1
            return 200, dict(self.watch)
        if rest == "release":
            return 200, {"version": "1.6.0-maipai.1", "ok": True}
        return 404, {"error": "not found"}


def _open(tmp_path: Path, tail: str = "#home", *, size: tuple[int, int] = (1100, 900), install: Any = None, **kw: Any) -> tuple[SettingsServer, ChromePage]:
    backend, _units = build(tmp_path / "data", **kw)
    backend.install_service = install or NoUsb()
    server = SettingsServer(backend, "127.0.0.1", 0)
    server.start()
    page = ChromePage(tmp_path / "profile", size)
    page.goto(f"http://127.0.0.1:{server.port}/settings{tail}")
    page.wait_for("document.querySelector('#pick')&&document.querySelector('#pick').dataset.ready==='1'")
    return server, page


def _close(server: SettingsServer, page: ChromePage) -> None:
    page.close()
    server.stop()


def _texts(page: ChromePage, selector: str) -> list[str]:
    return page.eval(f"[...document.querySelectorAll({json.dumps(selector)})].map(n=>n.textContent.replace(/\\s+/g,' ').trim())")


KEYS = {
    "ArrowDown": (40, "ArrowDown"), "ArrowUp": (38, "ArrowUp"), "Enter": (13, "Enter"), "Escape": (27, "Escape"), "Home": (36, "Home"), "End": (35, "End"), "Tab": (9, "Tab"),
}


def _press(page: ChromePage, key: str, *, ctrl: bool = False, meta: bool = False) -> None:
    """A real key press (the browser's own default actions run), by the DevTools protocol."""
    modifiers = (2 if ctrl else 0) | (4 if meta else 0)
    if key in KEYS:
        code, name = KEYS[key]
        extra = {"text": "\r"} if key == "Enter" else {}
    else:
        code, name, extra = ord(key.upper()), "Key" + key.upper(), ({} if (ctrl or meta) else {"text": key})
    page.call("Input.dispatchKeyEvent", type="keyDown", modifiers=modifiers, key=key, code=name, windowsVirtualKeyCode=code, **extra)
    page.call("Input.dispatchKeyEvent", type="keyUp", modifiers=modifiers, key=key, code=name, windowsVirtualKeyCode=code)


def _active(page: ChromePage) -> str:
    return page.eval("(document.activeElement.id||'')+'|'+(document.activeElement.dataset.id||document.activeElement.dataset.kind||'')")


def _open_menu(page: ChromePage) -> None:
    page.click("#pick")
    page.wait_for("document.querySelector('#pick').getAttribute('aria-expanded')==='true'&&!document.querySelector('#menu').hidden")


def _options(page: ChromePage) -> list[str]:
    return _texts(page, "#menu [role=option]")


@needs_chrome
def test_chrome_no_robot_says_no_robot_yet_with_a_gray_dot_and_plug_in_a_robot_opens_home(tmp_path: Path) -> None:
    server, page = _open(tmp_path, "#home", approved=())
    try:
        assert page.text("#pick .rsn") == "No robot yet" and page.eval("document.querySelector('#pick .rsd').className") == "rsd off"
        assert page.eval("document.querySelectorAll('#pick .rss').length") == 1 and page.text("#pick .rss") == ""
        _open_menu(page)
        assert _options(page) == ["Plug in a robot"]
        page.eval("document.querySelector('#menu [data-kind=plug]').click()")
        page.wait_for("location.pathname==='/settings/home'&&document.querySelector('#menu').hidden")
    finally:
        _close(server, page)


@needs_chrome
def test_chrome_one_robot_shows_face_name_id_tail_address_and_a_green_dot(tmp_path: Path) -> None:
    server, page = _open(tmp_path, "#home", approved=(KITCHEN,))
    try:
        assert page.text("#pick .rsn") == "Kitchen"
        assert page.text("#pick .rss") == "\u202610:01 \u00b7 192.0.2.41"
        assert page.eval("document.querySelector('#pick .rsd').className") == "rsd on"
        assert page.eval("document.querySelectorAll('#pick .rsf canvas').length") == 1
        page.wait_for("(()=>{const c=document.querySelector('#pick canvas');const d=c.getContext('2d').getImageData(0,0,c.width,c.height).data;let n=0;for(let i=0;i<d.length;i+=4)if(d[i]+d[i+1]+d[i+2]>120)n++;return n>20})()")
        _open_menu(page)
        assert _options(page) == ["Kitchen\u202610:01 \u00b7 192.0.2.41", "Plug in another robot"]
        assert page.eval("document.querySelector('#menu').getAttribute('role')") == "listbox" and page.eval("document.querySelector('#menu [data-id]').getAttribute('aria-selected')") == "true"
    finally:
        _close(server, page)


@needs_chrome
def test_chrome_three_robots_list_each_with_its_own_face_and_switching_calls_pick(tmp_path: Path) -> None:
    server, page = _open(tmp_path, "#home", robots=3)
    try:
        _open_menu(page)
        assert _options(page) == ["Kitchen\u202610:01 \u00b7 192.0.2.41", "Den\u202610:02 \u00b7 Not connected", "Attic\u202610:03 \u00b7 192.0.2.43", "Plug in another robot"]
        assert page.eval("[...document.querySelectorAll('#menu [data-kind=robot] .rsd')].map(d=>d.className)") == ["rsd on", "rsd off", "rsd on"]
        assert page.eval("[...document.querySelectorAll('#menu [data-kind=robot]')].map(o=>o.getAttribute('aria-selected'))") == ["true", "false", "false"]
        face = "(sel=>{const c=document.querySelector(sel);if(!c)return null;const d=c.getContext('2d').getImageData(0,0,c.width,c.height).data;let r=0,g=0,b=0,n=0;for(let i=0;i<d.length;i+=4){if(d[i]+d[i+1]+d[i+2]>120){r+=d[i];g+=d[i+1];b+=d[i+2];n++}}return n?[r/n,g/n,b/n]:null})"
        page.wait_for(f"{face}('#menu [data-id=\"{DEN}\"] canvas')")
        kitchen, den = page.eval(f"{face}('#menu [data-id=\"{KITCHEN}\"] canvas')"), page.eval(f"{face}('#menu [data-id=\"{DEN}\"] canvas')")
        assert kitchen and den, "each robot in the list draws its own face"
        page.eval(f"document.querySelector('#menu [data-id=\"{DEN}\"]').click()")
        page.wait_for("UNIT.device_id==='" + DEN + "'&&document.querySelector('#view .hero .hn').textContent==='Den'")
        assert page.text("#pick .rsn") == "Den" and page.text("#pick .rss") == "\u202610:02 \u00b7 Not connected" and page.eval("document.querySelector('#pick .rsd').className") == "rsd off"
        assert page.eval("document.querySelector('#menu').hidden") is True and _active(page).startswith("pick|")
        page.eval(f"pick('{ATTIC}')")  # the existing pick(id) moves the selector too
        page.wait_for("document.querySelector('#pick .rsn').textContent==='Attic'")
    finally:
        _close(server, page)


@needs_chrome
def test_chrome_unadopted_robots_follow_the_adopted_ones_then_the_plug_in_row(tmp_path: Path) -> None:
    fake = FakeInstall({"state": "new", "port": "/dev/sim", "chip_id": USB_CHIP, "description": "USB JTAG/serial debug unit"})
    server, page = _open(tmp_path, "#home", approved=(KITCHEN,), found=(FOUND,), install=fake)
    try:
        _open_menu(page)
        page.wait_for("document.querySelectorAll('#menu [data-kind=new]').length===2")
        opts = _options(page)
        assert opts[0].startswith("Kitchen") and opts[-1] == "Plug in another robot"
        assert any("New robot found" in o and "ee:77" in o and "Adopt" in o for o in opts) and any("Found a robot" in o and "4f:2a" in o for o in opts)
        assert page.eval("[...document.querySelectorAll('#menu [data-kind=new] .rsd')].every(d=>d.className==='rsd new')")
        assert page.eval("[...document.querySelectorAll('#menu [role=option]')].map(o=>o.dataset.kind)") == ["robot", "new", "new", "plug"]
        page.wait_for("document.querySelector('#view').dataset.home==='ready'")  # the page draws the hero after it has read the robots
        assert page.eval("document.querySelectorAll('#view .hero').length") == 1 and page.text("#pick .rsn") == "Kitchen"  # an unadopted robot never becomes the selected one
        page.eval("document.querySelector('#menu [data-kind=new]').click()")  # Adopt opens the install sheet
        page.wait_for("!!document.querySelector('dialog[open]')")
    finally:
        _close(server, page)


@needs_chrome
def test_chrome_the_selector_works_by_keyboard(tmp_path: Path) -> None:
    server, page = _open(tmp_path, "#home", robots=3)
    try:
        page.eval("document.querySelector('#pick').focus()")
        assert page.eval("document.querySelector('#pick').getAttribute('aria-haspopup')") == "listbox" and page.eval("document.querySelector('#pick').getAttribute('aria-expanded')") == "false"
        _press(page, "ArrowDown")
        page.wait_for("document.querySelector('#pick').getAttribute('aria-expanded')==='true'")
        assert _active(page) == "|" + KITCHEN  # focus lands on the selected robot
        _press(page, "ArrowDown")
        assert _active(page) == "|" + DEN
        _press(page, "ArrowDown")
        _press(page, "ArrowDown")
        assert _active(page) == "|plug"
        _press(page, "ArrowDown")
        assert _active(page) == "|plug"  # stops at the last row
        _press(page, "Home")
        assert _active(page) == "|" + KITCHEN
        _press(page, "End")
        _press(page, "ArrowUp")
        assert _active(page) == "|" + ATTIC
        _press(page, "Escape")
        page.wait_for("document.querySelector('#menu').hidden")
        assert _active(page) == "pick|" + "" and page.eval("document.querySelector('#pick').getAttribute('aria-expanded')") == "false"  # focus returns to the button
        _press(page, "ArrowDown")  # reopen, move to the Den, Enter switches
        page.wait_for("!document.querySelector('#menu').hidden")
        _press(page, "ArrowDown")
        _press(page, "Enter")
        page.wait_for("UNIT.device_id==='" + DEN + "'&&document.querySelector('#pick .rsn').textContent==='Den'")
        assert page.eval("document.querySelector('#menu').hidden") is True and _active(page).startswith("pick|")
        _press(page, "ArrowUp")  # type to jump: A goes to the Attic
        page.wait_for("!document.querySelector('#menu').hidden")
        _press(page, "a")
        assert _active(page) == "|" + ATTIC
        _press(page, "k")
        assert _active(page) == "|" + KITCHEN
        _press(page, "Tab")
        page.wait_for("document.querySelector('#menu').hidden")
    finally:
        _close(server, page)


@needs_chrome
def test_chrome_a_click_outside_closes_the_menu(tmp_path: Path) -> None:
    server, page = _open(tmp_path, "#home", robots=3)
    try:
        _open_menu(page)
        page.eval("document.querySelector('#main').click()")
        page.wait_for("document.querySelector('#menu').hidden&&document.querySelector('#pick').getAttribute('aria-expanded')==='false'")
    finally:
        _close(server, page)


@needs_chrome
def test_chrome_the_unadopted_watch_is_not_polled_twice(tmp_path: Path) -> None:
    fake = FakeInstall({"state": "new", "port": "/dev/sim", "chip_id": USB_CHIP})
    server, page = _open(tmp_path, "#home", approved=(KITCHEN,), install=fake)
    try:
        page.wait_for("document.querySelector('#view .usbcard')")  # Home asked the watch itself
        _open_menu(page)
        assert page.eval("LC.own") == 0, "Home just asked the watch: the selector reuses that answer"
        page.eval("nav('network','')")
        page.wait_for("!document.querySelector('#view .usbcard')&&location.pathname==='/settings/network'")
        _press(page, "Escape")
        page.eval("LC.seen=0")
        _open_menu(page)
        page.wait_for("LC.own>=1")  # off Home nobody else asks, so the open menu asks once
    finally:
        _close(server, page)


@needs_chrome
def test_chrome_the_top_bar_is_gone_and_selector_and_search_sit_in_the_left_column(tmp_path: Path) -> None:
    server, page = _open(tmp_path, "#home", approved=(KITCHEN,))
    try:
        assert page.eval("document.querySelectorAll('#main .bar, #main #pick, #main #menu, #main #q, #main .find').length") == 0
        assert page.eval("document.querySelectorAll('.side #pick, .side #q, .side #lc').length") == 3
        rects = page.eval("(()=>{const r=s=>{const e=document.querySelector(s).getBoundingClientRect();return[e.left,e.top,e.right,e.bottom]};return{side:r('.side'),brand:r('.brand'),pick:r('#pick'),q:r('#q'),nv:r('.nv'),foot:r('.side .foot'),first:r('#view>*:first-child')}})()")
        assert rects["brand"][3] <= rects["pick"][1] <= rects["pick"][3] <= rects["q"][1] <= rects["q"][3] <= rects["nv"][1], "logo, selector, search, nav, top to bottom"
        assert rects["nv"][3] <= rects["foot"][1] + 1
        assert rects["pick"][2] <= rects["side"][2] and rects["q"][2] <= rects["side"][2]
        assert rects["first"][1] < 100, "the content starts at the top of the pane"
        assert page.eval("getComputedStyle(document.querySelector('.side #lc')).position") != "fixed"
        assert page.eval("[...document.querySelectorAll('.side .nv a')].length") == 6
    finally:
        _close(server, page)


@needs_chrome
def test_chrome_cmd_k_and_ctrl_k_focus_the_search(tmp_path: Path) -> None:
    server, page = _open(tmp_path, "#home", approved=(KITCHEN,))
    try:
        assert page.eval("document.querySelector('#q').placeholder") == "Search"
        page.eval("document.querySelector('#main').focus()")
        _press(page, "k", meta=True)
        page.wait_for("document.activeElement.id==='q'")
        page.eval("document.activeElement.blur()")
        _press(page, "k", ctrl=True)
        page.wait_for("document.activeElement.id==='q'")
    finally:
        _close(server, page)


@needs_chrome
def test_chrome_search_results_open_as_a_panel_over_the_main_pane_and_close_again(tmp_path: Path) -> None:
    server, page = _open(tmp_path, "#home", approved=(KITCHEN,))
    try:
        page.eval("document.querySelector('#q').focus()")
        page.call("Input.insertText", text="wifi")
        page.wait_for("!document.querySelector('#hits').hidden&&document.querySelectorAll('#hits .r').length>0")
        box = page.eval("(()=>{const r=s=>{const e=document.querySelector(s).getBoundingClientRect();return[e.left,e.top,e.right,e.bottom]};return{hits:r('#hits'),side:r('.side'),main:r('#main'),pos:getComputedStyle(document.querySelector('#hits')).position,view:document.querySelector('#view').hidden}})()")
        assert box["hits"][0] >= box["side"][2] and box["hits"][2] <= box["main"][2] + 1 and box["pos"] == "fixed" and box["view"] is False, "a panel over the main pane; the page under it stays"
        assert "Wi-Fi" in " ".join(_texts(page, "#hits .rl"))
        _press(page, "Escape")  # closes and clears
        page.wait_for("document.querySelector('#hits').hidden")
        assert page.eval("document.querySelector('#q').value") == ""
        page.call("Input.insertText", text="wifi")  # click outside closes
        page.wait_for("!document.querySelector('#hits').hidden")
        page.eval("document.querySelector('#view').click()")
        page.wait_for("document.querySelector('#hits').hidden")
        page.eval("document.querySelector('#q').focus()")  # keyboard: down into the results, enter opens one
        page.eval("document.querySelector('#q').dispatchEvent(new Event('input',{bubbles:true}))")
        page.wait_for("!document.querySelector('#hits').hidden&&document.querySelectorAll('#hits .r.go').length>0")
        _press(page, "ArrowDown")
        assert page.eval("!!document.activeElement.closest('#hits')")
        _press(page, "ArrowDown")
        _press(page, "ArrowUp")
        _press(page, "Enter")
        page.wait_for("document.querySelector('#hits').hidden&&/^\\/settings\\/network/.test(location.pathname)")
    finally:
        _close(server, page)


@needs_chrome
def test_chrome_enter_in_the_search_opens_the_first_result(tmp_path: Path) -> None:
    server, page = _open(tmp_path, "#home", approved=(KITCHEN,))
    try:
        page.eval("document.querySelector('#q').focus()")
        page.call("Input.insertText", text="brightness")
        page.wait_for("!document.querySelector('#hits').hidden&&document.querySelectorAll('#hits .rw').length>0")
        _press(page, "Enter")
        page.wait_for("document.activeElement&&!!document.activeElement.closest('#hits')")  # a slider result takes focus, a go row opens its page
    finally:
        _close(server, page)


@needs_chrome
def test_chrome_locked_hits_show_their_lock_and_reason_with_no_robot(tmp_path: Path) -> None:
    server, page = _open(tmp_path, "#home", approved=())
    try:
        page.eval("document.querySelector('#q').focus()")
        page.call("Input.insertText", text="wake")
        page.wait_for("!document.querySelector('#hits').hidden&&document.querySelectorAll('#hits .lk').length>0")
        text = " ".join(_texts(page, "#hits .lk"))
        assert "Plug in your first robot first." in text and "Plug in a robot" in text
        assert page.eval("document.querySelectorAll('#hits .lk svg').length") > 0
    finally:
        _close(server, page)


@needs_chrome
def test_chrome_on_a_phone_selector_and_search_sit_above_the_content_inside_the_pane(tmp_path: Path) -> None:
    server, page = _open(tmp_path, "#home", size=(390, 800), robots=3)
    try:
        assert page.eval("getComputedStyle(document.querySelector('.side')).display") == "none"
        assert page.eval("document.querySelectorAll('#main #lc #pick, #main #lc #q').length") == 2
        assert page.eval("document.querySelectorAll('.bottom #pick, .bottom #q').length") == 0 and page.eval("document.querySelectorAll('.bottom a').length") == 6
        order = page.eval("(()=>{const y=s=>document.querySelector(s).getBoundingClientRect().top;return[y('#lc'),y('#pick'),y('#q'),y('#view')]})()")
        assert order == sorted(order) and order[3] > order[2]
        assert page.eval("document.documentElement.scrollWidth<=innerWidth+1")
        _open_menu(page)
        box = page.eval("(()=>{const r=document.querySelector('#menu').getBoundingClientRect();return[r.left,r.right,r.bottom,innerWidth,innerHeight]})()")
        assert box[0] >= 0 and box[1] <= box[3] and box[2] <= box[4]
        _press(page, "Escape")
        page.eval("document.querySelector('#q').focus()")
        page.call("Input.insertText", text="wifi")
        page.wait_for("!document.querySelector('#hits').hidden")
        box = page.eval("(()=>{const r=document.querySelector('#hits').getBoundingClientRect();return[r.left,r.right,r.bottom,innerWidth,innerHeight]})()")
        assert box[0] >= 0 and box[1] <= box[3] and box[2] <= box[4]
        page.eval("document.querySelector('#view').click()")
        # going back to a wide window moves them to the column again
        page.call("Emulation.setDeviceMetricsOverride", width=1100, height=800, deviceScaleFactor=1, mobile=False)
        page.wait_for("!!document.querySelector('.side #pick')&&!!document.querySelector('.side #q')")
    finally:
        _close(server, page)


def test_the_search_placeholder_word_exists_in_every_language() -> None:
    for code in i18n.ALL_LANGUAGES:
        words = i18n.catalog(code)
        assert words.get("Search", "").strip(), code
        if code != "en":
            assert words["Search"] != "Search", f"{code}: Search is still English"
