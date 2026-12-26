# ruff: noqa: E501
"""The install wizard (settings_ui_p_installwiz.py, lane wizard): the steps that replace the small install sheet of USB-first Home.

Source checks need no browser. The Chrome tests (they skip without Chrome) open the real page against the stand-in host with ``settings_sim.SimInstall``, the stand-in of the
install service, and drive Adopt, Rebuild and Set up again from scratch like a person: every step, Back and Next, the validation lines, the secrets rules (a Wi-Fi password and a
Tailscale key stay in the page's memory: never in storage or the address, never drawn back), the exact body of the install call, the stages, each error with its picture and fix,
the Cancel button, and a service that answers 404 (a plain line, never a blank screen). Placement: host tests."""

from __future__ import annotations

import base64
import json
import re
from pathlib import Path
from typing import Any

import pytest

from maipai_body import characters_store, install_flash
from maipai_bot_host import i18n, i18n_installwiz
from maipai_body import settings_ui_p_installwiz as iw
from maipai_body import settings_ui_p_usb as usb
from maipai_body import settings_ui_table as shell
from maipai_bot_host.settings_server import SettingsServer
from maipai_body.settings_sim import SIM_HOST, USB_DEMO_CHIP, SimBrain, SimInstall, build
from tests.chrome_cdp import CHROME, ChromePage
from tests.wizard_kit import ERRORS, phone

needs_chrome = pytest.mark.skipif(CHROME is None, reason="Chrome is not installed")
ROOT = Path(__file__).resolve().parents[2]
ASSETS = ROOT / "host" / "maipai_body" / "assets" / "install"
PASSWORD = "correct horse battery"
PASSWORD2 = "second network pass"
KEY = "tskey-auth-FAKETESTKEY0000000000"
HUB = "maipai-studio.cow-tint.ts.net"  # the computer the Away step picks first: this one
TITLES = ["Choose and style your robot", "Home Wi-Fi", "Choose your AI", "Away from home with Tailscale", "Before you start", "Review", "Install"]


# ---- the source ----


def test_a_new_adoption_saves_react_to_music_off_for_the_robot() -> None:
    """A robot's saved "React to music: on" (found 2026-11-20) made it show notes and move its eyes to talking. Adopt and Set up again from scratch save it off; Rebuild keeps the person's choice."""
    assert "if(!iwRebuild())await save(unitPath(id,'device'),{dance_to_music:false},true)" in iw.JS


def test_no_user_facing_text_says_brain() -> None:
    """The owner's rule (2026-11-20): the product says AI. Internal names (routes, keys, file names, config) may keep the old word; every sentence a person reads may not."""
    page = shell.js()
    asked = {k for k in re.findall(r"T\('((?:[^'\\]|\\.)*)'\)", page + iw.JS + usb.JS) if re.search(r"(?<![/.])\bbrain\b", k, re.I) and not k.startswith("fam.")}
    assert not asked, f"user-facing text with the word brain: {sorted(asked)[:3]}"
    for path in sorted((ROOT / "docs" / "user").glob("*.md")):
        for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
            plain = re.sub(r"`[^`]*`|\]\([^)]*\)|<[^>]*>", " ", line)
            assert not re.search(r"\bbrain\b", plain, re.I), f"{path.name}:{number}: {line[:80]}"



def test_the_wizard_code_is_on_the_page_and_the_old_sheet_is_gone() -> None:
    assert iw.JS in shell.js() and iw.CSS in shell.css()
    assert "installWizard(" in usb.JS and "usbSheet" not in usb.JS and "usbsheet" not in usb.CSS
    assert "function installWizard(" in iw.JS and "full:true" in iw.JS
    assert "ucs" in usb.JS and "'scratch'" in usb.JS  # the known robot card has Set up again from scratch


def test_nothing_in_the_steps_calls_the_digit_pairing_ui() -> None:
    for word in ("pairStep", "pairNowBox", "pairWizard", "code-entry", "six digits", "Approve"):
        assert word not in iw.JS, word
    assert "pairStep(" not in usb.JS and "pairNowBox(" not in usb.JS


def test_secrets_never_touch_browser_storage_or_the_address() -> None:
    for word in ("localStorage", "sessionStorage", "location.hash", "location.href", "history.", "document.cookie", "console.log"):
        assert word not in iw.JS, word
    assert "autocomplete:o.ac||'off'" in iw.JS and "'new-password'" in iw.JS  # the browser is not asked to keep the password
    assert "type:'password',name:'tskey'" in iw.JS  # the key box never shows the key


def test_no_em_dash_and_a_plain_vocabulary() -> None:
    assert "\u2014" not in iw.JS + iw.CSS and "\\u2014" not in iw.JS
    asked = " ".join(re.findall(r"T\('((?:[^'\\]|\\.)*)'\)", iw.JS)).lower()
    for word in ("firmware", "esptool", "endpoint", "json", "ssid", "chip id", "nvs", "bootloader", "flash"):
        assert word not in asked, f"technical word shown to the owner: {word}"


def test_the_pictures_and_characters_are_the_real_files() -> None:
    for name, file in (("cable", "step-1-cable-and-port"), ("reset", "step-2-hold-reset"), ("nocable", "error-no-cable"), ("busy", "error-port-busy"), ("driver", "error-driver")):
        assert base64.b64decode(iw.PICS[name].split(",", 1)[1]) == (ASSETS / f"{file}.svg").read_bytes()
    shipped = sorted(p.stem for p in characters_store.SHIPPED_DIR.glob("*.json"))
    assert [c["id"] for c in iw._shipped()] == shipped and "atlas" in shipped and "bruno" in shipped
    assert all("face" not in c for c in iw._shipped())


