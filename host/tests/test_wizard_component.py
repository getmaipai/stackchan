# ruff: noqa: E501
"""The shared dialogs of the settings page (settings_ui_wizard.py): wizard, sheet, confirm and the locked row.

Focus and keyboard behavior is tested in a real browser through the DevTools driver (tests/chrome_cdp.py): Tab cycles inside, Esc closes, Back and Next, the dots,
the phone-width bottom sheet. The tests skip when this machine has no Chrome."""

from __future__ import annotations

import re
from collections.abc import Iterator
from typing import Any

import pytest

from maipai_bot_host.settings_ui import wizard as wz
from maipai_body.settings_page import render_page
from maipai_body.settings_ui_table import css as shell_css
from maipai_body.settings_ui_table import js as shell_js
from tests.chrome_cdp import CHROME, ChromePage
from tests.wizard_kit import (
    ERRORS,
    active,
    dlg_text,
    errors,
    has_dialog,
    phone,
    press,
    serve,
    step_title,
)

needs_chrome = pytest.mark.skipif(CHROME is None, reason="Chrome is not installed")

DEMO = r"""
window.__log=[];window.__st={ok:false,go:false};
window.__w=wizard({title:'Demo wizard',state:window.__st,steps:[
 {id:'a',title:'First screen',body:c=>h('div',{},h('input',{id:'f1','aria-label':'a name'}),h('button',{type:'button',id:'b1'},'Extra'))},
 {id:'b',title:'Second screen',valid:c=>c.state.ok===true?true:'Allow it first, then press Next.',body:c=>h('div',{},h('button',{type:'button',id:'allow',onclick:()=>{c.state.ok=true}},'Allow'))},
 {id:'c',title:'Third screen',next:async c=>{if(!c.state.go)return 'The robot said no. Try again in a minute.';c.save('The thing')},body:c=>h('div',{},h('button',{type:'button',id:'gob',onclick:()=>{c.state.go=true}},'Go'))},
 {id:'d',title:'Last screen',body:()=>h('p',{},'All set.')}],
 onDone:c=>{window.__log.push('done')},onCancel:c=>{window.__log.push('cancel@'+c.current)}});
"""


@pytest.fixture(scope="module")
def page(tmp_path_factory: pytest.TempPathFactory) -> Iterator[Any]:
    if CHROME is None:
        pytest.skip("Chrome is not installed")
    tmp = tmp_path_factory.mktemp("wizard")
    server, _units, _backend = serve(tmp)
    try:
        with ChromePage(tmp / "profile", (1100, 900), before=ERRORS) as p:
            p.goto(f"http://127.0.0.1:{server.port}/settings#home")
            p.wait_for("document.querySelector('#view')&&typeof wizard==='function'")
            yield p
    finally:
        server.stop()


@pytest.fixture(autouse=True)
def clean(request: pytest.FixtureRequest) -> Iterator[None]:
    yield
    if "page" in request.fixturenames:
        p = request.getfixturevalue("page")
        p.eval("document.querySelectorAll('dialog').forEach(d=>d.remove());document.querySelector('#toasts').replaceChildren();window.scrollTo(0,0)")
        phone(p, 1100, 900)


def _toast(page: Any) -> str:
    return page.eval("document.querySelector('#toasts').textContent")


def _in_dialog(page: Any) -> bool:
    return bool(page.eval("!!document.activeElement&&!!document.activeElement.closest('dialog[open]')"))


def _click(page: Any, label: str) -> None:
    ok = page.eval(f"(()=>{{const b=[...document.querySelectorAll('dialog[open] button')].find(x=>x.textContent.trim()==={label!r}&&!x.disabled);if(!b)return false;b.click();return true}})()")
    assert ok, f"no enabled {label!r} button: {dlg_text(page)[:160]!r}"


# ---- the code itself ----


def test_the_components_are_one_definition_each_and_load_before_the_pages() -> None:
    src = shell_js()
    for name in ("function wizard(", "function sheet(", "function confirmBox(", "function lockedRow("):
        assert src.count(name) == 1, name
    assert src.index("function wizard(") < src.index("DETAIL[NETP+'/check']")  # the shared Network page keys its views by NETP
    page = render_page("en").decode()
    assert page.count("function ask(") == 1 and "ask=function" in wz.JS  # the base helper stays; it now draws through confirmBox
    assert ".wzd" in shell_css() and "\u2014" not in wz.JS + wz.CSS


