# ruff: noqa: E501
"""Home shows only real robots, and Get started only while a required step is open (lane homerules).

How a robot appears (the truth, also in docs/design/dashboard-wizards.md): Home lists ``PairingStore.paired_devices()``, the units with an approved record in the
host's pairing file. A unit that connects without one is only a pending request (``PairingStore.pending()``, or a six-digit exchange that waits); it is a "Found a
robot" card with a hint to use the USB cable and no button, never a robot card. Nothing is discovered by itself. An approved robot that is offline and was last seen over 30 days ago is
listed under Details, Previously seen, never as a hero or a card. Nothing at all is the USB-first welcome (plug in the cable and wait). Get started lists only the required
steps (pair, Wi-Fi, brain, personalize) and goes away when they are done; "paired" in it means the six-digit key pairing. The server side is tested against the
settings stand-in; the page is drawn by headless Chrome when this machine has it (those tests skip otherwise)."""

from __future__ import annotations

import json
import re
import time
import uuid
from pathlib import Path
from typing import Any

import pytest

from maipai_body import settings_ui_p_usb as usb
from maipai_body import settings_ui_p_home as home
from maipai_body import settings_ui_table as shell
from maipai_body.bodies.stackchan.xiaozhi.pairing import PairingStore
from maipai_bot_host.settings_server import SettingsServer
from maipai_body.settings_sim import DEN, FOUND, KITCHEN, build
from tests.chrome_cdp import CHROME, ChromePage
from tests.wizard_kit import NoUsb

FOUND_ROUTE = "/api/stackchan/pairings/found"
needs_chrome = pytest.mark.skipif(CHROME is None, reason="Chrome is not installed")
DAY = 86400
SOURCE = shell.js()
NOTICE = "Not adopted yet. Plug it in with the USB cable."
HEAD = "Plug your robot into this computer with the USB-C cable."
HINT = "This robot already has software. To set it up fully, plug it in with the USB cable."


def _get(backend: Any, path: str, admin: bool = True) -> tuple[int, Any]:
    status, _, body = backend.route_get(path, "en", admin)
    return status, json.loads(body)


# ---- the server: the list of found units and the last-seen time ----


def test_nothing_found_by_default(tmp_path: Path) -> None:
    backend, _units = build(tmp_path)
    assert _get(backend, FOUND_ROUTE) == (200, {"found": []})


def test_a_pending_unit_is_listed_with_the_last_five_characters_of_its_id(tmp_path: Path) -> None:
    backend, _units = build(tmp_path, found=(FOUND,))
    status, body = _get(backend, FOUND_ROUTE)
    assert status == 200 and body["found"] == [{"device_id": FOUND, "name": "", "short": "4f:2a"}]


def test_the_found_list_is_for_the_local_admin_only(tmp_path: Path) -> None:
    backend, _units = build(tmp_path, found=(FOUND,))
    status, body = _get(backend, FOUND_ROUTE, admin=False)
    assert status == 403 and "error" in body


class _Exchange:
    """What the voice server offers the settings page: its pairing store and the units that wait with six digits on screen."""

    def __init__(self, store: PairingStore, waiting: list[str]) -> None:
        self.pairing, self._waiting = store, waiting

    def waiting_exchanges(self) -> list[str]:
        return list(self._waiting)


def test_the_real_pairing_store_decides_who_is_found_pending_yes_approved_no(tmp_path: Path) -> None:
    backend, _units = build(tmp_path)
    store = PairingStore(tmp_path / "pairing.json")
    approved, pending, waiting = "aa:bb:cc:00:00:01", "aa:bb:cc:00:00:02", "aa:bb:cc:00:00:03"
    client = str(uuid.uuid4())
    store.request(approved, client)
    store.approve(approved, client)  # an approved record
    store.request(pending, str(uuid.uuid4()))  # a pending request, never approved
    store.request(approved, client)  # an approved unit that knocks again is not found
    backend.devices, backend.live = store.paired_devices, lambda _d: {"online": False}
    backend.pair_exchange = _Exchange(store, [waiting, approved])
    ids = [f["device_id"] for f in _get(backend, FOUND_ROUTE)[1]["found"]]
    assert sorted(ids) == [pending, waiting] and approved not in ids
    assert [u["device_id"] for u in backend.state()["units"]] == [approved]  # and only the approved one is a robot


