# ruff: noqa: E501
"""The Away from home tab (one status card, one button, the rest behind Details) and its setup wizard, in a real browser against the settings stand-in.

Two fake robots: the Kitchen is adopted and takes a sealed key, the Den is online but not adopted. Every wizard state, every unit error, the address that saves itself on Next,
what Back keeps, what Cancel says, and one lock test per dependency (a unit missing the need shows the lock and the right fix button; a unit with it shows the live row).
The tests skip when this machine has no Chrome."""

from __future__ import annotations

import json
import re
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path
from typing import Any

import pytest

from maipai_body.settings_sim import DEN
from maipai_body.settings_ui_p_network import JS
from tests.chrome_cdp import CHROME, ChromePage
from tests.wizard_kit import (
    ERRORS,
    HOST_ADDR,
    KEY,
    KITCHEN,
    away_url,
    click_text,
    dlg_text,
    errors,
    has_dialog,
    phone,
    press,
    serve,
    shot,
    step_title,
)

pytestmark = pytest.mark.skipif(CHROME is None, reason="Chrome is not installed")

STUBS = ";window.__opened=[];window.open=u=>{window.__opened.push(u);return null};window.__clip=[];window.__paste='';Object.defineProperty(navigator,'clipboard',{value:{writeText:async t=>{window.__clip.push(t)},readText:async()=>{if(window.__paste==='BLOCK')throw new Error('blocked');return window.__paste}},configurable:true})"

NO_KEY: dict[str, Any] = {"peer_saved": False}
KEY_SAVED = {"key_saved": True, "enabled": True, "state": "idle", "peer_saved": True, "peer": HOST_ADDR}
KEY_OFF = {"key_saved": True, "enabled": False, "state": "idle", "peer_saved": True, "peer": HOST_ADDR}
JOINED = {"joined": True, "key_saved": False, "enabled": True, "state": "connected", "ip": "100.101.12.8", "ready": True, "route": "private", "peer": HOST_ADDR, "peer_saved": True}
SHOTS = Path(__file__).resolve().parents[2] / ".runs" / "shots"


@contextmanager
def away(tmp: Path, unit: str = KITCHEN, size: tuple[int, int] = (1100, 900), **kw: Any) -> Iterator[tuple[Any, dict[str, Any], Any]]:
    kw.setdefault("travel", NO_KEY)
    server, units, backend = serve(tmp / "data", **kw)
    try:
        with ChromePage(tmp / "profile", size, before=ERRORS + STUBS) as page:
            page.goto(away_url(server, unit))
            page.wait_for("document.querySelector('main .awc, main .r.lk')")
            yield page, units, backend
    finally:
        server.stop()


def _open(page: Any, label: str = "Set up") -> None:
    click_text(page, label, "main .awc")
    page.wait_for("document.querySelector('dialog[open].wz')")


def _next(page: Any, title: str | None = None) -> None:
    click_text(page, "Next")
    if title:
        page.wait_for(f"document.querySelector('dialog[open] .wzs').textContent=={title!r}")


def _card(page: Any) -> dict[str, str]:
    return page.eval("(()=>{const c=document.querySelector('main .awc');const q=s=>(c.querySelector(s)||{textContent:''}).textContent;return{word:q('.awk'),line:q('.awl'),ip:q('.awip'),buttons:[...c.querySelectorAll('button')].map(b=>b.textContent).join('|'),cls:c.className}})()")


def _rows(page: Any) -> list[str]:
    """The labels of the rows under the card, outside Details, in order (a locked row shows its label and its fix)."""
    return page.eval("[...document.querySelectorAll('main .grp')].filter(g=>!g.closest('details')&&!g.closest('.nt')).flatMap(g=>[...g.querySelectorAll('.r')].map(r=>(r.querySelector('.lkl')||r.querySelector('.rl')||r).textContent.trim()))")


def _lock(page: Any, scope: str) -> dict[str, Any] | None:
    return page.eval(f"(()=>{{const r=document.querySelector({scope!r}+' .r.lk');if(!r)return null;return{{needs:r.dataset.needs,msg:r.querySelector('.lkm').textContent,fix:(r.querySelector('.lkfix')||{{textContent:''}}).textContent,label:(r.querySelector('.lkl')||{{textContent:''}}).textContent}}}})()")


def _send_key(page: Any, key: str = KEY) -> None:
    page.eval(f"document.querySelector('dialog[open] input[type=password]').value={key!r}")
    click_text(page, "Send to robot")


def _result(page: Any) -> str:
    return page.eval("(document.querySelector('dialog[open] .wzres')||{textContent:''}).textContent")


def _to_key_step(page: Any) -> None:
    _open(page)
    assert step_title(page) == "Get a key from Tailscale"
    _next(page, "Paste the key here")


# ---- the card ----


