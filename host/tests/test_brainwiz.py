# ruff: noqa: E501
"""The shared brain wizard (settings_ui_p_brainwiz.py, lane brainwiz): ``brainSteps(state, opts)`` is a step of the Add a robot wizard, ``brainWizard(opts)`` opens the same
steps alone from the Brain row of the AI page. The API is the old Brain page's (GET /api/stackchan/brain, POST .../test and .../apply); a fake plays it and records every call.

Source checks need no browser. The Chrome tests (they skip without Chrome) draw the steps against the stand-in host: three equal routes with none picked, each route's
screens, Test connection ok and error, the pasted-key rules, Choose later only in the Add wizard, and the Add wizard with and without the brain step. Words: every new sentence
has a translation in the six languages and a draft in the seven tier 1 languages."""

from __future__ import annotations

import base64
import json
import re
from pathlib import Path
from typing import Any

import pytest

from maipai_bot_host import brain_kinds, brain_route
from maipai_bot_host import i18n, i18n_brainwiz, i18n_installwiz, i18n_literals, i18n_tier1
from maipai_body import settings_ui_p_addrobot as addrobot
from tests import engine_js

aipaths = engine_js.module("aipaths")
brainwiz = engine_js.module("brainwiz")
from maipai_body import settings_ui_table as shell
from maipai_bot_host.settings_server import SettingsServer
from maipai_body.settings_sim import build
from tests.chrome_cdp import CHROME, ChromePage
from tests.wizard_kit import ERRORS, dlg_text, step_title

needs_chrome = pytest.mark.skipif(CHROME is None, reason="Chrome is not installed")
JS = brainwiz.JS
GOOD = "http://good.example:8080"
BAD = "http://bad.example:8080"
SECRET = "sk-live-" + "9f8e7d6c" + "5b4a39281706"  # built in parts so the secret scanner does not read a fake key as a real one
NOTHING = "Nothing answered at that address. Check that the program is running and the address and port are right."


# ---- the source ----


def test_the_module_exposes_both_entry_points_and_the_page_carries_it() -> None:
    assert "function brainSteps(" in JS and "function brainWizard(" in JS
    assert JS in shell.js()
    assert JS.count("wizard(") == 1, "brainWizard opens the one shared wizard; the steps are not a second component"


def test_no_em_dash_and_no_browser_storage_and_no_key_in_a_request() -> None:
    assert "\u2014" not in JS and "\\u2014" not in JS and "\u2014" not in brainwiz.CSS
    for word in ("localStorage", "sessionStorage", "indexedDB", "document.cookie"):
        assert word not in JS, word
    assert "api_key:" not in JS and "api_key'" not in JS, "the page never sends a key; the key variable is a name"


def test_the_add_wizard_puts_the_brain_steps_between_pair_and_name() -> None:
    assert "return[power,hotspot,setup,address,wait,pair,...brainSteps(ADDST,{skippable:true,hidden:" in addrobot.JS
    assert addrobot.JS.index("const pair=") < addrobot.JS.index("brainSteps(ADDST")
    assert addrobot.JS.count("brainSteps(ADDST") == 1 and "brain:null" in addrobot.JS
    assert brainwiz.CSS in shell.css()  # the page carries the shared step styles once (the brainwiz module)


def test_the_ai_page_brain_row_opens_the_wizard_and_the_old_page_still_works() -> None:
    row = next(line for line in shell.JS.splitlines() if "id:'brain'" in line and "page:'ai'" in line)
    assert "brainWizard(" in row and "location.href='/brain'" in row
    assert shell.WRAPPED["/brain"] == "ai"


def test_every_new_sentence_is_translated_in_all_thirteen_languages() -> None:
    asked = {k.replace("\\'", "'") for k in set(re.findall(r"T\('((?:[^'\\]|\\.)*)'\)", JS)) | set(re.findall(r'T\("([^"]*)"\)', JS))}
    en = i18n.catalog("en")
    missing = sorted(k for k in asked if k not in en and f"settings.ui.{k}" not in en)
    assert not missing, f"words missing from i18n_brainwiz.py: {missing[:3]}"
    new = {k for k in asked if k in i18n_brainwiz.KEYS}
    assert len(new) >= 25, len(new)
    assert i18n_brainwiz.KEYS == sorted(i18n_brainwiz.KEYS)
    for code in i18n.ALL_LANGUAGES:
        words = i18n.catalog(code)
        for key in i18n_brainwiz.KEYS:
            assert words.get(key, "").strip(), f"{code}: no words for {key!r}"
            if code != "en" and len(key) > 12:
                assert words[key] != key, f"{code}: {key!r} is still English"
            assert sorted(re.findall(r"\{[^{}]*\}", words[key])) == sorted(re.findall(r"\{[^{}]*\}", key)), f"{code}: placeholders of {key!r}"
    assert all("\u2014" not in v for c in i18n_brainwiz.CATALOGS.values() for v in c.values())
    assert set(i18n_tier1.CODES) <= set(i18n.ALL_LANGUAGES)