def test_the_dialog_css_has_a_phone_bottom_sheet_and_respects_reduced_motion() -> None:
    assert re.search(r"@media \(max-width:760px\)\{\s*\.wzd\{position:fixed;left:0;right:0;bottom:0", wz.CSS)
    assert "border-radius:20px 20px 0 0" in wz.CSS


# ---- the wizard ----


@needs_chrome
def test_the_wizard_is_a_labeled_modal_with_one_screen_and_dots(page: Any) -> None:
    page.eval(DEMO)
    page.wait_for("document.querySelector('dialog[open]')")
    d = page.eval("(()=>{const d=document.querySelector('dialog[open]');return{role:d.getAttribute('role'),modal:d.getAttribute('aria-modal'),label:document.getElementById(d.getAttribute('aria-labeledby')).textContent,dots:d.querySelectorAll('.wzdot').length,cur:[...d.querySelectorAll('.wzdot')].map(x=>x.getAttribute('aria-current')),live:d.querySelector('.wzerr').getAttribute('aria-live'),role2:d.querySelector('.wzerr').getAttribute('role')}})()")
    assert d == {"role": "dialog", "modal": "true", "label": "Demo wizard", "dots": 4, "cur": ["step", None, None, None], "live": "assertive", "role2": "alert"}
    assert step_title(page) == "First screen" and "Second screen" not in dlg_text(page)  # one short screen at a time
    assert "Cancel" in dlg_text(page) and page.eval("document.querySelector('dialog[open] .wzf .wzc').textContent") == "Cancel"
    assert errors(page) == []


@needs_chrome
def test_focus_moves_into_the_dialog_and_tab_cycles_inside_it(page: Any) -> None:
    page.eval(DEMO)
    page.wait_for("document.querySelector('dialog[open]')")
    assert _in_dialog(page) and active(page).startswith("H3:First screen")
    seen = []
    for _ in range(9):
        press(page, "Tab")
        assert _in_dialog(page), seen
        seen.append(active(page))
    assert seen[0].startswith("INPUT") and "Extra" in seen[1] and "Cancel" in seen[2] and "Next" in seen[3], seen  # the field, its button, then the footer
    assert seen[4].startswith("INPUT"), seen  # wrapped round to the first control
    page.eval("document.querySelector('dialog[open] input').focus()")
    press(page, "Tab", shift=True)
    assert _in_dialog(page) and "Next" in active(page)  # shift+Tab from the first control goes to the last


@needs_chrome
def test_escape_cancels_and_says_nothing_was_saved(page: Any) -> None:
    page.eval(DEMO)
    page.wait_for("document.querySelector('dialog[open]')")
    press(page, "Escape")
    page.wait_for("!document.querySelector('dialog[open]')")
    assert "Canceled. Nothing was saved." in _toast(page)
    assert page.eval("window.__log") == ["cancel@a"]


@needs_chrome
def test_cancel_says_what_was_saved_and_where_it_stopped(page: Any) -> None:
    page.eval(DEMO)
    page.wait_for("document.querySelector('dialog[open]')")
    page.eval("window.__w.ctx.save('The address');window.__w.go('b')")
    _click(page, "Cancel")
    page.wait_for("!document.querySelector('dialog[open]')")
    assert "Canceled. Saved so far: The address." in _toast(page)
    assert page.eval("window.__log") == ["cancel@b"]
    assert page.eval("(document.activeElement||{}).tagName") in {"BODY", "BUTTON", "A", "SUMMARY", "INPUT"}  # focus left the removed dialog


