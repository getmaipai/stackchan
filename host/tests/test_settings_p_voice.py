# ruff: noqa: E501
"""The Voice and listening page in the dashboard look: its view is in the script, the script parses in every language, and the rows stay few."""

from __future__ import annotations

import re
import shutil
import subprocess

import pytest

from maipai_body import settings_ui_p_voice
from maipai_bot_host import i18n
from maipai_body.settings_page import render_page


def _shared_voice_js() -> str:
    """The shared Voice frame (commons settings_ui/p_voice.py) as this robot's page draws it: the list and the wake word maker."""
    from maipai_bot_host import settings_ui

    return settings_ui.shared("voice")[0].JS.replace("__API__", "/api/stackchan")


def _block(js: str, key: str) -> str:
    start = js.index(f"DETAIL['{key}']=")
    nxt = js.find("\nDETAIL[", start + 1)
    return js[start : nxt if nxt != -1 else len(js)]


def test_the_page_script_has_the_voice_views() -> None:
    page = render_page("en").decode()
    for key in ("personalize/voice", "personalize/voice-more", "personalize/wakeword"):
        assert f"DETAIL['{key}']=" in page


def test_the_script_parses_in_every_language() -> None:
    node = shutil.which("node")
    if node is None:
        pytest.skip("node is not installed")
    for code in i18n.SUPPORTED:
        page = render_page(code).decode()
        script = re.search(r"<script>([\s\S]*)</script>", page)
        assert script is not None
        result = subprocess.run([node, "--check", "/dev/stdin"], input=script.group(1), capture_output=True, text=True)
        assert result.returncode == 0, result.stderr


def test_at_most_six_rows_before_the_fold_and_one_fold() -> None:
    assert "DETAIL['personalize/wakeword']=wakeMakerView('personalize')" in settings_ui_p_voice.JS  # the maker is the shared one (its rows are tested in commons)
    for key in ("personalize/voice",):
        block = _block(settings_ui_p_voice.JS, key)
        assert block.count("moreFold(") == 1
        main = block[block.index("add(v,grp(null,") : block.index("moreFold(")]
        rows = len(re.findall(r"\b(?:slRow|sgRow|swRow|rowEl)\(", main))
        assert 1 <= rows <= 6, (key, rows)


def test_every_word_the_voice_page_asks_for_exists() -> None:
    asked = set(re.findall(r"\bT\('([a-z0-9_]+\.[a-z0-9_.]+)'\)", settings_ui_p_voice.JS))
    assert asked
    for code in i18n.SUPPORTED:
        for key in asked:
            assert f"settings.ui.{key}" in i18n.CATALOG[code], (code, key)


def test_the_page_uses_the_old_save_calls() -> None:
    js = settings_ui_p_voice.JS
    for name in ("speech_speed", "wait_after_talking", "ignore_noise", "screen_lang", "speech_pitch", "volume_cap"):
        assert name in js


def test_the_voice_page_leads_with_speed_pitch_and_the_voice_name_and_keeps_the_rest_in_the_fold() -> None:
    block = _block(settings_ui_p_voice.JS, "personalize/voice")
    main = block[block.index("add(v,grp(null,") : block.index("moreFold(")]
    assert main.index("T('Speaking speed')") < main.index("T('Voice pitch')") < main.index("picker,")
    assert "voiceList(" in block and "T('Test voice')" in _shared_voice_js()
    assert "Your speech engine has one voice. Voices appear here when it offers more." in _shared_voice_js()   # the plain note, as on the character editor
    fold = block[block.index("moreFold(") :]
    for word in ("Wait after you stop", "Ignore noise", "Language", "Volume limit", "All voice settings"):
        assert f"T('{word}')" in fold, word
