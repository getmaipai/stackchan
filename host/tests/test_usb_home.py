# ruff: noqa: E501
"""USB-first Home, slice 1 (settings_ui_p_usb.py): the empty Home asks for the USB-C cable and waits, an unadopted robot card appears by itself when the
host's USB watch sees a robot, Adopt opens the install wizard (tests/test_install_wizard_ui.py), the old hotspot and digits entry points are off the page (their code and routes stay,
behind the hidden #recovery page), and the lock text says Plug in your first robot.

Source checks need no browser. The Chrome tests (they skip without Chrome) draw Home against the stand-in host with a fake install service whose watch
answers are scripted. Placement: host tests."""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

import pytest

from maipai_bot_host import i18n, i18n_tier1, i18n_welcome
from maipai_body import settings_ui_p_home as home
from maipai_body import settings_ui_p_usb as usb
from maipai_bot_host import shell_style
from maipai_bot_host.settings_ui import shell as engine_shell
from maipai_body import settings_ui_unit as unit
from maipai_body import settings_ui_table as shell
from maipai_bot_host.settings_ui import wizard as wz
from maipai_bot_host.settings_server import SettingsServer
from maipai_body.settings_sim import build
from tests.chrome_cdp import CHROME, ChromePage
from tests.wizard_kit import ERRORS, phone

needs_chrome = pytest.mark.skipif(CHROME is None, reason="Chrome is not installed")
ROOT = Path(__file__).resolve().parents[2]
SOURCE = shell.js()
RESET = "If it does not show up: press and hold the small reset button on the robot for about 3 seconds, until its green light comes on, then let go and try again."
HEAD = "Plug your robot into this computer with the USB-C cable."
UNAVAILABLE = "The USB check is not available. Restart the host and try again."
CHIP = "aa:bb:cc:dd:4f:2a"


# ---- the source ----


def test_the_old_entry_points_are_gone_from_the_page_code() -> None:
    for text in ("Add your robot", "I already set up my robot", "Other ways", "Connect with USB", "No cable?"):
        assert text not in SOURCE, text
    assert SOURCE.count("href:'/install'") == 1 and "href:'/install'" in usb.JS  # the one /install link lives on the recovery page
    menu = shell.JS[shell.JS.index("function pickMenu(") : shell.JS.index("function pick(id)", shell.JS.index("function pickMenu("))]
    assert "addRobot(" not in menu and "plus" not in menu
    assert "nav('network','pair')" not in home.JS and "addCard" not in home.JS  # no dashed Add a robot card, no Set up another robot row
    assert "addRobot(" not in home.JS.split("function foundCard(")[1].split("\n")[0]  # the pending card has no pairing button


def test_recovery_is_hidden_from_the_nav_and_the_search_and_holds_the_old_paths() -> None:
    assert "recovery" not in [n[0] for n in shell_style.NAV] and "recovery" not in shell.FRONT
    assert shell.resolve_route("recovery")["page"] == "recovery" and shell.resolve_route("nothing")["page"] == "home"
    assert "HIDDEN" in shell.RESOLVE_JS and "recovery:" in SOURCE and "function recoveryPage(" in usb.JS
    page = usb.JS[usb.JS.index("function recoveryPage(") :]
    assert "addRobot({fresh:true})" in page and "/install" in page
    assert not any(e for e in re.findall(r"\{id:'(\w+)',page:", shell.JS) if "recover" in e)  # no search entry
    doc = (ROOT / "docs" / "dev" / "recovery-paths.md").read_text(encoding="utf-8")
    assert "#recovery" in doc and "/install" in doc and "hotspot" in doc.lower() and "\u2014" not in doc


def test_the_watch_polls_every_second_and_stops_when_home_is_left() -> None:
    assert "let USBPOLL_MS=1000" in usb.JS and "/api/stackchan/install/watch" in usb.JS
    body = usb.JS[usb.JS.index("function usbPanel(") : usb.JS.index("/* the welcome of an empty Home")]
    assert "if(!box.isConnected){if(seen||++tries>40)return" in body and "setTimeout(tick,USBPOLL_MS)" in body  # a chain of timers that ends when the element leaves the page