def test_every_new_sentence_is_translated_in_all_thirteen_languages() -> None:
    asked = {k.replace("\\'", "'") for k in re.findall(r"T\('((?:[^'\\]|\\.)*)'\)", iw.JS + usb.JS)}
    new = {k for k in asked if k in i18n_installwiz.KEYS}
    assert len(new) >= 50
    for code in i18n.ALL_LANGUAGES:
        words = i18n.catalog(code)
        for key in sorted(new):
            assert words.get(key, "").strip(), f"{code}: no words for {key!r}"
            if code != "en" and len(key) > 14 and key != "Version {version}":  # the word Version is the same in French, German, Danish and Swedish
                assert words[key] != key, f"{code}: {key!r} is still English"
            assert sorted(re.findall(r"\{[^{}]*\}", words[key])) == sorted(re.findall(r"\{[^{}]*\}", key)), f"{code}: placeholders of {key!r}"
            assert "\u2014" not in words[key]
    missing = sorted(k for k in asked if "\\u" not in k and k != "net_error" and k not in i18n.catalog("en") and f"settings.ui.{k}" not in i18n.catalog("en"))  # the English words include this bot's overlay
    assert not missing, f"words missing from the word tables: {missing[:3]}"
    for stage in install_flash.STAGES:
        assert i18n.catalog("es").get(stage) or i18n.catalog("es").get(f"settings.ui.{stage}"), stage


def test_the_stand_in_holds_every_stage_and_a_record_for_the_known_robot() -> None:
    sim = SimInstall("known")
    assert [s for s, _ in sim.STAGES] == list(install_flash.STAGES)
    assert sim.handle("GET", "records", {})[1]["robots"][0]["device_id"] == USB_DEMO_CHIP
    assert SimInstall("new").handle("GET", "records", {})[1] == {"robots": []}
    assert SimInstall("none").handle("GET", "ports", {})[1]["ports"] == [] and SimInstall("new").handle("GET", "ports", {})[1]["ports"][0]["likely_robot"] is True
    assert SimInstall("new", dev=True).handle("GET", "release", {})[1]["dev"] is True


# ---- the page ----


def _open(tmp_path: Path, state: str = "new", *, size: tuple[int, int] = (1100, 900), dev: bool = False, sim: SimInstall | None = None, brain: str = "none", sb: SimBrain | None = None, **kw: Any) -> tuple[SettingsServer, ChromePage, SimInstall]:
    kw.setdefault("approved", ())
    backend, _units = build(tmp_path / "data", **kw)
    backend.host_lookup = lambda: dict(SIM_HOST)
    backend.brain_setup = sb or SimBrain(brain)
    sim = sim or SimInstall(state, dev=dev)
    backend.install_service = sim
    server = SettingsServer(backend, "127.0.0.1", 0)
    server.start()
    page = ChromePage(tmp_path / "profile", size, before=ERRORS)
    page.goto(f"http://127.0.0.1:{server.port}/settings#home")
    page.wait_for("document.querySelector('#view').dataset.home==='ready'")
    page.eval("USBPOLL_MS=80;IWJOB_MS=40;0")
    page.wait_for("document.querySelector('#view .usbcard .ucb')")
    return server, page, sim


def _close(server: SettingsServer, page: ChromePage) -> None:
    page.close()
    server.stop()


def _open_wizard(page: ChromePage, button: str = ".ucb") -> None:
    page.click(f"#view .usbcard {button}")
    page.wait_for("document.querySelector('dialog.full[open] .wzs')&&document.querySelector('dialog.full[open] .wzs').textContent.length>0")


def _title(page: ChromePage) -> str:
    return page.eval("(document.querySelector('dialog.full[open] .wzs')||{textContent:''}).textContent")


def _at(page: ChromePage, title: str) -> None:
    page.wait_for(f"(document.querySelector('dialog.full[open] .wzs')||{{textContent:''}}).textContent==={json.dumps(title)}")


def _fill(page: ChromePage, name: str, value: str) -> None:
    page.wait_for(f"document.querySelector('dialog.full[open] input[name={name}]')")
    page.eval(f"(()=>{{const i=document.querySelector('dialog.full[open] input[name={name}]');i.value={json.dumps(value)};i.dispatchEvent(new Event('input',{{bubbles:true}}))}})()")


def _next(page: ChromePage) -> None:
    page.eval("document.querySelector('dialog.full[open] [data-primary]').click()")


def _back(page: ChromePage) -> None:
    page.eval("[...document.querySelectorAll('dialog.full[open] .wzf .btn')].find(b=>!b.hasAttribute('data-primary')&&!b.hidden).click()")


def _error(page: ChromePage) -> str:
    return page.eval("(document.querySelector('dialog.full[open] .wzerr')||{textContent:''}).textContent")


def _text(page: ChromePage) -> str:
    return page.eval("(document.querySelector('dialog.full[open]')||{innerText:''}).innerText.replace(/\\s+/g,' ').trim()")


def _go(page: ChromePage, title: str, **o: Any) -> None:
    """Walk a new robot's wizard forward to ``title`` with good answers (``o`` can add the key, the second network or the remember box)."""
    steps = [
        ("Choose and style your robot", lambda: (o.get("recipe") and page.click(f"dialog.full[open] .iwkitfaces .tile[data-face={o['recipe'].split('-L')[0]}]"), _fill(page, "name", o.get("name", "Buddy")))),
        ("Home Wi-Fi", lambda: _wifi(page, **o)),
        ("Choose your AI", lambda: page.eval("[...document.querySelectorAll('dialog.full[open] button')].find(b=>b.textContent==='Choose later').click()")),
        ("Away from home with Tailscale", lambda: _away(page, **o)),
        ("Before you start", lambda: None),
        ("Review", lambda: None),
        ("Install", lambda: None),
    ]
    here, started = _title(page), False
    for step, do in steps:
        started = started or step == here
        if not started:
            continue
        _at(page, step)
        if step == title:
            return
        if step == "Choose your AI":
            do()
            continue  # Choose later presses Next itself
        do()
        _next(page)
    raise AssertionError(title)


def _wifi(page: ChromePage, **o: Any) -> None:
    _fill(page, "ssid", o.get("ssid", "Home Net"))
    _fill(page, "password", o.get("password", PASSWORD))
    if o.get("second"):
        page.click("dialog.full[open] .iwsecond")
        _fill(page, "ssid2", "Garage")
        _fill(page, "password2", PASSWORD2)
    if o.get("remember"):
        page.click("dialog.full[open] input[name=remember]")


def _away(page: ChromePage, **o: Any) -> None:
    if o.get("key"):
        _fill(page, "tskey", o["key"])
        page.wait_for("document.querySelector('dialog.full[open] .iwdev.sel')")  # this computer is chosen for the person
        if o.get("hub"):
            page.click("dialog.full[open] .iwmanual")
            _fill(page, "hub", o["hub"])


