# ruff: noqa: E501
"""The pairing tick, the Away tab and the Network pairing row follow the unit's real state (lane pairtruth).

Pairing is true only when the unit says it holds a pairing key (``paired: true`` in self.tailnet.status, or a self.tailnet.seal_challenge that does not
answer not_paired) AND this host holds the key K for it. An old token-only record on the host proves nothing. The server side is tested against the settings
stand-in (``unit_paired``, ``paired`` and ``SimExchange`` in settings_sim.py); the page is drawn by headless Chrome when this machine has it."""

from __future__ import annotations

import json
import re
import shutil
import subprocess
from pathlib import Path
from typing import Any

import pytest

from maipai_body.settings_page import TOKEN_ACCESS
from maipai_bot_host.settings_server import SettingsServer
from maipai_body.settings_sim import DEN, KITCHEN, SimExchange, build
from maipai_body.settings_ui_p_network import JS as NETWORK_JS
from maipai_body.settings_ui_table import FRONT, resolve_route
from maipai_body.settings_ui_unit import JS as WIZARD_JS  # the pairing step and the pairing wizard are this bot's own, next to the shared dialogs
from maipai_body.settings_ui_table import js as shell_js
from maipai_body.unit_extras import UnitExtras

PAIRING = "/api/stackchan/unit/{}/pairing"
START = "/api/stackchan/unit/{}/pair-start"
TRAVEL = "/api/stackchan/unit/{}/travel"
ENTRY = "/api/stackchan/pairings/code-entry"
WAITING = "/api/stackchan/pairings/waiting"
CHROME = shutil.which("google-chrome") or shutil.which("chromium") or next((p for p in ("/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",) if Path(p).exists()), None)
needs_chrome = pytest.mark.skipif(CHROME is None, reason="Chrome is not installed")
KEY = "tskey-auth-FAKETESTKEY0000000000"
HOST_ADDR = "100.101.102.103"


def _get(backend: Any, path: str, unit: str = KITCHEN) -> dict[str, Any]:
    status, _, body = backend.route_get(path.format(unit), "en", True)
    assert status == 200, body
    return json.loads(body)


def _post(backend: Any, path: str, body: dict[str, Any] | None = None, unit: str = KITCHEN, access: Any = True) -> tuple[int, dict[str, Any]]:
    return backend.route_post(path.format(unit), body or {}, access)


def _state(tmp_path: Path, **kw: Any) -> dict[str, Any]:
    backend, _units = build(tmp_path, **kw)
    return _get(backend, PAIRING)


# ---- the four states ----


@pytest.mark.parametrize(
    ("kw", "state"),
    [
        ({"unit_paired": True, "paired": True}, "paired"),
        ({"unit_paired": False, "paired": False}, "unit_unpaired"),  # no key on the unit, only an old token record here
        ({"unit_paired": False, "paired": True}, "unit_unpaired"),  # the unit says no: the host's key proves nothing
        ({"unit_paired": True, "paired": False}, "host_unpaired"),  # the unit has K, this host does not
    ],
    ids=["both", "unit-has-no-key", "unit-reset-host-keeps-key", "host-lost-key"],
)
def test_the_state_comes_from_both_halves(tmp_path: Path, kw: dict[str, Any], state: str) -> None:
    view = _state(tmp_path, **kw)
    assert view["state"] == state and view["tick"] is (state == "paired")
    assert view["unit_paired"] is kw["unit_paired"] and view["host_has_key"] is (kw["paired"] and kw["unit_paired"])  # a key the unit denies is dropped (lane pairfollow)


def test_a_robot_that_is_offline_is_unknown_not_unpaired_and_not_ticked(tmp_path: Path) -> None:
    backend, _units = build(tmp_path, paired=True)  # the Den stand-in is offline by default
    view = _get(backend, PAIRING, DEN)
    assert view["state"] == "unknown" and view["tick"] is False and view["button"] == ""
    assert view["status"] == "Robot is offline" and view["line"] == "Robot is offline"