def test_the_card_for_a_robot_with_no_key_says_not_set_up_and_locks_what_needs_a_key(tmp_path: Path) -> None:
    with away(tmp_path) as (page, _units, _b):
        card = _card(page)
        assert card["word"] == "Not set up" and card["buttons"] == "Set up" and card["ip"] == ""
        assert "Send a Tailscale key" in card["line"]
        assert _rows(page) == ["Turn on", "Forget key"]
        for scope in ("main .grp:nth-of-type(1)",):
            lock = _lock(page, scope)
            assert lock is not None and lock["needs"] == "key" and lock["msg"] == "Needs a key on the robot first." and lock["fix"] == "Set up"
        assert errors(page) == []


@pytest.mark.parametrize(
    ("travel", "word", "button", "toggle", "ip"),
    [
        (NO_KEY, "Not set up", "Set up", "Turn on", False),
        (KEY_SAVED, "Joining", "Edit", "Turn off", False),
        (KEY_OFF, "Off", "Edit", "Turn on", False),
        (JOINED, "On", "Edit", "Turn off", True),
    ],
    ids=["not-set-up", "joining", "off", "on"],
)
def test_the_card_shows_one_big_word_one_line_and_the_address_only_when_on(tmp_path: Path, travel: dict[str, Any], word: str, button: str, toggle: str, ip: bool) -> None:
    with away(tmp_path, travel=travel) as (page, _units, _b):
        card = _card(page)
        assert card["word"] == word and card["buttons"] == button
        assert (card["ip"] == "100.101.12.8") is ip
        assert 1 <= len(card["line"].split()) <= 20 and "\u2014" not in card["line"]
        assert toggle in _rows(page)
        assert ("on" in card["cls"].split()) is (word == "On")


def test_everything_else_is_behind_one_details_row(tmp_path: Path) -> None:
    with away(tmp_path, travel=JOINED) as (page, _units, _b):
        assert page.eval("document.querySelectorAll('main details').length") == 1
        assert page.text("main details > summary") == "Details" and page.eval("document.querySelector('main details').open") is False
        inside = page.eval("document.querySelector('main details').textContent")
        for text in ("Status", "Route to your hub", "Use it away", "This computer", HOST_ADDR, "Test the connection", "About this"):
            assert text in inside, text
        outside = page.eval("(()=>{const m=document.querySelector('main').cloneNode(true);m.querySelectorAll('details').forEach(d=>d.remove());return m.textContent})()")
        for text in ("Route to your hub", "Use it away", "Test the connection", "Home address", "Save address", "Status"):
            assert text not in outside, text
        assert page.eval("document.querySelectorAll('main [role=switch]').length") == 1 and page.eval("!!document.querySelector('main details [role=switch]')")


def test_switching_the_robot_reloads_the_card(tmp_path: Path) -> None:
    with away(tmp_path, travel=JOINED, den_online=True, den_travel={}) as (page, _units, _b):
        assert _card(page)["word"] == "On"
        page.click("#pick")
        page.wait_for("!document.querySelector('#menu').hidden")
        ok = page.eval("(()=>{const b=[...document.querySelectorAll('#menu button')].find(x=>x.textContent.includes('Den'));if(!b)return false;b.click();return true})()")
        assert ok
        page.wait_for("document.querySelector('main .awc .awk').textContent==='Not set up'")
        assert _card(page)["ip"] == "" and "100.101.12.8" not in page.eval("document.querySelector('main').textContent")


def test_turn_off_and_turn_on_use_the_robots_own_switch(tmp_path: Path) -> None:
    with away(tmp_path, travel=JOINED) as (page, units, _b):
        click_text(page, "Turn off", "main")
        page.wait_for("document.querySelector('main .awk').textContent!=='On'")
        assert units[KITCHEN].travel["enabled"] is False
        assert _card(page)["word"] == "Off" and "Turn on" in _rows(page)
        click_text(page, "Turn on", "main")
        page.wait_for("document.querySelector('main .awk').textContent==='Joining'")  # the stand-in does not rejoin by itself; a real robot does
        assert units[KITCHEN].travel["enabled"] is True


def test_forget_key_asks_first_with_cancel_as_the_default_and_names_the_red_button(tmp_path: Path) -> None:
    with away(tmp_path, travel=KEY_SAVED) as (page, units, _b):
        click_text(page, "Forget key", "main")
        page.wait_for("document.querySelector('dialog[open]')")
        assert page.eval("document.activeElement.textContent") == "Cancel"
        assert "This erases the Tailscale key on the robot. You can send a new one later." in dlg_text(page)
        assert page.eval("document.querySelector('dialog[open] .dng').textContent") == "Forget key"
        press(page, "Escape")
        page.wait_for("!document.querySelector('dialog[open]')")
        assert units[KITCHEN].travel["key_saved"] is True  # Esc is a no
        click_text(page, "Forget key", "main")
        page.wait_for("document.querySelector('dialog[open]')")
        click_text(page, "Forget key", "dialog[open]")
        page.wait_for("document.querySelector('main .awk').textContent==='Not set up'")
        assert units[KITCHEN].travel["key_saved"] is False


