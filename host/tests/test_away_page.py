# ruff: noqa: E501
"""The Away from home tab of the Network page shows one status card and one button, with the rest behind Details; the wizard is tested in test_away_wizard.py. The server block still has the steps, the live lines and the sealed words (settings_ui_p_network.py, unit_extras.travel_view).

The server side (the ``away`` block of the travel view) is tested against the settings stand-in; the page itself is drawn by headless Chrome
when this machine has it (the tests skip otherwise)."""

from __future__ import annotations

import json
import re
import shutil
import subprocess
from pathlib import Path
from typing import Any

import pytest

from maipai_bot_host.settings_server import SettingsServer
from maipai_body.settings_sim import KITCHEN, build
from maipai_body.settings_ui_p_network import JS
from maipai_body.settings_ui_shell import BANNED

GET = "/api/stackchan/unit/{}/travel"
KEY = "tskey-auth-FAKETESTKEY0000000000"
HOST_ADDR = "100.101.102.103"
CHROME = shutil.which("google-chrome") or shutil.which("chromium") or next((p for p in ("/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",) if Path(p).exists()), None)

NO_KEY: dict[str, Any] = {}
KEY_SAVED = {"key_saved": True, "enabled": True, "state": "idle"}
JOINED = {"joined": True, "key_saved": False, "enabled": True, "state": "connected", "ip": "100.101.12.8", "ready": True, "route": "private", "peer": HOST_ADDR, "peer_saved": True}


def _view(tmp_path: Path, travel: dict[str, Any], *, secure: bool = False, lang: str = "en", found: str | None = HOST_ADDR) -> dict[str, Any]:
    backend, _units = build(tmp_path, link_secure=secure, travel=travel, host_tailnet=lambda: found)
    status, _, body = backend.route_get(GET.format(KITCHEN), lang, True)
    assert status == 200
    return json.loads(body)


def _away(tmp_path: Path, travel: dict[str, Any], **kw: Any) -> dict[str, Any]:
    return _view(tmp_path, travel, **kw)["away"]


def _line(away: dict[str, Any], label_part: str) -> str:
    for row in away["live"]:
        if label_part.lower() in row["label"].lower():
            return row["value"]
    raise AssertionError(f"no live line with {label_part!r}: {away['live']}")


# ---- the steps are always there ----


@pytest.mark.parametrize("travel", [NO_KEY, KEY_SAVED, JOINED], ids=["no-key", "key-saved", "joined"])
def test_the_three_steps_are_always_there(tmp_path: Path, travel: dict[str, Any]) -> None:
    away = _away(tmp_path, travel, secure=False)
    assert [s["title"] for s in away["steps"]] == ["1. Get a key", "2. Home address", "3. On the robot"]
    one = away["steps"][0]
    assert one["button"] == "Get a key" and one["link"] == "https://login.tailscale.com/admin/settings/keys"
    text = " ".join(one["lines"]).lower()
    for needed in ("one-time", "ephemeral", "tag:robot"):
        assert needed in text, needed


def test_step_three_says_what_to_do_on_the_robot(tmp_path: Path) -> None:
    three = _away(tmp_path, NO_KEY)["steps"][2]
    text = " ".join(three["lines"])
    assert "On the robot, swipe up and tap the Wi-Fi tile, then Change Wi-Fi to open setup" in text
    assert "stackchan-XXXX" in text and "six-digit code is on the robot's screen" in text
    assert "Travel key (optional)" in text and "Home hub's private address (optional)" in text
    assert text.rstrip().endswith("then press Save.")


def test_step_two_fills_in_the_hosts_own_address_or_says_there_is_none(tmp_path: Path) -> None:
    view = _view(tmp_path, NO_KEY)
    assert view["host_tailnet_address"] == HOST_ADDR
    assert HOST_ADDR in view["away"]["steps"][1]["lines"][0]
    none = _view(tmp_path / "none", NO_KEY, found=None)
    assert none["host_tailnet_address"] == ""
    assert "no Tailscale address" in none["away"]["steps"][1]["lines"][0]


def test_the_steps_are_spoken_in_the_page_language(tmp_path: Path) -> None:
    en, es = _away(tmp_path / "en", NO_KEY), _away(tmp_path / "es", NO_KEY, lang="es")
    assert es["steps"][0]["title"] != en["steps"][0]["title"] and es["waiting"] != en["waiting"]
    assert "Travel key (optional)" in " ".join(es["steps"][2]["lines"])  # the robot's own field names stay as the robot shows them


# ---- no dead switch ----


