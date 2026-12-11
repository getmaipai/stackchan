# ruff: noqa: E501
"""Pairing from the host side, as the firmware really does it (lane pairfollow, firmware b129).

self.link.pair starts the exchange and answers {ok:true} with no digits; the unit shows six digits on its own screen, the host takes them, and the owner then
taps Keep on the robot within 60 seconds. The whole exchange ends at 330 seconds. self.link.forget erases K on the unit. The unit says link_paired {paired,
link_encrypted} when the result is known. A host key the unit has lost (paired:false) is stale and is removed, but never while a pairing is running."""

from __future__ import annotations

import json
import logging
import re
from pathlib import Path
from typing import Any

import pytest

from maipai_body.bodies.stackchan.companion import EVENT_KINDS, StackChanCompanion
from maipai_body.bodies.stackchan.xiaozhi.pairing import PairingStore
from maipai_body.link.checkin import UnitFacts
from maipai_body.settings_page import TOKEN_ACCESS
from maipai_body.settings_sim import DEN, KITCHEN, SimExchange, build
from maipai_body.settings_ui_shell import js as shell_js

PAIRING = "/api/stackchan/unit/{}/pairing"
START = "/api/stackchan/unit/{}/pair-start"
FORGET = "/api/stackchan/unit/{}/pair-forget"
ENTRY = "/api/stackchan/pairings/code-entry"

DIGITS_LINE = "Look at the robot's screen. Type the six digits shown there, then press Approve."
LOST_LINE = "This robot lost its pairing key, so the old key on this computer was removed. Press Pair now."
FORGOT_LINE = "Pairing removed. Press Pair now to pair again."

E_LOCKED = "the unit is locked: unlock it first"
E_HAS_KEY = "the unit already holds a link key: erase it on the unit first"
E_ADDRESS = "the pairing address must be a plain ws:// address"
E_RUNNING = "a pairing is already running"
E_NO_KEY = "no key could be made: try again"
E_NO_CONNECTION = "no connection: check the Wi-Fi"


class Clock:
    def __init__(self, start: float = 1000.0) -> None:
        self.t = start

    def __call__(self) -> float:
        return self.t


def _get(backend: Any, path: str, unit: str = KITCHEN, lang: str = "en") -> dict[str, Any]:
    status, _, body = backend.route_get(path.format(unit), lang, True)
    assert status == 200, body
    return json.loads(body)


def _post(backend: Any, path: str, body: dict[str, Any] | None = None, unit: str = KITCHEN, access: Any = True) -> tuple[int, dict[str, Any]]:
    return backend.route_post(path.format(unit), body or {}, access)


def _unpaired(tmp_path: Path, **kw: Any) -> tuple[Any, dict[str, Any]]:
    return build(tmp_path, unit_paired=False, paired=False, **kw)


# ---- 1. Start ----


def test_start_sends_no_url_and_the_answer_has_no_digits(tmp_path: Path) -> None:
    backend, units = _unpaired(tmp_path)
    status, payload = _post(backend, START)
    assert status == 200 and payload["ok"] is True and payload["message"] == DIGITS_LINE
    assert ("self.link.pair", {}) in units[KITCHEN].calls and units[KITCHEN].pair_started == 1
    assert not any(ch.isdigit() for ch in payload["message"])


def test_start_passes_a_plain_ws_address_and_refuses_any_other_before_asking_the_unit(tmp_path: Path) -> None:
    backend, units = _unpaired(tmp_path)
    assert _post(backend, START, {"url": "ws://192.0.2.7:8000/xiaozhi/v1/"})[0] == 200
    assert ("self.link.pair", {"url": "ws://192.0.2.7:8000/xiaozhi/v1/"}) in units[KITCHEN].calls
    other, other_units = _unpaired(tmp_path / "b")
    for bad in ("wss://example.test/x", "http://192.0.2.7/x", "192.0.2.7:8000"):
        status, payload = _post(other, START, {"url": bad})
        assert status == 400 and "ws://" in payload["error"]
    assert other_units[KITCHEN].calls == [] or all(name != "self.link.pair" for name, _ in other_units[KITCHEN].calls)


def test_the_state_carries_the_words_and_times_of_the_exchange(tmp_path: Path) -> None:
    backend, _units = _unpaired(tmp_path)
    view = _get(backend, PAIRING)
    assert view["digits"] == DIGITS_LINE
    assert view["after_approve"] == "Now tap Keep on the robot within 60 seconds."
    assert view["waiting"] == "Waiting for you to tap Keep on the robot"
    assert view["too_long"] == "That took too long. Press Pair now to start again."
    assert view["keep_s"] == 60 and view["total_s"] == 330


