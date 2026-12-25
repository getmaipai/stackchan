# ruff: noqa: E501
"""The welcome screen of an empty Home and the full-screen Add a robot wizard (lane welcome): settings_ui_p_home.py, settings_ui_p_addrobot.py, the ``full`` variant of
``wizard()`` in settings_ui_wizard.py, and the pictures in assets/firstrun/.

Source checks need no browser. The Chrome tests (they skip without Chrome) draw the page against the stand-in host: states of the welcome screen, each wizard step,
the Copy fallback, plain errors with a fix button, the reduced-motion rule, the phone layout, the light and dark contrast pairs. Words: every new sentence has a
translation in the six languages and a draft in the seven tier 1 languages."""

from __future__ import annotations

import hashlib
import json
import re
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any

import pytest

from maipai_bot_host import i18n, i18n_tier1, i18n_welcome
from maipai_body import settings_ui_p_addrobot as addrobot
from maipai_body import settings_ui_p_home as home
from maipai_body import settings_ui_p_usb as usb
from maipai_body import settings_ui_table as shell
from maipai_bot_host.settings_ui import wizard as wz
from maipai_bot_host.settings_server import SettingsServer
from maipai_body.settings_sim import KITCHEN, SIM_HOST, build
from tests.chrome_cdp import CHROME, ChromePage
from tests.test_add_robot import FakeExchange
from tests.test_dashboard_contrast import THEMES, ratio, rgb
from tests.wizard_kit import ERRORS, NoUsb, dlg_text, phone, step_title

needs_chrome = pytest.mark.skipif(CHROME is None, reason="Chrome is not installed")
ART = Path(__file__).resolve().parents[1] / "maipai_body" / "assets" / "firstrun"
STEPS = ["Turn on your robot", "Join its Wi-Fi", "Open its setup page", "Type your computer's address", "Waiting for your robot", "Check the six digits", "Name your robot", "Your robot is ready"]
CSS = home.CSS + addrobot.CSS + wz.CSS
JS = addrobot.JS


# ---- the pictures ----


def test_every_picture_matches_its_provenance_line_and_is_marked() -> None:
    text = (ART / "PROVENANCE-welcome.md").read_text(encoding="utf-8")
    lines = dict((name, digest) for digest, name in re.findall(r"^([0-9a-f]{64})  (\S+\.svg)$", text, re.M))
    files = sorted(p.name for p in ART.glob("*.svg") if p.name.startswith(("robot-", "step-power", "step-wifi", "step-setup", "step-computer")))
    assert files and sorted(lines) == files, "every SVG in assets/firstrun needs a sha256 line in PROVENANCE.md"
    for name in files:
        assert hashlib.sha256((ART / name).read_bytes()).hexdigest() == lines[name], f"{name} changed: update its sha256 line in PROVENANCE-welcome.md"
    assert "drawn for this project" in text and "kit face" in text


def test_pictures_load_nothing_and_carry_short_alt_text_or_none() -> None:
    for path in [q for q in ART.glob("*.svg") if q.name.startswith(("robot-", "step-power", "step-wifi", "step-setup", "step-computer"))]:
        svg = path.read_text(encoding="utf-8")
        assert not re.search(r"https?://(?!www\.w3\.org/2000/svg)", svg) and "<image" not in svg and "<script" not in svg and "href=" not in svg, path.name
        label = re.search(r'role="img" aria-label="([^"]*)"', svg)
        assert label or 'aria-hidden="true"' in svg, f"{path.name}: needs an aria-label or aria-hidden"
        assert not label or 0 < len(label.group(1)) < 155, path.name
        assert "\u2014" not in svg


def test_the_hero_is_a_real_render_of_big_eyes_with_two_blinking_eyes() -> None:
    svg = (ART / "robot-hero.svg").read_text(encoding="utf-8")
    assert svg.count('class="blink"') == 2 and "<circle" in svg and "<rect" in svg and "<line" in svg  # eyes, pupils and highlights, the mouth line


def _get(server: SettingsServer, path: str) -> tuple[int, str, bytes]:
    try:
        with urllib.request.urlopen(f"http://127.0.0.1:{server.port}{path}", timeout=10) as r:
            return r.status, r.headers.get("Content-Type", ""), r.read()
    except urllib.error.HTTPError as e:
        return e.code, e.headers.get("Content-Type", ""), e.read()