def test_a_host_with_no_pairing_store_finds_nobody(tmp_path: Path) -> None:
    backend, _units = build(tmp_path)
    backend.pair_exchange = None
    assert _get(backend, FOUND_ROUTE) == (200, {"found": []})


def test_each_robot_carries_when_it_was_last_seen(tmp_path: Path) -> None:
    long_ago = time.time() - 40 * DAY
    backend, _units = build(tmp_path, last_seen={DEN: long_ago})
    seen = {u["device_id"]: u["last_seen"] for u in backend.state()["units"]}
    assert seen[DEN] == long_ago  # offline: only the record says
    assert abs(seen[KITCHEN] - time.time()) < 60  # online now: seen now


def test_a_robot_seen_online_keeps_that_time_after_it_goes_offline_and_after_a_restart(tmp_path: Path) -> None:
    """The pairing record's last_seen is the pairing time, so a robot paired long ago must not look old just because it is offline right now."""
    long_ago = time.time() - 90 * DAY
    backend, units = build(tmp_path, den_online=True, last_seen={DEN: long_ago})
    assert abs({u["device_id"]: u["last_seen"] for u in backend.state()["units"]}[DEN] - time.time()) < 60
    units[DEN].online = False
    backend2, units2 = build(tmp_path, last_seen={DEN: long_ago})  # a new host process, same data folder
    assert units2[DEN].online is False
    assert abs({u["device_id"]: u["last_seen"] for u in backend2.state()["units"]}[DEN] - time.time()) < 60
    assert (tmp_path / "last-online.json").exists()


def test_the_stand_in_can_have_no_robot_at_all(tmp_path: Path) -> None:
    backend, _units = build(tmp_path, approved=())
    assert backend.state()["units"] == [] and backend.state()["default_unit"] is None


# ---- Get started: the list of steps ----


def test_only_four_steps_are_required_and_the_optional_ones_stay_in_the_list_for_their_links() -> None:
    steps = {s["id"]: s for s in shell.GET_STARTED}
    assert [i for i, s in steps.items() if not s["optional"]] == ["pair", "wifi", "brain", "look"]
    for optional in ("robot", "remote", "away"):
        assert steps[optional]["optional"] is True, optional


def test_the_card_and_the_ring_count_only_the_required_steps() -> None:
    start = SOURCE[SOURCE.index("function startState(") : SOURCE.index("function ringEl(")]
    assert "GSTART.filter(s=>!s.optional)" in start and "total:req.length" in start
    card = SOURCE[SOURCE.index("function startCard(") : SOURCE.index("/* Pair now:")]
    assert "!s.optional" in card and "optional" not in card.replace("!s.optional", "")  # no "(optional)" row is ever drawn
    assert "Try remote control" not in card and "Away from home" not in card


def test_the_word_approved_is_never_shown_to_a_person() -> None:
    texts = re.findall(r"T\('([^']+)'\)", home.JS) + re.findall(r"label:\s*'([^']+)'", home.JS)
    assert texts and not [t for t in texts if "approv" in t.lower()]
    user_docs = Path(__file__).resolve().parents[2] / "docs" / "user"
    for name in ("getting-started.md", "settings.md"):
        assert "approved" not in (user_docs / name).read_text(encoding="utf-8").lower(), name


def test_the_new_words_have_no_em_dash_and_one_notice_text() -> None:
    assert "\u2014" not in home.JS and NOTICE in home.JS.replace("\\u2014", "")


