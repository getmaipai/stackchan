# ruff: noqa: E501
"""The dashboard language (the language of the settings screen itself, not the robot's): a dropdown at the foot of the left navigation with a flag and the
language's own name, every supported language listed, machine drafts tagged, the choice kept per browser with the host default as the fallback, and a switch
that needs no reload. The language list is host/maipai_body/dashboard_languages.py; the picker is settings_ui_p_dashlang.py."""

from __future__ import annotations

import json
import re
import shutil
import subprocess
from pathlib import Path
from typing import Any

import pytest

from maipai_bot_host import dashboard_languages as dl
from maipai_bot_host import shell_style
from maipai_bot_host import i18n, i18n_dash, i18n_tier1
from maipai_body import settings_ui_p_home
from tests import engine_js

pick = engine_js.module("dashlang")
from maipai_bot_host.settings_server import SettingsServer
from maipai_body.settings_sim import DEN, KITCHEN, build
from maipai_body.settings_ui_table import LANGUAGE_HINT, js as shell_js

CHROME = shutil.which("google-chrome") or shutil.which("chromium") or next((p for p in ("/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",) if Path(p).exists()), None)
needs_chrome = pytest.mark.skipif(CHROME is None, reason="Chrome is not installed")
needs_node = pytest.mark.skipif(shutil.which("node") is None, reason="node is not installed")
NEW_WORDS = ("Home", "Who it is", "How it sounds", "How it acts", "Dashboard language", "Draft", "Type the six digits shown on the robot.", "About {n} minutes left.", "Less than 2 minutes left.", "Less than a minute left.", LANGUAGE_HINT)
REGIONAL = range(0x1F1E6, 0x1F1FF + 1)


def _entries() -> dict[str, dict[str, Any]]:
    return {e["code"]: e for e in dl.entries()}


# ---- the list ----


def test_every_supported_language_is_listed_once_in_the_catalog_order() -> None:
    assert [e["code"] for e in dl.entries()] == list(i18n.ALL_LANGUAGES)
    assert len(dl.entries()) == 13


@pytest.mark.parametrize("code", i18n.ALL_LANGUAGES)
def test_each_language_has_a_flag_and_its_own_name(code: str) -> None:
    entry = _entries()[code]
    assert len(entry["flag"]) == 2 and all(ord(c) in REGIONAL for c in entry["flag"]), f"{code}: the flag must be two regional indicator letters (an emoji flag, no picture file)"
    assert entry["native"].strip() and entry["native"][0].isupper()
    if code != "en":
        assert entry["native"] != "English"
    assert entry["label"] == f"{entry['flag']} {entry['native']}"  # never a flag alone
    if code in i18n_tier1.NATIVE:
        assert entry["native"] == i18n_tier1.NATIVE[code]


def test_the_six_languages_are_named_in_their_own_words() -> None:
    names = {c: e["native"] for c, e in _entries().items()}
    assert [names[c] for c in i18n.SUPPORTED] == ["English", "Español", "Français", "Deutsch", "Português", "Italiano"]


@pytest.mark.parametrize("code", i18n.ALL_LANGUAGES)
def test_each_language_has_its_dashboard_strings_or_is_marked_as_a_draft(code: str) -> None:
    entry = _entries()[code]
    assert entry["draft"] is (code in i18n_tier1.CODES)  # the tier 1 loader says which ones no native speaker has read
    words = i18n.catalog(code)
    keys = set(i18n_dash.EN)
    assert all(words.get(k, "").strip() for k in keys), f"{code}: dashboard words are missing"
    if not entry["draft"]:
        own = i18n_dash.CATALOGS[code]
        assert keys <= set(own), f"{code}: a language that is not a draft needs every dashboard word in i18n_dash.py, missing {sorted(keys - set(own))[:3]}"
    for word in NEW_WORDS:
        assert word in words and words[word].strip(), f"{code}: no translation for {word!r}"
        if code != "en" and word not in ("Home",):
            assert words[word] != i18n.CATALOG["en"][word] or len(word) <= 5, f"{code}: {word!r} is still English"


def test_the_nav_label_home_is_one_key_in_every_language() -> None:
    assert shell_style.HOME_LABEL == "Home" and shell_style.NAV[0][1] is shell_style.HOME_LABEL
    for code in i18n.ALL_LANGUAGES:
        assert i18n.CATALOG[code][shell_style.HOME_LABEL].strip(), code
    for code in ("es", "fr", "de", "pt", "it"):
        assert i18n.CATALOG[code]["Home"] != "Home", code