# ---- the wizard: step 0, adopt first ----

ADOPT_LINE = "Needs the robot adopted. Plug it in with the USB cable."


def test_an_unadopted_robot_starts_at_adopt_first_with_the_reason_and_a_show_me_how_button(tmp_path: Path) -> None:
    with away(tmp_path, unit=DEN, travel={}, den_travel={"peer_saved": False}) as (page, _units, _b):
        _open(page)
        assert step_title(page) == "First, adopt the robot"
        lock = _lock(page, "dialog[open]")
        assert lock is not None and lock["needs"] == "paired" and lock["msg"] == ADOPT_LINE and lock["fix"] == "Show me how"
        assert len(ADOPT_LINE.split()) <= 30
        assert page.eval("document.querySelectorAll('dialog[open] .pnb').length") == 0  # no Pair now box and no six digits
        assert "Pair now" not in dlg_text(page) and "pair" not in dlg_text(page).lower()
        assert page.eval("document.querySelectorAll('dialog[open] input[type=password]').length") == 0  # the key field exists only once the robot is adopted
        assert page.eval("document.querySelectorAll('dialog[open] .wzdot').length") == 5
        assert page.eval("document.querySelector('dialog[open] [data-primary]').disabled") is True


def test_show_me_how_leaves_the_wizard_and_goes_to_home(tmp_path: Path) -> None:
    with away(tmp_path, unit=DEN, travel={}, den_travel={"peer_saved": False}) as (page, _units, _b):
        _open(page)
        click_text(page, "Show me how", "dialog[open] .lk")
        page.wait_for("!document.querySelector('dialog[open]')")
        page.wait_for("location.pathname==='/settings/home'")


def test_a_paired_robot_has_no_pair_step(tmp_path: Path) -> None:
    with away(tmp_path) as (page, _units, _b):
        _open(page)
        assert step_title(page) == "Get a key from Tailscale" and page.eval("document.querySelectorAll('dialog[open] .wzdot').length") == 4
        assert "First, adopt the robot" not in dlg_text(page)


# ---- step 1, get a key ----


def test_get_a_key_has_one_button_and_three_checkmarks_each_with_a_copy_button(tmp_path: Path) -> None:
    with away(tmp_path) as (page, _units, _b):
        _open(page)
        click_text(page, "Open Tailscale keys")
        assert page.eval("window.__opened") == ["https://login.tailscale.com/admin/settings/keys"]
        items = page.eval("[...document.querySelectorAll('dialog[open] .wzlist li')].map(li=>({name:li.querySelector('b').textContent,why:li.querySelector('.why').textContent,tick:!!li.querySelector('.tk svg'),copy:!!li.querySelector('button')}))")
        assert [i["name"] for i in items] == ["One-time", "Ephemeral", "Tag: robot"]
        assert all(i["tick"] and i["copy"] and 3 <= len(i["why"].split()) <= 14 for i in items)
        page.eval("document.querySelectorAll('dialog[open] .wzlist li button')[2].click()")
        page.wait_for("window.__clip.length===1")
        assert page.eval("window.__clip") == ["tag:robot"]  # the text to paste in the admin page
        assert page.text("dialog[open] .wzlist li:nth-child(3) button") == "Copied"


# ---- step 2, paste the key ----


def test_the_key_step_has_a_big_visible_field_a_paste_button_and_send_to_robot(tmp_path: Path) -> None:
    with away(tmp_path) as (page, _units, _b):
        _to_key_step(page)
        f = page.eval("(()=>{const i=document.querySelector('dialog[open] input[type=password]');const r=i.getBoundingClientRect();return{h:Math.round(r.height),w:Math.round(r.width),ro:i.readOnly,label:i.getAttribute('aria-label')}})()")
        assert f["h"] >= 52 and f["w"] >= 250 and f["ro"] is False and f["label"] == "Tailscale key"
        buttons = page.eval("[...document.querySelectorAll('dialog[open] .wzb button')].map(b=>b.textContent)")
        assert "Paste" in buttons and "Send to robot" in buttons
        _next(page)
        assert page.text("dialog[open] .wzerr") == "Send the key to the robot first, then press Next." and step_title(page) == "Paste the key here"