def test_the_words_say_what_to_do(tmp_path: Path) -> None:
    unit = _state(tmp_path / "a", unit_paired=False, paired=False)
    assert unit["button"] == "Pair now" and "not paired" in unit["line"] and "Pair now" in unit["line"] and unit["status"] == "Not paired"
    host = _state(tmp_path / "b", unit_paired=True, paired=False)
    assert host["button"] == "Pair now" and "does not have" in host["line"] and "\n" not in host["line"]
    both = _state(tmp_path / "c")
    assert both["button"] == "" and both["status"] == "Paired" and both["line"] == ""
    assert "Look at the robot's screen. Type the six digits shown there, then press Approve." == both["digits"]


def test_the_words_are_spoken_in_spanish_too(tmp_path: Path) -> None:
    backend, _units = build(tmp_path, unit_paired=False)
    status, _, body = backend.route_get(PAIRING.format(KITCHEN), "es", True)
    es = json.loads(body)
    assert status == 200 and es["button"] != "Pair now" and es["digits"] != _get(backend, PAIRING)["digits"] and es["state"] == "unit_unpaired"


def test_firmware_that_leaves_paired_out_is_asked_for_a_challenge(tmp_path: Path) -> None:
    unpaired = _state(tmp_path / "a", sealed=True, unit_reports_paired=False, unit_paired=False, paired=False)
    assert unpaired["state"] == "unit_unpaired"  # seal_challenge answered not_paired
    paired = _state(tmp_path / "b", sealed=True, unit_reports_paired=False)
    assert paired["state"] == "paired"
    backend, units = build(tmp_path / "c", sealed=True, unit_reports_paired=False, unit_paired=False)
    assert _get(backend, PAIRING)["state"] == "unit_unpaired"
    assert any(name.endswith("seal_challenge") for name, _ in units[KITCHEN].calls)


def test_the_key_itself_is_never_in_the_answer(tmp_path: Path) -> None:
    backend, units = build(tmp_path)
    raw = backend.route_get(PAIRING.format(KITCHEN), "en", True)[2].decode()
    assert units[KITCHEN].host_k.hex() not in raw and "link_key" not in raw


def test_the_state_helper_works_without_a_pairing_store() -> None:
    extras = UnitExtras(lambda *a, **k: {"ok": True, "paired": True})
    assert extras.pairing_state("x")["state"] == "host_unpaired"


# ---- the Away tab ----


def test_away_tab_unit_unpaired_shows_the_pair_first_line_and_no_key_field(tmp_path: Path) -> None:
    backend, _units = build(tmp_path, sealed=True, unit_paired=False, paired=False, travel={"peer_saved": True, "peer": HOST_ADDR}, host_tailnet=lambda: HOST_ADDR)
    view = _get(backend, TRAVEL)
    assert view["sealed_key"] is True and view["sealed_paired"] is False
    assert view["away"]["sealed_unpaired"] and view["away"]["sealed_note"] == ""
    assert view["pairing"]["state"] == "unit_unpaired" and view["pairing"]["button"] == "Pair now"
    status, payload = _post(backend, "/api/stackchan/unit/{}/travel-seal", {"key": KEY})
    assert status == 400 and "pair" in payload["error"].lower()  # nothing is sent


def test_away_tab_with_an_old_host_record_and_an_unpaired_unit_does_not_offer_the_key_field(tmp_path: Path) -> None:
    backend, units = build(tmp_path, sealed=True, unit_paired=False, paired=True)
    view = _get(backend, TRAVEL)
    assert view["sealed_paired"] is False and view["pairing"]["state"] == "unit_unpaired"
    assert units[KITCHEN].sealed_received == 0