def test_the_new_words_are_spoken_in_spanish_too(tmp_path: Path) -> None:
    backend, _units = build(tmp_path, unit_paired=True, paired=False)  # the state that offers Forget pairing
    es, en = _get(backend, PAIRING, lang="es"), _get(backend, PAIRING)
    for key in ("digits", "after_approve", "waiting", "too_long", "forget_button"):
        assert es[key] and es[key] != en[key]


def test_the_whole_flow_digits_approve_keep(tmp_path: Path) -> None:
    clock = Clock()
    backend, units = _unpaired(tmp_path, now=clock)
    backend.pair_exchange = SimExchange(units, keep=True)
    assert _post(backend, START)[0] == 200
    assert _post(backend, ENTRY, {"device_id": KITCHEN, "code": SimExchange.DIGITS})[0] == 200
    clock.t += 20  # the owner has not tapped Keep yet: the host holds K, the unit does not, and the host key must stay
    wait = _get(backend, PAIRING)
    assert wait["state"] == "unit_unpaired" and wait["tick"] is False and wait["notice"] == ""
    assert units[KITCHEN].host_key_clears == 0 and wait["host_has_key"] is True and wait["running"] is True
    units[KITCHEN].tap_keep()
    done = _get(backend, PAIRING)
    assert done["state"] == "paired" and done["tick"] is True and done["running"] is False
    assert units[KITCHEN].events[-1] == {"kind": "link_paired", "paired": True, "link_encrypted": False}


def test_a_keep_that_never_comes_ends_with_the_old_key_removed_after_330_seconds(tmp_path: Path) -> None:
    clock = Clock()
    backend, units = _unpaired(tmp_path, now=clock)
    backend.pair_exchange = SimExchange(units, keep=True)
    _post(backend, START)
    _post(backend, ENTRY, {"device_id": KITCHEN, "code": SimExchange.DIGITS})
    clock.t += 329
    assert _get(backend, PAIRING)["notice"] == "" and units[KITCHEN].host_key_clears == 0
    clock.t += 2
    after = _get(backend, PAIRING)
    assert after["running"] is False and after["notice"] == LOST_LINE and units[KITCHEN].host_key_clears == 1
    assert after["button"] == "Pair now"


# ---- 2. Error words ----


@pytest.mark.parametrize(
    ("unit_says", "plain"),
    [
        (E_LOCKED, "The robot is locked. Unlock it, then press Pair now."),
        (E_HAS_KEY, "The robot already holds a pairing key. Press Forget pairing, then Pair now."),
        (E_ADDRESS, "The robot's server address must start with ws://. Fix it in the robot's Wi-Fi setup."),
        (E_RUNNING, "A pairing is already running. Finish it on the robot or wait 5 minutes."),
        (E_NO_KEY, "The robot could not make a key. Press Pair now again."),
        (E_NO_CONNECTION, "The robot cannot reach this computer. Check its Wi-Fi, then press Pair now."),
    ],
    ids=["locked", "has-key", "address", "running", "no-key", "no-connection"],
)
def test_each_unit_error_becomes_one_plain_sentence(tmp_path: Path, unit_says: str, plain: str) -> None:
    backend, units = _unpaired(tmp_path)
    units[KITCHEN].link_pair_error = unit_says
    status, payload = _post(backend, START)
    assert status == 400 and payload["error"] == plain and "\u2014" not in plain


def test_an_old_unit_without_the_tool_gets_the_update_sentence(tmp_path: Path) -> None:
    backend, units = _unpaired(tmp_path)
    units[KITCHEN].link_pair_tool = False
    status, payload = _post(backend, START)
    assert status == 400 and "Update the robot's firmware" in payload["error"]


def test_a_unit_that_holds_a_key_gets_the_forget_pairing_offer(tmp_path: Path) -> None:
    backend, _units = build(tmp_path, unit_paired=True, paired=False)
    status, payload = _post(backend, START)  # the sim unit refuses with the unit's exact words
    assert status == 400 and payload["error"].startswith("The robot already holds a pairing key.") and payload["code"] == "has_key"
    view = _get(backend, PAIRING)
    assert view["state"] == "host_unpaired" and view["forget_button"] == "Forget pairing" and view["can_forget"] is True and view["forget_ask"]
    assert _get(_unpaired(tmp_path / "b")[0], PAIRING)["can_forget"] is False