def test_the_tier_one_drafts_have_every_key() -> None:
    folder = i18n_tier1.DIR
    for code in ("cs", "da", "nb", "nl", "pl", "sv", "tr"):
        data = json.loads((folder / f"{code}_brainwiz.json").read_text(encoding="utf-8"))
        assert data["lang"] == code and sorted(data["strings"]) == i18n_brainwiz.KEYS, code
        assert all(v.strip() and "\u2014" not in v for v in data["strings"].values())


def test_mini_ai_picker_has_four_bundles_keeps_the_pick_and_confirms_swaps() -> None:
    js = aipaths.JS
    assert "const keys=['tiny','small','medium','large']" in js
    assert "Suggested for this computer" in js and "ov.recommended===x" in js
    assert "if(cur&&!AIP.touched&&!busy)AIP.size=keys.includes(cur)?cur" in js
    card = js[js.index("const sizes=h('div'"):js.index("const sel=opts[AIP.size]")]
    for label in ("Model: {name}", "Hearing: {name}", "Voice: {name}", "{download} to download, {memory} of GPU memory while it runs", "{download} to download, {memory} of memory (RAM) while it runs", "ov.gpu_backend===false"):
        assert label in card
    swap = js[js.index("const swapBtn="):js.index("const btns=")]
    assert "confirmBox" in swap and "This downloads the new AI first. Your current AI keeps working until it is ready." in swap
    assert "removed first" not in swap and "/api/stackchan/brain/remove" not in swap, "a tier change never removes the working AI before the new one is ready"
    assert "/api/stackchan/brain/install" in swap


def test_mini_ai_card_copy_is_translated_in_all_shipped_languages() -> None:
    canonical = {"Qwen2.5 0.5B", "Qwen3 1.7B", "Qwen3 4B Instruct 2507", "Qwen3 8B", "Moonshine tiny", "Moonshine base", "Piper LJSpeech medium"}
    for code in i18n.ALL_LANGUAGES:
        words = i18n.catalog(code)
        for key in i18n_literals._MINI_AI:
            assert words.get(key, "").strip(), f"{code}: missing {key!r}"
            if code != "en" and key not in canonical:
                assert words[key] != key, f"{code}: {key!r} is still English"
            assert sorted(re.findall(r"\{[^{}]*\}", words[key])) == sorted(re.findall(r"\{[^{}]*\}", key)), f"{code}: placeholders of {key!r}"


def test_add_robot_local_ai_step_offers_the_same_four_recommended_tiers() -> None:
    js = brainwiz.JS
    assert "ov.recommended||'tiny'" in js
    assert "names={tiny:T('Tiny'),small:T('Small'),medium:T('Medium'),large:T('Large')}" in js
    assert "ov.recommended===k?h('em'" in js
    assert "const notes={tiny:T('Smallest memory footprint.')" in js
    assert "better:T('Better')" not in js


# ---- drawn in Chrome ----