def test_away_tab_paired_shows_the_key_field(tmp_path: Path) -> None:
    backend, _units = build(tmp_path, sealed=True, travel={"peer_saved": True, "peer": HOST_ADDR}, host_tailnet=lambda: HOST_ADDR)
    view = _get(backend, TRAVEL)
    assert view["sealed_paired"] is True and view["away"]["sealed_note"] and view["away"]["sealed_unpaired"] == ""
    assert view["pairing"]["state"] == "paired" and view["pairing"]["button"] == ""
    assert _post(backend, "/api/stackchan/unit/{}/travel-seal", {"key": KEY})[0] == 200


def test_away_tab_host_unpaired_says_why_and_offers_pair_now(tmp_path: Path) -> None:
    backend, _units = build(tmp_path, sealed=True, unit_paired=True, paired=False)
    view = _get(backend, TRAVEL)
    assert view["sealed_paired"] is False and view["away"]["sealed_unpaired"]
    assert view["pairing"]["state"] == "host_unpaired" and "does not have" in view["pairing"]["line"]


def test_away_tab_that_cannot_take_a_sealed_key_keeps_its_plain_notes(tmp_path: Path) -> None:
    backend, _units = build(tmp_path, link_secure=False)
    view = _get(backend, TRAVEL)
    assert view["sealed_key"] is False and view["sealed_paired"] is False and view["away"]["key_off"]


# ---- Pair now, then the six digits ----


def test_pair_now_asks_the_unit_to_start_and_says_what_to_do(tmp_path: Path) -> None:
    backend, units = build(tmp_path, unit_paired=False, paired=False)
    status, payload = _post(backend, START)
    assert status == 200 and payload["ok"] is True
    assert payload["message"] == "Look at the robot's screen. Type the six digits shown there, then press Approve."
    assert units[KITCHEN].pair_started == 1 and ("self.link.pair", {}) in units[KITCHEN].calls  # the unit uses its saved server address


def test_pair_now_needs_the_owners_side_of_the_page(tmp_path: Path) -> None:
    backend, units = build(tmp_path, unit_paired=False, paired=False)
    assert _post(backend, START, access=TOKEN_ACCESS)[0] == 403
    assert units[KITCHEN].pair_started == 0


def test_the_digits_finish_the_pairing_and_the_page_reads_a_tick(tmp_path: Path) -> None:
    backend, units = build(tmp_path, unit_paired=False, paired=False)
    backend.pair_exchange = SimExchange(units)
    assert _get(backend, PAIRING)["tick"] is False
    assert _post(backend, START)[0] == 200
    assert json.loads(backend.route_get(WAITING, "en", True)[2]) == {"waiting": [KITCHEN]}
    status, payload = _post(backend, ENTRY, {"device_id": KITCHEN, "code": "000000"})
    assert status == 400 and "did not match" in payload["error"]  # the existing plain message
    assert _get(backend, PAIRING)["tick"] is False
    status, payload = _post(backend, ENTRY, {"device_id": KITCHEN, "code": SimExchange.DIGITS})
    assert status == 200 and payload["ok"] is True
    after = _get(backend, PAIRING)
    assert after["state"] == "paired" and after["tick"] is True and after["button"] == ""


def test_pair_now_after_a_unit_reset_with_an_old_host_record_ends_in_a_tick(tmp_path: Path) -> None:
    backend, units = build(tmp_path, unit_paired=False, paired=True, sealed=True)
    backend.pair_exchange = SimExchange(units)
    assert _get(backend, TRAVEL)["sealed_paired"] is False
    _post(backend, START)
    _post(backend, ENTRY, {"device_id": KITCHEN, "code": SimExchange.DIGITS})
    view = _get(backend, TRAVEL)
    assert view["sealed_paired"] is True and view["pairing"]["tick"] is True


def test_an_old_unit_that_does_not_know_the_pair_tool_is_told_to_update(tmp_path: Path) -> None:
    backend, units = build(tmp_path, unit_paired=False, paired=False)
    units[KITCHEN].link_pair_tool = False
    status, payload = _post(backend, START)
    assert status == 400 and "firmware" in payload["error"] and "Update" in payload["error"]


