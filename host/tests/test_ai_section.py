# ruff: noqa: E501
"""AI is its own left-nav section (settings_ui_p_ai.py): Brain, Model and address, Speech, Interpreter and Language coach. The nav label is one constant, the old
routes redirect, the pointers between How it talks and AI run both ways, and the phone bar still fits six labels at 375 px."""

from __future__ import annotations

import json
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path

import pytest
from maipai_bot_host import i18n, shell_style
from maipai_bot_host.brain_page import PAGE as BRAIN_PAGE
from maipai_bot_host.dashboard_shell import ACTIVE, apply
from maipai_bot_host.settings_server import SettingsServer

from maipai_body import settings_ui_table as shell
from maipai_body.settings_sim import build

SOURCE = shell.js()
PAGES = ["home", "personalize", "ai", "network", "control", "system"]
CHROME = shutil.which("google-chrome") or shutil.which("chromium") or next((p for p in ("/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",) if Path(p).exists()), None)
needs_chrome = pytest.mark.skipif(CHROME is None, reason="Chrome is not installed")


# ---- the label is one constant ----


def test_the_nav_has_six_items_and_ai_is_one_constant_used_everywhere() -> None:
    assert [n[0] for n in shell_style.NAV] == PAGES and list(shell.FRONT) == PAGES
    assert shell_style.AI_LABEL == "AI"
    assert shell_style.NAV[2][1] is shell_style.AI_LABEL and shell.FRONT["ai"]["title"] is shell_style.AI_LABEL
    assert shell.PATHS["ai"] == [shell_style.AI_LABEL]
    assert shell_style.NAV[2][2] == "/settings/ai" and shell_style.NAV[2][3].startswith("M")  # an icon path of its own


def test_the_ai_label_has_a_word_in_every_language() -> None:
    assert shell_style.AI_LABEL in i18n.CATALOG["en"]
    for code in i18n.ALL_LANGUAGES:
        assert i18n.CATALOG[code].get(shell_style.AI_LABEL, "").strip(), code
    for code in ("es", "fr", "de", "pt", "it"):
        assert i18n.CATALOG[code][shell_style.AI_LABEL] != "AI" or code == "xx", code
    assert i18n.CATALOG["de"][shell_style.AI_LABEL] == "KI"


def test_every_nav_label_is_one_word_and_six_fit_the_phone_bar() -> None:
    assert all(len(n[1].split()) == 1 and len(n[1]) <= 11 for n in shell_style.NAV)
    html = shell_style.bottom_html("ai")
    assert html.count("<a ") == 6 and html.count("aria-current=page") == 1
    assert 6 * 56 + 8 <= 375


# ---- the rows ----


def test_ai_has_five_rows_with_the_brain_first_and_each_row_belongs_to_the_page() -> None:
    spec = shell.FRONT["ai"]
    assert spec["rows"] == ["brain", "model", "speech", "interpreter", "coach"]
    assert spec["controls"] == ["AI", "Model and address", "Speech", "Interpreter", "Language coach"]
    assert 1 <= len(spec["rows"]) <= 7 and len(spec["controls"]) == len(spec["rows"])
    for row in spec["rows"]:
        assert re.search(r"\{id:'%s',page:'ai'" % row, SOURCE), row


def test_brain_interpreter_and_the_coach_left_system_and_control() -> None:
    assert "brain" not in shell.FRONT["system"]["rows"] and "interpreter" not in shell.FRONT["control"]["rows"] and "coach" not in shell.FRONT["control"]["rows"]
    assert not re.search(r"\{id:'brain',page:'system'", SOURCE)
    assert not re.search(r"id:'(interpreter|coach)',page:'control'", SOURCE)
    assert shell.FRONT["control"]["rows"] == ["mic", "camera", "lock", "remote", "games"]


def test_the_brain_row_shows_the_route_and_the_model_row_opens_its_own_model_section() -> None:
    brain = re.search(r"\{id:'brain',page:'ai'.*?(?=\n \{id:|\nSET\.push|\n\];)", SOURCE, re.S)
    model = re.search(r"\{id:'model',page:'ai'.*?(?=\n \{id:|\nSET\.push|\n\];)", SOURCE, re.S)
    assert brain and model
    assert "location.href='/brain'" in brain.group(0) and "STOCKNAME()" in brain.group(0) and "T('Your own model')" in brain.group(0) and "T('MaiPai Home AI')" in brain.group(0)
    assert "c.x.b.route" in brain.group(0) or "route==='stock'" in brain.group(0)
    assert "AIP.sel='own'" in model.group(0) and "vrow(" in model.group(0) and "T('Not set')" in model.group(0)


def test_the_old_brain_address_sends_the_browser_to_the_ai_page() -> None:
    assert "location.replace('/settings/ai')" in BRAIN_PAGE and 'url=/settings/ai' in BRAIN_PAGE and "<title>Choose your AI</title>" in BRAIN_PAGE


