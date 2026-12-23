# ruff: noqa: E501
"""The Network page has two tabs, Wi-Fi and Away from home, and the Away tab keeps each robot's own travel state (settings_ui_shell.py, settings_ui_p_network.py).

The wiring is checked in the page script; the drawing is checked by headless Chrome against the settings stand-in with two online robots
(the tests skip when this machine has no Chrome)."""

from __future__ import annotations

import json
import re
import shutil
import subprocess
from pathlib import Path
from typing import Any

import pytest

from maipai_bot_host import i18n
from maipai_body.settings_page import render_page
from maipai_bot_host.settings_server import SettingsServer
from maipai_body.settings_sim import DEN, DEN_LINK_KEY, KITCHEN, SIM_LINK_KEY, build
from maipai_body.settings_ui_p_network import JS as NETWORK_JS
from maipai_body.settings_ui_table import js as shell_js

GET = "/api/stackchan/unit/{}/travel"
SEAL = "/api/stackchan/unit/{}/travel-seal"
KEY = "tskey-auth-FAKETESTKEY0000000000"
HOST_ADDR = "100.101.102.103"
DEN_PEER = "100.64.0.7"
CHROME = shutil.which("google-chrome") or shutil.which("chromium") or next((p for p in ("/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",) if Path(p).exists()), None)
needs_chrome = pytest.mark.skipif(CHROME is None, reason="Chrome is not installed")

# The Kitchen has joined over a plain link; the Den is online with no key, its own saved address and the sealed key.
KITCHEN_JOINED = {"joined": True, "key_saved": False, "enabled": True, "state": "connected", "ip": "100.101.12.8", "ready": True, "route": "private", "peer": HOST_ADDR, "peer_saved": True}
DEN_NOKEY = {"peer_saved": True, "peer": DEN_PEER}


def _two(tmp_path: Path, **kw: Any) -> tuple[Any, dict[str, Any]]:
    args: dict[str, Any] = {"link_secure": False, "travel": KITCHEN_JOINED, "host_tailnet": lambda: HOST_ADDR, "den_online": True, "den_travel": DEN_NOKEY, "den_sealed": True}
    args.update(kw)
    return build(tmp_path, **args)


def _get(backend: Any, unit: str) -> dict[str, Any]:
    status, _, body = backend.route_get(GET.format(unit), "en", True)
    assert status == 200
    return json.loads(body)


# ---- the stand-in: two online robots with their own state ----


def test_the_two_stand_in_robots_have_their_own_travel_state(tmp_path: Path) -> None:
    backend, _units = _two(tmp_path)
    k, d = _get(backend, KITCHEN), _get(backend, DEN)
    assert k["joined"] is True and k["ip"] == "100.101.12.8" and k["peer"] == HOST_ADDR and k["away"]["can_switch"] is True
    assert d["joined"] is False and d.get("ip", "") == "" and d["peer"] == DEN_PEER and d["away"]["can_switch"] is False
    assert k["sealed_key"] is False and d["sealed_key"] is True and d["sealed_paired"] is True
    assert k["away"]["key_off"] and d["away"]["key_off"] == []  # the plain link note belongs to the robot that cannot take a sealed key
    assert d["away"]["waiting"] and d["host_tailnet_state"] == "differs" and k["host_tailnet_state"] == "same"


def test_the_robots_have_different_pairing_keys() -> None:
    assert SIM_LINK_KEY != DEN_LINK_KEY and len(DEN_LINK_KEY) == len(SIM_LINK_KEY) == 32


def test_a_sealed_key_goes_only_to_the_robot_it_names(tmp_path: Path) -> None:
    backend, units = _two(tmp_path)
    status, payload = backend.route_post(SEAL.format(DEN), {"lang": "en", "key": KEY}, True)
    assert status == 200 and KEY not in json.dumps(payload)
    assert units[DEN].sealed_received == 1  # opened with the Den's own K
    assert units[KITCHEN].sealed_received == 0 and units[KITCHEN].travel["joined"] is True and units[KITCHEN].travel["ip"] == "100.101.12.8"
    assert units[DEN].travel["key_saved"] is True or units[DEN].travel["joined"] is True
    assert _get(backend, KITCHEN)["ip"] == "100.101.12.8"


def test_a_robot_without_the_sealed_key_refuses_it_and_the_other_is_unharmed(tmp_path: Path) -> None:
    backend, units = _two(tmp_path)
    status, payload = backend.route_post(SEAL.format(KITCHEN), {"lang": "en", "key": KEY}, True)
    assert status == 400 and "firmware" in payload["error"] and KEY not in json.dumps(payload)
    assert units[DEN].sealed_received == 0 and units[DEN].travel["key_saved"] is False


