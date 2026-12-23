# ruff: noqa: E501
"""Home is a dashboard of all robots (settings_ui_p_home.py): the selected robot is a hero card (a live face in its style and color, name, online dot, battery,
version, the Get started ring while it is incomplete, quick actions), the other robots are small cards (face thumbnail, name, dot, battery) and one Add a robot
card. The stand-in (settings_sim) has two robots online with their own names, batteries and faces. The wiring is checked in the page script; the drawing is
checked by headless Chrome (those tests skip when this machine has no Chrome)."""

from __future__ import annotations

import json
import re
import shutil
import subprocess
from pathlib import Path
from typing import Any

import pytest

from maipai_body import settings_ui_p_home as home
from maipai_bot_host import shell_style
from maipai_body import settings_ui_table as shell
from maipai_bot_host.settings_server import SettingsServer
from maipai_body.settings_sim import DEN, KITCHEN, build
from tests.wizard_kit import NoUsb

CHROME = shutil.which("google-chrome") or shutil.which("chromium") or next((p for p in ("/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",) if Path(p).exists()), None)
needs_chrome = pytest.mark.skipif(CHROME is None, reason="Chrome is not installed")
SOURCE = shell.js()
TWO = {"den_online": True, "batteries": {KITCHEN: 82, DEN: 41}}


def _overview(backend: Any, unit: str) -> dict[str, Any]:
    status, _, body = backend.route_get(f"/api/stackchan/unit/{unit}/overview", "en", True)
    assert status == 200
    return json.loads(body)


# ---- the stand-in ----


def test_the_stand_in_has_two_online_robots_with_their_own_names_batteries(tmp_path: Path) -> None:
    backend, _units = build(tmp_path, **TWO)
    units = json.loads(backend.route_get("/api/stackchan/settings", "en", True)[2])["units"]
    assert [(u["name"], u["online"]) for u in units] == [("Kitchen", True), ("Den", True)]
    assert _overview(backend, KITCHEN)["battery"] == {"percent": 82, "charging": True}
    assert _overview(backend, DEN)["battery"] == {"percent": 41, "charging": False}


def test_the_default_stand_in_is_unchanged_den_offline_and_the_old_battery(tmp_path: Path) -> None:
    backend, _units = build(tmp_path)
    units = json.loads(backend.route_get("/api/stackchan/settings", "en", True)[2])["units"]
    assert [(u["name"], u["online"]) for u in units] == [("Kitchen", True), ("Den", False)]
    assert _overview(backend, KITCHEN)["battery"] == {"percent": 78, "charging": True}


# ---- the wiring in the page script ----


def test_home_is_one_nav_label_one_route_and_its_page_builds_the_hero_and_the_cards() -> None:
    assert shell.FRONT["home"]["title"] is shell_style.HOME_LABEL and shell.PAGES[0] == "home"
    assert "home:v=>homePage(v)" in SOURCE and "Object.assign(PAGE2," in SOURCE and "async function homePage(" in home.JS
    for name in ("heroCard", "robotCard", "faceThumb"):
        assert f"function {name}(" in home.JS, name
    assert "general:" not in SOURCE.split("const PAGE2=")[1].split("};")[0]


def test_the_hero_has_the_face_canvas_the_progress_ring_and_three_quick_actions_that_exist() -> None:
    body = home.JS[home.JS.index("function heroCard(") : home.JS.index("function robotCard(")]
    assert "faceThumb(u,c.v,480,!!u.online,c.fv&&c.fv.look)" in body and "ringEl(st.got,st.total)" in body and "st.left.length" in body
    assert "new Face(" in home.JS[home.JS.index("function faceThumb(") : home.JS.index("function statusLine(")]
    actions = home.ACTIONS
    assert [a["to"] for a in actions] == ["network/wifi", "control/remote", "personalize"]
    pages = set(shell.PAGES)
    for action in actions:
        path = action["to"].split(":")[0]
        assert path.split("/")[0] in pages
        assert path in SOURCE or path in pages
    assert re.search(r"DETAIL\['control/remote'\]|'control/remote'\s*:", SOURCE) and re.search(r"'network/wifi'\s*:", SOURCE)