def test_speech_has_its_own_page_that_reuses_the_voice_page() -> None:
    from maipai_body import settings_ui_p_ai as ai

    block = ai.JS[ai.JS.index("DETAIL['ai/speech']=") :]
    assert "nav('personalize','voice')" in block and "T('Voice and listening')" in block
    assert "T('Listening engine')" in block and "T('Speaking engine')" in block and "AIP.sel='own'" in block


def test_interpreter_and_the_language_coach_pages_live_under_ai() -> None:
    keys = set(re.findall(r"DETAIL\['([^']+)'\]\s*=", SOURCE))
    assert {"ai/speech", "ai/interpreter", "ai/language-coach", "ai/language-coach-cards", "ai/language-coach-lesson", "ai/language-coach-quiz"} <= keys
    assert not [k for k in keys if k.startswith("control/interpreter") or k.startswith("control/language-coach")]
    assert not re.search(r"nav\('control','(interpreter|language-coach[a-z-]*)'\)", SOURCE)
    assert re.search(r"detailHead\(T\('Interpreter'\),'ai'\)", SOURCE) and re.search(r"detailHead\(T\('Language coach'\),'ai'\)", SOURCE)


# ---- routes ----


@pytest.mark.parametrize(
    ("old", "page", "detail"),
    [
        ("system/brain", "ai", ""),
        ("brain", "ai", ""),
        ("control/interpreter", "ai", "interpreter"),
        ("control/language-coach", "ai", "language-coach"),
        ("control/language-coach-cards", "ai", "language-coach-cards"),
        ("control/language-coach-lesson", "ai", "language-coach-lesson"),
        ("control/language-coach-quiz", "ai", "language-coach-quiz"),
        ("more/interpreter", "ai", "interpreter"),
        ("more/language-coach", "ai", "language-coach"),
        ("more/language-coach-quiz", "ai", "language-coach-quiz"),
        ("ai", "ai", ""),
        ("ai/speech", "ai", "speech"),
    ],
)
def test_the_old_routes_redirect_to_ai(old: str, page: str, detail: str) -> None:
    got = shell.resolve_route(*old.partition("/")[::2])
    assert (got["page"], got["detail"], got["url"]) == (page, detail, ""), old


def test_the_wrapped_brain_page_keeps_its_url_and_lights_the_ai_item() -> None:
    assert shell.WRAPPED["/brain"] == "ai" and ACTIVE["brain"] == "ai"
    html = apply("<html><head><style></style></head><body><main><h1>x</h1></main></body></html>", "brain")
    assert 'data-nav="ai" aria-current="page"' in html and len(re.findall(r"<a [^>]*aria-current", html)) == 2
    assert ">AI</a>" in html and html.count("data-nav=") == 12


def test_get_started_choose_a_brain_links_to_ai_and_so_does_the_wifi_next_step() -> None:
    steps = {s["id"]: s for s in shell.GET_STARTED}
    assert steps["brain"]["label"] == "Choose your AI" and steps["brain"]["to"] == "ai"
    assert "location.href='/brain'" not in re.search(r"'network/wifi':.*?'network/pair'", SOURCE, re.S).group(0)
    assert "nav('ai','')" in SOURCE


# ---- pointers both ways ----


def test_how_it_talks_points_to_ai_and_ai_points_back_to_personalize() -> None:
    from maipai_body import settings_ui_p_personalize as pp

    assert "T('The model and where it runs are under AI.')" in pp.JS
    assert shell.FRONT["ai"]["help"] == "The way it talks is under Personalize."
    assert len(shell.FRONT["ai"]["help"].split()) <= 12


# ---- search ----


@pytest.mark.parametrize("word", ["ai", "brain", "model", "llm", "speech", "interpreter", "language coach"])
def test_search_finds_the_ai_rows_by_their_plain_words(word: str) -> None:
    entries = re.findall(r"\{id:'(\w+)',page:'ai',(?:at:'\w+',)?label:'([^']+)',words:'([^']*)'", SOURCE)
    assert len(entries) >= 5
    blob = " ".join(f"{label} {words}" for _id, label, words in entries).lower()
    assert word in blob or all(w in blob for w in word.split()), word


def test_search_shows_ai_rows_locked_without_a_robot() -> None:
    # owner decision 2026-11-19: with no robot added everything but Home is locked, AI included; search shows the lock and the reason (test_nav_locks.py)
    assert "const LOCKNAV=new Set(['personalize','ai','network','control','system'])" in SOURCE
    assert "locked:(page,detail)=>LOCKNAV.has(page)&&!UNITS.length" in SOURCE  # the bot's hook
    assert "HOOKS.locked(e.page,'')?lockedRow(HOOKS.lockOf(e))" in SOURCE  # the engine's search


# ---- the budget scripts ----


def test_the_words_check_reads_six_pages_and_passes() -> None:
    root = Path(__file__).resolve().parents[2]
    run = subprocess.run([sys.executable, str(root / "scripts" / "dashboard-words-check.py")], capture_output=True, text=True, cwd=root)  # the rules are the framework's (settings_ui.budget)
    assert list(shell.FRONT) == PAGES and run.returncode == 0 and run.stdout.strip() == "dashboard-words: ok", run.stdout