def _install(page: ChromePage, sim: SimInstall, **o: Any) -> None:
    _go(page, "Review", **o)
    _next(page)
    _at(page, "Install")
    _next(page)  # Start
    page.wait_for("document.querySelector('dialog.full[open] [data-primary]').textContent==='Done'", timeout=30)


# ---- each step ----


@needs_chrome
def test_chrome_adopt_opens_a_full_screen_wizard_and_every_step_renders(tmp_path: Path) -> None:
    server, page, sim = _open(tmp_path, "new")
    try:
        _open_wizard(page)
        assert page.eval("document.querySelectorAll('dialog.full[open]').length") == 1 and page.eval("document.querySelectorAll('dialog.sh[open]').length") == 0
        assert page.eval("document.querySelector('dialog.full[open] .wzt').textContent") == "Set up your robot"
        seen: list[str] = []
        shapes = {
            "Choose and style your robot": "input[name=name]",
            "Home Wi-Fi": "input[name=ssid]",
            "Choose your AI": ".brpick[data-route=home]",
            "Away from home with Tailscale": "input[name=tskey]",
            "Before you start": ".iwpriv",
            "Review": ".iwcard",
            "Install": ".iwins",
        }
        for title in TITLES:
            _go(page, title)
            seen.append(_title(page))
            assert page.eval(f"!!document.querySelector('dialog.full[open] {shapes[title]}')"), title
            assert page.eval("document.querySelector('dialog.full[open] .wzprog').getAttribute('aria-valuemax')") != "" and "Step" in page.eval("document.querySelector('dialog.full[open] .wzk').textContent")
            assert page.eval("document.querySelector('dialog.full[open] .wzs').getBoundingClientRect().height") > 20
        assert seen == TITLES
        assert not page.eval("window.__errs").__len__()
    finally:
        _close(server, page)


@needs_chrome
def test_chrome_back_and_next_keep_the_state(tmp_path: Path) -> None:
    server, page, sim = _open(tmp_path, "new")
    try:
        _open_wizard(page)
        page.click("dialog.full[open] .iwkitfaces .tile[data-face=bruno]")
        _fill(page, "name", "Nova")
        _next(page)
        _at(page, "Home Wi-Fi")
        _fill(page, "ssid", "Home Net")
        _fill(page, "password", PASSWORD)
        _back(page)
        _at(page, "Choose and style your robot")
        assert page.eval("IW.kitFace") == "bruno"
        assert page.eval("document.querySelector('dialog.full[open] input[name=name]').value") == "Nova"
        _next(page)
        _at(page, "Home Wi-Fi")
        assert page.eval("document.querySelector('dialog.full[open] input[name=ssid]').value") == "Home Net"
        assert page.eval("document.querySelector('dialog.full[open] input[name=password]').value") == PASSWORD
        assert page.eval("document.querySelector('dialog.full[open] input[name=password]').type") == "password"
    finally:
        _close(server, page)


@needs_chrome
def test_chrome_a_closed_wizard_resumes_where_it_stopped_with_the_same_answers(tmp_path: Path) -> None:
    server, page, sim = _open(tmp_path, "new")
    try:
        _open_wizard(page)
        _go(page, "Home Wi-Fi", name="Pippa")
        _fill(page, "ssid", "Home Net")
        page.eval("document.querySelector('dialog.full[open] .wzc').click()")
        page.wait_for("!document.querySelector('dialog.full[open]')")
        assert sim.posts == []
        _open_wizard(page)
        _at(page, "Home Wi-Fi")
        assert page.eval("document.querySelector('dialog.full[open] input[name=ssid]').value") == "Home Net"
        _back(page)
        assert page.eval("document.querySelector('dialog.full[open] input[name=name]').value") == "Pippa"
    finally:
        _close(server, page)


@needs_chrome
def test_chrome_the_watch_waits_while_the_wizard_is_open(tmp_path: Path) -> None:
    server, page, sim = _open(tmp_path, "new")
    try:
        _open_wizard(page)
        page.eval("new Promise(r=>setTimeout(r,300))")
        before = sum(1 for _m, r in sim.calls if r == "watch")
        page.eval("new Promise(r=>setTimeout(r,500))")
        assert sum(1 for _m, r in sim.calls if r == "watch") == before
        page.eval("document.querySelector('dialog.full[open] .wzc').click()")
        page.wait_for("!document.querySelector('dialog.full[open]')")
        page.eval("new Promise(r=>setTimeout(r,500))")
        assert sum(1 for _m, r in sim.calls if r == "watch") > before
    finally:
        _close(server, page)


# ---- the recipe-only face picker ----


@needs_chrome
def test_chrome_wizard_offers_snapshot_faces_and_sends_a_recipe(tmp_path: Path) -> None:
    server, page, sim = _open(tmp_path, "new")
    try:
        _open_wizard(page)
        _at(page, "Choose and style your robot")
        page.wait_for("document.querySelector('dialog.full[open] .iwkitfaces .tile[data-face=oval]')")
        assert page.eval("!document.querySelector('dialog.full[open] .swatch') && !document.querySelector('dialog.full[open] .iwshuf')")
        page.click("dialog.full[open] .iwkitfaces .tile[data-face=atlas]")
        assert page.eval("IW.kitFace") == "atlas"
        assert "Full look" in page.text("dialog.full[open] .iwlevels")
        page.eval("(()=>{const b=iwBody('new');return Object.keys(b).includes('kit_face')&&!Object.keys(b).some(k=>k.startsWith('face_'))})()")
    finally:
        _close(server, page)


# ---- validation ----