def test_a_locked_unit_and_a_unit_that_already_holds_a_key_get_plain_words(tmp_path: Path) -> None:
    backend, units = build(tmp_path / "a", unit_paired=False, paired=False)
    units[KITCHEN].link_pair_error = "the unit is locked: unlock it first"
    status, payload = _post(backend, START)
    assert status == 400 and "locked" in payload["error"] and "Unlock" in payload["error"]
    host, _units = build(tmp_path / "b", unit_paired=True, paired=False)
    status, payload = _post(host, START)
    assert status == 400 and "already" in payload["error"] and "Forget pairing" in payload["error"]


def test_pair_now_on_an_offline_robot_says_to_check_it_is_on(tmp_path: Path) -> None:
    backend, _units = build(tmp_path)
    status, payload = _post(backend, START, unit=DEN)
    assert status == 400 and "not connected" in payload["error"]


# ---- the page script: one place for the truth ----


def test_the_tick_reads_the_pairing_state_not_the_record() -> None:
    src = shell_js()
    start = src[src.index("function startState(") : src.index("function ringEl(")]
    flat = start.replace(" ", "")
    assert "UNITS.length>0" not in start and "ps&&ps.state==='paired'" in flat
    assert "ps:id=>api(unitPath(id,'pairing'))" in src.replace(" ", "")


def test_the_three_places_share_one_pair_now_box() -> None:
    src = shell_js()
    assert src.count("function pairNowBox(") == 1
    assert "pairStep(" not in NETWORK_JS  # digit pairing is retired: the Away tab's step 0 is a lock that says adopt first
    assert "pairNowBox(" in WIZARD_JS and WIZARD_JS.count("function pairStep(") == 1
    assert "pairWizard(" in src[src.index("function startCard(") : src.index("let BRAINSET")]  # Get started opens the pairing wizard
    assert "pairNowBox(" in src[src.index("'network/pair':") : src.index("'control/lock'")]  # the Network pairing page
    box = src[src.index("function pairNowBox(") : src.index("function pairNowBox(") + 5000]
    assert "pair-start" in box and "/api/stackchan/pairings/code-entry" in box and "inputmode:'numeric'" in box and "maxlength:6" in box


def test_no_em_dash_in_the_new_words() -> None:
    assert "\u2014" not in shell_js()


# ---- drawn by Chrome ----


def _chrome(url: str, profile: Path) -> str:
    cmd = [CHROME or "", "--headless=new", "--disable-gpu", "--hide-scrollbars", f"--user-data-dir={profile}", "--window-size=1100,1500", "--virtual-time-budget=9000", "--dump-dom", url]
    return subprocess.run(cmd, check=True, capture_output=True, text=True, timeout=120).stdout


def _dom(tmp_path: Path, tail: str, **kw: Any) -> str:
    backend, units = build(tmp_path, **kw)
    backend.pair_exchange = SimExchange(units)
    server = SettingsServer(backend, "127.0.0.1", 0)
    server.start()
    try:
        return _chrome(f"http://127.0.0.1:{server.port}/settings{tail}", tmp_path / "profile")
    finally:
        server.stop()


def _page(dom: str) -> str:
    return re.sub(r"<script[\s\S]*?</script>", "", dom)


def _pair_step(page: str) -> str:
    """The Get started row named Pair your robot, as drawn."""
    match = re.search(r'<(?:div|button)[^>]*class="step[^"]*"[^>]*>(?:(?!</(?:div|button)>)[\s\S])*?Pair your robot[\s\S]*?</(?:div|button)>(?:<p[^>]*>[\s\S]*?</p>)?', page)
    assert match is not None, "no Get started row named Pair your robot"
    return match.group(0)


@needs_chrome
def test_chrome_old_token_record_does_not_tick_and_shows_pair_now(tmp_path: Path) -> None:
    page = _page(_dom(tmp_path, "", unit_paired=False, paired=False))
    step = _pair_step(page)
    assert "step done" not in step and "Pair now" in step