def test_the_lock_text_says_plug_in_your_first_robot() -> None:
    assert "Plug in your first robot first." in shell.JS and "Add your first robot first." not in shell.JS
    assert "if(HOOKS.locked(n[0],'')){toast(HOOKS.lockText());return}" in shell.JS and "lockText:()=>T('Plug in your first robot to unlock this')" in shell.JS
    assert "if(HOOKS.locked(page,detail)){toast(HOOKS.lockText());location.replace(SECT+HOME);return}" in shell.JS
    assert "robot:['Plug in your first robot first.','Plug in a robot']" in wz.JS
    assert "lockOf:e=>lockFor('robot',()=>nav(HOME,''),{label:e.label})" in shell.JS


def test_the_home_notice_says_not_adopted_yet() -> None:
    assert "Not adopted yet. Plug it in with the USB cable." in home.JS and "Not paired with a key yet" not in home.JS


def test_the_reset_sentence_is_one_constant() -> None:
    assert usb.JS.count(RESET) == 1 and "const USBRESET=" in usb.JS


def test_every_new_sentence_is_translated_in_all_thirteen_languages() -> None:
    asked = {k.replace("\\'", "'") for k in re.findall(r"T\('((?:[^'\\]|\\.)*)'\)", usb.JS + home.JS + engine_shell.JS + unit.JS)} | {RESET}
    new = {k for k in asked if k in i18n_welcome.KEYS}
    for key in ("Waiting for your robot...", "Adopt", "Rebuild", "New robot found", "Found {name}", "Plug in your first robot first.", "Plug in your first robot to unlock this", HEAD, UNAVAILABLE, RESET, "Not adopted yet. Plug it in with the USB cable.", "This USB device is not a @@bot@@."):
        assert key in new or key in i18n_welcome.KEYS, key
    for code in i18n.ALL_LANGUAGES:
        words = i18n.catalog(code)
        for key in sorted(new):
            assert words.get(key, "").strip(), f"{code}: no words for {key!r}"
            if code != "en" and len(key) > 14:
                assert words[key] != key, f"{code}: {key!r} is still English"
            assert sorted(re.findall(r"\{[^{}]*\}", words[key])) == sorted(re.findall(r"\{[^{}]*\}", key)), f"{code}: placeholders of {key!r}"
            assert "\u2014" not in words[key]
    assert set(i18n_tier1.CODES) <= set(i18n.ALL_LANGUAGES)
    english = i18n.catalog("en")  # the shared words plus this bot's own overlay
    missing = sorted(k for k in asked if k not in english and f"settings.ui.{k}" not in english)
    assert not missing, f"words missing from the word tables: {missing[:3]}"


def test_no_em_dash_and_a_plain_vocabulary_in_the_new_module() -> None:
    assert usb.JS in SOURCE and usb.CSS in shell.css() and "\u2014" not in usb.JS + usb.CSS and "\\u2014" not in usb.JS
    asked = " ".join(re.findall(r"T\('((?:[^'\\]|\\.)*)'\)", usb.JS)).lower()
    for word in ("firmware", "esptool", "endpoint", "json", "token", "ssid", "chip id", "port"):
        assert word not in asked, f"technical word shown to the owner: {word}"


def test_the_cable_picture_is_embedded_as_an_image() -> None:
    import base64

    assert usb.CABLE.startswith("data:image/svg+xml;base64,")
    svg = base64.b64decode(usb.CABLE.split(",", 1)[1]).decode("utf-8")
    assert svg == (ROOT / "host" / "maipai_body" / "assets" / "install" / "step-1-cable-and-port.svg").read_text(encoding="utf-8")
    assert "h('img',{src:USBCABLE" in usb.JS  # an img keeps the picture's own style rules (.card, .t, svg{}) out of the page


# ---- the fake install service ----


