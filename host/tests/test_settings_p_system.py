# ruff: noqa: E501
"""The System page in the dashboard look (settings_ui_p_system.py): found by file name, parses in every language, within the row budget."""

from __future__ import annotations

import re
import shutil
import subprocess

import pytest

from maipai_body import settings_ui_p_system
from maipai_bot_host import i18n
from maipai_body.settings_page import render_page

JS = settings_ui_p_system.JS


@pytest.mark.parametrize("code", list(i18n.SUPPORTED))
def test_the_page_script_holds_the_system_views(code: str) -> None:
    page = render_page(code).decode()
    for key in ("system/advanced", "system/updates", "system/reset", "system/details"):
        assert f"DETAIL['{key}']=" in page, key


def test_the_page_script_parses_in_every_language() -> None:
    node = shutil.which("node")
    if node is None:
        pytest.skip("node is not installed")
    for code in i18n.SUPPORTED:
        script = re.search(r"<script>([\s\S]*)</script>", render_page(code).decode())
        assert script is not None
        result = subprocess.run([node, "--check", "/dev/stdin"], input=script.group(1), capture_output=True, text=True)
        assert result.returncode == 0, (code, result.stderr)


def test_advanced_has_three_short_groups_and_one_fold() -> None:
    view = JS.split("DETAIL['system/advanced']=")[1].split("DETAIL['system/link']")[0]
    ids = re.findall(r"\[((?:'[a-z]+',?)+)\]\.map\(i=>rowOf", view) + re.findall(r"rowOf\('([a-z]+)',c\)", view)
    rows = [i for chunk in ids for i in re.findall(r"[a-z]+", chunk)]
    assert set(rows) == {"packs", "behavior", "details", "access", "link", "family", "reset"}, rows
    assert view.count("moreFold(") == 1 and "T('Safety policy')" in view


def test_the_support_row_opens_the_sponsor_page_in_a_new_tab() -> None:
    from maipai_body.settings_ui_shell import js

    assert "https://github.com/sponsors/JesseWebDotCom','_blank','noopener,noreferrer'" in js()


def test_about_goes_to_the_about_page_and_reset_needs_the_typed_word() -> None:
    from maipai_body.settings_ui_shell import js

    assert "location.href='/about'" in js()
    assert "word.value!=='RESET'" in JS and "ask(" in JS and "confirm_word:word.value" in JS


def test_the_encrypted_link_page_is_one_switch_and_the_state() -> None:
    view = JS.split("DETAIL['system/link']=")[1].split("DETAIL['system/updates']")[0]
    assert view.count("swRow(") == 1 and "unitPath(id,'link')" in view and "encrypted:on" in view


def test_the_visible_rows_use_plain_words() -> None:
    view = JS.split("DETAIL['system/advanced']=")[1].split("DETAIL['system/link']")[0]
    visible = view.split("add(v,grp(null,")[1].split("moreFold(")[0].lower()
    for word in ("psk", "token", "namespace", "firmware", "codec", "jitter", "passphrase", "endpoint", "json"):
        assert word not in visible, word
    assert chr(0x2014) not in JS