@needs_chrome
def test_chrome_validation_says_what_is_wrong_and_what_to_do(tmp_path: Path) -> None:
    server, page, sim = _open(tmp_path, "new")
    try:
        _open_wizard(page)
        _fill(page, "name", "")
        _next(page)
        page.wait_for("document.querySelector('dialog.full[open] .wzerr').textContent.length>0")
        assert _error(page) == "Type a name for your robot."
        page.click("dialog.full[open] .wzfix")  # the fix button suggests a name
        assert page.eval("document.querySelector('dialog.full[open] input[name=name]').value") in ("Astro", "Clover", "Ember", "Nova", "Pippa", "Rover")
        _fill(page, "name", "x" * 21)
        _next(page)
        page.wait_for("document.querySelector('dialog.full[open] .wzerr').textContent.includes('1 to 20')")
        _fill(page, "name", "Buddy")
        _next(page)
        _at(page, "Home Wi-Fi")
        page.wait_for("document.querySelector('dialog.full[open] input[name=ssid]').value!==''")  # the picker preselected a network
        page.eval("(()=>{const i=document.querySelector('dialog.full[open] input[name=ssid]');i.value='';i.dispatchEvent(new Event('input',{bubbles:true}))})()")
        assert "Choose your Wi-Fi network" in page.text("dialog.full[open] .wzwhy") and page.eval("document.querySelector('dialog.full[open] [data-primary]').disabled") is True  # Next waits, with its reason, instead of failing
        _fill(page, "ssid", "n" * 33)
        _next(page)
        page.wait_for("document.querySelector('dialog.full[open] .wzerr').textContent.includes('at most 32')")
        _fill(page, "ssid", "Home Net")
        _fill(page, "password", "short")
        _next(page)
        page.wait_for("document.querySelector('dialog.full[open] .wzerr').textContent.includes('8 to 63')")
        _fill(page, "password", "p" * 64)
        _next(page)
        page.wait_for("document.querySelector('dialog.full[open] .wzerr').textContent.includes('8 to 63')")
        page.click("dialog.full[open] .iwsecond")
        _fill(page, "password", PASSWORD)
        _next(page)
        page.wait_for("document.querySelector('dialog.full[open] .wzerr').textContent.includes('second network')")
        page.click("dialog.full[open] .iwsecond")  # remove it
        assert page.eval("!document.querySelector('dialog.full[open] input[name=ssid2]')")
        _fill(page, "password", "")  # an empty password is an open network: allowed
        _next(page)
        _at(page, "Choose your AI")
    finally:
        _close(server, page)


@needs_chrome
def test_chrome_the_away_step_lists_the_computers_checks_the_key_and_the_name_and_skip_clears_both(tmp_path: Path) -> None:
    server, page, sim = _open(tmp_path, "new")
    try:
        _open_wizard(page)
        _go(page, "Away from home with Tailscale")
        _fill(page, "tskey", "not-a-key")
        _next(page)
        page.wait_for("document.querySelector('dialog.full[open] .wzerr').textContent.includes('tskey-')")
        _fill(page, "tskey", KEY)
        page.wait_for("document.querySelector('dialog.full[open] .iwdev.sel')")
        names = page.eval("[...document.querySelectorAll('dialog.full[open] .iwdev .wfs')].map(e=>e.textContent)")
        assert names == ["maipai-studio", "laptop", "old-phone"], "this computer first, then the others"
        assert "This computer" in page.text("dialog.full[open] .iwdev.sel") and page.eval("document.querySelectorAll('dialog.full[open] .iwdev.off').length") == 1
        assert not re.search(r"\b100\.", _text(page)) and "maipai-studio.cow-tint.ts.net" not in _text(page).split("Enter a name")[0], "no address anywhere"
        page.click("dialog.full[open] .iwmanual")
        _fill(page, "hub", "my computer")
        _next(page)
        page.wait_for("document.querySelector('dialog.full[open] .wzerr').textContent.includes('Paste your computer')")
        assert "100" not in _error(page)
        _fill(page, "hub", "Laptop.cow-tint.ts.net.")
        _next(page)
        _at(page, "Before you start")
        _back(page)
        _at(page, "Away from home with Tailscale")
        page.wait_for("document.querySelector('dialog.full[open] .iwmanual, dialog.full[open] input[name=hub]')")
        assert page.eval("document.querySelector('dialog.full[open] input[name=tskey]').value") == ""  # never drawn back
        assert "A key is set" in _text(page) and KEY not in _text(page)
        page.click("dialog.full[open] .iwskip")
        _at(page, "Before you start")
        _next(page)
        _at(page, "Review")
        assert "Not set" in page.text("dialog.full[open] .iwline[data-for=away]")
    finally:
        _close(server, page)


# ---- secrets, review and the exact install call ----


@needs_chrome
def test_chrome_review_shows_dots_and_no_secret_and_edit_goes_back_to_review(tmp_path: Path) -> None:
    server, page, sim = _open(tmp_path, "new")
    try:
        _open_wizard(page)
        _go(page, "Review", key=KEY, second=True, recipe="bruno", name="Nova")
        text = _text(page)
        for secret in (PASSWORD, PASSWORD2, KEY):
            assert secret not in text, secret
        assert page.text("dialog.full[open] .iwline[data-for=password] .iwv") == "\u2022" * 8
        assert page.text("dialog.full[open] .iwline[data-for=robot] .iwv").startswith("Nova \u00b7 Bruno") and page.text("dialog.full[open] .iwline[data-for=robot] .k, dialog.full[open] .iwline[data-for=robot] .iwk") == "Robot"
        assert page.text("dialog.full[open] .iwline[data-for=wifi] .iwv") == "Home Net, Garage"
        assert page.text("dialog.full[open] .iwline[data-for=away] .iwv") == "maipai-studio" and page.text("dialog.full[open] .iwline[data-for=away] .iwk") == "Tailscale" and page.text("dialog.full[open] .iwline[data-for=brain] .iwv") == "Choose later"
        assert page.eval("document.querySelectorAll('dialog.full[open] .iwedit').length") == 5
        assert "Version 1.6.0-maipai.1" in text and "Development build" not in text
        page.click("dialog.full[open] .iwline[data-for=robot] .iwedit")
        _at(page, "Choose and style your robot")
        assert page.eval("document.querySelector('dialog.full[open] [data-primary]').textContent") == "Back to review"
        _fill(page, "name", "Rover")
        _next(page)
        _at(page, "Review")
        assert page.text("dialog.full[open] .iwline[data-for=robot] .iwv").startswith("Rover \u00b7 ")
    finally:
        _close(server, page)