def test_the_screenshot_script_has_an_ai_page_and_a_time_page() -> None:
    text = (Path(__file__).resolve().parents[2] / "scripts" / "make-dashboard-shots.py").read_text()
    assert '"ai": "#ai"' in text and '"time": "#system/time"' in text


# ---- drawn by Chrome ----


def _serve(tmp_path: Path):
    from maipai_bot_host.brain_setup.controller import BrainSetup
    from maipai_bot_host.brain_setup.installer import Installer

    backend, _units = build(tmp_path / "data", time_source=True)
    config = tmp_path / "robot.toml"
    config.write_text('[llm]\nurl = "http://192.0.2.10:8080"\nmodel = "llama-small"\nstt_url = "http://192.0.2.10:9000"\ntts_url = "http://192.0.2.10:9001"\n', encoding="utf-8")
    backend.brain_setup = BrainSetup(config, tmp_path / "stack", installer=Installer(tmp_path / "stack", platform_id="linux-x64", free_disk=lambda p: 10**12, memory=lambda: 16000))
    server = SettingsServer(backend, "127.0.0.1", 0)
    server.start()
    return server


@needs_chrome
def test_chrome_the_ai_page_shows_its_rows_with_values_and_old_routes_land_on_it(tmp_path: Path) -> None:
    from tests.chrome_cdp import ChromePage

    server = _serve(tmp_path)
    try:
        with ChromePage(tmp_path / "profile") as page:
            base = f"http://127.0.0.1:{server.port}/settings"
            page.goto(base + "#ai")
            page.wait_for("document.querySelectorAll('#view .aipp').length===4")
            assert page.eval("document.querySelectorAll('#view .rows .r').length") == 0, "the four paths hold everything; no extra rows"
            assert page.eval("[...document.querySelectorAll('#view .aipp')].map(b=>b.dataset.path).join()") == "setup,home,own,stock"
            assert page.eval("document.querySelector('#view .aipp.sel').dataset.path") == "own" and page.eval("document.querySelector('#view .aipp.sel i').textContent") == "In use now"
            assert page.text("#view .lt") == "AI" and page.text("#view .sub") == "The way it talks is under Personalize."
            assert page.eval("document.querySelector('.side [data-nav=ai]').getAttribute('aria-current')") == "page"
            assert page.eval("document.querySelectorAll('.side .nv a').length") == 6
            for old, new in (("#system/brain", "#ai"), ("#control/interpreter", "#ai/interpreter"), ("#control/language-coach-quiz", "#ai/language-coach-quiz"), ("#brain", "#ai")):
                page.goto(base + old)
                page.wait_for(f"location.pathname==={json.dumps('/settings/' + new[1:])}")
            page.goto(base + "#ai/speech")
            page.wait_for("location.pathname==='/settings/ai/speech'&&document.querySelector('#view .lt')&&document.querySelectorAll('#view .rows .r').length>=3")
            assert page.text("#view .lt") == "Speech"
            texts = page.eval("[...document.querySelectorAll('#view .rows .r')].map(r=>r.textContent)")
            assert any("Voice and listening" in t for t in texts) and any("Listening engine" in t for t in texts)
    finally:
        server.stop()


@needs_chrome
def test_chrome_six_labels_fit_the_phone_bar_at_375_px_in_every_language(tmp_path: Path) -> None:
    from tests.chrome_cdp import ChromePage

    server = _serve(tmp_path)
    measure = """(()=>{const out=[];for(const a of document.querySelectorAll('.bottom a')){const r=document.createRange();r.selectNodeContents(a);
      const box=a.getBoundingClientRect(),cs=getComputedStyle(a),pad=parseFloat(cs.paddingLeft)+parseFloat(cs.paddingRight);
      const t=[...a.childNodes].find(n=>n.nodeType===3),tr=document.createRange();tr.selectNodeContents(t);out.push([a.textContent,Math.round(tr.getBoundingClientRect().width),Math.round(box.width-pad)])}return out})()"""
    try:
        with ChromePage(tmp_path / "profile", size=(375, 800)) as page:
            base = f"http://127.0.0.1:{server.port}/settings"
            page.goto(base + "/ai")  # the browser keeps the language per address: open the page once, then set it
            for code in i18n.ALL_LANGUAGES:
                page.eval("localStorage.setItem('dashlang'," + json.dumps(code) + ")")
                page.goto(base + "/ai")
                page.wait_for("document.querySelectorAll('.bottom a').length===6")
                # The page draws the bar again when it applies the language, so a measure taken right after the wait can
                # meet an empty bar (0.3.4 release gate: 0 == 6 once, passed alone). Measure until the bar is whole.
                got = []
                for _ in range(50):
                    got = page.eval(measure)
                    if len(got) == 6:
                        break
                    time.sleep(0.1)
                assert len(got) == 6
                for text, need, have in got:
                    assert need <= have, (code, text, need, have)
                assert page.eval("document.documentElement.scrollWidth<=document.documentElement.clientWidth")
    finally:
        server.stop()