def test_the_switch_needs_a_saved_key(tmp_path: Path) -> None:
    waiting = _away(tmp_path / "a", NO_KEY)
    assert waiting["can_switch"] is False and waiting["waiting"] == "Waiting for the key on the robot."
    assert _away(tmp_path / "b", KEY_SAVED)["can_switch"] is True
    assert _away(tmp_path / "c", JOINED)["can_switch"] is True
    assert _away(tmp_path / "d", {"peer_saved": True, "peer": HOST_ADDR})["can_switch"] is False  # an address alone is not a key


# ---- live status ----


def test_live_status_in_plain_words(tmp_path: Path) -> None:
    none = _away(tmp_path / "a", NO_KEY)
    assert _line(none, "key") == "No" and _line(none, "joined") == "No" and _line(none, "address") == "None yet"
    assert _line(none, "route") == "Your home network"
    saved = _away(tmp_path / "b", KEY_SAVED)
    assert _line(saved, "key") == "Yes" and _line(saved, "joined") == "No"
    joined = _away(tmp_path / "c", JOINED)
    assert _line(joined, "joined") == "Yes" and _line(joined, "address") == "100.101.12.8"
    assert _line(joined, "route") == "Your private network"
    assert "erased" in _line(joined, "key")  # the robot drops the key once it has joined


# ---- the key field ----


def test_the_key_notes_show_only_on_a_plain_link(tmp_path: Path) -> None:
    plain = _away(tmp_path / "a", NO_KEY, secure=False)
    assert plain["key_off"] == [
        "This robot talks to your host over a link that is not encrypted yet, so the key is not sent from here. Use step 3 on the robot instead.",
        "The encrypted link is off in the robot's default image; turning it on needs a firmware update.",
    ]
    secure = _away(tmp_path / "b", NO_KEY, secure=True)
    assert secure["key_off"] == []
    assert _view(tmp_path / "c", NO_KEY, secure=True)["key_ok"] is True


def test_the_server_still_refuses_a_key_on_a_plain_link(tmp_path: Path) -> None:
    backend, units = build(tmp_path, link_secure=False)
    status = backend.route_post(GET.format(KITCHEN), {"lang": "en", "key": KEY}, True)[0]
    assert status == 400 and units[KITCHEN].travel["key_saved"] is False


def test_the_view_never_carries_a_key(tmp_path: Path) -> None:
    view = _view(tmp_path, {"key": KEY, "key_saved": True})
    assert KEY not in json.dumps(view)


# ---- words ----


def test_the_server_words_are_short_plain_and_clean(tmp_path: Path) -> None:
    for lang in ("en", "es"):
        away = _away(tmp_path / lang, JOINED, secure=True, lang=lang)
        labels = [s["title"] for s in away["steps"]] + [away["steps"][0]["button"], away["live_title"]] + [r["label"] for r in away["live"]]
        for label in labels:
            assert 1 <= len(re.findall(r"[\w'-]+", label)) <= 4, label
        everything = json.dumps(away, ensure_ascii=False)
        assert "\u2014" not in everything
        for sentence in re.split(r"(?<=[.!?])\s+", " ".join(sum((s["lines"] for s in away["steps"]), []) + away["key_off"] + [away["waiting"]])):
            assert len(sentence.split()) <= 30, sentence
    en = json.dumps(_away(tmp_path / "x", NO_KEY, lang="en")["steps"])
    for bad in BANNED:
        if bad != "firmware":
            assert not re.search(rf"\b{bad}\b", en, re.I), bad


# ---- the page script ----


def _away_js() -> str:
    """The whole Away section of the Network module: the picture, the card, the wizard and the tab."""
    start = JS.index("/* A small drawing")
    return JS[start : JS.index("NETTAB.away=awayTab")]


def test_the_page_script_is_wired_to_the_server_block() -> None:
    js = _away_js()
    assert "d.away" in js and "TS_LINK" in js and "setInterval" in js
    assert "isConnected" in js and "clearInterval" in js  # the refresh stops when the page is left
    assert re.search(r"\b10000\b", js)
    assert "T('ra.refresh')" in js


def test_the_password_field_and_the_switch_sit_behind_their_checks() -> None:
    js = _away_js()
    assert js.count("type:'password'") == 1 and js.count("swRow(") == 1
    flat = js.replace(" ", "")
    # the key field is built only after the early return for a unit that cannot take the key from the page
    assert flat.index("if(!canSend(d)){") < flat.index("type:'password'")
    assert "canSend=d=>!!((d.sealed_key&&d.sealed_paired)||d.key_ok)" in flat  # the field shows on an encrypted link or when the unit can take a sealed key
    # the switch is built only inside the gate: a unit with no key gets the locked row instead
    assert re.search(r"gate\(\(d\.away\|\|\{\}\)\.can_switch\?null:lockFor\('key'.*?swRow\(", js.replace("\n", ""), re.S)


