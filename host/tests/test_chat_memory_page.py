"""The Remember things switch, the privacy note and the Forget everything button on the AI page (docs/design/mini-personality.md). The routes are tested in commons (settings_backend)."""

from __future__ import annotations


def test_the_page_script_has_the_switch_the_privacy_note_and_the_button():
    import maipai_body.settings_ui_table as shell
    from maipai_bot_host import i18n

    js = shell.js()
    for words in ("Remember things I say", "Stays on this computer.", "Forget everything", "/api/stackchan/chat-memory/set", "/api/stackchan/chat-memory/forget"):
        assert words in js
    for words in ("Remember things I say", "Stays on this computer.", "Forget everything"):
        assert all(i18n.CATALOG[code].get(words) for code in ("en", "es", "fr", "de", "pt", "it")), words