def test_the_host_serves_the_pictures_the_way_it_serves_the_brand_art(tmp_path: Path) -> None:
    backend, _units = build(tmp_path / "data")
    server = SettingsServer(backend, "127.0.0.1", 0)
    server.start()
    try:
        status, kind, body = _get(server, "/assets/firstrun/robot-hero.svg")
        assert status == 200 and kind.startswith("image/svg+xml") and body == (ART / "robot-hero.svg").read_bytes()
        assert _get(server, "/assets/brand/maipai-stackchan-logo-light.png")[0] == 200
        for bad in ("/assets/firstrun/nothing.svg", "/assets/firstrun/PROVENANCE.md", "/assets/firstrun/..%2Fbrand%2Fmaipai-brand-icon.png", "/assets/firstrun/%2e%2e/x.svg", "/assets/other/robot-hero.svg"):
            assert _get(server, bad)[0] == 404, bad
    finally:
        server.stop()


# ---- the source ----


def test_the_wizard_has_one_full_variant_not_a_second_component() -> None:
    assert wz.JS.count("function wizard(") == 1 and "o.full" in wz.JS and "full:true" in JS and JS.count("wizard(") == 1
    assert ".wzd.full" in wz.CSS and "wzprog" in wz.JS and "wzart" in wz.JS and "wzfix" in wz.JS


def test_the_eight_steps_are_in_order_and_each_has_a_picture() -> None:
    ids = re.findall(r"const (power|hotspot|setup|address|wait|pair|name|hello)=\{id:'", JS)
    assert ids == ["power", "hotspot", "setup", "address", "wait", "pair", "name", "hello"]
    assert "return[power,hotspot,setup,address,wait,pair,...brainSteps(ADDST,{skippable:true,hidden:()=>brainHidden(ADDST)}),name,hello]" in JS  # the shared brain steps sit between pair and name; they are left out when a brain is set
    for name in ("robot-hero", "step-power", "step-wifi", "step-setup", "step-computer"):
        assert name in JS + home.JS, name


def test_reduced_motion_turns_off_every_animation() -> None:
    blocks = re.findall(r"@media\s*\(prefers-reduced-motion:\s*reduce\)\s*\{(.*?)\n\}", CSS, re.S)
    assert blocks, "no prefers-reduced-motion block"
    reduced = "\n".join(blocks)
    outside = CSS
    for b in blocks:
        outside = outside.replace(b, "")
    for selector in (".rbt .blink", ".radar .sweep", ".wzd"):
        assert re.search(re.escape(selector) + r"[^{}]*\{[^{}]*animation:\s*[a-z]", outside), f"{selector} has no animation to stop"
        assert re.search(re.escape(selector) + r"[^{}]*\{[^{}]*animation:\s*none", reduced), f"{selector} still moves under prefers-reduced-motion"
    assert re.search(r"\.cring \.arc\{[^{}]*transition:\s*none", reduced) and re.search(r"\.wzprog i\{[^{}]*transition:\s*none", reduced)


def test_new_color_pairs_meet_the_contrast_rules_in_light_and_dark() -> None:
    for theme, t in THEMES.items():
        for fg, bg in (("fg", "grp2"), ("mut", "grp2"), ("ac", "grp2"), ("mut", "bg"), ("fg", "bg"), ("ac", "bg"), ("fg", "grp"), ("mut", "grp"), ("ac", "grp")):
            assert ratio(rgb(t[fg]), rgb(t[bg])) >= 4.5, f"{theme}: {fg} on {bg}"
        assert ratio(rgb(t["on-ac"]), rgb(t["ac"])) >= 4.5, f"{theme}: the check mark and the big button"
        assert ratio(rgb(t["ac"]), rgb(t["bg"])) >= 3.0 and ratio(rgb(t["sep"]), rgb(t["bg"])) >= 1.0
    # the CSS of this lane uses only tokens, never a loose hex color for text
    for rule in re.findall(r"[^{}]+\{[^{}]*\}", home.CSS + addrobot.CSS):
        assert not re.search(r"(?<![\w-])color:\s*#", rule), rule[:80]


def test_the_page_carries_the_modules_and_has_no_em_dash_and_a_plain_vocabulary() -> None:
    assert JS in shell.js() and addrobot.CSS in shell.css()
    for text in (JS, home.JS, addrobot.CSS, home.CSS):
        assert "\u2014" not in text and "\\u2014" not in text
    asked = " ".join(a or b for a, b in re.findall(r"T\((?:'((?:[^'\\]|\\.)*)'|\"([^\"]*)\")\)", JS + home.JS)).lower()
    for word in ("hotspot", "xxxx", "firmware", "token", "endpoint", "json", "psk", "ipv4", "mdns", "router", "ssid", "travel key", "hub private"):
        assert word not in asked, f"technical word in the flow: {word}"