def test_the_page_draws_a_small_setup_page_picture_without_a_file() -> None:
    js = _away_js()
    assert "setupPic" in js and "<svg" not in js.replace("setupPic", "")  # built in JavaScript, not pasted markup
    assert "aria-label" in js and "Save" in js
    assert not re.search(r"(\.png|\.jpg|\.svg|<img)", js)
    assert "\u2014" not in js


# ---- drawn by Chrome ----

def _dom(tmp_path: Path, travel: dict[str, Any], *, secure: bool, flip: dict[str, Any] | None = None, budget: int = 7000, sealed: bool = False, paired: bool = True) -> str:
    backend, units = build(tmp_path, link_secure=secure, travel=travel, host_tailnet=lambda: HOST_ADDR, sealed=sealed, paired=paired)
    if flip:
        unit, real, count = units[KITCHEN], units[KITCHEN].handle, {"n": 0}

        def handle(name: str, args: dict[str, Any]) -> dict[str, Any]:
            if name == "self.tailnet.status":
                count["n"] += 1
                if count["n"] >= 2:
                    unit.travel.update(flip)
            return real(name, args)

        unit.handle = handle  # type: ignore[method-assign]
    server = SettingsServer(backend, "127.0.0.1", 0)
    server.start()
    try:
        cmd = [CHROME or "", "--headless=new", "--disable-gpu", "--hide-scrollbars", "--window-size=1100,1400", f"--virtual-time-budget={budget}", "--dump-dom", f"http://127.0.0.1:{server.port}/settings#more/network-away"]
        out = subprocess.run(cmd, check=True, capture_output=True, text=True, timeout=90)
        return out.stdout
    finally:
        server.stop()


@pytest.mark.skipif(CHROME is None, reason="Chrome is not installed")
def test_chrome_no_key_saved_shows_the_card_and_locks_but_no_switch_or_key_field(tmp_path: Path) -> None:
    dom = _dom(tmp_path, NO_KEY, secure=False)
    for text in ("Not set up", "Set up", "Needs a key on the robot first.", "Details", "Turn on", "Forget key", HOST_ADDR, "not encrypted yet"):
        assert text in dom, text
    assert 'role="switch"' not in dom and 'type="password"' not in dom  # the switch is a locked row, the key field lives in the wizard
    assert 'class="r lk"' in dom and 'data-needs="key"' in dom
    page = re.sub(r"<script[\s\S]*?</script>", "", dom)  # the script and its word table hold every phrase whether it is shown or not
    for gone in ("1. Get a key", "Save address", "Waiting for the key on the robot."):
        assert gone not in page, gone


@pytest.mark.skipif(CHROME is None, reason="Chrome is not installed")
def test_chrome_key_saved_and_joined_shows_the_switch_and_live_status(tmp_path: Path) -> None:
    dom = _dom(tmp_path, JOINED, secure=False)
    assert 'role="switch"' in dom and "100.101.12.8" in dom and "Your private network" in dom
    assert "Edit" in dom and "Turn off" in dom and 'data-needs="key"' not in dom and 'type="password"' not in dom


@pytest.mark.skipif(CHROME is None, reason="Chrome is not installed")
def test_chrome_encrypted_link_has_no_not_encrypted_note_and_no_field_on_the_card(tmp_path: Path) -> None:
    dom = _dom(tmp_path, NO_KEY, secure=True)
    assert 'type="password"' not in dom and "not encrypted yet" not in dom and 'role="switch"' not in dom  # the key field is in the wizard, tested in test_away_wizard.py


@pytest.mark.skipif(CHROME is None, reason="Chrome is not installed")
def test_chrome_the_page_refreshes_itself_every_ten_seconds(tmp_path: Path) -> None:
    dom = _dom(tmp_path, NO_KEY, secure=False, flip=JOINED, budget=16000)
    assert "100.101.12.8" in dom and 'role="switch"' in dom and 'data-needs="key"' not in dom


# ---- the sealed key (wire shape v1): the field shows only when the unit says sealed_key ----

SEALED_PHRASE = "Send to robot"
UNPAIRED = "Pair this host with the robot once, then the key can be sent from here."


def _sealed_view(tmp_path: Path, *, sealed: bool = True, paired: bool = True, secure: bool = False, lang: str = "en") -> dict[str, Any]:
    backend, _units = build(tmp_path, link_secure=secure, sealed=sealed, paired=paired, host_tailnet=lambda: HOST_ADDR)
    status, _, body = backend.route_get(GET.format(KITCHEN), lang, True)
    assert status == 200
    return json.loads(body)


