# ruff: noqa: E501
"""The Network page in the new dashboard look (settings_ui_p_network.py)."""

from __future__ import annotations

import re
import shutil
import subprocess

import pytest

from maipai_bot_host import i18n
from maipai_body.settings_page import render_page
from maipai_body.settings_ui_p_network import JS

KEYS = ("network/check", "network/robots")


def _script(code: str) -> str:
    match = re.search(r"<script>([\s\S]*)</script>", render_page(code).decode())
    assert match is not None
    return match.group(1)


def _view(key: str) -> str:
    if key == "away":  # the Away steps are a tab of the Wi-Fi page (awayTab); the old page address redirects to it (ROUTES in settings_ui_shell.py)
        return JS[JS.index("async function awayTab(") : JS.index("NETTAB.away=awayTab")]
    from maipai_bot_host.settings_ui import p_network as shared  # the check and the robots are the shared Network page of commons

    source = JS if f"DETAIL['{key}']" in JS else shared.JS
    marker = f"DETAIL['{key}']" if f"DETAIL['{key}']" in source else "DETAIL[NETP+'/" + key.split("/")[1] + "']"
    start = source.index(marker)
    nxt = source.find("DETAIL[", start + 10)
    return source[start : nxt if nxt > 0 else len(source)]


@pytest.mark.parametrize("code", list(i18n.SUPPORTED))
def test_the_page_script_has_the_network_views_and_parses(code: str) -> None:
    script = _script(code)
    for key in KEYS:
        assert f"DETAIL['{key}']" in script or "DETAIL[NETP+'/" + key.split("/")[1] + "']" in script  # the shared page keys its views by NETP
    node = shutil.which("node")
    if node is None:
        pytest.skip("node is not installed")
    result = subprocess.run([node, "--check", "/dev/stdin"], input=script, capture_output=True, text=True)
    assert result.returncode == 0, result.stderr


def test_at_most_six_rows_before_the_fold() -> None:
    # The Away from home page is the guided steps: three numbered groups and the live status, each short (tests/test_away_page.py); only its extras sit behind the fold.
    for key in KEYS:
        body = _view(key)
        front = body.split("moreFold(")[0]
        rows = len(re.findall(r"\browEl\(|\bswRow\(|\bslRow\(|\bsgRow\(", front))
        assert rows <= 6, (key, rows)


def test_the_old_network_addresses_land_on_the_network_pages() -> None:
    from maipai_body.settings_ui_table import resolve_route

    assert resolve_route("more", "network")["page"] == "network" and resolve_route("more", "network")["detail"] == ""
    away = resolve_route("more", "network-away")
    assert (away["page"], away["detail"], away["tab"]) == ("network", "wifi", "away")
    assert "DETAIL['more/network-away']" not in JS


def test_the_visible_rows_use_plain_words() -> None:
    page = _view("away")
    labels = re.findall(r"label:T\('([^']+)'\)", page)
    assert {"Home address", "Forget key", "Use it away", "Test the connection", "ra.refresh"} <= set(labels)
    assert "Save address" not in labels and "Forget the code" not in labels  # the address saves itself on Next, and the key is forgotten from the card
    for text in labels:
        assert not re.search(r"\b(token|psk|passphrase|endpoint|json)\b", text, re.I), text
    card, details = page.split("h('details'")
    assert "Test the connection" in details and "Test the connection" not in card  # the technical rows sit behind the one Details row
    assert "\u2014" not in JS