class FakeInstall:
    """What ``SettingsBackend._install_service()`` returns: the same ``handle(method, rest, body)``, with a scripted watch answer."""

    def __init__(self, watch: dict[str, Any] | None = None, *, status: int = 200) -> None:
        self.watch = watch or {"state": "none"}
        self.status = status
        self.calls: list[tuple[str, str]] = []
        self.posts: list[dict[str, Any]] = []
        self.views: list[dict[str, Any]] = [{"stage": "Preparing", "percent": 5, "done": False}, {"stage": "Writing software", "percent": 60, "done": False}, {"stage": "Restarting", "percent": 100, "done": True, "version": "1.6.0-maipai.1"}]
        self.release: dict[str, Any] = {"version": "1.6.0-maipai.1", "ok": True}
        self.refuse: dict[str, Any] | None = None

    def count(self, rest: str) -> int:
        return sum(1 for _m, r in self.calls if r == rest)

    def handle(self, method: str, rest: str, body: dict[str, Any]) -> tuple[int, dict[str, Any]]:
        self.calls.append((method, rest))
        if rest == "watch":
            return (200, dict(self.watch)) if self.status == 200 else (self.status, {"error": "not found"})
        if rest == "release":
            return 200, dict(self.release)
        if method == "POST" and rest == "flash":
            self.posts.append(body)
            return (400, self.refuse) if self.refuse else (200, {"job": "j1"})
        if rest == "flash/j1":
            return 200, (self.views.pop(0) if len(self.views) > 1 else self.views[0])
        return 404, {"error": "not found"}


def _open(tmp_path: Path, fake: FakeInstall, *, size: tuple[int, int] = (1100, 900), **kw: Any) -> tuple[SettingsServer, ChromePage]:
    found = list(kw.pop("found", ()))
    kw.setdefault("approved", ())
    backend, _units = build(tmp_path / "data", **kw)
    backend.found_units = lambda: [{"device_id": d, "name": ""} for d in found]
    backend.install_service = fake
    server = SettingsServer(backend, "127.0.0.1", 0)
    server.start()
    page = ChromePage(tmp_path / "profile", size, before=ERRORS)
    page.goto(f"http://127.0.0.1:{server.port}/settings/home")
    page.wait_for("document.querySelector('#view').dataset.home==='ready'")
    return server, page


def _close(server: SettingsServer, page: ChromePage) -> None:
    page.close()
    server.stop()


def _text(page: ChromePage, selector: str = "#view") -> str:
    return page.eval(f"(document.querySelector({json.dumps(selector)})||{{innerText:''}}).innerText.replace(/\\s+/g,' ').trim()")


# ---- drawn in Chrome ----


@needs_chrome
def test_chrome_the_empty_home_asks_for_the_cable_with_a_picture_and_a_waiting_dot(tmp_path: Path) -> None:
    fake = FakeInstall()
    server, page = _open(tmp_path, fake)
    try:
        assert page.eval("document.querySelector('#view .hempty h2.hetitle').textContent") == HEAD
        assert page.eval("document.querySelectorAll('#view .hempty .usbart img').length") == 1
        page.wait_for("document.querySelector('#view .uwait .uw-t')&&document.querySelector('#view .uwait .uw-t').textContent==='Waiting for your robot...'")
        assert page.eval("document.querySelector('#view .uwait').getAttribute('role')") == "status"
        assert page.eval("getComputedStyle(document.querySelector('#view .uwait .uw-d')).animationName") not in ("none", "")
        assert page.eval("document.querySelectorAll('#view .usbcard').length") == 0 and not page.eval("window.__errs").__len__()
        page.call("Emulation.setEmulatedMedia", features=[{"name": "prefers-reduced-motion", "value": "reduce"}])
        assert page.eval("getComputedStyle(document.querySelector('#view .uwait .uw-d')).animationName") == "none"
        for gone in ("Add your robot", "I already set up my robot", "Other ways", "Add a robot", "Connect with USB"):
            assert gone not in _text(page), gone
        assert page.text("#pick .rsn") == "No robot yet" and page.eval("document.querySelector('#pick .rsd').className") == "rsd off"  # the selector in the left column is always there
    finally:
        _close(server, page)


