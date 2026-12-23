# ruff: noqa: E501
"""The Language coach pages in the dashboard look (settings_ui_p_language_coach.py): views, words in every language, row budget, calls."""

from __future__ import annotations

import re
import shutil
import subprocess

import pytest

from maipai_bot_host import i18n, i18n_dash, i18n_tier1
from maipai_body.settings_page import render_page
from tests import engine_js

JS = engine_js.module("language_coach").JS

KEYS = ("ai/language-coach", "ai/language-coach-lesson", "ai/language-coach-cards", "ai/language-coach-quiz")
EM = chr(0x2014)  # written this way so the hygiene check never sees the character here
TIER1_DIR = i18n_tier1.DIR


def _view(key: str) -> str:
    start = JS.index(f"DETAIL['{key}']=")
    end = JS.find("\nDETAIL[", start + 1)
    return JS[start : end if end > 0 else len(JS)]


def _asked() -> set[str]:
    return set(re.findall(r"\bT\('([^'\\]+)'\)", JS))


def test_the_page_script_holds_every_coach_view() -> None:
    page = render_page("en").decode()
    for key in KEYS:
        assert f"DETAIL['{key}']=" in page


def test_the_script_parses_in_every_language() -> None:
    node = shutil.which("node")
    if node is None:
        pytest.skip("node is not installed")
    for code in i18n.SUPPORTED:
        script = re.search(r"<script>([\s\S]*)</script>", render_page(code).decode())
        assert script is not None
        result = subprocess.run([node, "--check", "/dev/stdin"], input=script.group(1), capture_output=True, text=True)
        assert result.returncode == 0, (code, result.stderr)


def test_the_front_view_has_at_most_six_rows_before_the_fold_and_one_fold() -> None:
    body = _view("ai/language-coach")
    assert body.count("moreFold(") == 1
    before = body[: body.index("moreFold(")]
    assert 1 <= len(re.findall(r"rowEl\(|swRow\(|slRow\(|sgRow\(", before)) <= 6
    assert "Not yet reviewed by a native speaker" in body


def test_the_other_views_stay_small() -> None:
    for key in KEYS[1:]:
        assert len(re.findall(r"rowEl\(|swRow\(|slRow\(|sgRow\(", _view(key))) <= 6, key


def test_the_pages_use_the_coach_routes_and_show_the_lock_when_the_package_is_off() -> None:
    assert "/api/stackchan/language-coach" in JS
    for action in ("lesson", "cards", "quiz", "grade", "seen", "progress", "more-cards", "forget"):
        assert f"'{action}'" in JS, action
    assert "st.enabled" in JS and "coachState()" in _view("ai/language-coach") and "coachLock()" in _view("ai/language-coach") and "pkgLock('coachpkg','language_coach'" in JS
    assert "SET.push({id:'coach',page:'ai'" in JS and "x:['cc']" in JS, "the AI page gets the entry row, locked while the package is off"


def test_extra_cards_are_marked_model_made_on_every_card_view() -> None:
    for key in ("ai/language-coach-lesson", "ai/language-coach-cards", "ai/language-coach-quiz"):
        assert "coachMade(" in _view(key), key
    assert "made_by==='model'" in JS and "T('Model-made')" in JS


def test_no_em_dash_and_short_plain_labels() -> None:
    assert EM not in JS
    labels = re.findall(r"label:T\('([^']+)'\)", JS)
    assert labels
    for label in labels:
        assert 1 <= len(label.split()) <= 4, label
        assert not re.search(r"\b(psk|token|namespace|firmware|codec|jitter|passphrase|endpoint|json)\b", label, re.I)


def test_every_word_the_pages_ask_for_is_in_all_six_languages_and_not_left_in_english() -> None:
    asked = _asked()
    assert len(asked) >= 20
    for code in i18n.SUPPORTED:
        for key in asked:
            assert key in i18n.CATALOG[code] or f"settings.ui.{key}" in i18n.CATALOG[code], (code, key)
    for code in ("es", "fr", "de", "pt", "it"):
        own = getattr(i18n_dash, code.upper())
        for key in asked & set(i18n_dash.EN):
            assert own.get(key, "").strip() and EM not in own[key], (code, key)
    assert i18n_dash.ES["Language coach"] != i18n_dash.EN["Language coach"]


def test_the_seven_draft_languages_have_every_new_word() -> None:
    new = _asked() & set(i18n_dash.EN)
    assert "Language coach" in new
    for code in i18n_tier1.CODES:
        data = i18n_tier1.load(code)
        missing = sorted(k for k in new if k not in data)
        assert not missing, f"{code}: add {missing[:3]} to a host/maipai_body/i18n_tier1/{code}_<n>.json file"