class FakeBrain:
    """The Brain page's object: ``view``, ``test`` and ``apply``. Every call is recorded so a test can read what the page sent."""

    def __init__(self, mode: str = "none", *, route: str = "custom", proven: bool = False, apply_error: str = "", consent: bool = False) -> None:
        self.mode, self.route, self.proven, self.apply_error, self.consent = mode, route, proven, apply_error, consent
        self.calls: list[tuple[str, dict[str, Any]]] = []

    def view(self) -> dict[str, Any]:
        return {"mode": self.mode, "route": self.route, "stock_proven": self.proven, "voice_line": {}, "home_url": "", "llm_url": "", "model": "", "stt_url": "", "tts_url": "", "api_key_env": "", "install": {}, "overview": {}}

    def test(self, kind: str, url: str, model: str = "", api_key: str = "") -> dict[str, Any]:
        self.calls.append(("test", {"kind": kind, "url": url, "model": model, "api_key": api_key}))
        if "good" in url:
            return {"ok": True, "message": "The model server answered. Models: tiny."}
        if "slow" in url and kind == "stt":
            return {"ok": False, "message": "The speech-to-text server answered with an error (502). Check its own log."}
        return {"ok": False, "message": NOTHING}

    def apply(self, mode: str, body: dict[str, Any]) -> dict[str, Any]:
        self.calls.append(("apply", {"mode": mode, **{k: v for k, v in body.items() if k != "lang"}}))
        if self.apply_error:
            return {"ok": False, "error": self.apply_error}
        if mode == "stock" and not self.proven:
            return {"ok": False, "error": "The hosted route is planned, not ready. Pick Custom for now."}
        if mode == "stock" and self.consent and body.get("confirm_notice") is not True:  # what BrainSetup.apply answers before Stock is confirmed
            return {"ok": False, "needs_consent": True, "notice": brain_kinds.CLOUD_NOTICE, "notice_version": brain_kinds.NOTICE_VERSION}
        leave = {"note": brain_route.LEAVE_NOTE} if self.route == "stock" and mode != "stock" else {}
        self.mode = "own" if mode == "own" else mode
        self.route = "stock" if mode == "stock" else "custom"
        return {"ok": True, "message": f"Saved. The host now uses {mode}. Restart the host to use it.", **leave}

    def applies(self) -> list[dict[str, Any]]:
        return [c[1] for c in self.calls if c[0] == "apply"]

    def tests(self) -> list[dict[str, Any]]:
        return [c[1] for c in self.calls if c[0] == "test"]


def _open(tmp_path: Path, brain: FakeBrain | None, *, size: tuple[int, int] = (1100, 1000), url: str = "#home") -> tuple[SettingsServer, ChromePage]:
    backend, _units = build(tmp_path / "data")
    if brain is not None:
        backend.brain_setup = brain
    server = SettingsServer(backend, "127.0.0.1", 0)
    server.start()
    page = ChromePage(tmp_path / "profile", size, before=ERRORS)
    page.goto(f"http://127.0.0.1:{server.port}/settings{url}")
    page.wait_for("document.querySelector('#view')&&document.readyState==='complete'&&typeof brainWizard==='function'")
    page.wait_for("UNITS.length>0")
    return server, page


def _close(server: SettingsServer, page: ChromePage) -> None:
    page.close()
    server.stop()


def _start(page: ChromePage, opts: str = "{}") -> None:
    page.eval(f"brainWizard({opts}).then(w=>{{window.__w=w;return 1}})")
    page.wait_for("window.__w&&document.querySelector('dialog[open] .wzs')")


def _btn(page: ChromePage, label: str) -> None:
    ok = page.eval(f"(()=>{{const b=[...document.querySelectorAll('dialog[open] button')].find(x=>x.textContent.trim()==={label!r}&&!x.disabled&&x.getClientRects().length);if(!b)return false;b.click();return true}})()")
    assert ok, f"no enabled button {label!r}: {dlg_text(page)[:300]!r}"


def _top_btn(page: ChromePage, label: str) -> None:
    """Press the button of the top-most open dialog (a confirm sheet sits above the wizard, and both have a Cancel)."""
    ok = page.eval(f"(()=>{{const d=[...document.querySelectorAll('dialog[open]')].pop(),b=d&&[...d.querySelectorAll('button')].find(x=>x.textContent.trim()==={label!r}&&!x.disabled);if(!b)return false;b.click();return true}})()")
    assert ok, f"no enabled button {label!r} in the top dialog: {dlg_text(page)[:300]!r}"


def _at(page: ChromePage, title: str) -> None:
    page.wait_for(f"(document.querySelector('dialog[open] .wzs')||{{}}).textContent==={title!r}")


def _next(page: ChromePage, title: str) -> None:
    _btn(page, "Next")
    _at(page, title)


def _type(page: ChromePage, selector: str, value: str) -> None:
    page.eval(f"(()=>{{const i=document.querySelector({selector!r});i.value={value!r};i.dispatchEvent(new Event('input',{{bubbles:true}}));i.focus()}})()")