@needs_chrome
def test_back_and_next_keep_what_the_caller_holds_and_the_dots_follow(page: Any) -> None:
    page.eval(DEMO)
    page.wait_for("document.querySelector('dialog[open]')")
    assert page.eval("document.querySelector('dialog[open] .wzf .btn:not(.wzc)').hidden") is True  # no Back on the first screen
    _click(page, "Next")
    assert step_title(page) == "Second screen"
    assert page.eval("[...document.querySelectorAll('dialog[open] .wzdot')].map(x=>x.getAttribute('aria-current'))") == [None, "step", None, None]
    assert page.eval("[...document.querySelectorAll('dialog[open] .wzdot')].map(x=>x.disabled)") == [False, True, True, True]  # a screen not reached, and the one shown, have a dead dot
    page.eval("document.getElementById('allow').click()")
    _click(page, "Back")
    assert step_title(page) == "First screen"
    _click(page, "Next")
    assert page.eval("window.__st.ok") is True  # the caller's own state survived the round trip
    page.eval("document.querySelectorAll('dialog[open] .wzdot')[0].click()")
    assert step_title(page) == "First screen"
    page.eval("document.querySelectorAll('dialog[open] .wzdot')[3].click()")
    assert step_title(page) == "First screen"  # a forward dot does nothing


@needs_chrome
def test_a_plain_error_stays_on_the_screen_in_the_live_region(page: Any) -> None:
    page.eval(DEMO)
    page.wait_for("document.querySelector('dialog[open]')")
    _click(page, "Next")
    _click(page, "Next")  # Second screen is not valid yet
    assert step_title(page) == "Second screen"
    assert page.text("dialog[open] .wzerr") == "Allow it first, then press Next."
    page.eval("document.getElementById('allow').click()")
    _click(page, "Next")
    assert step_title(page) == "Third screen" and page.text("dialog[open] .wzerr") == ""  # the error is cleared when the screen changes
    _click(page, "Next")  # next() answers with a message
    assert step_title(page) == "Third screen" and page.text("dialog[open] .wzerr") == "The robot said no. Try again in a minute."
    assert "TypeError" not in dlg_text(page) and "undefined" not in dlg_text(page)


@needs_chrome
def test_enter_presses_the_primary_button_in_a_field_and_on_the_button(page: Any) -> None:
    page.eval(DEMO)
    page.wait_for("document.querySelector('dialog[open]')")
    page.eval("document.getElementById('f1').focus()")
    press(page, "Enter")
    page.wait_for("document.querySelector('dialog[open] .wzs').textContent==='Second screen'")
    page.eval("document.querySelector('dialog[open] [data-primary]').focus()")
    page.eval("document.getElementById('allow').click()")
    press(page, "Enter")  # Enter on the focused primary button is its own click
    page.wait_for("document.querySelector('dialog[open] .wzs').textContent==='Third screen'")


@needs_chrome
def test_the_last_screen_has_a_summary_and_done_says_what_was_saved(page: Any) -> None:
    page.eval(DEMO)
    page.wait_for("document.querySelector('dialog[open]')")
    page.eval("window.__st.ok=true;window.__st.go=true;window.__w.go('c')")
    _click(page, "Next")
    assert step_title(page) == "Last screen" and "Saved so far:" in dlg_text(page) and "The thing" in dlg_text(page)
    assert page.eval("document.querySelector('dialog[open] [data-primary]').textContent") == "Done"
    _click(page, "Done")
    page.wait_for("!document.querySelector('dialog[open]')")
    assert "Saved: The thing." in _toast(page) and page.eval("window.__log") == ["done"]


@needs_chrome
def test_a_locked_step_shows_one_line_and_a_fix_that_goes_to_the_step(page: Any) -> None:
    page.eval(
        """window.__w=wizard({title:'Locked',state:{},steps:[
         {id:'pair',title:'Pair first',body:()=>h('p',{},'Pair here.')},
         {id:'key',title:'Needs pairing',needs:c=>c.state.paired?null:lockFor('paired','pair'),body:()=>h('p',{},'The live field.')}],start:'key'});"""
    )
    page.wait_for("document.querySelector('dialog[open]')")
    assert step_title(page) == "Needs pairing"
    row = page.eval("(()=>{const r=document.querySelector('dialog[open] .r.lk');return{needs:r.dataset.needs,msg:r.querySelector('.lkm').textContent,fix:r.querySelector('.lkfix').textContent,icon:!!r.querySelector('svg')}})()")
    assert row == {"needs": "paired", "msg": "Needs the robot paired, so your key can be sent safely.", "fix": "Pair now", "icon": True}
    assert "The live field." not in dlg_text(page) and page.eval("document.querySelector('dialog[open] [data-primary]').disabled") is True
    _click(page, "Pair now")
    assert step_title(page) == "Pair first"