def test_home_asks_for_the_found_units_once_and_draws_the_four_states() -> None:
    page = home.JS[home.JS.index("async function homePage(") :]
    assert FOUND_ROUTE in home.JS and home.JS.count(FOUND_ROUTE) == 1
    for name in ("foundCard", "previouslySeen", "isOld"):
        assert f"function {name}(" in home.JS, name
    assert "async function emptyHome(" in usb.JS  # the empty state is the USB-first welcome of settings_ui_p_usb.py
    assert "30*86400" in home.JS.replace(" ", "") and "Previously seen" in home.JS and "To add another robot, plug it in with the USB-C cable." in home.JS and "Set up another robot" not in home.JS
    assert "map(foundCard)" in page and "await emptyHome()" in page and "previouslySeen(" in page


# ---- drawn and tapped in Chrome ----


def _open(tmp_path: Path, tail: str = "#home", *, size: tuple[int, int] = (1100, 1200), looked: bool = False, brain: str | None = None, **kw: Any) -> tuple[SettingsServer, ChromePage]:
    backend, _units = build(tmp_path / "data", **({"brain": brain} if brain else {}), **kw)
    backend.install_service = NoUsb()
    server = SettingsServer(backend, "127.0.0.1", 0)
    server.start()
    before = f"localStorage.setItem('looked.{KITCHEN}','1');" if looked else ""
    page = ChromePage(tmp_path / "profile", size, before=before)
    page.goto(f"http://127.0.0.1:{server.port}/settings{tail}")
    page.wait_for("document.querySelector('#view').dataset.home==='ready'")
    return server, page


def _texts(page: ChromePage, selector: str) -> list[str]:
    return page.eval(f"[...document.querySelectorAll({json.dumps(selector)})].map(n=>n.textContent.replace(/\\s+/g,' ').trim())")


def _view(page: ChromePage) -> str:
    return page.eval("document.querySelector('#view').innerText")


def _close(server: SettingsServer, page: ChromePage) -> None:
    page.close()
    server.stop()


@needs_chrome
def test_chrome_none_is_the_usb_welcome_with_no_button(tmp_path: Path) -> None:
    server, page = _open(tmp_path, approved=())
    try:
        assert page.eval("document.querySelectorAll('#view .hero').length") == 0
        assert _texts(page, "#view .hempty h2") == [HEAD] and page.eval("document.querySelectorAll('#view .hempty .btn.pri, #view .hempty .wlink').length") == 0
        text = _view(page)
        assert "Waiting for your robot..." in text and "Get started" not in text and "Found a robot" not in text and "Previously seen" not in text
    finally:
        _close(server, page)


@needs_chrome
def test_chrome_a_found_unpaired_unit_is_an_unadopted_card_with_a_hint_and_no_button_and_no_hero(tmp_path: Path) -> None:
    server, page = _open(tmp_path, approved=(), found=(FOUND,))
    try:
        cards = _texts(page, "#view .fc")
        assert len(cards) == 1 and "Found a robot" in cards[0] and "4f:2a" in cards[0] and FOUND not in cards[0] and HINT in cards[0]
        assert page.eval("document.querySelectorAll('#view .fc button').length") == 0 and "Pair" not in cards[0].replace("Found a robot", "")
        text = _view(page)
        assert page.eval("document.querySelectorAll('#view .hero').length") == 0
        assert "Online" not in text and "Get started" not in text and HEAD in text  # the USB-first welcome stays: the cable is the way
    finally:
        _close(server, page)


@needs_chrome
def test_chrome_a_found_unit_sits_next_to_a_real_robot_without_becoming_one(tmp_path: Path) -> None:
    server, page = _open(tmp_path, approved=(KITCHEN,), found=(FOUND,))
    try:
        assert _texts(page, "#view .hero .hn") == ["Kitchen"]
        assert len(_texts(page, "#view .fc")) == 1 and page.eval("document.querySelectorAll('#view .rc:not(.fc):not(.add)').length") == 0
        page.click("#pick")  # the selector lists the unit that knocked as an unadopted row, after the real robots, and it never becomes the selected one
        page.wait_for("document.querySelectorAll('#menu [data-kind=new]').length===1")
        assert page.eval("[...document.querySelectorAll('#menu [role=option]')].map(o=>o.dataset.kind)") == ["robot", "new", "plug"]
        assert "4f:2a" in page.text("#menu [data-kind=new]") and page.text("#pick .rsn") == "Kitchen"
    finally:
        _close(server, page)