@needs_chrome
def test_chrome_the_release_line_says_development_build_for_a_dev_release(tmp_path: Path) -> None:
    server, page, sim = _open(tmp_path, "new", dev=True)
    try:
        _open_wizard(page)
        _go(page, "Review")
        assert page.text("dialog.full[open] .iwrel") == "Version 1.6.0-maipai.1, Development build"
    finally:
        _close(server, page)


@needs_chrome
def test_chrome_the_install_call_has_the_right_fields_and_the_secrets_stay_out_of_storage(tmp_path: Path) -> None:
    server, page, sim = _open(tmp_path, "new")
    try:
        _open_wizard(page)
        _install(page, sim, key=KEY, second=True, recipe="bruno", name="Nova")
        assert len(sim.posts) == 1
        post = sim.posts[0]
        assert post == {
            "mode": "new", "port": "/dev/sim-robot", "ssid": "Home Net", "password": PASSWORD, "ssid2": "Garage", "password2": PASSWORD2, "name": "Nova", "name_index": 3,
            "character": "atlas", "lang": "en", "route": 2, "tskey": KEY, "hub": HUB, "remember_wifi": False, "kit_face": "bruno",
        }
        store = page.eval("JSON.stringify([Object.entries(localStorage),Object.entries(sessionStorage),location.href,document.title])")
        for secret in (PASSWORD, PASSWORD2, KEY, "FAKETESTKEY"):
            assert secret not in store, secret
        assert page.text("dialog.full[open] .wzgreet") == "Hello, I am Nova."
        assert not page.eval("window.__errs").__len__()
    finally:
        _close(server, page)


@needs_chrome
def test_chrome_remember_is_off_by_default_and_a_custom_name_is_index_six(tmp_path: Path) -> None:
    server, page, sim = _open(tmp_path, "new")
    try:
        _open_wizard(page)
        assert page.eval("(()=>{return iwIndex('nova')===3&&iwIndex(' Astro ')===0&&iwIndex('Zed')===6&&iwIndex('StackChan')===6})()")
        assert page.eval("iwLang('pt')==='es'&&iwLang('fr')==='es'&&iwLang('es')==='es'&&iwLang('de')==='en'&&iwLang('en')==='en'&&iwLang('')==='en'")
        _install(page, sim, name="Zed")
        post = sim.posts[0]
        assert post["remember_wifi"] is False and post["name"] == "Zed" and post["name_index"] == 6 and "tskey" not in post and "hub" not in post and "ssid2" not in post
        assert post["route"] == 2  # the brain was left for later: set up for me
    finally:
        _close(server, page)


@needs_chrome
def test_chrome_remember_sends_true_when_ticked(tmp_path: Path) -> None:
    server, page, sim = _open(tmp_path, "new")
    try:
        _open_wizard(page)
        _install(page, sim, remember=True)
        assert sim.posts[0]["remember_wifi"] is True
    finally:
        _close(server, page)


@needs_chrome
def test_chrome_an_ai_that_is_already_set_is_never_taken_silently_the_step_always_asks(tmp_path: Path) -> None:
    server, page, sim = _open(tmp_path, "new", brain="home")
    try:
        _open_wizard(page)
        _fill(page, "name", "Buddy")
        _next(page)
        _at(page, "Home Wi-Fi")
        _fill(page, "ssid", "Home Net")
        _fill(page, "password", PASSWORD)
        _next(page)
        _at(page, "Choose your AI")  # asked even though this computer already has one
        assert page.eval("document.querySelectorAll('dialog.full[open] .brpick[aria-pressed=true]').length") == 0, "nothing is chosen for the person"
        assert page.eval("document.querySelector('dialog.full[open] .brpick[data-route=setup]').disabled") is False, "the local setup choice is on"
        _next(page)
        page.wait_for("document.querySelector('dialog.full[open] .wzerr').textContent.includes('Pick one')")
        page.click("dialog.full[open] .brpick[data-route=home]")
        _next(page)
        _at(page, "Your Home hub")
        _back(page)
        _at(page, "Choose your AI")
        page.eval("[...document.querySelectorAll('dialog.full[open] button')].find(b=>b.textContent==='Choose later').click()")
        _at(page, "Away from home with Tailscale")
        _next(page)
        _next(page)
        _at(page, "Review")
        assert page.text("dialog.full[open] .iwline[data-for=brain] .iwk") == "AI" and page.text("dialog.full[open] .iwline[data-for=brain] .iwv") == "Choose later"
        assert not page.eval("window.__errs").__len__()
    finally:
        _close(server, page)


@needs_chrome
def test_chrome_the_brain_step_shows_this_computers_address_read_only(tmp_path: Path) -> None:
    server, page, sim = _open(tmp_path, "new")
    try:
        _open_wizard(page)
        _go(page, "Choose your AI")
        assert page.text("dialog.full[open] .iwhost") == f"This computer: {SIM_HOST['host_lan_address']}"
        assert page.eval("document.querySelectorAll('dialog.full[open] .iwhost input').length") == 0
        page.click("dialog.full[open] .brpick[data-route=stock]")
        _next(page)
        page.wait_for("document.querySelector('dialog.full[open] .wzs').textContent==='Stock'")  # the shared steps run
    finally:
        _close(server, page)


# ---- the install step ----


@needs_chrome
def test_chrome_the_install_shows_stage_names_and_a_progress_bar_then_hello_and_done(tmp_path: Path) -> None:
    server, page, sim = _open(tmp_path, "new")
    try:
        _open_wizard(page)
        _go(page, "Review", name="Nova", recipe="bruno")
        _next(page)
        _at(page, "Install")
        page.wait_for("document.querySelector('dialog.full[open] .iwport').textContent.includes('is on the cable')")
        assert page.eval("document.querySelector('dialog.full[open] [data-primary]').textContent") == "Start"
        page.eval("IWJOB_MS=150;0")
        _next(page)
        stages: list[str] = []
        for _ in range(300):
            now = page.eval("(document.querySelector('dialog.full[open] .iwstage')||{textContent:''}).textContent")
            if now and (not stages or stages[-1] != now):
                stages.append(now)
            if page.eval("document.querySelector('dialog.full[open] [data-primary]').textContent==='Done'"):
                break
            page.eval("new Promise(r=>setTimeout(r,40))")
        names = [re.sub(r"\s*\d+%$", "", s) for s in stages]
        assert names[0] == "Preparing" and "Writing software" in names and set(names) <= {"Preparing", "Erasing", "Writing settings", "Writing software", "Restarting", "Connecting", "Setting up", "Hello"}
        assert any(s.endswith("60%") for s in stages)
        assert page.eval("document.querySelector('dialog.full[open] .upbar')===null")  # the bar goes with the run
        _at(page, "Your robot is ready")
        assert page.text("dialog.full[open] .wzgreet") == "Hello, I am Nova."
        assert "Bruno full look" == page.text("dialog.full[open] .wzhello")
        assert "six digits" not in _text(page).lower() and "Approve" not in _text(page)
        _next(page)  # Done
        page.wait_for("!document.querySelector('dialog.full[open]')")
        assert page.eval("document.querySelector('#view').dataset.home==='ready'") and len(page.eval("document.querySelector('#view').innerText")) > 40
        assert not page.eval("window.__errs").__len__()
    finally:
        _close(server, page)