def _pick(page: ChromePage, route: str) -> None:
    page.click(f"dialog[open] .brpick[data-route={route}]")
    page.wait_for(f"document.querySelector('dialog[open] .brpick[data-route={route}]').getAttribute('aria-pressed')==='true'")


def _has(page: ChromePage, label: str) -> bool:
    return bool(page.eval(f"[...document.querySelectorAll('dialog[open] button')].some(b=>b.textContent.trim()==={label!r}&&b.getClientRects().length)"))


def _result(page: ChromePage) -> tuple[str, str]:
    return page.eval("(()=>{const r=document.querySelector('dialog[open] .wzres[data-state]');return r?[r.dataset.state,r.textContent]:['','']})()")


def _test(page: ChromePage, kind: str, state: str) -> str:
    page.click(f"dialog[open] button[data-test={kind}]")
    page.wait_for(f"(()=>{{const r=document.querySelector('dialog[open] .wzres[data-for={kind}]');return r&&r.dataset.state==={state!r}}})()")
    return page.text(f"dialog[open] .wzres[data-for={kind}]")


@needs_chrome
def test_chrome_the_first_step_shows_three_equal_routes_and_none_is_picked(tmp_path: Path) -> None:
    server, page = _open(tmp_path, FakeBrain())
    try:
        _start(page)
        assert step_title(page) == "Choose your AI"
        picks = page.eval("[...document.querySelectorAll('dialog[open] .brpick')].map(b=>({route:b.dataset.route,pressed:b.getAttribute('aria-pressed'),cls:b.className,h:Math.round(b.getBoundingClientRect().height),w:Math.round(b.getBoundingClientRect().width),text:b.innerText.replace(/\\s+/g,' ')}))")
        assert [p["route"] for p in picks] == ["home", "own", "stock", "setup"]
        assert picks[3]["text"].startswith("MaiPai Mini AI") and "Managed for you" in picks[3]["text"]
        assert all(p["pressed"] == "false" for p in picks), "no route is highlighted on open"
        picks = picks[:3]
        assert len({p["cls"] for p in picks}) == 1 and len({p["h"] for p in picks}) == 1 and len({p["w"] for p in picks}) == 1, "the three choices look the same"
        assert picks[0]["text"].startswith("MaiPai Home") and "Home hub on your network" in picks[0]["text"]
        assert picks[1]["text"].startswith("Your own model") and "Ollama" in picks[1]["text"] and "LM Studio" in picks[1]["text"]
        assert picks[2]["text"].startswith("Stock") and "as shipped" in picks[2]["text"]
        assert min(p["h"] for p in picks) >= 64
        _btn(page, "Next")
        assert step_title(page) == "Choose your AI" and "Pick one" in page.text("dialog[open] .wzerr")
        assert page.eval("window.__errs").__len__() == 0
    finally:
        _close(server, page)


@needs_chrome
def test_chrome_the_home_route_tests_the_connection_then_saves_and_says_the_route(tmp_path: Path) -> None:
    fake = FakeBrain()
    server, page = _open(tmp_path, fake)
    try:
        _start(page)
        _pick(page, "home")
        _next(page, "Your Home hub")
        _type(page, "dialog[open] input.wzbig", "x")
        _btn(page, "Save")
        assert step_title(page) == "Your Home hub" and "http://" in page.text("dialog[open] .wzerr")
        assert fake.applies() == [], "a bad address is stopped on the page"
        _type(page, "dialog[open] input.wzbig", BAD)
        text = _test(page, "home", "bad")
        assert NOTHING in text and _result(page)[0] == "bad"
        _type(page, "dialog[open] input.wzbig", GOOD)
        assert _result(page) == ["", ""], "an old answer goes when the address changes"
        text = _test(page, "home", "ok")
        assert "MaiPai Home" in text and "Connected" in text
        assert fake.tests()[-1]["url"] == GOOD
        _btn(page, "Save")
        _at(page, "AI saved")
        assert "Your AI is set: MaiPai Home" in dlg_text(page)
        assert [a["mode"] for a in fake.applies()] == ["home"] and fake.applies()[0]["url"] == GOOD
        _btn(page, "Done")
        page.wait_for("!document.querySelector('dialog[open]')")
        assert fake.mode == "home" and page.eval("window.__errs").__len__() == 0
    finally:
        _close(server, page)