def test_machine_drafts_are_the_seven_tier_one_languages() -> None:
    assert sorted(c for c, e in _entries().items() if e["draft"]) == sorted(i18n_tier1.CODES)


# ---- the picker in the page script ----


def test_the_picker_keeps_the_choice_in_the_browser_with_a_try_and_the_host_default_as_the_fallback() -> None:
    js = pick.JS
    assert "localStorage.getItem('dashlang')" in js and "localStorage.setItem('dashlang'" in js
    for call in ("getItem", "setItem"):
        assert re.search(r"try\{[^}]*%s[^}]*\}catch" % call, js), call
    assert "function dashLangChoice(" in js and "function parseStrings(" in js and "async function setDashLang(" in js


def test_the_picker_needs_no_network_and_no_picture_file_and_is_named_for_assistive_tech() -> None:
    assert "http" not in pick.JS and "<img" not in pick.JS and "src:" not in pick.JS
    assert "T('Dashboard language')" in pick.JS and "aria-haspopup" in pick.JS and "role:'listbox'" in pick.JS and "role:'option'" in pick.JS
    assert "T('Draft')" in pick.JS and "d.native" in pick.JS and "d.flag" in pick.JS


def test_the_page_changes_language_without_a_reload_by_loading_the_string_table() -> None:
    js = shell_js()
    from maipai_bot_host.settings_ui import kit

    assert "let S=" in kit.PAGE and "S=t;" in pick.JS
    body = pick.JS[pick.JS.index("async function setDashLang(") :]
    assert "fetch('/settings?lang='" in body or "'/settings?lang='" in body
    assert "location.reload" not in body and "location.href" not in body
    assert "relang()" in body
    relang = js[js.index("function relang(") : js.index("/* pages */")]  # the engine draws the chrome again; the bot's hook redraws its selector and its old panels
    assert "shell()" in relang and "render()" in relang and "HOOKS.relang()" in relang
    from maipai_body import settings_ui_unit

    assert "relang:()=>{" in settings_ui_unit.JS and "drawPick()" in settings_ui_unit.JS[settings_ui_unit.JS.index("relang:()=>{") :]
    assert "let LANG" in js


def test_the_picker_sits_in_the_left_nav_above_the_sponsor_line_and_on_the_home_page_for_a_phone() -> None:
    js = shell_js()
    side = js[js.index("const side=h('nav'") : js.index("const bottom=h('nav'")]
    assert side.index("dashLangPicker(") < side.index("sponsorLine()") and "Support this project" in js
    assert "dashLangPicker(" in settings_ui_p_home.JS
    from maipai_bot_host import shell_style

    # the phone layout of the picker is part of the one shared left column now (shell_style), not a style of the picker module
    assert "@media (max-width:760px)" in shell_style.CSS and ".dlw" in shell_style.CSS


# ---- the helpers, run in node ----


def _fn(name: str) -> str:
    start = pick.JS.index(f"function {name}(")
    return pick.JS[start : pick.JS.index("\n", start)]


@needs_node
def test_a_stored_language_wins_when_it_is_supported_otherwise_the_host_default_applies() -> None:
    codes = json.dumps(list(i18n.ALL_LANGUAGES))
    cases = [("es", "en"), ("nl", "en"), ("xx", "de"), (None, "fr"), ("", "pt"), ("ES", "en"), ("es", "xx")]
    out = subprocess.run(["node", "-e", f"{_fn('dashLangChoice')};const c={codes};console.log(JSON.stringify({json.dumps(cases)}.map(a=>dashLangChoice(a[0],a[1],c))))"], capture_output=True, text=True, check=True).stdout
    assert json.loads(out) == ["es", "nl", "de", "fr", "pt", "en", "es"]


@needs_node
def test_the_string_table_is_read_from_the_page_the_host_serves_for_that_language() -> None:
    from maipai_body.settings_page import render_page

    html = render_page("es").decode()
    code = f"{_fn('parseStrings')};const html=require('fs').readFileSync(0,'utf8');const t=parseStrings(html);console.log(JSON.stringify({{n:Object.keys(t).length,home:t['Home'],lang:t['settings.lang.es']}}))"
    out = json.loads(subprocess.run(["node", "-e", code], input=html, capture_output=True, text=True, check=True).stdout)
    assert out["n"] > 1000 and out["home"] == i18n.CATALOG["es"]["Home"] and out["lang"] == "Español"