@needs_chrome
def test_chrome_cancel_during_the_install_stops_the_job_and_offers_start_again(tmp_path: Path) -> None:
    server, page, sim = _open(tmp_path, "new")
    try:
        _open_wizard(page)
        sim.script = [{"stage": "Writing software", "percent": 40, "done": False}]
        _go(page, "Review")
        _next(page)
        _at(page, "Install")
        _next(page)
        page.wait_for("document.querySelector('dialog.full[open] .iwstage')&&document.querySelector('dialog.full[open] .iwstage').textContent.includes('40%')")
        assert page.eval("document.querySelector('dialog.full[open] .upbar').getAttribute('aria-valuenow')") == "40"
        page.click("dialog.full[open] .iwcancel")
        page.wait_for("document.querySelector('dialog.full[open] .iwmsg')&&document.querySelector('dialog.full[open] .iwmsg').textContent.includes('Start to try again')")  # the message is the answer to the cancel, so wait for its words, not only for the node
        # The button sets the message and sends the cancel in the same click (settings_ui_p_installwiz.py, the iwcancel handler), but the request
        # reaches the simulated server a moment after the message is painted: wait for the call instead of reading it at the instant of the paint.
        for _ in range(100):
            if ("POST", "flash/demo/cancel") in sim.calls:
                break
            page.eval("new Promise(r=>setTimeout(r,40))")
        assert ("POST", "flash/demo/cancel") in sim.calls and "Start to try again" in page.text("dialog.full[open] .iwmsg")
        assert page.eval("document.querySelector('dialog.full[open] [data-primary]').textContent") == "Start"
    finally:
        _close(server, page)


@needs_chrome
def test_chrome_start_right_after_cancel_runs_one_job_not_two(tmp_path: Path) -> None:
    server, page, sim = _open(tmp_path, "new")
    try:
        _open_wizard(page)
        page.eval("IWJOB_MS=300;0")
        sim.script = [{"stage": "Writing software", "percent": 40, "done": False}]
        _go(page, "Review")
        _next(page)
        _at(page, "Install")
        _next(page)
        page.wait_for("document.querySelector('dialog.full[open] .iwcancel')")
        page.click("dialog.full[open] .iwcancel")
        sim.script = None
        _next(page)  # Start again before the first poll loop woke up
        page.wait_for("document.querySelector('dialog.full[open] [data-primary]').textContent==='Done'", timeout=30)
        page.eval("new Promise(r=>setTimeout(r,900))")
        assert len(sim.posts) == 2 and sum(1 for m, r in sim.calls if r == "flash/demo" and m == "GET") <= 10  # one loop: eight stages, a ninth call at most
        assert page.eval("document.querySelectorAll('dialog.full[open]').length") == 1 and page.text("dialog.full[open] .wzgreet").startswith("Hello")
    finally:
        _close(server, page)


ERRS = [
    ("no_port", "nocable", "Try again"),
    ("cable_out", "nocable", "Try again"),
    ("port_busy", "busy", "Try again"),
    ("permission_denied", "driver", "Try again"),
    ("bootloader_needed", "reset", "Try again"),
    ("chip_unreadable", "reset", "Try again"),
    ("write_failed", None, "Try again"),
    ("release_refused", None, "Try again"),
]


@needs_chrome
@pytest.mark.parametrize(("code", "kind", "button"), ERRS, ids=[e[0] for e in ERRS])
def test_chrome_each_install_error_shows_its_message_its_fix_and_the_matching_picture(tmp_path: Path, code: str, kind: str | None, button: str) -> None:
    message, fix = install_flash.MESSAGES[code]
    server, page, sim = _open(tmp_path, "new")
    try:
        _open_wizard(page)
        sim.script = [{"stage": "Erasing", "percent": 12, "done": True, "error": {"message": message, "fix": fix}}]
        _go(page, "Review")
        _next(page)
        _at(page, "Install")
        _next(page)
        page.wait_for("document.querySelector('dialog.full[open] .iwerr')")
        assert page.text("dialog.full[open] .iwem") == message and page.text("dialog.full[open] .iwfix") == fix
        assert page.eval("document.querySelector('dialog.full[open] [data-primary]').textContent") == button
        pics = page.eval("[...document.querySelectorAll('dialog.full[open] .iwpic')].map(p=>p.dataset.kind)")
        assert pics == ([kind] if kind else [])
        if kind:
            src = page.eval("document.querySelector('dialog.full[open] .iwpic img').src")
            assert src == iw.PICS[kind] and page.eval("document.querySelector('dialog.full[open] .iwpic img').naturalWidth") > 0
        sim.script = None  # Try again works from here
        _next(page)
        page.wait_for("document.querySelector('dialog.full[open] [data-primary]').textContent==='Done'", timeout=30)
        assert len(sim.posts) == 2 and sim.posts[1]["mode"] == "new"
    finally:
        _close(server, page)


