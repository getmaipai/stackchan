"""The Away from home step shows one readiness pill: not set up, needs a key, needs a computer, ready."""

from maipai_body import settings_ui_p_installwiz as wiz
from maipai_bot_host import i18n_installwiz

WORDS = ("Not set up (optional)", "Needs a key", "Needs a computer", "Ready")


def test_the_pill_has_all_four_states_and_updates_while_shown():
    body = wiz.JS[wiz.JS.index("function iwAway(){") :]
    for word in WORDS:
        assert f"T('{word}')" in body
    assert "pillDraw()" in body and "pill.isConnected" in body and "role:'status'" in body


def test_every_pill_word_is_translated_in_every_catalog_language():
    for word in WORDS:
        assert word in i18n_installwiz.EN
        for code, catalog in i18n_installwiz.CATALOGS.items():
            assert catalog.get(word), f"{code} lacks {word!r}. Add it to _AWAY_PILL in i18n_installwiz.py."


def test_the_install_phase_is_the_robots_update_cover_in_the_browser():
    """Black glass, the unit's accent blue (0x5AAAFF) on its surface track (0x202028), a big stage name with the percent, a calm ring, the cable line and the told line."""
    js, css = wiz.JS, wiz.CSS
    assert "iwins iwprog iwcover" in js and "class:'iwring'" in js and "iwTold()" in js and "Keep the cable plugged in" in js
    for color in ("#000", "#202028", "#5aaaff"):
        assert color in css
    assert "prefers-reduced-motion" in css