def test_alt_text_is_short_or_empty() -> None:
    for text in re.findall(r"(?:alt|aria-label):'([^']{155,})'", JS + home.JS):
        raise AssertionError(f"alt text over 155 characters: {text[:40]}")
    assert "alt:'MaiPai for StackChan'" not in JS  # the logo stays in the left nav, not on the welcome screen


def test_every_new_sentence_is_translated_in_all_thirteen_languages() -> None:
    asked = set(re.findall(r"T\('((?:[^'\\]|\\.)*)'\)", JS + home.JS + usb.JS)) | set(re.findall(r'T\("([^"]*)"\)', JS + home.JS + usb.JS))
    asked = {k.replace("\\'", "'") for k in asked}
    new = {k for k in asked if k in i18n_welcome.KEYS}
    assert len(new) >= 50, len(new)
    for code in i18n.ALL_LANGUAGES:
        words = i18n.catalog(code)
        for key in i18n_welcome.KEYS:
            assert words.get(key, "").strip(), f"{code}: no words for {key!r}"
            if code != "en" and len(key) > 12:
                assert words[key] != key, f"{code}: {key!r} is still English"
        for key in i18n_welcome.KEYS:
            assert sorted(re.findall(r"\{[^{}]*\}", words[key])) == sorted(re.findall(r"\{[^{}]*\}", key)), f"{code}: placeholders of {key!r}"
    assert all("\u2014" not in v for c in i18n_welcome.CATALOGS.values() for v in c.values())
    en = i18n.CATALOG["en"]
    missing = sorted(k for k in asked if k not in en and f"settings.ui.{k}" not in en)
    assert not missing, f"words missing from the word tables: {missing[:3]}"
    assert set(i18n_tier1.CODES) <= set(i18n.ALL_LANGUAGES)


def test_the_found_card_has_no_button_and_the_top_bar_does_not_open_the_wizard() -> None:
    card = home.JS[home.JS.index("function foundCard(") : home.JS.index("/* emptyHome()")]
    assert "addRobot(" not in card and "<button" not in card and "'button'" not in card and "nav('network','pair')" not in card
    menu = shell.JS[shell.JS.index("function pickMenu(") : shell.JS.index("function pick(id)", shell.JS.index("function pickMenu("))]
    assert "addRobot(" not in menu and "nav('network','pair')" not in menu
    assert "wlink" not in JS and "I already set up my robot" not in JS + home.JS  # the quiet link of the old welcome is gone


# ---- drawn in Chrome ----


def _open(tmp_path: Path, *, size: tuple[int, int] = (1100, 1000), host: Any = None, scheme: str | None = None, **kw: Any) -> tuple[SettingsServer, ChromePage, dict[str, Any]]:
    found = list(kw.pop("found", ()))
    backend, _units = build(tmp_path / "data", **kw)
    state: dict[str, Any] = {"found": found, "approved": {}}
    backend.devices = lambda: dict(state["approved"])
    backend.found_units = lambda: [{"device_id": d, "name": ""} for d in state["found"]]
    backend.pair_exchange = FakeExchange(state)
    backend.install_service = NoUsb()
    if host is not None:
        backend.host_lookup = host
    server = SettingsServer(backend, "127.0.0.1", 0)
    server.start()
    page = ChromePage(tmp_path / "profile", size, before=ERRORS)
    if scheme:
        page.call("Emulation.setEmulatedMedia", features=[{"name": "prefers-color-scheme", "value": scheme}])
    page.goto(f"http://127.0.0.1:{server.port}/settings#home")
    page.wait_for("document.querySelector('#view').dataset.home==='ready'")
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


def _at(page: ChromePage, title: str) -> None:
    page.wait_for(f"(document.querySelector('dialog[open] .wzs')||{{}}).textContent==={title!r}")


def _next(page: ChromePage, title: str) -> None:
    _btn(page, "Next")
    _at(page, title)


def _type(page: ChromePage, selector: str, value: str) -> None:
    page.eval(f"(()=>{{const i=document.querySelector({selector!r});i.value={value!r};i.dispatchEvent(new Event('input',{{bubbles:true}}));i.focus()}})()")


def _start(page: ChromePage) -> None:
    page.eval("addRobot({fresh:true});0")  # the hotspot wizard is behind #recovery now; the USB-first welcome has no button for it
    _at(page, STEPS[0])