@needs_chrome
def test_chrome_the_own_route_has_a_model_screen_and_a_speech_screen_and_saves_all_fields(tmp_path: Path) -> None:
    fake = FakeBrain()
    server, page = _open(tmp_path, fake)
    try:
        _start(page)
        _pick(page, "own")
        _next(page, "Your model server")
        assert "Install a small model" in dlg_text(page) and "opens the AI page" in dlg_text(page)
        _btn(page, "Next")
        assert step_title(page) == "Your model server" and "http://" in page.text("dialog[open] .wzerr")
        _type(page, "dialog[open] input[name=llm_url]", BAD)
        assert NOTHING in _test(page, "model", "bad")
        _type(page, "dialog[open] input[name=llm_url]", GOOD)
        _type(page, "dialog[open] input[name=model]", "tiny")
        _test(page, "model", "ok")
        assert fake.tests()[-1] == {"kind": "model", "url": GOOD, "model": "tiny", "api_key": ""}
        _next(page, "Speech engines")
        _type(page, "dialog[open] input[name=stt_url]", "http://slow.example:9000")
        assert "answered with an error" in _test(page, "stt", "bad")
        _type(page, "dialog[open] input[name=stt_url]", "http://good.example:9000")
        _test(page, "stt", "ok")
        _type(page, "dialog[open] input[name=tts_url]", "http://good.example:9001")
        _test(page, "tts", "ok")
        _btn(page, "Save")
        _at(page, "AI saved")
        assert "Your AI is set: Your own model" in dlg_text(page)
        assert fake.applies() == [{"mode": "own", "llm_url": GOOD, "model": "tiny", "stt_url": "http://good.example:9000", "tts_url": "http://good.example:9001", "api_key_env": ""}]
        assert page.eval("window.__errs").__len__() == 0
    finally:
        _close(server, page)


@needs_chrome
def test_chrome_a_save_the_host_refuses_says_so_and_stays_on_the_screen(tmp_path: Path) -> None:
    fake = FakeBrain(apply_error="robot.toml could not be written. Fix the folder permissions, then press Save again.")
    server, page = _open(tmp_path, fake)
    try:
        _start(page)
        _pick(page, "home")
        _next(page, "Your Home hub")
        _type(page, "dialog[open] input.wzbig", GOOD)
        _btn(page, "Save")
        page.wait_for("document.querySelector('dialog[open] .wzerr').textContent.includes('Fix the folder permissions')")
        assert step_title(page) == "Your Home hub" and fake.mode == "none"
    finally:
        _close(server, page)


@needs_chrome
def test_chrome_stock_shows_the_notice_and_saves_only_after_the_person_confirms(tmp_path: Path) -> None:
    fake = FakeBrain(proven=True, consent=True)
    server, page = _open(tmp_path, fake)
    try:
        _start(page)
        _pick(page, "stock")
        _next(page, "Stock")
        _btn(page, "Save")
        page.wait_for("/Switch to Stock/.test(document.body.innerText)")  # the notice, in a confirm step
        assert page.eval("/cloud service/.test([...document.querySelectorAll('dialog[open]')].pop().innerText)")
        _top_btn(page, "Cancel")
        page.wait_for("!/Switch to Stock/.test(document.body.innerText)")
        assert [a.get("confirm_notice") for a in fake.applies()] == [None] and fake.route == "custom"  # Cancel: asked once, nothing saved
        _btn(page, "Save")
        page.wait_for("/Switch to Stock/.test(document.body.innerText)")
        _top_btn(page, "Confirm")
        _at(page, "AI saved")
        assert [a.get("confirm_notice") for a in fake.applies()] == [None, None, True] and fake.route == "stock"
    finally:
        _close(server, page)


@needs_chrome
def test_chrome_stock_is_locked_until_the_route_is_proven_and_then_saves(tmp_path: Path) -> None:
    fake = FakeBrain()
    server, page = _open(tmp_path, fake)
    try:
        _start(page)
        _pick(page, "stock")
        _next(page, "Stock")
        assert "outside your home" in dlg_text(page)
        assert page.eval("!!document.querySelector('dialog[open] .r.lk')") and "not ready yet" in dlg_text(page)
        assert page.eval("[...document.querySelectorAll('dialog[open] button')].find(b=>b.textContent.trim()==='Save').disabled")
        _btn(page, "Choose another route")
        _at(page, "Choose your AI")
        assert fake.applies() == []
    finally:
        _close(server, page)
    fake = FakeBrain(proven=True)
    server, page = _open(tmp_path / "two", fake)
    try:
        _start(page)
        _pick(page, "stock")
        _next(page, "Stock")
        assert not page.eval("!!document.querySelector('dialog[open] .r.lk')")
        _btn(page, "Save")
        _at(page, "AI saved")
        assert "Your AI is set: Stock" in dlg_text(page) and [a["mode"] for a in fake.applies()] == ["stock"]
    finally:
        _close(server, page)