@needs_chrome
def test_chrome_a_paired_unit_with_the_host_key_ticks(tmp_path: Path) -> None:
    page = _page(_dom(tmp_path, "", unit_paired=True, paired=True))
    assert "step done" in _pair_step(page) and "Pair now" not in _pair_step(page)


@needs_chrome
def test_chrome_host_unpaired_shows_pair_now_and_one_line(tmp_path: Path) -> None:
    page = _page(_dom(tmp_path, "", unit_paired=True, paired=False))
    step = _pair_step(page)
    assert "step done" not in step and "Pair now" in step and "does not have" in step


@needs_chrome
def test_chrome_an_offline_robot_shows_no_tick_and_says_so(tmp_path: Path) -> None:
    page = _page(_dom(tmp_path, f"?unit={DEN}", den_online=False))
    step = _pair_step(page)
    assert "step done" not in step and "Robot is offline" in step and "Pair now" not in step


@needs_chrome
def test_chrome_the_network_pair_row_follows_the_same_state(tmp_path: Path) -> None:
    unpaired = _page(_dom(tmp_path / "a", "#network", unit_paired=False, paired=False))
    assert "Not paired" in unpaired
    paired = _page(_dom(tmp_path / "b", "#network"))
    assert "Not paired" not in paired and ">Paired<" in paired


@needs_chrome
def test_chrome_the_network_pair_page_offers_pair_now(tmp_path: Path) -> None:
    page = _page(_dom(tmp_path, "#network/pair", unit_paired=False, paired=False))
    assert "Pair now" in page and "not paired" in page


@needs_chrome
def test_chrome_the_away_tab_has_no_key_field_on_its_card_whatever_the_pairing(tmp_path: Path) -> None:
    """The key field and the pair-first screen are in the Away wizard (tests/test_away_wizard.py); the tab itself only shows the card."""
    page = _page(_dom(tmp_path, "#more/network-away", sealed=True, link_secure=False, unit_paired=False, paired=False, travel={"peer_saved": True, "peer": HOST_ADDR}))
    assert "Not set up" in page and "Send to robot" not in page and 'type="password"' not in page
    ok = _page(_dom(tmp_path / "ok", "#more/network-away", sealed=True, link_secure=False, travel={"peer_saved": True, "peer": HOST_ADDR}))
    assert "Not set up" in ok and "Send to robot" not in ok and 'type="password"' not in ok


# ---- the Family and safety card, back in the new navigation ----


def test_family_is_a_row_of_the_system_advanced_page_because_control_is_full() -> None:
    assert len(FRONT["control"]["rows"]) <= 7 and "family" not in FRONT["control"]["rows"]
    assert all(len(f["rows"]) <= 7 for f in FRONT.values() if not f.get("grouped"))
    src = shell_js()
    assert re.search(r"\{id:'family',page:'system',at:'advanced',label:'Family'", src)
    assert "T('Family')" in src


def test_the_family_route_resolves_to_a_page_that_exists() -> None:
    assert resolve_route("system", "family") == {"page": "system", "detail": "family", "tab": "", "url": ""}
    assert "'system/family':" in shell_js()


def test_the_family_card_is_one_builder_shared_by_the_old_home_and_the_new_page() -> None:
    from maipai_body.settings_ui_family import JS_FAMILY

    assert JS_FAMILY.count("async function famCards(") == 1
    assert "famCards(" in shell_js()[shell_js().index("'system/family':") :]


@needs_chrome
def test_chrome_the_family_page_draws_the_card(tmp_path: Path) -> None:
    page = _page(_dom(tmp_path, "#system/family"))
    assert "Family and safety" in page and "Microphone" in page and "Lock" in page and "no history" in page.lower()


@needs_chrome
def test_chrome_advanced_lists_the_family_row(tmp_path: Path) -> None:
    page = _page(_dom(tmp_path, "#system/advanced"))
    assert ">Family<" in page