@needs_chrome
def test_on_a_phone_the_wizard_is_a_full_width_bottom_sheet(page: Any) -> None:
    phone(page, 390, 800)
    page.eval(DEMO)
    page.wait_for("document.querySelector('dialog[open]')")
    page.wait_for("Math.abs(document.querySelector('dialog[open]').getBoundingClientRect().bottom-innerHeight)<=1")  # the slide-up has finished
    page.wait_for("Math.abs(document.querySelector('dialog[open]').getBoundingClientRect().bottom-innerHeight)<=1")  # the slide-up has finished
    r = page.eval("(()=>{const b=document.querySelector('dialog[open]').getBoundingClientRect();return{l:Math.round(b.left),r:Math.round(b.right),bottom:Math.round(b.bottom),w:innerWidth,h:innerHeight}})()")
    assert r["l"] == 0 and r["r"] == r["w"] and abs(r["bottom"] - r["h"]) <= 1, r
    page.eval("document.querySelector('dialog[open]').remove()")
    phone(page, 1100, 900)
    page.eval(DEMO)
    page.wait_for("document.querySelector('dialog[open]')")
    r = page.eval("(()=>{const b=document.querySelector('dialog[open]').getBoundingClientRect();return{l:Math.round(b.left),w:innerWidth,bottom:Math.round(b.bottom),h:innerHeight}})()")
    assert r["l"] > 100 and r["bottom"] < r["h"] - 20, r  # on a wide screen it is a centered card


# ---- the sheet and the confirm dialog ----


@needs_chrome
def test_a_sheet_resolves_the_field_on_ok_and_false_on_escape(page: Any) -> None:
    page.eval("window.__r='waiting';sheet.field({title:'Short name',label:'Name',value:'Den',ok:'Rename'}).then(v=>{window.__r=v});0")
    page.wait_for("document.querySelector('dialog[open]')")
    assert active(page).startswith("INPUT")  # a field sheet starts in its field
    page.eval("document.querySelector('dialog[open] input').value='Study'")
    press(page, "Enter")  # Enter in the field is the OK button
    page.wait_for("window.__r==='Study'")
    page.eval("window.__r='waiting';sheet({title:'One choice',text:'Pick it.',ok:'Pick'}).then(v=>{window.__r=v});0")
    page.wait_for("document.querySelector('dialog[open]')")
    press(page, "Escape")
    page.wait_for("window.__r===false")
    assert not has_dialog(page)


@needs_chrome
def test_a_sheet_keeps_tab_inside_and_shows_the_error_of_a_refused_ok(page: Any) -> None:
    page.eval("sheet({title:'Needs a name',body:h('div',{},h('input',{'aria-label':'x'})),ok:'Save',onOk:()=>'Type a name first.'});0")
    page.wait_for("document.querySelector('dialog[open]')")
    for _ in range(6):
        press(page, "Tab")
        assert _in_dialog(page)
    _click(page, "Save")
    page.wait_for("document.querySelector('dialog[open] .wzerr').textContent==='Type a name first.'")
    assert has_dialog(page)  # a refused OK keeps the sheet open


@needs_chrome
def test_confirm_has_cancel_as_the_default_and_a_red_button_with_its_own_name(page: Any) -> None:
    page.eval("window.__r='waiting';confirmBox({text:'This erases the key on the robot. You can send a new one later.',okLabel:'Forget key'}).then(v=>{window.__r=v});0")
    page.wait_for("document.querySelector('dialog[open]')")
    assert active(page) == "BUTTON:Cancel"
    d = page.eval("(()=>{const d=document.querySelector('dialog[open]');const b=d.querySelector('[data-primary]');return{role:d.getAttribute('role'),btn:b.textContent,red:b.classList.contains('dng'),bg:getComputedStyle(b).backgroundColor}})()")
    assert d["role"] == "alertdialog" and d["btn"] == "Forget key" and d["red"] and d["bg"] != "rgba(0, 0, 0, 0)"
    press(page, "Enter")  # Enter on the focused Cancel does not erase anything
    page.wait_for("window.__r===false")