@needs_chrome
def test_chrome_a_paired_online_robot_is_the_hero_with_no_notice(tmp_path: Path) -> None:
    server, page = _open(tmp_path, approved=(KITCHEN,))
    try:
        hero = _texts(page, "#view .hero")[0]
        assert "Kitchen" in hero and "Online" in hero and NOTICE not in hero and "Pair now" not in hero
        assert page.eval("document.querySelectorAll('#view .fc, #view .hempty, #view details').length") == 0
    finally:
        _close(server, page)


@needs_chrome
def test_chrome_an_offline_robot_seen_recently_stays_a_normal_card_with_the_offline_dot(tmp_path: Path) -> None:
    server, page = _open(tmp_path, last_seen={DEN: time.time() - 2 * DAY})
    try:
        cards = _texts(page, "#view .rc:not(.add)")
        assert len(cards) == 1 and "Den" in cards[0] and "Offline" in cards[0]
        assert page.eval("document.querySelectorAll('#view .rc:not(.add) .dotl.on').length") == 0
        assert "Previously seen" not in _view(page)
    finally:
        _close(server, page)


@needs_chrome
def test_chrome_an_offline_robot_not_seen_for_over_thirty_days_is_only_under_previously_seen(tmp_path: Path) -> None:
    server, page = _open(tmp_path, last_seen={DEN: time.time() - 40 * DAY})
    try:
        assert page.eval("document.querySelectorAll('#view .rc:not(.add)').length") == 0
        assert _texts(page, "#view .hero .hn") == ["Kitchen"]
        details = _texts(page, "#view details.prev")
        assert len(details) == 1 and "Details" in details[0] and "Previously seen" in details[0] and "Den" in details[0]
        assert page.eval("document.querySelector('#view details.prev').open") is False  # closed until opened
    finally:
        _close(server, page)


@needs_chrome
def test_chrome_when_the_only_robot_is_old_there_is_no_hero_and_the_empty_state_shows(tmp_path: Path) -> None:
    server, page = _open(tmp_path, approved=(DEN,), last_seen={DEN: time.time() - 90 * DAY})
    try:
        assert page.eval("document.querySelectorAll('#view .hero, #view .rc:not(.add)').length") == 0
        assert _texts(page, "#view .hempty h2") == [HEAD] and "Previously seen" in _texts(page, "#view details.prev")[0]
        assert "Get started" not in _view(page)
    finally:
        _close(server, page)


@needs_chrome
def test_chrome_an_online_robot_is_never_hidden_however_old_its_record(tmp_path: Path) -> None:
    server, page = _open(tmp_path, den_online=True, last_seen={KITCHEN: time.time() - 400 * DAY, DEN: time.time() - 400 * DAY})
    try:
        assert _texts(page, "#view .hero .hn") == ["Kitchen"] and len(_texts(page, "#view .rc:not(.add)")) == 1
        assert "Previously seen" not in _view(page)
    finally:
        _close(server, page)


@needs_chrome
def test_chrome_an_old_robot_that_was_selected_does_not_stay_the_hero(tmp_path: Path) -> None:
    server, page = _open(tmp_path, tail="?unit=" + DEN.replace(":", "%3A") + "#home", last_seen={DEN: time.time() - 40 * DAY})
    try:
        page.wait_for("document.querySelector('#view .hero .hn')&&document.querySelector('#view').dataset.home==='ready'")
        assert _texts(page, "#view .hero .hn") == ["Kitchen"]
    finally:
        _close(server, page)


@needs_chrome
def test_chrome_two_robots_are_a_hero_and_one_card_and_no_found_card(tmp_path: Path) -> None:
    server, page = _open(tmp_path, den_online=True, batteries={KITCHEN: 82, DEN: 41})
    try:
        assert _texts(page, "#view .hero .hn") == ["Kitchen"] and len(_texts(page, "#view .rc:not(.add)")) == 1
        assert page.eval("document.querySelectorAll('#view .fc, #view .hempty').length") == 0
    finally:
        _close(server, page)