def test_a_small_card_selects_its_robot_and_there_is_no_add_card_since_usb_first() -> None:
    card = home.JS[home.JS.index("function robotCard(") : home.JS.index("/* battery and face of a robot")]
    assert "pick(u.device_id)" in card and "faceThumb(" in card and "u.online" in card
    assert "addCard" not in home.JS and "T('Add a robot')" not in home.JS  # a second robot appears as an unadopted card when its cable is plugged in (settings_ui_p_usb.py)


def test_an_offline_robot_gets_a_static_face_and_the_hero_face_is_live_only_when_online() -> None:
    thumb = home.JS[home.JS.index("function faceThumb(") : home.JS.index("function statusLine(")]
    assert "live:!!live" in thumb and "if(!live)f.drawOnce()" in thumb  # a still face unless the caller asks for a live one
    assert "faceThumb(u,c.v,480,!!u.online,c.fv&&c.fv.look)" in home.JS  # the hero is live only when the robot is online
    assert "faceThumb(u,info.vals,240,false,info.look)" in home.JS  # a small card is always still


def test_home_adds_one_read_the_found_units_and_otherwise_the_overview_and_face_data_the_page_already_has() -> None:
    # the one extra read is the Mini AI chip's percent while an update downloads (settings_ui_p_home.miniChipEl); it never runs otherwise
    assert "fetch(" not in home.JS and re.findall(r"""['"](/api/[^'"]*)""", home.JS) == ["/api/stackchan/brain/mini-ai", "/api/stackchan/pairings/found"]  # tests/test_home_rules.py covers it
    assert "unitPath(u.device_id,'overview')" in home.JS and "faceView(u.device_id)" in home.JS


def test_the_get_started_list_sits_under_the_hero_and_goes_away_when_it_is_done() -> None:
    page = home.JS[home.JS.index("async function homePage(") :]
    assert page.index("heroCard(") < page.rindex("startCard(") and "if(st.left.length)add(v,startCard(st))" in page
    assert "usbPanel(false)" in page and "others.length" in page  # with one robot it is just the hero (and a quiet plug-in line once Get started is done)


def test_the_layout_is_calm_a_hero_over_a_wrapping_row_of_small_cards_and_stacks_on_a_phone() -> None:
    css = home.CSS
    assert ".hero{" in css and ".rcs{" in css and "flex-wrap:wrap" in css
    assert "@media(max-width:760px)" in css.replace(" ", "")
    assert "min-height:44px" in css  # a card is a big tap target


# ---- drawn by Chrome ----


def _dom(tmp_path: Path, tail: str, *, size: str = "1100,900", one: bool = False, **kw: Any) -> str:
    backend, _units = build(tmp_path / "data", **{**TWO, **kw})
    if one:
        backend.devices = lambda: {KITCHEN: {}}
    backend.install_service = NoUsb()  # a robot on this computer's USB cable must not change a page test
    server = SettingsServer(backend, "127.0.0.1", 0)
    server.start()
    try:
        cmd = [CHROME or "", "--headless=new", "--disable-gpu", "--hide-scrollbars", f"--user-data-dir={tmp_path / 'profile'}", f"--window-size={size}", "--virtual-time-budget=9000", "--dump-dom", f"http://127.0.0.1:{server.port}/settings{tail}"]
        return subprocess.run(cmd, check=True, capture_output=True, text=True, timeout=120).stdout
    finally:
        server.stop()


def _page(dom: str) -> str:
    return re.sub(r"<script[\s\S]*?</script>", "", dom)


def _hero(page: str) -> str:
    return re.search(r'<div class="hero[\s\S]*?(?=<section class="grp"|<div class="rcs"|<p class="foot2"|<div class="foot2")', page).group(0)


@needs_chrome
def test_chrome_the_selected_robot_is_the_hero_and_the_other_is_a_small_card(tmp_path: Path) -> None:
    page = _page(_dom(tmp_path, "#home"))
    hero = _hero(page)
    assert "Kitchen" in hero and "Online" in hero and "82%" in hero and "<canvas" in hero and "Version" in hero
    for label in ("Wi-Fi", "Remote control", "Personalize"):
        assert f">{label}<" in hero, label
    cards = re.findall(r'<button[^>]*class="rc"[\s\S]*?</button>', page)
    assert len(cards) == 1 and "Den" in cards[0] and "41%" in cards[0] and "<canvas" in cards[0] and "Kitchen" not in cards[0]
    assert "Add a robot" not in page  # no dashed card since USB first: the next robot shows as an unadopted card by itself