def test_the_view_has_the_sealed_fields_only_for_a_unit_that_says_so(tmp_path: Path) -> None:
    on = _sealed_view(tmp_path / "a")
    assert on["sealed_key"] is True and on["sealed_paired"] is True
    assert on["away"]["send_sealed"] == SEALED_PHRASE and on["away"]["sealed_unpaired"] == "" and on["away"]["sealed_note"]
    off = _sealed_view(tmp_path / "b", sealed=False)
    assert off["sealed_key"] is False and off["sealed_paired"] is False
    assert off["away"]["sealed_note"] == "" and off["away"]["sealed_unpaired"] == ""


def test_unsupported_units_keep_the_steps_page_as_it_was(tmp_path: Path) -> None:
    plain = _sealed_view(tmp_path / "a", sealed=False, secure=False)
    assert len(plain["away"]["key_off"]) == 2
    secure = _sealed_view(tmp_path / "b", sealed=False, secure=True)
    assert secure["away"]["key_off"] == [] and secure["key_ok"] is True


def test_a_sealed_unit_does_not_show_the_not_encrypted_notes(tmp_path: Path) -> None:
    view = _sealed_view(tmp_path)
    assert view["away"]["key_off"] == [] and view["key_ok"] is False


def test_an_unpaired_host_sees_the_plain_sentence(tmp_path: Path) -> None:
    view = _sealed_view(tmp_path, paired=False)
    assert view["sealed_paired"] is False and view["away"]["sealed_unpaired"] == UNPAIRED


def test_the_sealed_words_are_spanish_too(tmp_path: Path) -> None:
    away = _sealed_view(tmp_path, lang="es")["away"]
    assert away["send_sealed"] == "Enviar al robot" and away["sealed_note"]
    es = _sealed_view(tmp_path / "u", paired=False, lang="es")["away"]["sealed_unpaired"]
    assert es and es != UNPAIRED


def test_the_sealed_labels_and_lines_are_short_and_clean(tmp_path: Path) -> None:
    for lang in ("en", "es"):
        for paired in (True, False):
            away = _sealed_view(tmp_path / f"{lang}{paired}", paired=paired, lang=lang)["away"]
            assert 1 <= len(away["send_sealed"].split()) <= 4
            for line in (away["sealed_note"], away["sealed_unpaired"]):
                assert "\u2014" not in line and len(line.split()) <= 30


def test_a_sealed_send_through_the_page_route_reaches_the_unit_once(tmp_path: Path) -> None:
    backend, units = build(tmp_path, sealed=True, link_secure=False, host_tailnet=lambda: HOST_ADDR)
    status, payload = backend.route_post(GET.format(KITCHEN).replace("/travel", "/travel-seal"), {"lang": "en", "key": KEY}, True)
    assert status == 200 and payload["message"] in {"Key stored on the robot", "Joined"}
    assert units[KITCHEN].sealed_received == 1 and KEY not in json.dumps(payload)
    assert units[KITCHEN].travel["peer"] == HOST_ADDR  # the host's found address went along because none was saved


def test_the_sealed_unit_errors_reach_the_page_as_plain_sentences(tmp_path: Path) -> None:
    backend, units = build(tmp_path, sealed=True, link_secure=False)
    units[KITCHEN].seal_error = {"seal_challenge": "locked"}
    status, payload = backend.route_post(GET.format(KITCHEN).replace("/travel", "/travel-seal"), {"lang": "en", "key": KEY}, True)
    assert status == 400 and payload["error"] == "The robot is locked. Unlock it, then send the key again."
    units[KITCHEN].seal_error = {"set_sealed": "expired"}
    status, payload = backend.route_post(GET.format(KITCHEN).replace("/travel", "/travel-seal"), {"lang": "en", "key": KEY}, True)
    assert status == 400 and "too long" in payload["error"] and KEY not in json.dumps(payload)


def test_an_old_unit_through_the_route_says_update_the_firmware(tmp_path: Path) -> None:
    backend, _units = build(tmp_path, sealed=False, link_secure=False)
    status, payload = backend.route_post(GET.format(KITCHEN).replace("/travel", "/travel-seal"), {"lang": "en", "key": KEY}, True)
    assert status == 400 and "firmware" in payload["error"] and "Unknown tool" not in payload["error"]


def test_the_page_script_sends_the_sealed_route_and_clears_the_field_first() -> None:
    js = _away_js()
    flat = js.replace(" ", "").replace("\n", "")
    assert "sealed?'travel-seal':'travel'" in flat
    assert "a.send_sealed" in js
    # the field is emptied before the request is made, on every outcome
    assert flat.index("inp.value=''") < flat.index("awaitapi(unitPath(id,sealed?")
    assert "removeAttribute('value')" in js
    assert js.count("type:'password'") == 1


def test_the_sealed_field_is_built_only_inside_its_check() -> None:
    js = _away_js()
    assert re.search(r"sealed=!!\(d\.sealed_key&&d\.sealed_paired\)", js)