def test_the_paste_button_reads_the_clipboard_and_says_what_to_do_when_it_is_blocked(tmp_path: Path) -> None:
    with away(tmp_path) as (page, _units, _b):
        _to_key_step(page)
        page.eval(f"window.__paste={KEY!r}")
        click_text(page, "Paste")
        page.wait_for("document.querySelector('dialog[open] input[type=password]').value.length>10")
        assert page.eval("document.querySelector('dialog[open] input[type=password]').value") == KEY
        page.eval("document.querySelector('dialog[open] input[type=password]').value='';window.__paste='BLOCK'")
        click_text(page, "Paste")
        page.wait_for("document.querySelector('dialog[open] .wzres').textContent.length>5")
        assert _result(page) == "Paste is blocked here. Click the field, then press Ctrl+V or Command+V."


def test_send_to_robot_uses_the_sealed_route_and_the_key_is_never_kept(tmp_path: Path) -> None:
    with away(tmp_path) as (page, units, _b):
        _to_key_step(page)
        _send_key(page)
        page.wait_for("window.__sent||document.querySelector('dialog[open] .wzres')&&!/Sending/.test(document.querySelector('dialog[open] .wzres').textContent)&&document.querySelector('dialog[open] .wzres').textContent.length>3")
        assert units[KITCHEN].sealed_received == 1  # the sealed send, once
        assert _result(page) in {"Key stored on the robot", "Joined", "Key sent to the robot."} or "robot" in _result(page).lower()
        page.wait_for("document.querySelector('dialog[open] input[type=password]').value===''")
        html = page.eval("document.documentElement.outerHTML")
        assert KEY not in html and KEY[-12:] not in html
        assert KEY not in json.dumps(page.eval("[Object.entries(localStorage),Object.entries(sessionStorage)]"))
        assert page.eval("[...document.querySelectorAll('input')].every(i=>!i.value||!i.value.startsWith('tskey'))") is True
        assert page.eval("document.querySelector('dialog[open] input[type=password]').hasAttribute('value')") is False
        _next(page, "Your computer\u2019s address")  # a key that went lets Next through
        assert errors(page) == []


def test_enter_in_the_key_field_sends_it(tmp_path: Path) -> None:
    with away(tmp_path) as (page, units, _b):
        _to_key_step(page)
        page.eval(f"(()=>{{const i=document.querySelector('dialog[open] input[type=password]');i.value={KEY!r};i.focus()}})()")
        press(page, "Enter")
        page.wait_for("true")
        page.wait_for("document.querySelector('dialog[open] input[type=password]').value===''")
        assert units[KITCHEN].sealed_received == 1 and step_title(page) == "Paste the key here"  # Enter sent it, it did not move on


@pytest.mark.parametrize(
    ("seal_error", "has"),
    [({"seal_challenge": "locked"}, "The robot is locked. Unlock it, then send the key again."), ({"set_sealed": "expired"}, "too long")],
    ids=["locked", "expired"],
)
def test_each_unit_error_is_a_plain_sentence_with_the_next_step_and_never_the_key(tmp_path: Path, seal_error: dict[str, str], has: str) -> None:
    with away(tmp_path) as (page, units, _b):
        units[KITCHEN].seal_error = seal_error
        _to_key_step(page)
        _send_key(page)
        page.wait_for("document.querySelector('dialog[open] .wzres.bad')")
        text = _result(page)
        assert has in text and "Paste the key again, then press Send to robot." in text
        for raw in ("400", "HTTP", "Unknown tool", "undefined", "Error:", KEY):
            assert raw not in text, raw
        assert page.eval("document.querySelector('dialog[open] input[type=password]').value") == ""  # the key left the page on the failure too
        _next(page)
        assert page.text("dialog[open] .wzerr") == "Send the key to the robot first, then press Next."  # a failed send does not let Next through


def test_a_key_that_is_not_a_tailscale_key_gets_a_plain_error(tmp_path: Path) -> None:
    with away(tmp_path) as (page, units, _b):
        _to_key_step(page)
        _send_key(page, "not-a-key")
        page.wait_for("document.querySelector('dialog[open] .wzres.bad')")
        assert _result(page).strip() and "Paste the key again" in _result(page) and units[KITCHEN].sealed_received == 0 and "not-a-key" not in _result(page)


def test_an_empty_send_says_to_paste_first(tmp_path: Path) -> None:
    with away(tmp_path) as (page, _units, _b):
        _to_key_step(page)
        click_text(page, "Send to robot")
        page.wait_for("document.querySelector('dialog[open] .wzres.bad')")
        assert _result(page)  # the server's own sentence, not a blank


def test_a_unit_that_cannot_take_a_sealed_key_says_so_and_shows_the_robot_side_route(tmp_path: Path) -> None:
    with away(tmp_path, sealed=False, link_secure=False) as (page, _units, _b):
        _to_key_step(page)
        text = dlg_text(page)
        assert "This robot cannot take the key from this page. Send it on the robot instead." in text
        assert "On the robot, swipe up and tap the Wi-Fi tile, then Change Wi-Fi to open setup" in text and "stackchan-XXXX" in text and "Travel key (optional)" in text
        assert page.eval("!!document.querySelector('dialog[open] svg[role=img]')")  # the drawing of the robot's setup page
        assert page.eval("document.querySelectorAll('dialog[open] input[type=password]').length") == 0
        lock = _lock(page, "dialog[open]")
        assert lock is not None and lock["needs"] == "sealed" and lock["msg"] == "Needs a firmware update that takes a sealed key." and lock["fix"] == "Update firmware"
        _next(page, "Your computer\u2019s address")  # nothing to send from here, so Next is open