# ---- 5. Forget ----


def test_forget_erases_the_unit_key_then_the_host_key(tmp_path: Path) -> None:
    backend, units = build(tmp_path)
    assert _get(backend, PAIRING)["state"] == "paired"
    status, payload = _post(backend, FORGET)
    assert status == 200 and payload["ok"] is True and payload["message"] == FORGOT_LINE
    assert ("self.link.forget", {}) in units[KITCHEN].calls
    assert units[KITCHEN].seal_k is None and units[KITCHEN].host_holds is False and units[KITCHEN].host_key_clears == 1
    after = _get(backend, PAIRING)
    assert after["state"] == "unit_unpaired" and after["button"] == "Pair now" and after["notice"] == ""
    assert units[KITCHEN].events[-1] == {"kind": "link_paired", "paired": False}


def test_forget_needs_the_owners_side_of_the_page(tmp_path: Path) -> None:
    backend, units = build(tmp_path)
    assert _post(backend, FORGET, access=TOKEN_ACCESS)[0] == 403
    assert units[KITCHEN].seal_k is not None and units[KITCHEN].host_holds is True


@pytest.mark.parametrize("why", ["locked", "old", "refused"])
def test_the_host_keeps_its_key_when_the_unit_did_not_erase_its_own(tmp_path: Path, why: str) -> None:
    backend, units = build(tmp_path)
    if why == "locked":
        units[KITCHEN].link_forget_error = E_LOCKED
    elif why == "old":
        units[KITCHEN].link_forget_tool = False
    else:
        units[KITCHEN].link_forget_error = "something else"
    status, payload = _post(backend, FORGET)
    assert status == 400 and payload["error"]
    assert units[KITCHEN].seal_k is not None and units[KITCHEN].host_holds is True and units[KITCHEN].host_key_clears == 0
    if why == "locked":
        assert payload["error"] == "The robot is locked. Unlock it, then press Pair now."
    if why == "old":
        assert "Update the robot's firmware" in payload["error"]


def test_forget_on_an_offline_robot_changes_nothing(tmp_path: Path) -> None:
    backend, units = build(tmp_path)
    status, payload = _post(backend, FORGET, unit=DEN)
    assert status == 400 and "not connected" in payload["error"] and units[DEN].host_key_clears == 0 and units[DEN].host_holds is True


# ---- 4. A key the unit lost ----


def test_a_stale_host_key_is_dropped_when_the_unit_says_paired_false(tmp_path: Path) -> None:
    backend, units = build(tmp_path, unit_paired=False, paired=True)
    first = _get(backend, PAIRING)
    assert units[KITCHEN].host_key_clears == 1 and units[KITCHEN].host_holds is False
    assert first["notice"] == LOST_LINE and first["state"] == "unit_unpaired" and first["button"] == "Pair now" and first["host_has_key"] is False
    second = _get(backend, PAIRING)
    assert second["notice"] == "" and units[KITCHEN].host_key_clears == 1  # said once
    assert "link_key" not in json.dumps(first)


def test_the_robots_name_and_settings_survive_the_dropped_key(tmp_path: Path) -> None:
    backend, _units = build(tmp_path, unit_paired=False, paired=True)
    _get(backend, PAIRING)
    saved = json.loads((tmp_path / "units.json").read_text(encoding="utf-8"))
    assert json.dumps(saved).count("Kitchen") >= 1


def test_the_stale_key_is_dropped_through_the_away_tab_read_too(tmp_path: Path) -> None:
    backend, units = build(tmp_path, sealed=True, unit_paired=False, paired=True)
    view = _get(backend, "/api/stackchan/unit/{}/travel")
    assert units[KITCHEN].host_key_clears == 1 and view["pairing"]["notice"] == LOST_LINE and view["sealed_paired"] is False


def test_a_not_paired_challenge_answer_also_drops_the_key(tmp_path: Path) -> None:
    backend, units = build(tmp_path, sealed=True, unit_reports_paired=False, unit_paired=False, paired=True)
    assert _get(backend, PAIRING)["state"] == "unit_unpaired" and units[KITCHEN].host_key_clears == 1