@needs_chrome
def test_chrome_polling_runs_once_a_second_while_home_is_shown_and_stops_when_it_is_left(tmp_path: Path) -> None:
    fake = FakeInstall()
    server, page = _open(tmp_path, fake)
    try:
        assert page.eval("USBPOLL_MS") == 1000
        page.eval("USBPOLL_MS=100;0")
        page.wait_for("true")
        for _ in range(60):
            if fake.count("watch") >= 4:
                break
            page.wait_for("document.readyState==='complete'")
            page.eval("new Promise(r=>setTimeout(r,100))")
        assert fake.count("watch") >= 4
        page.eval("nav('network','pair')")
        page.wait_for("location.pathname==='/settings/network/pair'")
        page.eval("new Promise(r=>setTimeout(r,400))")
        stopped = fake.count("watch")
        page.eval("new Promise(r=>setTimeout(r,700))")
        assert fake.count("watch") == stopped, "the page kept asking the USB watch after Home was left"
        page.eval("nav('home')")
        page.wait_for("document.querySelector('#view').dataset.home==='ready'")
        page.eval("new Promise(r=>setTimeout(r,500))")
        assert fake.count("watch") > stopped
    finally:
        _close(server, page)


STATES = [
    ("new", {"state": "new", "port": "/dev/x", "description": "USB JTAG", "chip_id": CHIP}, ["New robot found", "\u20264f:2a"], "Adopt", []),
    ("known", {"state": "known", "port": "/dev/x", "chip_id": CHIP, "robot": {"device_id": CHIP, "name": "Kitchen"}}, ["Found Kitchen", "\u20264f:2a"], "Rebuild", []),
    ("bootloader", {"state": "bootloader", "port": "/dev/x", "chip_id": CHIP}, ["New robot found", RESET], "Adopt", []),
    ("unreadable", {"state": "unreadable", "port": "/dev/x"}, ["New robot found", RESET], "Adopt", []),
]


@needs_chrome
@pytest.mark.parametrize(("name", "watch", "words", "button", "absent"), STATES, ids=[s[0] for s in STATES])
def test_chrome_each_watch_state_shows_its_unadopted_card(tmp_path: Path, name: str, watch: dict[str, Any], words: list[str], button: str, absent: list[str]) -> None:
    fake = FakeInstall(watch)
    server, page = _open(tmp_path, fake)
    try:
        page.eval("USBPOLL_MS=80;0")
        page.wait_for("document.querySelectorAll('#view .usbcard').length===1")
        text = _text(page)
        for word in words:
            assert word in text, (name, word, text)
        assert page.eval("[...document.querySelectorAll('#view .usbcard button.btn.pri')].map(b=>b.textContent)") == [button]
        assert page.eval("document.querySelectorAll('#view .usbcard svg').length") >= 1  # the robot picture
        assert (RESET in text) == (name in ("bootloader", "unreadable"))
        assert page.eval("document.querySelector('#view .usbcard .ucb').getBoundingClientRect().height") >= 52  # a big button
        if name == "unreadable":
            assert "4f:2a" not in text
        assert not page.eval("window.__errs").__len__()
    finally:
        _close(server, page)


@needs_chrome
def test_chrome_another_usb_device_says_it_is_not_a_stackchan_and_keeps_waiting(tmp_path: Path) -> None:
    fake = FakeInstall({"state": "other", "port": "/dev/y", "description": "Some adapter"})
    server, page = _open(tmp_path, fake)
    try:
        page.eval("USBPOLL_MS=80;0")
        page.wait_for("document.querySelector('#view .uother')")
        text = _text(page)
        assert "This USB device is not a StackChan." in text and "Waiting for your robot..." in text and HEAD in text
        assert page.eval("document.querySelectorAll('#view .usbcard').length") == 0
        fake.watch = {"state": "none"}
        page.wait_for("!document.querySelector('#view .uother')")
        fake.watch = {"state": "new", "port": "/dev/x", "chip_id": CHIP}
        page.wait_for("document.querySelectorAll('#view .usbcard').length===1")  # the card appears by itself, no reload
        fake.watch = {"state": "none"}
        page.wait_for("document.querySelectorAll('#view .usbcard').length===0 && document.querySelector('#view .hempty h2.hetitle').textContent===" + json.dumps(HEAD))
    finally:
        _close(server, page)