@needs_chrome
def test_chrome_choosing_the_other_robot_makes_it_the_hero(tmp_path: Path) -> None:
    page = _page(_dom(tmp_path, "?unit=" + DEN.replace(":", "%3A") + "#home"))
    hero = _hero(page)
    assert "Den" in hero and "41%" in hero and "Kitchen" not in hero
    cards = re.findall(r'<button[^>]*class="rc"[\s\S]*?</button>', page)
    assert len(cards) == 1 and "Kitchen" in cards[0] and "82%" in cards[0]


@needs_chrome
def test_chrome_an_offline_robot_shows_offline_and_still_has_a_face(tmp_path: Path) -> None:
    page = _page(_dom(tmp_path, "#home", den_online=False))
    card = re.findall(r'<button[^>]*class="rc"[\s\S]*?</button>', page)[0]
    assert "Den" in card and "Offline" in card and "<canvas" in card


@needs_chrome
def test_chrome_with_one_robot_home_is_just_the_hero(tmp_path: Path) -> None:
    page = _page(_dom(tmp_path, "#home", one=True))
    assert "Kitchen" in _hero(page) and 'class="rcs"' not in page and "Add a robot" not in page


@needs_chrome
def test_chrome_on_a_phone_the_hero_comes_first_and_the_five_pages_are_in_the_bottom_bar(tmp_path: Path) -> None:
    page = _page(_dom(tmp_path, "#home", size="390,900"))
    assert page.index('class="hero') < page.index('class="rcs"') and page.count('data-nav="') >= 10
    assert 'class="bottom"' in page


@needs_chrome
def test_chrome_the_old_general_address_lands_on_home(tmp_path: Path) -> None:
    dom = _dom(tmp_path, "#general")
    assert 'data-nav="home" aria-current="page"' in dom and "Kitchen" in _hero(_page(dom))


# ---- tapped in Chrome ----


@needs_chrome
def test_chrome_tapping_a_small_card_selects_that_robot_and_it_becomes_the_hero(tmp_path: Path) -> None:
    from tests.chrome_cdp import ChromePage

    backend, _units = build(tmp_path / "data", **TWO)
    backend.install_service = NoUsb()  # a robot on this computer's USB cable must not change a page test
    server = SettingsServer(backend, "127.0.0.1", 0)
    server.start()
    try:
        with ChromePage(tmp_path / "profile") as page:
            page.goto(f"http://127.0.0.1:{server.port}/settings/home")
            page.wait_for("document.querySelector('.hero .hn')&&document.querySelector('.rc:not(.add)')")
            assert page.text(".hero .hn") == "Kitchen"
            page.click(".rc:not(.add)")
            page.wait_for("document.querySelector('.hero .hn').textContent==='Den'&&document.querySelector('#view').dataset.home==='ready'")  # the small cards are drawn last
            assert "41%" in page.text(".hero")
            assert page.text(".rc:not(.add) .rn") == "Kitchen" and "82%" in page.text(".rc:not(.add)")
            assert page.text("#pick") .startswith("Den")  # the robot selector in the left column follows
            page.click(".rc:not(.add)")  # and back
            page.wait_for("document.querySelector('.hero .hn').textContent==='Kitchen'&&document.querySelector('#view').dataset.home==='ready'")
    finally:
        server.stop()


@needs_chrome
def test_chrome_there_is_no_add_card_and_a_quick_action_opens_its_page(tmp_path: Path) -> None:
    from tests.chrome_cdp import ChromePage

    backend, _units = build(tmp_path / "data", **TWO)
    backend.install_service = NoUsb()  # a robot on this computer's USB cable must not change a page test
    server = SettingsServer(backend, "127.0.0.1", 0)
    server.start()
    try:
        with ChromePage(tmp_path / "profile") as page:
            base = f"http://127.0.0.1:{server.port}/settings"
            page.goto(base + "#home")
            page.wait_for("document.querySelector('.qa')")
            assert page.eval("document.querySelectorAll('.rc.add').length") == 0
            page.wait_for("document.querySelector('.qa')")
            page.eval("[...document.querySelectorAll('.qa')].find(b=>b.textContent.includes('Remote')).click()")
            page.wait_for("location.pathname==='/settings/control/remote'")
            page.goto(base + "#home")
            page.wait_for("document.querySelector('.qa')")
            page.eval("[...document.querySelectorAll('.qa')].find(b=>b.textContent.includes('Wi-Fi')).click()")
            page.wait_for("location.pathname==='/settings/network/wifi'")
    finally:
        server.stop()