def test_an_offline_robot_never_costs_the_host_its_key(tmp_path: Path) -> None:
    backend, units = build(tmp_path, paired=True)  # the Den stand-in is offline
    view = _get(backend, PAIRING, DEN)
    assert view["state"] == "unknown" and view["notice"] == "" and units[DEN].host_key_clears == 0 and units[DEN].host_holds is True


def test_a_unit_that_cannot_say_either_way_keeps_the_host_key(tmp_path: Path) -> None:
    backend, units = build(tmp_path, unit_reports_paired=False, paired=True)  # no paired field, no sealed tools
    view = _get(backend, PAIRING)
    assert view["state"] == "paired" and units[KITCHEN].host_key_clears == 0


def test_a_paired_unit_with_the_host_key_is_left_alone(tmp_path: Path) -> None:
    backend, units = build(tmp_path)
    assert _get(backend, PAIRING)["state"] == "paired" and units[KITCHEN].host_key_clears == 0


def test_a_unit_that_holds_a_key_the_host_lacks_is_not_a_stale_host_key(tmp_path: Path) -> None:
    backend, units = build(tmp_path, unit_paired=True, paired=False)
    assert _get(backend, PAIRING)["state"] == "host_unpaired" and units[KITCHEN].host_key_clears == 0


def test_the_link_paired_event_false_drops_a_stale_key_and_true_does_not(tmp_path: Path) -> None:
    backend, units = build(tmp_path)
    backend.extras.note_link_event(KITCHEN, {"paired": True, "link_encrypted": False})
    assert units[KITCHEN].host_key_clears == 0
    backend.extras.note_link_event(KITCHEN, {"paired": False})
    assert units[KITCHEN].host_key_clears == 1 and units[KITCHEN].host_holds is False
    backend.extras.note_link_event(KITCHEN, {"paired": "maybe"})  # not a clear answer
    backend.extras.note_link_event("nobody", {"paired": False})
    assert units[KITCHEN].host_key_clears == 1


def test_the_link_paired_event_does_not_drop_a_key_while_a_pairing_runs(tmp_path: Path) -> None:
    backend, units = _unpaired(tmp_path, now=Clock())
    backend.pair_exchange = SimExchange(units, keep=True)
    _post(backend, START)
    _post(backend, ENTRY, {"device_id": KITCHEN, "code": SimExchange.DIGITS})
    backend.extras.note_link_event(KITCHEN, {"paired": False})
    assert units[KITCHEN].host_key_clears == 0 and units[KITCHEN].host_holds is True


# ---- the host's key store ----


def test_the_store_clears_only_the_link_key(tmp_path: Path, caplog: pytest.LogCaptureFixture) -> None:
    store = PairingStore(tmp_path / "pairing.json")
    device, client, key = "aa:bb:cc:dd:ee:01", "11111111-2222-3333-4444-555555555555", bytes(range(32))
    store.store_link_key(device, client, key)
    store.set_link_mode(device, "required")
    with caplog.at_level(logging.DEBUG):
        assert store.clear_link_key(device) is True
    assert key.hex() not in caplog.text and key.hex() not in (tmp_path / "pairing.json").read_text(encoding="utf-8")
    assert store.link_key(device) is None
    record = store.paired_devices()[device]
    assert record["client_id"] == client and record["link_encryption"] == "required" and "link_key_hex" not in record
    assert store.clear_link_key(device) is False  # nothing left to clear
    assert store.clear_link_key("aa:bb:cc:dd:ee:02") is False
    assert PairingStore(tmp_path / "pairing.json").link_key(device) is None  # on disk too


# ---- 3. The event ----


def test_the_link_paired_event_passes_the_companion_filter_with_its_booleans() -> None:
    assert "link_paired" in EVENT_KINDS
    items = [{"kind": "link_paired", "at_ms": 5, "paired": True, "link_encrypted": False}, {"kind": "link_paired", "at_ms": 6, "paired": False}]
    events = StackChanCompanion(lambda name, args: json.dumps(items)).poll_events()
    assert [e.extra for e in events] == [{"paired": True, "link_encrypted": False}, {"paired": False}]


def test_unit_facts_keep_the_event_as_booleans() -> None:
    facts = UnitFacts()
    facts.observe("link_paired", {"paired": True, "link_encrypted": False})
    assert facts.snapshot() == {"link_paired": True, "link_paired_encrypted": False}
    facts.observe("link_paired", {"paired": False})
    assert facts.snapshot()["link_paired"] is False and facts.snapshot()["link_paired_encrypted"] is False
    other = UnitFacts()
    other.observe("link_paired", {"paired": 1, "link_encrypted": "yes"})  # only real booleans count
    assert other.snapshot() == {}


