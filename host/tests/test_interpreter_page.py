# ruff: noqa: E501
# Placement: host dashboard (More > Interpreter in the new look)
"""The Interpreter page: its routes, its view in the script, its words in every language."""

from __future__ import annotations

import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest

from maipai_body import settings_ui_p_interpreter
from maipai_bot_host import i18n
from maipai_body.settings_page import render_page
from maipai_body.settings_sim import build

JS = settings_ui_p_interpreter.JS
API = "/api/stackchan/interpreter"


class Model:
    def __init__(self) -> None:
        self.prompts: list[str] = []

    def __call__(self, prompt: str) -> str:
        self.prompts.append(prompt)
        return "Hola."


@pytest.fixture
def backend(tmp_path: Path):
    from maipai_packages.interpreter import Interpreter

    backend, _units = build(tmp_path)
    backend.interpreter = Interpreter(Model())
    return backend


def _get(backend, local_admin=True):
    status, _type, body = backend.route_get(API, "en", local_admin)
    return status, json.loads(body)


# ---- the routes -------------------------------------------------------------------------------------------

def test_the_page_says_off_when_the_package_is_not_switched_on(tmp_path) -> None:
    backend, _ = build(tmp_path)
    assert getattr(backend, "interpreter", None) is None
    assert _get(backend) == (200, {"enabled": False})
    assert backend.route_post(API + "/set", {"active": True}, True) is None


def test_the_view_is_for_the_host_computer_only(backend) -> None:
    assert _get(backend, local_admin=False)[0] == 403
    status, payload = backend.route_post(API + "/set", {"active": True}, False)
    assert status == 403 and "host computer" in payload["error"]
    assert backend.interpreter.active is False


def test_the_view_shows_the_toggle_the_language_and_the_choices(backend) -> None:
    status, view = _get(backend)
    assert status == 200 and view["enabled"] is True and view["active"] is False and view["target"] == "es" and view["controls"] is True
    assert len(view["languages"]) == 6


def test_set_turns_it_on_and_picks_the_language(backend) -> None:
    status, payload = backend.route_post(API + "/set", {"active": True, "target": "fr"}, True)
    assert status == 200 and payload["ok"] is True and payload["active"] is True and payload["target"] == "fr"
    assert backend.interpreter.active is True and backend.interpreter.target == "fr"


def test_speak_it_is_on_the_view_and_the_set_route_changes_it_alone(backend) -> None:
    assert _get(backend)[1]["speak"] is True
    status, payload = backend.route_post(API + "/set", {"speak": False}, True)
    assert status == 200 and payload["speak"] is False and backend.interpreter.speak is False and backend.interpreter.active is False
    status, payload = backend.route_post(API + "/set", {"speak": "no"}, True)
    assert status == 400 and "true or false" in payload["error"]
    assert backend.interpreter.speak is False


def test_a_bad_language_or_value_is_refused_in_plain_words_and_changes_nothing(backend) -> None:
    status, payload = backend.route_post(API + "/set", {"target": "xx"}, True)
    assert status == 400 and "pick one of" in payload["error"].lower()
    status, payload = backend.route_post(API + "/set", {"active": "maybe"}, True)
    assert status == 400 and payload["error"]
    status, payload = backend.route_post(API + "/set", {}, True)
    assert status == 400 and payload["error"]
    assert backend.interpreter.active is False and backend.interpreter.target == "es"


def test_the_stock_route_refuses_the_toggle_and_sends_nothing(tmp_path) -> None:
    from maipai_packages.interpreter import Interpreter

    backend, _ = build(tmp_path)
    model = Model()
    backend.interpreter = Interpreter(model, route=lambda: "stock")
    status, view = _get(backend)
    assert view["controls"] is False and view["route"] == "stock"
    status, payload = backend.route_post(API + "/set", {"active": True}, True)
    assert status == 400 and "stock" in payload["error"].lower()
    assert model.prompts == []


def test_an_unknown_action_is_not_found(backend) -> None:
    assert backend.route_post(API + "/nope", {}, True)[0] == 404


# ---- the script --------------------------------------------------------------------------------------------

def _block(key: str) -> str:
    start = JS.index(f"DETAIL['{key}']=")
    end = JS.find("\nDETAIL[", start + 1)
    return JS[start : end if end > 0 else len(JS)]


def test_the_page_script_has_the_interpreter_view_and_the_more_row() -> None:
    page = render_page("en").decode()
    assert "DETAIL['ai/interpreter']=" in page
    assert "ai/interpreter" in _block("ai/interpreter") and "nav('ai','interpreter')" in JS


def test_the_script_parses_in_every_language() -> None:
    node = shutil.which("node")
    if node is None:
        pytest.skip("node is not installed")
    for code in i18n.ALL_LANGUAGES:
        page = render_page(code).decode()
        script = re.search(r"<script>([\s\S]*)</script>", page)
        assert script is not None
        result = subprocess.run([node, "--check", "/dev/stdin"], input=script.group(1), capture_output=True, text=True)
        assert result.returncode == 0, (code, result.stderr)


def test_one_toggle_one_language_and_nothing_else_before_the_fold() -> None:
    block = _block("ai/interpreter")
    main = block[block.index("add(v,grp(null,") :]
    main = main[: main.index("moreFold(")] if "moreFold(" in main else main
    assert len(re.findall(r"\bswRow\(", main)) == 1
    assert len(re.findall(r"\b(?:rowEl|swRow|sgRow|slRow)\(", main)) <= 3
    assert "select" in block


def test_speak_it_sits_behind_the_fold_with_its_help_line_and_posts_to_set() -> None:
    block = _block("ai/interpreter")
    assert "moreFold(" in block and block.index("T('Speak it')") > block.index("moreFold(")
    assert "speak:on" in block.replace(" ", "") and "T('Off shows captions only and the robot stays quiet.')" in block


def test_the_stock_and_off_states_draw_no_controls() -> None:
    block = _block("ai/interpreter")
    assert "d.enabled" in block and "d.controls" in block and "d.message" in block


def test_the_page_uses_only_the_two_routes() -> None:
    assert re.findall(r"/api/stackchan/[a-z/]+", JS) == ["/api/stackchan/interpreter"]
    assert set(re.findall(r"INTERP\+'(/[a-z]+)'", JS)) == {"/set"}


def test_no_em_dash_and_no_banned_word_on_the_labels() -> None:
    from maipai_body.settings_ui_shell import BANNED

    assert chr(0x2014) not in JS
    for word in BANNED:
        assert not re.search(rf"\b{word}\b", " ".join(re.findall(r"T\('([^']+)'\)", JS)), re.I)


def test_every_label_the_page_asks_for_has_all_twelve_languages() -> None:
    asked = set(re.findall(r"\bT\('([^']+)'\)", JS))
    assert len(asked) >= 5
    for code in i18n.ALL_LANGUAGES:
        for key in sorted(asked):
            words = i18n.CATALOG[code]
            assert key in words or "settings.ui." + key in words, (code, key)
            if code != "en":
                assert words.get(key) or words.get("settings.ui." + key), (code, key)


def test_the_new_labels_are_translated_not_left_in_english() -> None:
    for key in ("Interpreter", "Translate what I say", "Translate into", "Speak it", "Off shows captions only and the robot stays quiet."):
        assert key in i18n.CATALOG["en"]
        for code in ("es", "fr", "de", "pt", "it"):
            assert i18n.CATALOG[code][key] != key, (code, key)
