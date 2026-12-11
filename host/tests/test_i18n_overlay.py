"""The StackChan-only words come from this repo's overlay, and every shared word still reads as it did before bot-host 0.8.0."""

from __future__ import annotations

import maipai_body  # noqa: F401  (configures the identity and registers the overlay)
from maipai_bot_host import i18n

ONLY_HERE = ("update.wrong_chip", "The StackChan robot with big friendly eyes.", "StackChan as shipped: the maker's service handles voice.")


def test_every_language_has_the_stackchan_only_words():
    for lang in i18n.ALL_LANGUAGES:
        words = i18n.catalog(lang)
        for key in ONLY_HERE:
            assert "StackChan" in words[key], (lang, key)


def test_the_robot_name_tokens_read_as_stackchan():
    assert i18n.t("en", "settings.title") == "StackChan settings"
    assert i18n.t("en", "Switch on your @@bot@@ and wait a moment.") == "Switch on your StackChan and wait a moment."