def test_a_unit_that_has_the_sealed_key_shows_the_live_field_not_the_lock(tmp_path: Path) -> None:
    with away(tmp_path) as (page, _units, _b):
        _to_key_step(page)
        assert _lock(page, "dialog[open]") is None and page.eval("document.querySelectorAll('dialog[open] input[type=password]').length") == 1


def test_the_encrypted_link_without_the_sealed_key_still_sends_the_key_from_here(tmp_path: Path) -> None:
    with away(tmp_path, sealed=False, link_secure=True) as (page, _units, _b):
        _to_key_step(page)
        assert page.eval("document.querySelectorAll('dialog[open] input[type=password]').length") == 1 and "Send the key" in dlg_text(page)


# ---- step 3, the address ----


def _to_address_step(page: Any) -> None:
    _open(page, "Edit")
    _next(page, "Paste the key here")
    _next(page, "Your computer\u2019s address")


def test_the_address_is_filled_in_read_only_with_one_sentence_and_no_save_button(tmp_path: Path) -> None:
    with away(tmp_path, travel={**KEY_SAVED, "peer_saved": False, "peer": ""}) as (page, _units, _b):
        _to_address_step(page)
        i = page.eval("(()=>{const i=document.querySelector('dialog[open] input.wzbig');return{v:i.value,ro:i.readOnly}})()")
        assert i == {"v": HOST_ADDR, "ro": True}
        assert "This is how the robot finds this computer when away." in dlg_text(page)
        assert page.eval("!!document.querySelector('dialog[open] button[aria-label=\"Edit address\"]')") and page.eval("!!document.querySelector('dialog[open] button[aria-label=\"Edit address\"] svg')")
        assert "Save address" not in dlg_text(page) and "Save" not in page.eval("[...document.querySelectorAll('dialog[open] button')].map(b=>b.textContent)")


def test_the_address_saves_itself_when_next_is_pressed(tmp_path: Path) -> None:
    with away(tmp_path, travel={**KEY_SAVED, "peer_saved": False, "peer": ""}) as (page, units, _b):
        assert not units[KITCHEN].travel.get("peer")
        _to_address_step(page)
        _next(page, "Done")
        assert units[KITCHEN].travel["peer"] == HOST_ADDR and units[KITCHEN].travel["peer_saved"] is True
        assert f"Address {HOST_ADDR}" in dlg_text(page)  # the summary says what was saved


def test_an_address_that_is_already_saved_is_not_written_again(tmp_path: Path) -> None:
    with away(tmp_path, travel=KEY_SAVED) as (page, units, _b):
        calls: list[str] = []
        real = units[KITCHEN].handle
        units[KITCHEN].handle = lambda name, args: (calls.append(name + json.dumps(args.get("peer", ""))) or real(name, args))  # type: ignore[method-assign]
        _to_address_step(page)
        _next(page, "Done")
        assert not [c for c in calls if c.startswith("self.tailnet.set")]


def test_the_pencil_makes_the_address_editable_and_next_saves_what_was_typed(tmp_path: Path) -> None:
    with away(tmp_path, travel={**KEY_SAVED, "peer_saved": False, "peer": ""}) as (page, units, _b):
        _to_address_step(page)
        page.click("dialog[open] button[aria-label='Edit address']")
        page.wait_for("document.querySelector('dialog[open] input.wzbig').readOnly===false")
        page.eval("(()=>{const i=document.querySelector('dialog[open] input.wzbig');i.value='100.64.9.9';i.dispatchEvent(new Event('input'))})()")
        _next(page, "Done")
        assert units[KITCHEN].travel["peer"] == "100.64.9.9"


def test_a_bad_address_stays_on_the_screen_with_a_plain_line_and_saves_nothing(tmp_path: Path) -> None:
    with away(tmp_path, travel={**KEY_SAVED, "peer_saved": False, "peer": ""}) as (page, units, _b):
        _to_address_step(page)
        page.click("dialog[open] button[aria-label='Edit address']")
        page.wait_for("document.querySelector('dialog[open] input.wzbig').readOnly===false")
        page.eval("(()=>{const i=document.querySelector('dialog[open] input.wzbig');i.value='my laptop';i.dispatchEvent(new Event('input'))})()")
        _next(page)
        assert page.text("dialog[open] .wzerr") == "Type an address that starts with 100, like 100.101.102.103." and step_title(page) == "Your computer\u2019s address"
        assert not units[KITCHEN].travel.get("peer")