@needs_chrome
def test_chrome_a_missing_watch_route_keeps_the_welcome_and_adds_one_plain_line(tmp_path: Path) -> None:
    fake = FakeInstall(status=404)
    server, page = _open(tmp_path, fake)
    try:
        page.wait_for("document.querySelector('#view .unote')")
        text = _text(page)
        assert HEAD in text and UNAVAILABLE in text and text.count(UNAVAILABLE) == 1
        assert page.eval("document.querySelectorAll('#view .usbart img').length") == 1 and page.eval("document.querySelector('#view').innerText.trim().length") > 40
        page.eval("USBPOLL_MS=80;0")
        page.eval("new Promise(r=>setTimeout(r,500))")
        assert _text(page).count(UNAVAILABLE) == 1 and not page.eval("window.__errs").__len__()
        fake.status = 200
        fake.watch = {"state": "new", "port": "/dev/x", "chip_id": CHIP}
        page.wait_for("document.querySelectorAll('#view .usbcard').length===1 && !document.querySelector('#view .unote')")  # the route comes back: the line goes away
    finally:
        _close(server, page)


@needs_chrome
def test_chrome_a_broken_answer_never_blanks_home(tmp_path: Path) -> None:
    fake = FakeInstall()
    fake.handle = lambda method, rest, body: (200, {"unexpected": True}) if rest == "watch" else (404, {})  # type: ignore[method-assign]
    server, page = _open(tmp_path, fake)
    try:
        page.wait_for("document.querySelector('#view .unote')")
        assert HEAD in _text(page) and UNAVAILABLE in _text(page)
    finally:
        _close(server, page)


@needs_chrome
def test_chrome_adopt_opens_the_full_screen_install_wizard_and_not_a_small_sheet(tmp_path: Path) -> None:
    fake = FakeInstall({"state": "new", "port": "/dev/x", "chip_id": CHIP})
    server, page = _open(tmp_path, fake)
    try:
        page.eval("USBPOLL_MS=80;0")
        page.wait_for("document.querySelector('#view .usbcard .ucb')")
        page.click("#view .usbcard .ucb")
        page.wait_for("!!document.querySelector('dialog.full[open] .wzs')")
        assert page.eval("document.querySelectorAll('dialog[open] .usbsheet').length") == 0
        assert page.eval("document.querySelector('dialog.full[open] .wzt').textContent") == "Set up your robot" and page.eval("document.querySelector('dialog.full[open] .wzs').textContent") == "Choose and style your robot"
        assert fake.posts == []  # nothing is written before the last step
    finally:
        _close(server, page)


@needs_chrome
def test_chrome_rebuild_opens_the_wizard_at_the_wifi_password_and_a_known_robot_has_a_second_button(tmp_path: Path) -> None:
    fake = FakeInstall({"state": "known", "port": "/dev/x", "chip_id": CHIP, "robot": {"device_id": CHIP, "name": "Kitchen"}})
    fake.handle = lambda method, rest, body: (200, {"robots": [{"device_id": CHIP, "name": "Kitchen", "name_index": 6, "character": "atlas", "lang": "en", "brain": "home", "away": False, "ssids": ["Home Net"], "remember_wifi": False}]}) if rest == "records" else FakeInstall.handle(fake, method, rest, body)  # type: ignore[method-assign]
    server, page = _open(tmp_path, fake)
    try:
        page.eval("USBPOLL_MS=80;0")
        page.wait_for("document.querySelector('#view .usbcard .ucb')")
        assert page.eval("[...document.querySelectorAll('#view .usbcard button.btn.pri')].map(b=>b.textContent)") == ["Rebuild"]
        assert page.eval("document.querySelector('#view .usbcard .ucs').textContent") == "Set up again from scratch"
        page.click("#view .usbcard .ucb")
        page.wait_for("!!document.querySelector('dialog.full[open] .wzs')")
        assert page.eval("document.querySelector('dialog.full[open] .wzt').textContent") == "Rebuild" and page.eval("document.querySelector('dialog.full[open] .wzs').textContent") == "Home Wi-Fi"
        assert page.eval("[...document.querySelectorAll('dialog.full[open] input')].filter(i=>i.type!=='checkbox').length") == 1
    finally:
        _close(server, page)