@needs_node
def test_a_page_without_a_string_table_gives_null_so_the_old_language_stays() -> None:
    out = subprocess.run(["node", "-e", f"{_fn('parseStrings')};console.log(JSON.stringify([parseStrings('<html>no table</html>'),parseStrings('')]))"], capture_output=True, text=True, check=True).stdout
    assert json.loads(out) == [None, None]


# ---- drawn by Chrome ----


def _dom(tmp_path: Path, tail: str, *, size: str = "1100,900") -> str:
    backend, _units = build(tmp_path / "data", den_online=True, batteries={KITCHEN: 82, DEN: 41})
    server = SettingsServer(backend, "127.0.0.1", 0)
    server.start()
    try:
        cmd = [CHROME or "", "--headless=new", "--disable-gpu", "--hide-scrollbars", f"--user-data-dir={tmp_path / 'profile'}", f"--window-size={size}", "--virtual-time-budget=9000", "--dump-dom", f"http://127.0.0.1:{server.port}/settings{tail}"]
        return subprocess.run(cmd, check=True, capture_output=True, text=True, timeout=120).stdout
    finally:
        server.stop()


def _page(dom: str) -> str:
    return re.sub(r"<script[\s\S]*?</script>", "", dom)


@needs_chrome
def test_chrome_the_foot_of_the_nav_shows_the_flag_and_the_name_of_the_current_language(tmp_path: Path) -> None:
    page = _page(_dom(tmp_path, "#home"))
    side = re.search(r'<nav class="side"[\s\S]*?</nav>', page).group(0)
    button = re.search(r'<button[^>]*class="dl[ "][^>]*>[\s\S]*?</button>', side).group(0)
    assert "English" in button and "\U0001F1FA\U0001F1F8" in button and 'aria-label="Dashboard language' in button
    assert side.index('class="dl') < side.index("Support this project")


@needs_chrome
def test_chrome_the_list_holds_every_language_with_a_flag_its_own_name_and_a_draft_tag_on_seven(tmp_path: Path) -> None:
    page = _page(_dom(tmp_path, "#home"))
    side = re.search(r'<nav class="side"[\s\S]*?</nav>', page).group(0)
    options = re.findall(r'<(?:button|li|div)[^>]*role="option"[^>]*>[\s\S]*?</(?:button|li|div)>', side)
    assert len(options) == 13
    names = [re.sub(r"<[^>]+>", " ", o) for o in options]
    for entry in dl.entries():
        row = next(n for n in names if entry["native"] in n)
        assert entry["flag"] in row, entry["code"]
        assert (" Draft" in row) is entry["draft"], entry["code"]
    assert sum(" Draft" in n for n in names) == 7


@needs_chrome
def test_chrome_a_spanish_host_shows_spanish_and_the_picker_says_español(tmp_path: Path) -> None:
    page = _page(_dom(tmp_path, "?lang=es#home"))
    side = re.search(r'<nav class="side"[\s\S]*?</nav>', page).group(0)
    assert f">{i18n.CATALOG['es']['Home']}</a>" in side and "General</a>" not in side
    button = re.search(r'<button[^>]*class="dl[ "][^>]*>[\s\S]*?</button>', side).group(0)
    assert "Español" in button and "\U0001F1EA\U0001F1F8" in button


@needs_chrome
def test_chrome_on_a_phone_the_compact_control_sits_at_the_top_of_the_home_page(tmp_path: Path) -> None:
    page = _page(_dom(tmp_path, "#home", size="390,900"))
    top = re.search(r'<[a-z]+[^>]*class="dltop"[\s\S]*?class="dl[ "][\s\S]*?</button>', page)
    assert top and "English" in top.group(0)
    assert page.index('class="dltop"') < page.index('class="hero')


# ---- switched in Chrome ----


def _served(tmp_path: Path):
    backend, units = build(tmp_path / "data", den_online=True, batteries={KITCHEN: 82, DEN: 41})
    server = SettingsServer(backend, "127.0.0.1", 0)
    server.start()
    return server, units


def _nav_home(page: Any) -> str:
    return page.text(".side .nv a[data-nav=home]")