@needs_chrome
@pytest.mark.parametrize("scheme", ["light", "dark"])
def test_chrome_welcome_has_no_logo_in_the_pane_and_uses_the_page_colors(tmp_path: Path, scheme: str) -> None:
    server, page, _state = _open(tmp_path, scheme=scheme)
    try:
        assert page.eval("document.querySelectorAll('#view img.wlogo').length") == 0  # the logo stays in the left nav
        assert page.eval("[...document.querySelectorAll('#view h1')].every(h=>h.classList.contains('srh'))")  # the Home title is only for screen readers
        bg = page.eval("getComputedStyle(document.body).backgroundColor")
        assert bg == ("rgb(0, 0, 0)" if scheme == "dark" else "rgb(242, 242, 247)")
    finally:
        _close(server, page)


@needs_chrome
def test_chrome_reduced_motion_stops_the_radar_and_the_sweep(tmp_path: Path) -> None:
    server, page, _state = _open(tmp_path)
    try:
        page.call("Emulation.setEmulatedMedia", features=[{"name": "prefers-reduced-motion", "value": "reduce"}])
        _start(page)
        for title in STEPS[1:5]:
            _next(page, title)
        assert page.eval("getComputedStyle(document.querySelector('dialog[open] .radar .sweep')).animationName") == "none"
    finally:
        _close(server, page)


@needs_chrome
def test_chrome_the_phone_wizard_fits_without_sideways_scrolling(tmp_path: Path) -> None:
    server, page, _state = _open(tmp_path, size=(390, 800))
    try:
        phone(page)
        assert page.eval("document.documentElement.scrollWidth<=document.documentElement.clientWidth+1")
        _start(page)
        assert page.eval("(()=>{const d=document.querySelector('dialog[open]').getBoundingClientRect();return d.left<=0&&d.right>=innerWidth-1&&d.top<=1&&d.bottom>=innerHeight-1})()")
        assert page.eval("document.documentElement.scrollWidth<=document.documentElement.clientWidth+1")
    finally:
        _close(server, page)


@needs_chrome
def test_chrome_each_wizard_step_renders_with_one_picture_a_progress_line_and_large_type(tmp_path: Path) -> None:
    server, page, state = _open(tmp_path)
    try:
        _start(page)
        assert page.eval("document.querySelectorAll('dialog[open].full').length") == 1
        for i, title in enumerate(STEPS[:5]):
            assert step_title(page) == title and page.eval("document.querySelectorAll('dialog[open] .wzart svg').length") >= 1, title
            bar = page.eval("(()=>{const b=document.querySelector('dialog[open] .wzprog');return[b.getAttribute('role'),+b.getAttribute('aria-valuenow'),+b.getAttribute('aria-valuemax'),b.querySelector('i').style.width]})()")
            assert bar[0] == "progressbar" and bar[1] == i + 1 and bar[2] == 8, (title, bar)
            assert float(page.eval("parseFloat(getComputedStyle(document.querySelector('dialog[open] .wzs')).fontSize)")) >= 28
            if i < 4:
                _next(page, STEPS[i + 1])
        state["found"].append(KITCHEN)
        page.wait_for("document.querySelector('dialog[open] .radar.found svg.rbt')")
        _next(page, STEPS[5])
        assert page.eval("document.querySelectorAll('dialog[open] .wzart svg, dialog[open] .wzart .cring').length") >= 1
        _type(page, "dialog[open] input.wzbig", "123456")
        _btn(page, "Approve")
        _at(page, STEPS[6])
        # The character buttons are fetched from the robot after the step is drawn, so wait for them.
        page.wait_for("document.querySelectorAll('dialog[open] .wzchars button').length>=1")
        _type(page, "dialog[open] input.wzbig", "Kitchen buddy")
        _next(page, STEPS[7])
        assert "Kitchen buddy" in dlg_text(page) and page.eval("document.querySelectorAll('dialog[open] .wzhello canvas').length") == 1
        assert not page.eval("window.__errs").__len__()
        _btn(page, "Done")
        page.wait_for("!document.querySelector('dialog[open]')&&document.querySelector('#view .hero')")
    finally:
        _close(server, page)