@needs_chrome
def test_chrome_leaving_stock_asks_first_and_cancel_saves_nothing(tmp_path: Path) -> None:
    fake = FakeBrain("none", route="stock", proven=True)
    server, page = _open(tmp_path, fake)
    try:
        _start(page)
        _pick(page, "home")
        _next(page, "Your Home hub")
        _type(page, "dialog[open] input.wzbig", GOOD)
        _btn(page, "Save")
        page.wait_for("document.querySelectorAll('dialog[open]').length===2")
        assert page.eval("[...document.querySelectorAll('dialog[open]')].some(d=>d.innerText.toLowerCase().includes('leaving the hosted ai'))")
        assert page.eval("document.activeElement.textContent.trim()") == "Cancel", "Cancel has the focus"
        page.eval("[...document.querySelectorAll('dialog.sh button')].find(b=>b.textContent.trim()==='Cancel').click()")
        page.wait_for("document.querySelectorAll('dialog[open]').length===1")
        assert fake.applies() == [] and step_title(page) == "Your Home hub"
        _btn(page, "Save")
        page.wait_for("document.querySelectorAll('dialog[open]').length===2")
        page.eval("[...document.querySelectorAll('dialog.sh button')].find(b=>b.textContent.trim()==='Leave hosted').click()")
        _at(page, "AI saved")
        assert [a["mode"] for a in fake.applies()] == ["home"] and "removed" in dlg_text(page)
    finally:
        _close(server, page)


@needs_chrome
def test_chrome_a_pasted_key_is_never_echoed_kept_sent_or_stored(tmp_path: Path) -> None:
    fake = FakeBrain()
    server, page = _open(tmp_path, fake)
    try:
        _start(page)
        _pick(page, "own")
        _next(page, "Your model server")
        _type(page, "dialog[open] input[name=llm_url]", GOOD)
        _type(page, "dialog[open] input[name=key_env]", SECRET)  # a person pastes the key itself into the name box
        _btn(page, "Next")
        assert step_title(page) == "Your model server"
        said = page.text("dialog[open] .wzerr")
        assert "name" in said.lower() and SECRET not in said and SECRET not in dlg_text(page)
        assert page.eval("document.querySelector('dialog[open] input[name=key_env]').value") == "", "the box is emptied"
        assert not page.eval(f"JSON.stringify(window.__w.ctx.state).includes({SECRET!r})"), "the page does not keep it"
        assert page.eval(f"[...document.querySelectorAll('dialog[open] input')].every(i=>!i.value.includes({SECRET!r}))")
        _test(page, "model", "ok")
        assert all(c[1].get("api_key", "") == "" for c in fake.calls) and fake.applies() == []
        assert not page.eval(f"Object.entries(sessionStorage).concat(Object.entries(localStorage)).some(e=>e.join('').includes({SECRET!r}))")
        _type(page, "dialog[open] input[name=key_env]", "MY_MODEL_KEY")
        _next(page, "Speech engines")
        _type(page, "dialog[open] input[name=stt_url]", "http://good.example:9000")
        _type(page, "dialog[open] input[name=tts_url]", "http://good.example:9001")
        _btn(page, "Save")
        _at(page, "AI saved")
        assert fake.applies()[0]["api_key_env"] == "MY_MODEL_KEY"
        assert SECRET not in json.dumps(fake.calls)
    finally:
        _close(server, page)