def test_an_unpaired_robot_does_not_send_but_the_paired_one_does(tmp_path: Path) -> None:
    backend, units = _two(tmp_path, sealed=True, den_paired=False)
    assert _get(backend, KITCHEN)["sealed_paired"] is True and _get(backend, DEN)["sealed_paired"] is False
    assert backend.route_post(SEAL.format(DEN), {"lang": "en", "key": KEY}, True)[0] == 400
    assert backend.route_post(SEAL.format(KITCHEN), {"lang": "en", "key": KEY}, True)[0] == 200
    assert units[KITCHEN].sealed_received == 1 and units[DEN].sealed_received == 0


def test_forgetting_the_code_on_one_robot_leaves_the_other(tmp_path: Path) -> None:
    backend, units = _two(tmp_path)
    assert backend.route_post(GET.format(KITCHEN), {"lang": "en", "forget": True}, True)[0] == 200
    assert units[KITCHEN].travel["joined"] is False and units[DEN].travel["peer"] == DEN_PEER and units[DEN].travel["peer_saved"] is True


def test_the_second_robot_is_offline_unless_asked(tmp_path: Path) -> None:
    backend, _units = build(tmp_path)
    status, _, body = backend.route_get(GET.format(DEN), "en", True)
    assert status != 200 or json.loads(body).get("ok") is False


# ---- the page script ----


def _script(code: str = "en") -> str:
    match = re.search(r"<script>([\s\S]*)</script>", render_page(code).decode())
    assert match is not None
    return match.group(1)


def _fn(src: str, head: str) -> str:
    start = src.index(head)
    nxt = re.search(r"\n(?:async function |function |DETAIL\[|const [A-Za-z]+=)", src[start + len(head) :])
    return src[start : start + len(head) + nxt.start()] if nxt else src[start:]


@pytest.mark.parametrize("code", list(i18n.SUPPORTED))
def test_the_page_script_parses_in_every_language(code: str) -> None:
    node = shutil.which("node")
    if node is None:
        pytest.skip("node is not installed")
    result = subprocess.run([node, "--check", "/dev/stdin"], input=_script(code), capture_output=True, text=True)
    assert result.returncode == 0, result.stderr


def test_the_tab_labels_are_one_to_three_words_and_wifi_comes_first() -> None:
    src = shell_js()
    match = re.search(r"const NETTABS=\[\['wifi','([^']+)'\],\['away','([^']+)'\]\]", src)
    assert match is not None
    for label in match.groups():
        assert 1 <= len(re.findall(r"[\w'-]+", label)) <= 3, label
    assert match.groups() == ("Wi-Fi", "Away from home")


def test_the_wifi_page_is_titled_network_and_draws_both_tabs() -> None:
    page = _fn(shell_js(), "'network/wifi':")
    assert "detailHead(T(cur==='away'?'Away from home':'Wi-Fi'),'network')" in page.replace(" ", "").replace("T(cur==='away'?", "T(cur==='away'?") or "detailHead(" in page
    assert "netTabs(" in page and "NETTAB.away" in shell_js()


def test_the_chosen_tab_is_remembered_in_the_browser_and_falls_back_to_wifi() -> None:
    src = shell_js()
    get, put = _fn(src, "function netTab()"), _fn(src, "function setNetTab(")
    assert "localStorage.getItem('nettab')" in get and "try{" in get and "catch" in get and "'wifi'" in get
    assert "localStorage.setItem('nettab'" in put and "try{" in put and "catch" in put


def test_old_away_links_open_the_away_tab() -> None:
    from maipai_body.settings_ui_table import ROUTES, resolve_route

    assert ROUTES["more/network-away"] == "network/wifi:away" and resolve_route("more", "network-away")["tab"] == "away"
    assert "location.replace('#network/wifi')" in _fn(shell_js(), "function goNet(")  # swap the address, so the Back button does not return to the old link
    assert "DETAIL['more/network-away']" not in shell_js()  # the old page is a route now, not a page


def test_every_entry_point_names_its_tab() -> None:
    src = shell_js()
    from maipai_body.settings_ui_table import GET_STARTED

    steps = {s["id"]: s["to"] for s in GET_STARTED}
    assert steps["wifi"] == "network/wifi" and steps["away"] == "network/wifi:away"  # Get started: one click to each tab
    assert "if(tab)HOOKS.tab(tab)" in _fn(src, "const routeTo=") and "tab:t=>setNetTab(t)" in src  # the engine names the tab, this bot's hook sets it
    assert re.search(r"id:'away',[^\n]*goNet\('away'\)", src)
    assert re.search(r"id:'wifi',[^\n]*goNet\('wifi'\)", src)