@needs_chrome
def test_chrome_the_setup_screens_name_the_fields_and_the_address_step_has_a_big_copy_button_and_the_exact_line(tmp_path: Path) -> None:
    server, page, _state = _open(tmp_path)
    try:
        _start(page)
        _next(page, STEPS[1])
        assert "Wi-Fi" in dlg_text(page) and "stackchan" in dlg_text(page).lower()
        _next(page, STEPS[2])
        text = dlg_text(page)
        for field in ("Setup code", "Network", "Password", "Home address"):
            assert field in text, field
        assert page.eval("document.querySelectorAll('dialog[open] .wzart [role=img][aria-label]').length") == 1
        _next(page, STEPS[3])
        assert _texts(page, "dialog[open] .addrline .addrk") == ["Home address"] and page.eval("document.querySelector('dialog[open] .addrline .addrv').value") == SIM_HOST["host_lan_address"]
        assert page.eval("document.querySelectorAll('dialog[open] button.wcopy').length") == 1 and float(page.eval("document.querySelector('dialog[open] button.wcopy').getBoundingClientRect().height")) >= 52
        page.eval("window.__clip=[];navigator.clipboard.writeText=t=>{window.__clip.push(t);return Promise.resolve()};0")
        page.click("dialog[open] button.wcopy")
        page.wait_for("document.querySelector('dialog[open] button.wcopy').textContent==='Copied'")
        assert page.eval("window.__clip") == [SIM_HOST["host_lan_address"]]
        page.eval("navigator.clipboard.writeText=()=>Promise.reject(new Error('blocked'));document.execCommand=()=>false;0")
        page.click("dialog[open] button.wcopy")
        page.wait_for("document.querySelector('dialog[open] .addrh').textContent.length>0")
        assert "Ctrl+C" in page.text("dialog[open] .addrh")
        assert page.eval("(()=>{const i=document.querySelector('dialog[open] .addrv');return document.activeElement===i&&i.selectionEnd===i.value.length&&i.value.length>0})()")
    finally:
        _close(server, page)


@needs_chrome
def test_chrome_nothing_found_after_the_wait_shows_three_checks_and_fix_buttons(tmp_path: Path) -> None:
    server, page, state = _open(tmp_path)
    try:
        _start(page)
        for title in STEPS[1:5]:
            _next(page, title)
        assert page.eval("document.querySelector('dialog[open] .radar [aria-live]')!==null") and "Looking for your robot..." in dlg_text(page)
        assert page.eval("document.querySelectorAll('dialog[open] .radar.found').length") == 0
        page.wait_for("document.querySelectorAll('dialog[open] .wzhelp:not([hidden]) .wzchecks li').length===3")
        assert page.eval("[...document.querySelectorAll('dialog[open] .wzchecks li')].every(li=>li.querySelector('svg'))")
        _btn(page, "Next")  # nothing found: a plain line and a fix button, no dead end
        assert "has not shown up" in page.text("dialog[open] .wzerr") and _texts(page, "dialog[open] .wzfix")
        page.click("dialog[open] .wzfix")
        page.wait_for("(document.querySelector('dialog[open] .wzs')||{}).textContent!==" + json.dumps(STEPS[4]))
        assert step_title(page) in STEPS[:4]
        for title in STEPS[step_titles_index(page) + 1 : 5]:
            _next(page, title)
        state["found"].append(KITCHEN)
        page.wait_for("document.querySelector('dialog[open] .radar.found')")
        assert "Found your robot" in page.eval("document.querySelector('dialog[open] .radar [aria-live]').textContent")
    finally:
        _close(server, page)


def step_titles_index(page: ChromePage) -> int:
    return STEPS.index(step_title(page))


@needs_chrome
def test_chrome_a_wrong_code_and_a_robot_that_does_not_confirm_say_what_to_do_with_a_fix_button(tmp_path: Path) -> None:
    server, page, state = _open(tmp_path)
    try:
        state["found"].append(KITCHEN)
        page.eval(f"addRobot({{found:{{device_id:{KITCHEN!r},short:'4f:2a',name:''}}}});0")
        _at(page, STEPS[5])
        _btn(page, "Approve")  # nothing typed
        assert "six digits" in page.text("dialog[open] .wzerr")
        _type(page, "dialog[open] input.wzbig", "000000")
        _btn(page, "Approve")
        page.wait_for("document.querySelector('dialog[open]').innerText.includes('did not match')")
        assert _texts(page, "dialog[open] .wzfix") == ["Try the digits again"]
        page.click("dialog[open] .wzfix")
        assert page.eval("document.activeElement.classList.contains('wzbig')")
        _type(page, "dialog[open] input.wzbig", "123456")
        # the code is right but the person never taps Keep: the stand-in robot never answers
        page.eval("window.__pr=api;api=async(p,b)=>/pairing$/.test(p)?{ok:true,d:{tick:false}}:window.__pr(p,b);0")
        _btn(page, "Approve")
        page.wait_for("document.querySelector('dialog[open] .cring[role=timer]')")
        label = page.eval("document.querySelector('dialog[open] .cring').getAttribute('aria-label')")
        assert re.search(r"\d", label) and "Keep" in dlg_text(page)
        page.wait_for("document.querySelector('dialog[open] .wzerr').textContent.includes('did not confirm')", timeout=20)
        assert _texts(page, "dialog[open] .wzfix") == ["Try again"]
    finally:
        _close(server, page)