@needs_chrome
def test_chrome_a_refused_start_shows_the_plain_reason_with_its_picture(tmp_path: Path) -> None:
    message, fix = install_flash.MESSAGES["port_busy"]
    server, page, sim = _open(tmp_path, "new")
    try:
        _open_wizard(page)
        sim.refuse = {"error": message, "fix": fix}
        _go(page, "Review")
        _next(page)
        _at(page, "Install")
        _next(page)
        page.wait_for("document.querySelector('dialog.full[open] .iwerr')")
        assert page.text("dialog.full[open] .iwem") == message and page.text("dialog.full[open] .iwfix") == fix
        assert page.eval("document.querySelector('dialog.full[open] .iwpic').dataset.kind") == "busy"
    finally:
        _close(server, page)


@needs_chrome
def test_chrome_finish_failed_offers_try_again_that_starts_a_rebuild(tmp_path: Path) -> None:
    message, fix = install_flash.MESSAGES["finish_failed"]
    server, page, sim = _open(tmp_path, "new")
    try:
        _open_wizard(page)
        sim.script = [{"stage": "Setting up", "percent": 98, "done": True, "device_id": USB_DEMO_CHIP, "error": {"message": message, "fix": fix}}]
        _go(page, "Review")
        _next(page)
        _at(page, "Install")
        _next(page)
        page.wait_for("document.querySelector('dialog.full[open] .iwerr')")
        assert page.text("dialog.full[open] .iwem") == message and "Rebuild" in _text(page)
        assert page.eval("document.querySelector('dialog.full[open] [data-primary]').textContent") == "Try again"
        sim.script = None
        _next(page)
        page.wait_for("document.querySelector('dialog.full[open] [data-primary]').textContent==='Done'", timeout=30)
        assert sim.posts[1]["mode"] == "rebuild" and sim.posts[1]["device_id"] == USB_DEMO_CHIP and sim.posts[1]["password"] == PASSWORD
        assert "ssid" not in sim.posts[1] and "name" not in sim.posts[1]
    finally:
        _close(server, page)


@needs_chrome
def test_chrome_no_cable_at_start_shows_the_no_cable_picture_before_anything_is_posted(tmp_path: Path) -> None:
    server, page, sim = _open(tmp_path, "new")
    try:
        _open_wizard(page)
        sim.state = "none"  # the cable came out while the questions were answered
        _go(page, "Review")
        _next(page)
        _at(page, "Install")
        page.wait_for("document.querySelector('dialog.full[open] .iwport .iwpill.bad')")  # Start waits and says why instead of failing after a click
        assert sim.posts == [] and page.eval("document.querySelector('dialog.full[open] [data-primary]').disabled") is True
        assert "No robot on the cable" in page.text("dialog.full[open] .iwport .iwpill b") and "Plug it in" in page.text("dialog.full[open] .wzwhy")
    finally:
        _close(server, page)


class _Dead(SimInstall):
    """An install service whose routes are all missing except the watch (the card still appears)."""

    def handle(self, method: str, rest: str, body: dict[str, Any]) -> tuple[int, dict[str, Any]]:
        if rest == "watch":
            return 200, self.watch()
        return 404, {"error": "not found"}


@needs_chrome
def test_chrome_a_404_from_the_api_is_one_plain_line_never_a_blank_screen(tmp_path: Path) -> None:
    server, page, sim = _open(tmp_path, "new", sim=_Dead("new"))
    try:
        _open_wizard(page)
        _go(page, "Review")
        assert "The software version could not be checked." in _text(page) and len(_text(page)) > 80
        _next(page)
        _at(page, "Install")
        _next(page)  # ports 404 but the watch gave a port: the start is refused by the missing flash route
        page.wait_for("document.querySelector('dialog.full[open] .iwerr')")
        assert page.text("dialog.full[open] .iwem") == "The installer did not answer." and "Restart the host" in page.text("dialog.full[open] .iwfix")
        assert page.eval("document.querySelectorAll('dialog.full[open] .iwpic').length") == 0 and len(_text(page)) > 60
        assert not page.eval("window.__errs").__len__()
    finally:
        _close(server, page)


@needs_chrome
def test_chrome_a_status_that_goes_missing_during_the_run_is_a_plain_error(tmp_path: Path) -> None:
    class Vanishing(SimInstall):
        def handle(self, method: str, rest: str, body: dict[str, Any]) -> tuple[int, dict[str, Any]]:
            if method == "GET" and rest == "flash/demo":
                return 404, {"error": "That install does not exist.", "fix": "Start the install again."}
            return super().handle(method, rest, body)

    server, page, sim = _open(tmp_path, "new", sim=Vanishing("new"))
    try:
        _open_wizard(page)
        _go(page, "Review")
        _next(page)
        _at(page, "Install")
        _next(page)
        page.wait_for("document.querySelector('dialog.full[open] .iwerr')")
        assert page.text("dialog.full[open] .iwem") == "That install does not exist." and page.text("dialog.full[open] .iwfix") == "Start the install again."
    finally:
        _close(server, page)


# ---- a known robot ----


@needs_chrome
def test_chrome_the_known_robot_card_has_rebuild_and_set_up_again_from_scratch(tmp_path: Path) -> None:
    server, page, sim = _open(tmp_path, "known")
    try:
        assert page.eval("[...document.querySelectorAll('#view .usbcard button.btn.pri')].map(b=>b.textContent)") == ["Rebuild"]
        assert page.text("#view .usbcard .ucs") == "Set up again from scratch"
    finally:
        _close(server, page)


@needs_chrome
def test_chrome_rebuild_asks_only_for_the_wifi_password(tmp_path: Path) -> None:
    server, page, sim = _open(tmp_path, "known")
    try:
        _open_wizard(page)
        assert page.eval("document.querySelector('dialog.full[open] .wzt').textContent") == "Rebuild"
        _at(page, "Home Wi-Fi")  # steps 1, 2, 4 and 5 are skipped
        assert page.eval("[...document.querySelectorAll('dialog.full[open] input')].filter(i=>i.type!=='checkbox').map(i=>i.name)") == ["password"]
        assert "Home Net" in _text(page)
        _next(page)
        page.wait_for("document.querySelector('dialog.full[open] .wzerr').textContent.includes('Type the Wi-Fi password for Home Net')")
        _fill(page, "password", PASSWORD)
        _next(page)
        _at(page, "Before you start")
        _next(page)
        _at(page, "Review")
        assert page.text("dialog.full[open] .iwline[data-for=robot] .iwv").startswith("Kitchen") and page.eval("document.querySelectorAll('dialog.full[open] .iwline[data-for=robot] .iwedit').length") == 0
        assert PASSWORD not in _text(page)
        _next(page)
        _at(page, "Install")
        _next(page)
        page.wait_for("document.querySelector('dialog.full[open] [data-primary]').textContent==='Done'", timeout=30)
        assert sim.posts == [{"mode": "rebuild", "port": "/dev/sim-robot", "remember_wifi": False, "device_id": USB_DEMO_CHIP, "password": PASSWORD, "lang": "en"}]  # lang is the page language the page adds to every call
        assert page.text("dialog.full[open] .wzgreet") == "Hello, I am Kitchen."
    finally:
        _close(server, page)