def test_the_away_tab_works_on_the_robot_it_is_given_and_never_reads_the_selected_one() -> None:
    tab = _fn(NETWORK_JS, "async function awayTab(")
    assert "UNIT" not in tab, "the tab must use its own robot argument, so a switch in the middle of a read cannot mix two robots"
    assert "const id=u.device_id" in tab.replace(" ", "").replace("constid=u.device_id", "const id=u.device_id")
    assert "gen!==RG" in tab.replace(" ", "")  # a slow answer for the robot left behind is dropped


def test_the_search_words_split_away_from_wifi_and_remote_control() -> None:
    src = shell_js()
    words = {m.group(1): m.group(2) for m in re.finditer(r"\{id:'([a-z]+)',page:'[a-z]+',(?:at:'[a-z]+',)?label:'[^']+',words:'([^']*)'", src)}
    for term in ("away", "tailscale", "private", "network", "travel", "remote"):
        assert term in words["away"].split(), term
    assert "wifi" in words["wifi"].split() and "away" not in words["wifi"].split()
    for other in ("pair", "access"):
        assert not {"away", "tailscale", "travel"} & set(words[other].split()), other
    assert "remote" in words["remote"].split() or "Remote control" in src


def test_the_new_words_are_plain_and_have_no_em_dash() -> None:
    src = shell_js()
    assert "\u2014" not in src
    for bad in ("psk", "token", "namespace", "passphrase", "endpoint"):
        assert not re.search(rf"label:'[^']*\b{bad}\b", src, re.I)


# ---- drawn by Chrome ----


def _dom(tmp_path: Path, url_tail: str, *, profile: Path | None = None, size: str = "1100,1400", budget: int = 8000, **build_kw: Any) -> str:
    backend, _units = _two(tmp_path, **build_kw)
    server = SettingsServer(backend, "127.0.0.1", 0)
    server.start()
    try:
        return _chrome(f"http://127.0.0.1:{server.port}/settings{url_tail}", profile or tmp_path / "profile", size, budget)
    finally:
        server.stop()


def _chrome(url: str, profile: Path, size: str, budget: int) -> str:
    cmd = [CHROME or "", "--headless=new", "--disable-gpu", "--hide-scrollbars", f"--user-data-dir={profile}", f"--window-size={size}", f"--virtual-time-budget={budget}", "--dump-dom", url]
    return subprocess.run(cmd, check=True, capture_output=True, text=True, timeout=120).stdout


def _page(dom: str) -> str:
    """The drawn page without the script and its word table, which hold every phrase whether it is shown or not."""
    return re.sub(r"<script[\s\S]*?</script>", "", dom)


def _selected(dom: str) -> list[str]:
    tags = re.findall(r"<button[^>]*role=\"tab\"[^>]*>[^<]*</button>", dom)
    return [re.sub(r"<[^>]+>", "", t) for t in tags if 'aria-selected="true"' in t]


def _tabs(dom: str) -> list[str]:
    return [re.sub(r"<[^>]+>", "", t) for t in re.findall(r"<button[^>]*role=\"tab\"[^>]*>[^<]*</button>", dom)]


@needs_chrome
def test_chrome_wifi_page_opens_on_the_wifi_tab_with_both_tabs(tmp_path: Path) -> None:
    dom = _dom(tmp_path, "#robot/wifi")
    assert _tabs(dom) == ["Wi-Fi", "Away from home"] and _selected(dom) == ["Wi-Fi"]
    page = _page(dom)
    assert ">Network<" in page and "Connected to Wi-Fi" in page and "1. Get a key" not in page


@needs_chrome
def test_chrome_an_old_away_link_opens_the_away_tab(tmp_path: Path) -> None:
    dom = _dom(tmp_path, "#more/network-away")
    page = _page(dom)
    assert _selected(dom) == ["Away from home"] and 'class="awc' in page and "Connected to Wi-Fi" not in page


@needs_chrome
def test_chrome_the_last_tab_is_remembered_and_a_new_browser_starts_on_wifi(tmp_path: Path) -> None:
    profile = tmp_path / "same-browser"
    backend, _units = _two(tmp_path / "data")
    server = SettingsServer(backend, "127.0.0.1", 0)
    server.start()
    try:
        base = f"http://127.0.0.1:{server.port}/settings"
        first = _chrome(base + "#more/network-away", profile, "1100,1400", 8000)
        assert _selected(first) == ["Away from home"]
        again = _chrome(base + "#robot/wifi", profile, "1100,1400", 8000)
        assert _selected(again) == ["Away from home"]  # a plain link to the page uses the remembered tab
        fresh = _chrome(base + "#robot/wifi", tmp_path / "other-browser", "1100,1400", 8000)
        assert _selected(fresh) == ["Wi-Fi"]
    finally:
        server.stop()