@needs_chrome
def test_chrome_the_countdown_ring_counts_down_with_a_spoken_label(tmp_path: Path) -> None:
    server, page, state = _open(tmp_path)
    try:
        state["found"].append(KITCHEN)
        page.eval(f"ADDKEEP_S=30;addRobot({{found:{{device_id:{KITCHEN!r},short:'4f:2a',name:''}}}});window.__pr=api;api=async(p,b)=>/pairing$/.test(p)?{{ok:true,d:{{tick:false}}}}:window.__pr(p,b);0")
        _at(page, STEPS[5])
        _type(page, "dialog[open] input.wzbig", "123456")
        _btn(page, "Approve")
        page.wait_for("document.querySelector('dialog[open] .cring[role=timer]')")
        first = int(page.eval("document.querySelector('dialog[open] .cring .rn').textContent"))
        page.wait_for(f"+document.querySelector('dialog[open] .cring .rn').textContent<{first}")
        assert "seconds left" in page.eval("document.querySelector('dialog[open] .cring').getAttribute('aria-label')")
        assert page.eval("document.querySelector('dialog[open] .cring').getAttribute('aria-live')") in (None, "off")
        assert "Tap Keep on the robot" in dlg_text(page)
    finally:
        _close(server, page)


@needs_chrome
def test_chrome_the_name_step_offers_start_from_and_the_last_screen_greets_with_a_face(tmp_path: Path) -> None:
    server, page, state = _open(tmp_path)
    try:
        state["approved"][KITCHEN] = {}
        page.eval(f"(async()=>{{ADDST.dev={{device_id:{KITCHEN!r},short:'4f:2a',name:'Kitchen'}};ADDST.paired=true;ADDST.name='Kitchen';ADDST.at='name';await addRobot()}})();0")
        _at(page, STEPS[6])
        names = _texts(page, "dialog[open] .wzchars button")
        assert len(names) >= 2 and page.eval("document.querySelectorAll('dialog[open] .wzchars button[aria-pressed=true]').length") == 1
        page.eval("[...document.querySelectorAll('dialog[open] .wzchars button')].find(b=>b.getAttribute('aria-pressed')==='false').click()")
        page.wait_for("document.querySelectorAll('dialog[open] .wzchars button[aria-pressed=true]').length===1")
        _type(page, "dialog[open] input.wzbig", "Kitchen buddy")
        _next(page, STEPS[7])
        assert page.eval("document.querySelectorAll('dialog[open] .confetti, dialog[open] [class*=confetti]').length") == 0
        assert "Hello" in dlg_text(page) and "Kitchen buddy" in dlg_text(page)
    finally:
        _close(server, page)


@needs_chrome
def test_chrome_focus_starts_on_the_step_title_tab_stays_inside_and_escape_cancels(tmp_path: Path) -> None:
    from tests.wizard_kit import press

    server, page, _state = _open(tmp_path)
    try:
        _start(page)
        _next(page, STEPS[1])
        _next(page, STEPS[2])
        _next(page, STEPS[3])
        assert page.eval("document.activeElement.classList.contains('wzs')")
        order = []
        for _ in range(8):
            press(page, "Tab")
            order.append(page.eval("(()=>{const e=document.activeElement;return [!!e.closest('dialog[open]'),e.className,(e.textContent||'').trim().slice(0,12)]})()"))
        assert all(inside for inside, _c, _t in order), order
        names = [t for _i, _c, t in order]
        assert names.index("Copy") < names.index("Back") < names.index("Next"), names  # the page's controls first, then Back, then Next; Cancel is last in the loop
        press(page, "Escape")
        page.wait_for("!document.querySelector('dialog[open]')")
        assert page.eval("ADDST.at") == "address"
    finally:
        _close(server, page)