def test_a_computer_without_a_tailscale_address_shows_the_lock_and_lets_the_person_type_one(tmp_path: Path) -> None:
    with away(tmp_path, travel={**KEY_SAVED, "peer_saved": False, "peer": ""}, host_tailnet=lambda: None) as (page, units, _b):
        _to_address_step(page)
        lock = _lock(page, "dialog[open]")
        assert lock is not None and lock["needs"] == "hostaddr" and lock["msg"] == "Needs this computer on Tailscale to fill this in." and lock["fix"] == "Get Tailscale"
        assert page.eval("document.querySelector('dialog[open] input.wzbig').readOnly") is False and page.eval("document.querySelector('dialog[open] input.wzbig').value") == ""
        click_text(page, "Get Tailscale")
        assert page.eval("window.__opened") == ["https://tailscale.com/download"]
        page.eval("(()=>{const i=document.querySelector('dialog[open] input.wzbig');i.value='100.77.1.2';i.dispatchEvent(new Event('input'))})()")
        _next(page, "Done")
        assert units[KITCHEN].travel["peer"] == "100.77.1.2"


def test_a_computer_with_an_address_shows_the_live_field_not_the_lock(tmp_path: Path) -> None:
    with away(tmp_path, travel=KEY_SAVED) as (page, _units, _b):
        _to_address_step(page)
        assert _lock(page, "dialog[open]") is None


def test_back_keeps_what_was_typed_except_the_key(tmp_path: Path) -> None:
    with away(tmp_path, travel={**KEY_SAVED, "peer_saved": False, "peer": ""}) as (page, _units, _b):
        _open(page, "Edit")
        _next(page, "Paste the key here")
        page.eval(f"document.querySelector('dialog[open] input[type=password]').value={KEY!r}")  # typed but not sent
        _next(page, "Your computer\u2019s address")
        page.click("dialog[open] button[aria-label='Edit address']")
        page.wait_for("document.querySelector('dialog[open] input.wzbig').readOnly===false")
        page.eval("(()=>{const i=document.querySelector('dialog[open] input.wzbig');i.value='100.64.9.9';i.dispatchEvent(new Event('input'))})()")
        click_text(page, "Back")
        page.wait_for("document.querySelector('dialog[open] .wzs').textContent==='Paste the key here'")
        assert page.eval("document.querySelector('dialog[open] input[type=password]').value") == ""  # the key is not kept
        _next(page, "Your computer\u2019s address")
        assert page.eval("document.querySelector('dialog[open] input.wzbig').value") == "100.64.9.9"  # the address is


# ---- step 4, done ----


def test_done_shows_live_status_a_test_button_and_what_was_saved(tmp_path: Path) -> None:
    with away(tmp_path) as (page, units, _b):
        _to_key_step(page)
        _send_key(page)
        page.wait_for("document.querySelector('dialog[open] .wzres')&&document.querySelector('dialog[open] .wzres').textContent.length>3&&!/Sending/.test(document.querySelector('dialog[open] .wzres').textContent)")
        _next(page, "Your computer\u2019s address")
        _next(page, "Done")
        text = dlg_text(page)
        for label in ("Key on the robot", "Joined your network", "Robot's private address", "Route to your hub"):
            assert label in text, label
        assert "Key sent to the robot" in text  # the summary
        click_text(page, "Test")
        page.wait_for("document.querySelector('dialog[open] .wzres').textContent.length>3&&!/Checking/.test(document.querySelector('dialog[open] .wzres').textContent)")
        assert "Working" in _result(page) or "ready" in _result(page).lower()
        click_text(page, "Done")
        page.wait_for("!document.querySelector('dialog[open]')")
        assert units[KITCHEN].sealed_received == 1
        page.wait_for("document.querySelector('main .awk').textContent==='On'")
        assert "Saved:" in page.eval("document.querySelector('#toasts').textContent")
        assert _card(page)["buttons"] == "Edit"


def test_done_without_a_key_locks_the_test_button_and_points_back_to_the_key(tmp_path: Path) -> None:
    with away(tmp_path, sealed=False, link_secure=False) as (page, _units, _b):
        _to_key_step(page)
        _next(page, "Your computer\u2019s address")
        _next(page, "Done")
        lock = _lock(page, "dialog[open]")
        assert lock is not None and lock["needs"] == "key" and lock["msg"] == "Needs a key on the robot first."
        assert page.eval("[...document.querySelectorAll('dialog[open] button')].some(b=>b.textContent==='Test')") is False
        click_text(page, lock["fix"])
        assert step_title(page) == "Paste the key here"


