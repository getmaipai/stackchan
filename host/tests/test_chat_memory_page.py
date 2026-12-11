"""The Remember things switch, the privacy note and the Forget everything button on the AI page (docs/design/mini-personality.md)."""

from __future__ import annotations

import pytest

from maipai_bot_host import child_gate
from tests.test_chat_memory import make_brain, notes_text, private_notes_dir, say


@pytest.fixture
def notes_dir(tmp_path, monkeypatch):
    yield private_notes_dir(tmp_path, monkeypatch)
    child_gate._UNTIL.clear()


# ---- the dashboard switch and the Forget everything button ---------------------------------------------------

def test_the_switch_and_forget_button_round_trip(notes_dir):
    import json

    from maipai_body.settings_page import SettingsBackend

    backend = SettingsBackend(devices=lambda: {})
    status, _, payload = backend.route_get("/api/stackchan/chat-memory", "en", True)
    assert status == 200 and json.loads(payload) == {"enabled": True, "active": True, "available": True}  # on by default for the built-in model
    assert backend.route_get("/api/stackchan/chat-memory", "en", False)[0] == 403
    assert backend.route_post("/api/stackchan/chat-memory/set", {"enabled": False}, True) == (200, {"enabled": True, "active": False})
    assert json.loads(backend.route_get("/api/stackchan/chat-memory", "en", True)[2])["active"] is False
    assert backend.route_post("/api/stackchan/chat-memory/set", {"enabled": "yes"}, True)[0] == 400
    assert backend.route_post("/api/stackchan/chat-memory/set", {"enabled": True}, True) == (200, {"enabled": True, "active": True})
    brain, _model = make_brain()
    say(brain, "I'm making slushies.")
    assert backend.route_post("/api/stackchan/chat-memory/forget", {}, False)[0] == 403
    status, body = backend.route_post("/api/stackchan/chat-memory/forget", {}, True)
    assert status == 200 and body["removed"] >= 1 and notes_text(notes_dir) == ""


def test_the_switch_refuses_to_turn_on_without_the_built_in_model(tmp_path, monkeypatch):
    from maipai_body.settings_page import SettingsBackend

    toml = tmp_path / "robot.toml"
    toml.write_text('brain = "llm"\n[llm]\nurl = "https://model.example"\nmodel = "chosen"\n', encoding="utf-8")
    monkeypatch.setenv("MAIPAI_ROBOT_TOML", str(toml))
    status, body = SettingsBackend(devices=lambda: {}).route_post("/api/stackchan/chat-memory/set", {"enabled": True}, True)
    assert status == 400 and "MaiPai Mini AI" in body["error"]


def test_the_page_script_has_the_switch_the_privacy_note_and_the_button():
    import maipai_body.settings_ui_shell as shell
    from maipai_bot_host import i18n

    js = shell.js()
    for words in ("Remember things I say", "Stays on this computer.", "Forget everything", "/api/stackchan/chat-memory/set", "/api/stackchan/chat-memory/forget"):
        assert words in js
    for words in ("Remember things I say", "Stays on this computer.", "Forget everything"):
        assert all(i18n.CATALOG[code].get(words) for code in ("en", "es", "fr", "de", "pt", "it")), words