# ---- Get started in Chrome ----


@needs_chrome
def test_chrome_get_started_lists_only_required_steps_and_the_ring_counts_four(tmp_path: Path) -> None:
    server, page = _open(tmp_path, unit_paired=False, paired=False)
    try:
        steps = _texts(page, "#view .step .rl")
        assert steps == ["Pair your robot", "Connect to Wi-Fi", "Choose your AI", "Personalize your robot"]
        text = _view(page)
        for gone in ("Try remote control", "Away from home (optional)", "Pick your robot", "Optional"):
            assert gone not in text, gone
        assert page.eval("document.querySelector('#view .hero .ring').getAttribute('aria-label')") == "Get started 1/4"
    finally:
        _close(server, page)


@needs_chrome
def test_chrome_with_one_open_step_get_started_shows_just_that_step(tmp_path: Path) -> None:
    server, page = _open(tmp_path, looked=True, brain="home", unit_paired=False, paired=False)
    try:
        assert _texts(page, "#view .step .rl") == ["Pair your robot"]
        assert page.eval("document.querySelector('#view .hero .ring').getAttribute('aria-label')") == "Get started 3/4"
    finally:
        _close(server, page)


@needs_chrome
def test_chrome_get_started_is_gone_when_the_required_steps_are_done_and_a_quiet_line_says_how_to_add_another_robot(tmp_path: Path) -> None:
    server, page = _open(tmp_path, approved=(KITCHEN,), looked=True, brain="home")
    try:
        text = _view(page)
        assert "Get started" not in text and page.eval("document.querySelectorAll('#view .step, #view .hero .ring').length") == 0
        assert _texts(page, "#view .usbhint") == ["To add another robot, plug it in with the USB-C cable."] and page.eval("document.querySelectorAll('#view .more1, #view .rc.add').length") == 0
    finally:
        _close(server, page)


@needs_chrome
def test_chrome_the_optional_steps_never_bring_get_started_back(tmp_path: Path) -> None:
    server, page = _open(tmp_path, approved=(KITCHEN,), looked=True, brain="home", travel={"available": True, "enabled": False})
    try:
        assert "Get started" not in _view(page) and "Away from home" not in _view(page)
    finally:
        _close(server, page)


# ---- the quiet notice when no key is held ----


@needs_chrome
@pytest.mark.parametrize("kw", [{"unit_paired": False, "paired": False}, {"unit_paired": True, "paired": False}])
def test_chrome_a_connected_robot_without_a_key_shows_the_notice_and_one_primary_pair_now_in_get_started(tmp_path: Path, kw: dict[str, bool]) -> None:
    server, page = _open(tmp_path, approved=(KITCHEN,), **kw)
    try:
        assert _texts(page, "#view .hero .pnote .pnl") == [NOTICE]
        assert _texts(page, "#view .hero .pnote button") == []  # the hero keeps only the quiet line
        assert _texts(page, "#view .step button.pri") == ["Pair now"] and page.eval("document.querySelectorAll('#view .btn.pri').length") == 1
        assert "Online" in _texts(page, "#view .hero")[0]  # it is still a normal hero
    finally:
        _close(server, page)


@needs_chrome
def test_chrome_a_robot_with_the_key_has_no_notice(tmp_path: Path) -> None:
    server, page = _open(tmp_path, approved=(KITCHEN,))
    try:
        assert page.eval("document.querySelectorAll('#view .pnote').length") == 0
    finally:
        _close(server, page)


@needs_chrome
def test_chrome_pair_now_in_get_started_opens_the_six_digit_wizard_on_home(tmp_path: Path) -> None:
    server, page = _open(tmp_path, approved=(KITCHEN,), unit_paired=False, paired=False)
    try:
        page.click("#view .step button.pri")
        page.wait_for("document.querySelector('dialog[open].wz input[inputmode=numeric]')")
        assert page.eval("location.pathname") == "/settings/home"
    finally:
        _close(server, page)