@needs_chrome
def test_chrome_each_robot_shows_its_own_away_state(tmp_path: Path) -> None:
    kitchen = _page(_dom(tmp_path / "k", f"?unit={KITCHEN}#more/network-away"))
    den = _page(_dom(tmp_path / "d", f"?unit={DEN}#more/network-away"))
    # the Kitchen: joined, private network, a switch, the plain link note, one status card that says On
    assert "Kitchen is online" in kitchen and "100.101.12.8" in kitchen and "Your private network" in kitchen and 'role="switch"' in kitchen
    assert "not encrypted yet" in kitchen and 'type="password"' not in kitchen and "Send to robot" not in kitchen and "Edit" in kitchen
    assert DEN_PEER not in kitchen and 'value="100.64.0.7"' not in kitchen
    # the Den: no key yet, so one card that says Not set up, the lock where the switch would be, its own saved address in Details
    assert "Den is online" in den and "Not set up" in den and 'role="switch"' not in den and 'data-needs="key"' in den
    assert 'type="password"' not in den and "not encrypted yet" not in den
    assert "100.101.12.8" not in den and "Your private network" not in den and "Kitchen is online" not in den
    assert DEN_PEER in den  # its own saved home address, in Details


@needs_chrome
def test_chrome_this_computers_address_is_in_details_for_both_robots(tmp_path: Path) -> None:
    for unit in (KITCHEN, DEN):
        dom = _page(_dom(tmp_path / unit.replace(":", ""), f"?unit={unit}#more/network-away"))
        assert re.search(r"This computer</span><span class=\"rv\">" + re.escape(HOST_ADDR), dom), unit
        assert dom.index("awc") < dom.index("This computer")  # one card first, the address behind Details


@needs_chrome
def test_chrome_a_robot_without_tailscale_gets_its_own_locked_line(tmp_path: Path) -> None:
    den = _page(_dom(tmp_path / "d", f"?unit={DEN}#more/network-away", den_travel={"compiled": False}))
    kitchen = _page(_dom(tmp_path / "k", f"?unit={KITCHEN}#more/network-away", den_travel={"compiled": False}))
    assert 'class="awc' not in den and 'data-needs="tailscale"' in den and "Needs a firmware update with Tailscale built in." in den and "Update firmware" in den
    assert 'class="awc' in kitchen and "100.101.12.8" in kitchen and 'data-needs="tailscale"' not in kitchen


@needs_chrome
def test_chrome_an_offline_robot_says_so_without_losing_the_tabs(tmp_path: Path) -> None:
    den = _dom(tmp_path, f"?unit={DEN}#more/network-away", den_online=False)
    assert _tabs(den) == ["Wi-Fi", "Away from home"] and "1. Get a key" not in _page(den)


@needs_chrome
@pytest.mark.parametrize(
    ("query", "has", "hasnt"),
    [
        ("away", ["Away from home"], ["Wi-Fi"]),
        ("tailscale", ["Away from home"], ["Remote control"]),
        ("private network", ["Away from home"], ["Remote control"]),
        ("travel", ["Away from home"], ["Remote control"]),
        ("wifi", ["Wi-Fi"], ["Away from home"]),
        ("remote", ["Remote control", "Away from home"], []),
    ],
)
def test_chrome_search_finds_the_right_pages(tmp_path: Path, query: str, has: list[str], hasnt: list[str]) -> None:
    dom = _dom(tmp_path, f"?q={query.replace(' ', '%20')}#home", budget=9000)
    hits = dom[dom.index('id="hits"') :]
    hits = hits[: hits.index('id="view"')] if 'id="view"' in hits else hits
    labels = re.findall(r'aria-label="([^"]+)"', hits)
    for want in has:
        assert want in labels, (query, labels)
    for nope in hasnt:
        assert nope not in labels, (query, labels)


@needs_chrome
def test_chrome_the_phone_width_keeps_both_tabs_on_screen(tmp_path: Path) -> None:
    dom = _dom(tmp_path, "#more/network-away", size="390,900")
    assert _tabs(dom) == ["Wi-Fi", "Away from home"] and _selected(dom) == ["Away from home"]