@needs_chrome
def test_chrome_choose_later_is_only_in_the_add_wizard_and_never_after_a_save(tmp_path: Path) -> None:
    server, page = _open(tmp_path, FakeBrain())
    try:
        _start(page)
        assert not _has(page, "Choose later"), "alone, the wizard cannot be skipped"
        _btn(page, "Cancel")
        page.wait_for("!document.querySelector('dialog[open]')")
        page.eval("addRobot({fresh:true}).then(w=>{window.__w2=w;return 1})")
        page.wait_for("window.__w2")
        page.eval("window.__w2.go('brain')")
        _at(page, "Choose your AI")
        assert _has(page, "Choose later")
        _pick(page, "own")
        _next(page, "Your model server")
        _btn(page, "Back")  # nothing is saved yet, so skipping is still fine
        _at(page, "Choose your AI")
        _btn(page, "Choose later")
        _at(page, "Name your robot")
        assert page.eval("window.__errs").__len__() == 0
    finally:
        _close(server, page)


@needs_chrome
def test_chrome_the_add_wizard_has_the_brain_steps_after_pair_and_before_name_and_counts_them(tmp_path: Path) -> None:
    fake = FakeBrain()
    server, page = _open(tmp_path, fake)
    try:
        page.eval("addRobot({fresh:true}).then(w=>{window.__w=w;return 1})")
        page.wait_for("window.__w&&document.querySelector('dialog[open] .wzprog')")
        assert page.eval("document.querySelector('dialog[open] .wzprog').getAttribute('aria-valuemax')") == "10", "eight steps, the brain choice and its done line (the route screens join once a route is picked)"
        order = page.eval("addSteps().map(s=>s.id)")
        assert order.index("pair") < order.index("brain") < order.index("brdone") < order.index("name") < order.index("hello")
        page.eval("ADDST.paired=true;window.__w.go('brain')")  # a robot that is already paired hides the six digits
        _at(page, "Choose your AI")
        assert "Step 6/9" in dlg_text(page)
        _pick(page, "own")
        _next(page, "Your model server")
        assert page.eval("document.querySelector('dialog[open] .wzprog').getAttribute('aria-valuemax')") == "11", "the own route adds its two screens"
        _btn(page, "Cancel")
        page.wait_for("!document.querySelector('dialog[open]')")
        assert page.eval("ADDST.at") == "brmodel"
    finally:
        _close(server, page)


@needs_chrome
def test_chrome_the_add_wizard_hides_the_brain_steps_when_a_brain_is_set_or_the_host_cannot_ask(tmp_path: Path) -> None:
    for name, brain, total in (("none", FakeBrain(), "10"), ("set", FakeBrain("home"), "8"), ("noapi", None, "8")):
        server, page = _open(tmp_path / name, brain)
        try:
            page.eval("addRobot({fresh:true}).then(w=>{window.__w=w;return 1})")
            page.wait_for("window.__w&&document.querySelector('dialog[open] .wzprog')")
            assert page.eval("document.querySelector('dialog[open] .wzprog').getAttribute('aria-valuemax')") == total, name
            assert page.eval("window.__errs").__len__() == 0
        finally:
            _close(server, page)


@needs_chrome
def test_chrome_the_ai_page_lists_the_four_paths_and_shows_details_for_the_chosen_one(tmp_path: Path) -> None:
    fake = FakeBrain("home")
    plain = fake.view
    opt = {"download_bytes": 637000000, "disk_bytes": 1000000000, "memory_mb": 1400, "addresses": ["example.com"]}
    fake.view = lambda: {**plain(), "overview": {"supported": True, "recommended": "medium", "options": {"tiny": opt, "small": opt, "medium": opt, "large": opt}}}
    server, page = _open(tmp_path, fake, size=(1400, 1000), url="#ai")
    try:
        page.wait_for("document.querySelectorAll('#view .aipp').length===4")
        assert page.eval("[...document.querySelectorAll('#view .aipp b')].map(b=>b.innerText.replace(/\\s+/g,' ').trim()).join('|')") == "MaiPai Mini AI|MaiPai Home AI In use now|Your own model|Stock"
        assert page.eval("document.querySelector('#view .aipp.sel').dataset.path") == "home" and page.eval("!!document.querySelector('#view .aipr input[name=home_url]')")
        page.eval("document.querySelector('#view .aipp[data-path=setup]').click()")
        page.wait_for("document.querySelector('#view .aipr .aipsz')")
        assert page.eval("[...document.querySelectorAll('#view .aipsz [data-choice]')].map(b=>b.dataset.choice).join()") == "tiny,small,medium,large"
        assert page.eval("document.querySelector('#view .aipsz [data-choice=medium]').innerText.includes('Suggested for this computer')") is True
        assert page.eval("document.querySelector('#view .aip').getBoundingClientRect().width<=1240") is True
        shot = page.call("Page.captureScreenshot", format="png", captureBeyondViewport=True)
        image_path = tmp_path / "mini-ai-picker-1400.png"
        image_path.write_bytes(base64.b64decode(shot["data"]))
        assert image_path.stat().st_size > 10_000
        assert "null" not in page.text("#view .aipr")
        page.eval("document.querySelector('#view .aipp[data-path=stock]').click()")
        page.wait_for("document.querySelector('#view .aipr h2').textContent==='Stock'")
        assert page.eval("document.querySelector('#view .aipr .btn.pri').disabled") is True
        assert page.eval("window.__errs").__len__() == 0
    finally:
        _close(server, page)