@needs_chrome
def test_chrome_rebuild_skips_the_wifi_step_when_this_computer_remembers_the_password(tmp_path: Path) -> None:
    sim = SimInstall("known")
    sim.record["remember_wifi"] = True
    server, page, sim = _open(tmp_path, "known", sim=sim)
    try:
        _open_wizard(page)
        _at(page, "Before you start")
        _next(page)
        _at(page, "Review")
        assert "Saved on this computer" in page.text("dialog.full[open] .iwline[data-for=password]")
        _next(page)
        _next(page)
        page.wait_for("document.querySelector('dialog.full[open] [data-primary]').textContent==='Done'", timeout=30)
        assert "password" not in sim.posts[0] and sim.posts[0]["mode"] == "rebuild"
    finally:
        _close(server, page)


@needs_chrome
def test_chrome_rebuild_of_a_robot_with_away_asks_for_the_key_or_turns_it_off(tmp_path: Path) -> None:
    sim = SimInstall("known")
    sim.record["away"] = True
    server, page, sim = _open(tmp_path, "known", sim=sim)
    try:
        _open_wizard(page)
        _at(page, "Home Wi-Fi")
        _fill(page, "password", PASSWORD)
        _next(page)
        _at(page, "Away from home with Tailscale")
        assert "This robot used Away from home" in _text(page)
        page.click("dialog.full[open] .iwskip")
        _at(page, "Before you start")
        _next(page)
        _next(page)
        _next(page)
        page.wait_for("document.querySelector('dialog.full[open] [data-primary]').textContent==='Done'", timeout=30)
        assert sim.posts[0]["away"] is False and "tskey" not in sim.posts[0]
    finally:
        _close(server, page)


@needs_chrome
def test_chrome_rebuild_with_no_record_says_so_plainly(tmp_path: Path) -> None:
    sim = SimInstall("known")
    sim.record["device_id"] = "11:22:33:44:55:66"  # the host has a record, but not for this robot
    server, page, sim = _open(tmp_path, "known", sim=sim)
    try:
        _open_wizard(page)
        _at(page, "Home Wi-Fi")
        assert "no record of this robot" in _text(page)
        _next(page)
        page.wait_for("document.querySelector('dialog.full[open] .wzerr').textContent.includes('no record')")
        assert sim.posts == []
    finally:
        _close(server, page)


@needs_chrome
def test_chrome_from_scratch_runs_every_step_with_empty_fields_and_needs_a_confirm(tmp_path: Path) -> None:
    server, page, sim = _open(tmp_path, "known")
    try:
        _open_wizard(page, ".ucs")
        _at(page, "Choose and style your robot")
        assert page.eval("document.querySelector('dialog.full[open] input[name=name]').value") == "Atlas"  # the first character's own name, not the old robot's
        _go(page, "Review")
        _next(page)
        _at(page, "Install")
        assert "erases the old setup" in _text(page)
        _next(page)  # Start: the confirm opens
        page.wait_for("document.querySelector('dialog.sh[open]')")
        assert "removes its old pairing" in page.text("dialog.sh[open]") and page.eval("document.activeElement.textContent") == "Cancel"
        page.eval("document.querySelector('dialog.sh[open] .wzc').click()")
        page.wait_for("!document.querySelector('dialog.sh[open]')")
        page.eval("new Promise(r=>setTimeout(r,300))")
        assert sim.posts == []
        _next(page)
        page.wait_for("document.querySelector('dialog.sh[open]')")
        page.eval("document.querySelector('dialog.sh[open] [data-primary]').click()")
        page.wait_for("document.querySelector('dialog.full[open] [data-primary]').textContent==='Done'", timeout=30)
        post = sim.posts[0]
        assert post["mode"] == "scratch" and post["confirm_erase"] is True and post["device_id"] == USB_DEMO_CHIP and post["ssid"] == "Home Net" and post["name"] == "Buddy"
    finally:
        _close(server, page)


# ---- layout ----


@needs_chrome
def test_chrome_every_step_fits_a_phone_and_keeps_its_buttons_in_reach(tmp_path: Path) -> None:
    server, page, sim = _open(tmp_path, "new", size=(390, 800))
    try:
        phone(page)
        _open_wizard(page)
        for title in TITLES:
            _go(page, title, key=KEY)
            assert page.eval("document.documentElement.scrollWidth<=document.documentElement.clientWidth+1"), title
            assert page.eval("(()=>{const d=document.querySelector('dialog.full[open]'),b=document.querySelector('dialog.full[open] [data-primary]').getBoundingClientRect();return b.height>=48&&b.right<=innerWidth&&b.left>=0&&b.bottom<=innerHeight+1&&d.scrollWidth<=d.clientWidth+1})()"), title
    finally:
        _close(server, page)


@needs_chrome
def test_chrome_the_wizard_fits_800_by_600_with_the_next_button_on_screen(tmp_path: Path) -> None:
    server, page, sim = _open(tmp_path, "new", size=(800, 600))
    try:
        _open_wizard(page)
        for title in TITLES:
            _go(page, title, key=KEY)
            assert page.eval("(()=>{const b=document.querySelector('dialog.full[open] [data-primary]').getBoundingClientRect();return b.bottom<=innerHeight+1&&b.top>=0})()"), title
    finally:
        _close(server, page)


def test_the_install_step_says_what_it_will_do():
    from maipai_body import settings_ui_p_installwiz as wiz

    assert "This installs the software on your robot and sets it up. It takes about 2 minutes. Keep the cable plugged in." in wiz.JS