@needs_chrome
def test_chrome_a_pending_network_robot_is_an_unadopted_card_with_a_hint_and_no_pair_button(tmp_path: Path) -> None:
    fake = FakeInstall()
    server, page = _open(tmp_path, fake, found=("aa:bb:cc:dd:4f:2a",))
    try:
        assert page.eval("document.querySelectorAll('#view .fc').length") == 1
        text = _text(page, "#view .fc")
        assert "Found a robot" in text and "\u20264f:2a" in text and "This robot already has software. To set it up fully, plug it in with the USB cable." in text
        assert page.eval("document.querySelectorAll('#view .fc button').length") == 0 and "Pair" not in text.replace("Found a robot", "")
        assert "Waiting for your robot..." in _text(page)  # still the USB-first page
    finally:
        _close(server, page)


@needs_chrome
def test_chrome_with_a_robot_already_adopted_the_card_still_appears_under_the_hero(tmp_path: Path) -> None:
    fake = FakeInstall({"state": "new", "port": "/dev/x", "chip_id": CHIP})
    server, page = _open(tmp_path, fake, approved=None)
    try:
        page.eval("USBPOLL_MS=80;0")
        page.wait_for("document.querySelectorAll('#view .usbcard').length===1 && !!document.querySelector('#view .hero')")
        assert page.eval("document.querySelectorAll('#view .uwait').length") == 0  # no welcome text, no waiting dot beside a robot
        assert "Set up another robot" not in _text(page)
        assert page.text("#pick .rsn") == "Kitchen"
        fake.watch = {"state": "none"}
        page.wait_for("document.querySelectorAll('#view .usbcard').length===0")
    finally:
        _close(server, page)


@needs_chrome
def test_chrome_the_locked_menu_says_plug_in_your_first_robot(tmp_path: Path) -> None:
    fake = FakeInstall()
    server, page = _open(tmp_path, fake)
    try:
        assert page.eval("document.querySelector('.side [data-nav=network]').title") == "Plug in your first robot first."
        page.eval("document.querySelector('.side [data-nav=network]').click()")
        page.wait_for("document.querySelector('#toasts').textContent.includes('Plug in your first robot to unlock this')")
    finally:
        _close(server, page)


@needs_chrome
def test_chrome_recovery_lists_the_old_paths_and_is_not_in_the_menu(tmp_path: Path) -> None:
    fake = FakeInstall()
    server, page = _open(tmp_path, fake)
    try:
        assert "Recovery" not in _text(page, ".side") and "Recovery" not in _text(page, ".bottom")
        page.eval("nav('recovery','')")
        page.wait_for("!!document.querySelector('#view .recovery')")
        assert page.eval("location.pathname") == "/settings/recovery"
        assert page.eval("document.querySelector('#view .recovery a[href=\"/install\"]')!==null")
        page.click("#view .recovery .rhot")
        page.wait_for("!!document.querySelector('dialog[open] .wzs')")  # the old hotspot Add wizard still opens from here
        assert page.eval("document.querySelectorAll('dialog[open].full').length") == 1
        page.eval("document.querySelector('dialog[open] .wzc').click()")
        # the search offers no recovery entry
        page.eval("showHits('recovery')")
        page.wait_for("document.querySelector('#hits')&&!document.querySelector('#hits').hidden")
        assert "Recovery" not in _text(page, "#hits")
    finally:
        _close(server, page)


@needs_chrome
def test_chrome_the_phone_layout_is_one_column_and_never_blank(tmp_path: Path) -> None:
    fake = FakeInstall()
    server, page = _open(tmp_path, fake, size=(390, 800))
    try:
        phone(page)
        for watch in ({"state": "none"}, {"state": "unreadable", "port": "/dev/x"}):
            fake.watch = watch
            page.eval("USBPOLL_MS=80;0")
            page.wait_for("document.querySelector('#view .uwait')" if watch["state"] == "none" else "document.querySelector('#view .usbcard')")
            assert page.eval("document.documentElement.scrollWidth<=document.documentElement.clientWidth+1")
            assert len(_text(page)) > 40
        assert page.eval("(()=>{const b=document.querySelector('#view .usbcard .ucb').getBoundingClientRect();return b.height>=52&&b.right<=innerWidth&&b.left>=0})()")
    finally:
        _close(server, page)