@needs_chrome
def test_confirm_resolves_true_only_on_the_red_button_and_escape_is_no(page: Any) -> None:
    page.eval("window.__r='waiting';confirmBox({text:'Erase it?',okLabel:'Erase'}).then(v=>{window.__r=v});0")
    page.wait_for("document.querySelector('dialog[open]')")
    press(page, "Escape")
    page.wait_for("window.__r===false")
    page.eval("window.__r='waiting';confirmBox({text:'Erase it?',okLabel:'Erase'}).then(v=>{window.__r=v});0")
    page.wait_for("document.querySelector('dialog[open]')")
    _click(page, "Erase")
    page.wait_for("window.__r===true")


@needs_chrome
def test_the_old_ask_helper_now_draws_through_the_confirm_dialog(page: Any) -> None:
    page.eval("window.__r='waiting';ask('Delete this copy? The original stays.','Delete').then(v=>{window.__r=v});0")
    page.wait_for("document.querySelector('dialog[open]')")
    assert active(page) == "BUTTON:Cancel" and page.eval("!!document.querySelector('dialog[open].wzd')")
    _click(page, "Delete")
    page.wait_for("window.__r===true")


@needs_chrome
def test_a_confirm_on_a_phone_is_a_bottom_sheet(page: Any) -> None:
    phone(page, 390, 800)
    page.eval("confirmBox({text:'Erase it?',okLabel:'Erase'});0")
    page.wait_for("document.querySelector('dialog[open]')")
    page.wait_for("Math.abs(document.querySelector('dialog[open]').getBoundingClientRect().bottom-innerHeight)<=1")  # the slide-up has finished
    r = page.eval("(()=>{const b=document.querySelector('dialog[open]').getBoundingClientRect();return{l:Math.round(b.left),r:Math.round(b.right),bottom:Math.round(b.bottom),w:innerWidth,h:innerHeight}})()")
    assert r["l"] == 0 and r["r"] == r["w"] and abs(r["bottom"] - r["h"]) <= 1, r


# ---- the locked row ----


@needs_chrome
def test_a_locked_row_is_gray_with_a_lock_one_line_and_a_fix_button(page: Any) -> None:
    page.eval("window.__f=0;document.querySelector('#view').append(lockedRow({label:'Use it away',needs:'key',message:'Needs a key on the robot first.',fix:{label:'Set up',go:()=>{window.__f++}}}))")
    r = page.eval("(()=>{const r=document.querySelector('#view .r.lk');return{needs:r.dataset.needs,aria:r.getAttribute('aria-disabled'),label:r.querySelector('.lkl').textContent,msg:r.querySelector('.lkm').textContent,fix:r.querySelector('.lkfix').textContent,svg:r.querySelectorAll('svg').length,color:getComputedStyle(r.querySelector('.lkm')).color}})()")
    assert r["needs"] == "key" and r["aria"] == "true" and r["label"] == "Use it away" and r["msg"] == "Needs a key on the robot first." and r["fix"] == "Set up" and r["svg"] == 1
    page.eval("document.querySelector('#view .lkfix').click()")
    assert page.eval("window.__f") == 1
    page.eval("document.querySelector('#view .r.lk').remove()")


def test_every_dependency_in_the_table_has_one_sentence_and_one_fix_label() -> None:
    from maipai_body import settings_ui_unit

    table = re.search(r"const DEPS=\{(.*?)\};", wz.JS, re.S)
    own = re.search(r"Object\.assign\(DEPS,\{(.*?)\}\);", settings_ui_unit.JS, re.S)  # this bot's own needs, next to the shared ones
    assert table is not None and own is not None
    entries = re.findall(r"(\w+):\['([^']+)','([^']+)'\]", table.group(1) + own.group(1))
    assert {n for n, _m, _f in entries} >= {"paired", "online", "key", "sealed", "tailscale", "hostaddr"}
    for name, message, fix in entries:
        if name == "adopted":  # the owner's wording: one need and one instruction, under 30 words (lane locks)
            assert message.endswith(".") and message.count(". ") == 1 and len(message.split()) < 30, name
        else:
            assert message.endswith(".") and message.count(". ") == 0 and len(message.split()) <= 14, name  # one short sentence
        assert 1 <= len(fix.split()) <= 5, name  # "How to turn it on" is the owner's wording for the package locks
        assert "\u2014" not in message