def test_a_link_paired_event_wakes_the_checkin() -> None:
    facts = UnitFacts()
    facts.observe("link_paired", {"paired": True, "link_encrypted": False})
    assert facts.changed.is_set()


# ---- the page script ----


def test_the_pair_box_follows_the_firmware_flow() -> None:
    src = shell_js()
    box = src[src.index("function pairNowBox(") : src.index("let BRAINSET")]
    flat = box.replace(" ", "")
    assert "pair-start" in box and "ps.after_approve" in box and "ps.waiting" in box and "ps.too_long" in box
    assert "setInterval" in box and "3000" in box and "ps.total_s" in box  # polls every 3 s while Waiting, ends at 330 s
    assert "unitPath(id,'pairing')" in flat and "clearInterval" in box
    assert "pair-forget" in box and "ps.forget_button" in box and "ask(" in box and "ps.forget_ask" in box
    assert "ps.notice" in box and "ps.can_forget" in box and "code==='has_key'" in flat
    assert "\u2014" not in box


def test_firmware_b130_error_codes_win_over_the_text():
    from maipai_body.unit_extras import UnitExtras

    for code, word in (("locked", "locked"), ("already_running", "already running"), ("bad_address", "ws://"), ("no_key", "could not make a key"), ("no_connection", "cannot reach")):
        refused = UnitExtras._pair_refusal("some other words", "en", code)
        assert word in str(refused).lower(), (code, str(refused))
    assert UnitExtras._pair_refusal("x", "en", "already_paired").code == "has_key"



# ---- the six digits are on the robot: the window the dashboard counts down (lane homelang) ----


def test_a_robot_waiting_for_the_digits_gives_the_dashboard_a_countdown(tmp_path: Path) -> None:
    backend, units = _unpaired(tmp_path, now=Clock())
    idle = _get(backend, PAIRING)
    assert idle["unit_waiting"] is False and idle["expires_s"] == 0
    assert _post(backend, START)[0] == 200
    assert units[KITCHEN].events[-1] == {"kind": "link_pair_waiting", "waiting": True, "expires_s": 330}
    waiting = _get(backend, PAIRING)
    assert waiting["unit_waiting"] is True and waiting["expires_s"] == 330 and waiting["total_s"] == 330


def test_the_countdown_follows_what_the_unit_reports_and_ends_with_the_exchange(tmp_path: Path) -> None:
    backend, units = _unpaired(tmp_path, now=Clock())
    backend.pair_exchange = SimExchange(units)
    _post(backend, START)
    units[KITCHEN].pair_expires_s = 240  # the unit counts its own window and reports what is left
    assert _get(backend, PAIRING)["expires_s"] == 240
    assert _post(backend, ENTRY, {"device_id": KITCHEN, "code": SimExchange.DIGITS})[0] == 200
    done = _get(backend, PAIRING)
    assert done["unit_waiting"] is False and done["expires_s"] == 0 and done["state"] == "paired"


def test_the_link_pair_waiting_event_sets_the_window_for_firmware_that_leaves_pairing_out_of_the_status(tmp_path: Path) -> None:
    clock = Clock()
    backend, units = _unpaired(tmp_path, now=clock)
    units[KITCHEN].reports_pairing = False
    assert _get(backend, PAIRING)["expires_s"] == 0
    backend.extras.note_link_event(KITCHEN, {"waiting": True, "expires_s": 300})
    clock.t += 60
    assert _get(backend, PAIRING)["expires_s"] == 240 and _get(backend, PAIRING)["unit_waiting"] is True
    clock.t += 241
    assert _get(backend, PAIRING)["expires_s"] == 0
    backend.extras.note_link_event(KITCHEN, {"waiting": True, "expires_s": 300})
    backend.extras.note_link_event(KITCHEN, {"waiting": False, "expires_s": 0})
    assert _get(backend, PAIRING)["unit_waiting"] is False
    backend.extras.note_link_event(KITCHEN, {"waiting": "yes", "expires_s": "soon"})  # not a clear answer: ignored
    assert _get(backend, PAIRING)["expires_s"] == 0