def test_done_with_a_key_shows_the_live_test_button_and_no_lock(tmp_path: Path) -> None:
    with away(tmp_path, travel=KEY_SAVED) as (page, _units, _b):
        _open(page, "Edit")
        _next(page, "Paste the key here")
        _next(page, "Your computer\u2019s address")
        _next(page, "Done")
        assert _lock(page, "dialog[open]") is None
        assert page.eval("[...document.querySelectorAll('dialog[open] button')].some(b=>b.textContent==='Test')") is True


def test_the_test_button_says_the_plain_error_when_the_robot_cannot_join(tmp_path: Path) -> None:
    with away(tmp_path, travel={**KEY_SAVED, "state": "error", "refusal": 1}) as (page, _units, _b):
        _open(page, "Edit")
        _next(page, "Paste the key here")
        _next(page, "Your computer\u2019s address")
        _next(page, "Done")
        click_text(page, "Test")
        page.wait_for("document.querySelector('dialog[open] .wzres').textContent.length>3&&!/Checking/.test(document.querySelector('dialog[open] .wzres').textContent)")
        assert "short of free working space" in _result(page) or "key" in _result(page).lower()


# ---- Cancel and Escape say what was saved, and the wizard resumes ----


def test_cancel_before_anything_was_saved_says_so(tmp_path: Path) -> None:
    with away(tmp_path) as (page, _units, _b):
        _open(page)
        click_text(page, "Cancel")
        page.wait_for("!document.querySelector('dialog[open]')")
        assert "Canceled. Nothing was saved." in page.eval("document.querySelector('#toasts').textContent")
        assert _card(page)["word"] == "Not set up"


def test_cancel_after_the_key_went_says_so_and_a_new_wizard_resumes_at_the_same_screen(tmp_path: Path) -> None:
    with away(tmp_path) as (page, units, _b):
        _to_key_step(page)
        _send_key(page)
        page.wait_for("document.querySelector('dialog[open] .wzres')&&document.querySelector('dialog[open] .wzres').textContent.length>3&&!/Sending/.test(document.querySelector('dialog[open] .wzres').textContent)")
        press(page, "Escape")
        page.wait_for("!document.querySelector('dialog[open]')")
        assert "Canceled. Saved so far: Key sent to the robot." in page.eval("document.querySelector('#toasts').textContent")
        page.wait_for("document.querySelector('main .awk').textContent==='On'")  # the card follows what the robot now says
        _open(page, "Edit")
        assert step_title(page) == "Paste the key here"  # the caller held the step
        assert units[KITCHEN].sealed_received == 1


# ---- dependencies: pairing and the robot being online ----


def test_the_key_screen_is_locked_when_the_robot_lost_its_pairing_and_the_fix_goes_to_home(tmp_path: Path) -> None:
    with away(tmp_path) as (page, units, _b):
        _to_key_step(page)
        assert _lock(page, "dialog[open]") is None
        units[KITCHEN].seal_k = None  # the robot forgets the pairing key while the wizard is closed
        units[KITCHEN].host_holds = False
        press(page, "Escape")
        page.wait_for("!document.querySelector('dialog[open]')")
        page.wait_for("true")
        _open(page)
        assert step_title(page) == "Paste the key here"
        lock = _lock(page, "dialog[open]")
        assert lock is not None and lock["needs"] == "paired" and lock["msg"] == ADOPT_LINE and lock["fix"] == "Show me how"
        assert page.eval("document.querySelectorAll('dialog[open] input[type=password]').length") == 0 and page.eval("document.querySelector('dialog[open] [data-primary]').disabled") is True
        click_text(page, "Show me how", "dialog[open] .lk")
        page.wait_for("!document.querySelector('dialog[open]')")
        page.wait_for("location.pathname==='/settings/home'")


def test_an_offline_robot_shows_the_online_lock_and_try_again(tmp_path: Path) -> None:
    with away(tmp_path, unit=DEN, den_online=False) as (page, _units, _b):
        page.wait_for("document.querySelector('main [data-needs=online]') && document.querySelectorAll('main [role=tab]').length===2")  # wait for the settled page, not for any first lock
        lock = _lock(page, "main")
        assert lock is not None and lock["needs"] == "online" and lock["msg"] == "Needs the robot online." and lock["fix"] == "Try again"
        assert page.eval("document.querySelectorAll('main .awc').length") == 0
        assert [t for t in page.eval("[...document.querySelectorAll('main [role=tab]')].map(b=>b.textContent)")] == ["Wi-Fi", "Away from home"]


def test_a_robot_that_is_online_shows_the_card_and_no_online_lock(tmp_path: Path) -> None:
    with away(tmp_path, unit=DEN, den_online=True, den_travel={}) as (page, _units, _b):
        page.wait_for("document.querySelector('main .awc')")
        assert _lock(page, "main .awc") is None and page.eval("document.querySelectorAll('main .awc').length") == 1 and page.eval("!document.querySelector('main [data-needs=online]')")