@needs_chrome
def test_chrome_picking_a_language_changes_the_screen_at_once_without_a_reload_and_is_kept(tmp_path: Path) -> None:
    from tests.chrome_cdp import ChromePage

    server, _units = _served(tmp_path)
    try:
        url = f"http://127.0.0.1:{server.port}/settings/home"
        with ChromePage(tmp_path / "profile") as page:
            page.goto(url)
            page.wait_for("document.querySelector('.hero .hn')")
            assert _nav_home(page) == "Home"
            page.eval("window.__same_page=42")
            page.click(".side .dl")
            page.wait_for("!document.querySelector('.side .dlm').hidden")
            page.click(".side .dlm button[lang=es]")
            page.wait_for("document.querySelector('.side .nv a[data-nav=home]').textContent==='%s'" % i18n.CATALOG["es"]["Home"])
            assert page.eval("window.__same_page") == 42  # the page did not reload
            page.wait_for("document.querySelector('#view .hero .hn')&&document.querySelector('#view').dataset.home==='ready'")  # the page draws the robots again after the words change
            assert page.eval("localStorage.getItem('dashlang')") == "es" and page.eval("document.documentElement.lang") == "es"
            assert "Español" in page.text(".side .dl") and page.text(".hero .hn") == "Kitchen"  # the robots stay, the words change
            assert i18n.CATALOG["es"]["Get started"] in page.text("main")
            page.goto(url)  # a new visit in the same browser starts in the chosen language, the host says English
            page.wait_for("document.querySelector('.hero .hn')")
            assert _nav_home(page) == i18n.CATALOG["es"]["Home"]
    finally:
        server.stop()


@needs_chrome
def test_chrome_the_choice_of_the_browser_beats_the_host_and_an_unknown_choice_falls_back_to_the_host(tmp_path: Path) -> None:
    from tests.chrome_cdp import ChromePage

    server, _units = _served(tmp_path)
    try:
        base = f"http://127.0.0.1:{server.port}/settings"
        with ChromePage(tmp_path / "profile") as page:
            page.goto(base + "?lang=de#home")  # no choice yet: the host's language
            page.wait_for("document.querySelector('.hero .hn')")
            assert _nav_home(page) == i18n.CATALOG["de"]["Home"] and "Deutsch" in page.text(".side .dl")
            page.eval("localStorage.setItem('dashlang','fr')")
            page.goto(base + "?lang=de#home")
            page.wait_for("document.querySelector('.hero .hn')")
            assert _nav_home(page) == i18n.CATALOG["fr"]["Home"]  # this browser's choice wins
            page.eval("localStorage.setItem('dashlang','xx')")
            page.goto(base + "?lang=de#home")
            page.wait_for("document.querySelector('.hero .hn')")
            assert _nav_home(page) == i18n.CATALOG["de"]["Home"]  # not a language we have: the host's
    finally:
        server.stop()


@needs_chrome
def test_chrome_a_browser_that_refuses_localstorage_still_shows_the_page_and_switches(tmp_path: Path) -> None:
    from tests.chrome_cdp import ChromePage

    server, _units = _served(tmp_path)
    try:
        blocked = "Object.defineProperty(window,'localStorage',{get(){throw new Error('storage is blocked')}})"
        with ChromePage(tmp_path / "profile", before=blocked) as page:
            page.goto(f"http://127.0.0.1:{server.port}/settings/home")
            page.wait_for("document.querySelector('.hero .hn')")
            page.click(".side .dl")
            page.click(".side .dlm button[lang=it]")
            page.wait_for("document.querySelector('.side .nv a[data-nav=home]').textContent==='%s'" % i18n.CATALOG["it"]["Home"])
    finally:
        server.stop()


@needs_chrome
def test_chrome_the_tier_one_picker_row_has_the_draft_tag_and_a_switch_to_it_loads_its_strings(tmp_path: Path) -> None:
    from tests.chrome_cdp import ChromePage

    server, _units = _served(tmp_path)
    try:
        with ChromePage(tmp_path / "profile") as page:
            page.goto(f"http://127.0.0.1:{server.port}/settings/personalize")
            page.wait_for("document.querySelector('.gt')")
            page.click(".side .dl")
            assert "Draft" in page.text(".side .dlm button[lang=nl]") and "Draft" not in page.text(".side .dlm button[lang=es]")
            page.click(".side .dlm button[lang=nl]")
            page.wait_for("document.querySelector('.gt').textContent==='%s'" % i18n.CATALOG["nl"]["Who it is"])
            assert page.text("h1.lt") == i18n.CATALOG["nl"]["Personalize"]  # the page that was open is drawn again in the new language
    finally:
        server.stop()