def test_the_pair_box_reacts_at_once_and_counts_down_with_the_prompt() -> None:
    js = shell_js()
    box = js[js.index("function pairNowBox(") : js.index("let BRAINSET")]
    assert "T('Type the six digits shown on the robot.')" in box and "pairLeft(" in box
    assert "ps.too_long" in box and "expires_s" in box and "unit_waiting" in box
    assert "setInterval" in box and "document.body.contains(box)" in box  # the watcher and the clock stop when the box is gone


def _node(code: str) -> str:
    import shutil
    import subprocess

    if shutil.which("node") is None:
        pytest.skip("node is not installed")
    return subprocess.run(["node", "-e", code], capture_output=True, text=True, check=True).stdout.strip()


def test_the_countdown_line_says_minutes_then_less_than_two_then_less_than_one() -> None:
    js = shell_js()
    start = js.index("function pairLeft(")
    fn = js[start : js.index("\n", start)]
    out = json.loads(_node(f"const T=k=>k;{fn};console.log(JSON.stringify([330,240,150,119,59,0].map(pairLeft)))"))
    assert out == ["About 6 minutes left.", "About 4 minutes left.", "About 3 minutes left.", "Less than 2 minutes left.", "Less than a minute left.", ""]


# ---- the Pair now box reacts to the robot in a real page ----


def _chrome_ok() -> bool:
    from tests.chrome_cdp import CHROME

    return CHROME is not None


@pytest.mark.skipif(not _chrome_ok(), reason="Chrome is not installed")
def test_chrome_the_box_shows_the_digit_prompt_with_a_countdown_when_the_robot_starts_pairing_and_the_too_slow_line_at_zero(tmp_path: Path) -> None:
    from maipai_bot_host.settings_server import SettingsServer
    from tests.chrome_cdp import ChromePage

    backend, units = _unpaired(tmp_path / "data")
    server = SettingsServer(backend, "127.0.0.1", 0)
    server.start()
    try:
        with ChromePage(tmp_path / "profile") as page:
            page.goto(f"http://127.0.0.1:{server.port}/settings#network/pair")  # the inline box stays on the Network pair page
            page.wait_for("document.querySelector('#view .pnb button.btn')")
            assert "digits" not in page.text(".pnb").lower()
            units[KITCHEN].pair_started = 1  # the owner started pairing on the robot's own screen: the dashboard was not asked
            units[KITCHEN].pair_expires_s = 240
            page.wait_for("document.querySelector('.pnb input')", timeout=15)  # the page looks every 3 seconds
            assert page.text(".pnb p") .startswith("Type the six digits shown on the robot. About 4 minutes left.")
            units[KITCHEN].pair_started = 0
            page.goto(f"http://127.0.0.1:{server.port}/settings#network/pair")
            page.wait_for("document.querySelector('#view .pnb button.btn')")
            units[KITCHEN].pair_started, units[KITCHEN].pair_expires_s = 1, 2  # two seconds left
            page.wait_for("document.querySelector('.pnb input')", timeout=15)
            page.wait_for("document.querySelector('.pnb p')&&document.querySelector('.pnb p').textContent.includes('That took too long')", timeout=15)
            assert page.eval("!!document.querySelector('.pnb button.btn')") is True  # Pair now is offered again
    finally:
        server.stop()


@pytest.mark.skipif(not _chrome_ok(), reason="Chrome is not installed")
def test_chrome_pair_now_shows_the_prompt_at_once_with_the_full_window(tmp_path: Path) -> None:
    from maipai_bot_host.settings_server import SettingsServer
    from tests.chrome_cdp import ChromePage

    backend, _units = _unpaired(tmp_path / "data")
    server = SettingsServer(backend, "127.0.0.1", 0)
    server.start()
    try:
        with ChromePage(tmp_path / "profile") as page:
            page.goto(f"http://127.0.0.1:{server.port}/settings#home")
            page.click("#view .step button.pri")  # Home's Pair now opens the pairing wizard, which starts the exchange
            page.wait_for("document.querySelector('dialog[open] .pnb input')")
            assert re.fullmatch(r"Type the six digits shown on the robot\. About [56] minutes left\.", page.text("dialog[open] .pnb p"))  # 330 seconds, counting down
    finally:
        server.stop()


def test_the_pair_box_never_appends_null_as_text():
    """DOM append(null) draws the word null on the page: the box filters its optional parts."""
    from maipai_body.settings_ui_shell import js

    text = js()
    line = [l for l in text.splitlines() if "box.append(...[note?" in l]
    assert line and ".filter(" in line[0], line