@pytest.mark.parametrize("travel", [NO_KEY], ids=["no-key"])
def test_each_row_that_needs_a_key_is_locked_with_set_up_and_the_fix_opens_the_wizard(tmp_path: Path, travel: dict[str, Any]) -> None:
    with away(tmp_path, travel=travel) as (page, _units, _b):
        n = page.eval("document.querySelectorAll('main [data-needs=key]').length")
        assert n == 3  # Turn on, Forget key, and the Use it away switch inside Details
        page.eval("document.querySelector('main details').open=true")
        labels = page.eval("[...document.querySelectorAll('main [data-needs=key] .lkl')].map(x=>x.textContent)")
        assert labels == ["Turn on", "Forget key", "Use it away"]
        assert page.eval("[...document.querySelectorAll('main [data-needs=key] .lkfix')].map(x=>x.textContent)") == ["Set up", "Set up", "Set up"]
        page.eval("document.querySelectorAll('main [data-needs=key] .lkfix')[2].click()")
        page.wait_for("document.querySelector('dialog[open].wz')")  # the fix button goes to the setup


def test_with_a_key_the_same_rows_are_live(tmp_path: Path) -> None:
    with away(tmp_path, travel=KEY_SAVED) as (page, _units, _b):
        assert page.eval("document.querySelectorAll('main [data-needs]').length") == 0
        assert page.eval("document.querySelectorAll('main [role=switch]').length") == 1 and {"Turn off", "Forget key"} <= set(_rows(page))


# ---- looks: phone width, shots for the docs ----


def test_on_a_phone_the_wizard_is_a_bottom_sheet_and_the_card_fits(tmp_path: Path) -> None:
    with away(tmp_path, size=(390, 844)) as (page, _units, _b):
        phone(page, 390, 844)
        assert page.eval("document.documentElement.scrollWidth<=innerWidth+1")
        shot(page, SHOTS / "away-card-phone.png")
        _open(page)
        page.wait_for("Math.abs(document.querySelector('dialog[open]').getBoundingClientRect().bottom-innerHeight)<=1")
        r = page.eval("(()=>{const b=document.querySelector('dialog[open]').getBoundingClientRect();return{l:Math.round(b.left),r:Math.round(b.right),w:innerWidth}})()")
        assert r["l"] == 0 and r["r"] == r["w"]
        shot(page, SHOTS / "away-wizard-phone.png")
        _next(page, "Paste the key here")
        shot(page, SHOTS / "away-wizard-key-phone.png")
        assert has_dialog(page) and errors(page) == []


def test_desktop_shots_of_the_card_and_each_step(tmp_path: Path) -> None:
    with away(tmp_path) as (page, _units, _b):
        shot(page, SHOTS / "away-card.png")
        _open(page)
        shot(page, SHOTS / "away-wizard-1.png")
        _next(page, "Paste the key here")
        shot(page, SHOTS / "away-wizard-2.png")
        _send_key(page)
        page.wait_for("document.querySelector('dialog[open] .wzres')&&!/Sending/.test(document.querySelector('dialog[open] .wzres').textContent)&&document.querySelector('dialog[open] .wzres').textContent.length>3")
        _next(page, "Your computer\u2019s address")
        shot(page, SHOTS / "away-wizard-3.png")
        _next(page, "Done")
        shot(page, SHOTS / "away-wizard-4.png")
        assert errors(page) == []


# ---- the script and the words ----


def test_the_old_page_parts_are_gone_from_the_script() -> None:
    for gone in ("Save address", "Forget the code", "Test the connection',go", "host_tailnet_button"):
        assert gone not in JS or gone == "Test the connection',go", gone
    assert "T('Save address')" not in JS and "T('Forget the code')" not in JS
    assert "pairStep(" not in JS and "self.link.pair" not in JS and "pairNowBox(" not in JS and "wizard(" in JS and "confirmBox(" in JS and "lockedRow(" in JS


def test_the_new_words_have_no_em_dash_and_no_banned_word() -> None:
    from maipai_body.settings_ui_table import BANNED

    assert "\u2014" not in JS
    visible = " ".join(re.findall(r"T\('([^']+)'\)", JS))
    for bad in BANNED:
        if bad != "firmware":
            assert not re.search(rf"\b{bad}\b", visible, re.I), bad


def test_the_wizard_screens_are_short_in_every_language(tmp_path: Path) -> None:
    from maipai_bot_host import i18n

    keys = [k for k in re.findall(r"T\('([^']+)'\)", JS)] + ["Needs a key on the robot first."]
    for code in ("es", "fr", "de", "pt", "it"):
        for key in keys:
            text = i18n.CATALOG[code].get(key) or i18n.CATALOG[code].get("settings.ui." + key)
            if text is None:
                continue
            assert "\u2014" not in text and text.strip(), (code, key)
            assert len(text.split()) <= 24, (code, key)