@needs_chrome
def test_chrome_personalize_is_three_groups_with_the_moved_rows_and_ai_holds_the_brain(tmp_path: Path) -> None:
    backend, _units = build(tmp_path / "data", **TWO)
    backend.install_service = NoUsb()  # a robot on this computer's USB cable must not change a page test
    server = SettingsServer(backend, "127.0.0.1", 0)
    server.start()
    try:
        base = f"http://127.0.0.1:{server.port}/settings"
        dom = _page(_chrome_dom(base + "#personalize", tmp_path / "p1"))
        titles = re.findall(r'<h2 class="gt">([^<]*)</h2>', dom)
        assert titles == ["Who it is", "How it sounds", "How it acts"]
        groups = [re.sub(r"\s*\|[|\s]*", "|", re.sub(r"<[^>]+>", "|", g)) for g in re.findall(r'<div class="rows">([\s\S]*?)</div></section>', dom)]
        assert len(groups) == 3
        for word in ("Start from", "Name", "Face", "How it talks"):
            assert f"|{word}|" in groups[0], word
        for word in ("Voice", "Volume", "Language"):
            assert f"|{word}|" in groups[1], word
        for word in ("Screen brightness", "Captions", "React to music", "Quiet"):
            assert f"|{word}|" in groups[2], word
        acts = re.search(r'<div class="rows">([\s\S]*?)</div></section>', dom.split("How it acts")[1])
        row = re.search(r"React to music[\s\S]{0,900}", acts.group(0) if acts else "")
        assert row and 'aria-checked="false"' in row.group(0), "React to music is off until the person turns it on"
        assert "Off keeps the robot still when it hears talking or room noise." in dom
        assert "What the robot speaks and shows. Not this screen&#39;s language." in dom or "What the robot speaks and shows. Not this screen's language." in dom
        ai = _page(_chrome_dom(base + "#ai", tmp_path / "p2"))
        assert "The way it talks is under Personalize." in ai
        general = _page(_chrome_dom(base + "#general", tmp_path / "p3"))
        assert "Language" not in general and "Quiet" not in general and "Volume" not in general
    finally:
        server.stop()


def _chrome_dom(url: str, profile: Path) -> str:
    cmd = [CHROME or "", "--headless=new", "--disable-gpu", "--hide-scrollbars", f"--user-data-dir={profile}", "--window-size=1100,1300", "--virtual-time-budget=9000", "--dump-dom", url]
    return subprocess.run(cmd, check=True, capture_output=True, text=True, timeout=120).stdout


@needs_chrome
@pytest.mark.parametrize(
    ("query", "label", "path"),
    [("brain", "AI", "AI"), ("quiet", "Quiet", "Personalize"), ("volume", "Volume", "Personalize"), ("brightness", "Screen brightness", "Personalize"), ("captions", "Captions", "Personalize"), ("music", "React to music", "Personalize"), ("language", "Language", "Personalize"), ("language", "Dashboard language", "Home"), ("general", "Home", "Home")],
)
def test_chrome_search_finds_each_moved_setting_on_its_new_page(tmp_path: Path, query: str, label: str, path: str) -> None:
    page = _page(_dom(tmp_path, f"?q={query}#home"))
    hits = re.search(r'<div id="hits"[\s\S]*?(?=<div id="view")', page)
    assert hits, "the search results did not draw"
    rows = re.findall(r'<div class="rw">([\s\S]*?<div class="rh rpath">[^<]*</div>)</div>', hits.group(0))
    found = [r for r in rows if f">{label}<" in r]
    assert found, (label, [re.sub(r"<[^>]+>", "|", r)[:80] for r in rows])
    assert any(re.search(r'<div class="rh rpath">%s(?: &gt; [^<]*)?</div>' % path, r) for r in found), (label, path)