GPU_NOTE = "GPU memory means the graphics memory the AI runs in"


def test_gpu_memory_wording_is_one_definition_translated_in_every_language() -> None:
    old = "{download} to download, {memory} of memory while it runs"
    for js in (aipaths.JS, brainwiz.JS):
        assert old not in js and GPU_NOTE in js and "(RAM)" in js
    keys = [k for k in i18n_installwiz.KEYS if "GPU memory" in k or "(RAM) while it runs" in k]
    assert len(keys) == 3 and old not in i18n_installwiz.KEYS
    for code in i18n.ALL_LANGUAGES:
        words = i18n.catalog(code)
        for key in keys:
            assert words.get(key, "").strip(), f"{code}: missing {key!r}"
            if code != "en":
                assert words[key] != key, f"{code}: {key!r} is still English"
            assert "\u2014" not in words[key]
            assert sorted(re.findall(r"\{[^{}]*\}", words[key])) == sorted(re.findall(r"\{[^{}]*\}", key)), f"{code}: placeholders of {key!r}"


@needs_chrome
@pytest.mark.parametrize(("backend", "line", "other"), [(True, "of GPU memory while it runs", "(RAM)"), (None, "of GPU memory while it runs", "(RAM)"), (False, "of memory (RAM) while it runs", "GPU memory while")])
def test_chrome_the_size_cards_say_gpu_memory_and_say_ram_when_there_is_no_graphics_card(tmp_path: Path, backend: bool | None, line: str, other: str) -> None:
    fake = FakeBrain("home")
    plain = fake.view
    opt = {"download_bytes": 637000000, "disk_bytes": 1000000000, "memory_mb": 1400, "addresses": ["example.com"]}
    extra = {} if backend is None else {"gpu_backend": backend}
    fake.view = lambda: {**plain(), "overview": {"supported": True, "recommended": "medium", **extra, "options": {"tiny": opt, "small": opt, "medium": opt, "large": opt}}}
    server, page = _open(tmp_path, fake, size=(1400, 1000), url="#ai")
    try:
        page.wait_for("document.querySelectorAll('#view .aipp').length===4")
        page.eval("document.querySelector('#view .aipp[data-path=setup]').click()")
        page.wait_for("document.querySelector('#view .aipr .aipsz')")
        cards = page.eval("[...document.querySelectorAll('#view .aipsz [data-choice]')].map(b=>b.innerText)")
        assert len(cards) == 4 and all("1.4 GB " + line in c for c in cards)
        assert all(other not in c for c in cards)
        assert GPU_NOTE in page.text("#view .aipr")
        assert page.eval("window.__errs").__len__() == 0
    finally:
        _close(server, page)


@needs_chrome
def test_chrome_the_phone_fits_and_the_old_page_address_still_serves(tmp_path: Path) -> None:
    import urllib.request

    server, page = _open(tmp_path, FakeBrain(), size=(390, 800))
    try:
        page.call("Emulation.setDeviceMetricsOverride", width=390, height=800, deviceScaleFactor=1, mobile=False)
        _start(page)
        assert page.eval("(()=>{const d=document.querySelector('dialog[open]').getBoundingClientRect();return d.left>=0&&d.right<=innerWidth+1})()")
        assert page.eval("[...document.querySelectorAll('dialog[open] .brpick')].every(b=>b.getBoundingClientRect().right<=innerWidth)")
        with urllib.request.urlopen(f"http://127.0.0.1:{server.port}/brain", timeout=5) as r:  # the old page keeps working
            assert r.status == 200 and b"Choose your AI" in r.read()
    finally:
        _close(server, page)
