"""Every dashboard color pair that carries text or an icon meets WCAG AA in light and dark, and the selected nav item keeps its colors on hover.

The tokens are read from the shared bot-host shell_style.py (the one place they live), so a new color cannot slip in unchecked."""

from __future__ import annotations

import re
from pathlib import Path

import pytest
from maipai_bot_host import shell_style

SOURCE = Path(shell_style.__file__).read_text(encoding="utf-8")  # the shared module in the pinned bot-host package


def tokens(block: str) -> dict[str, str]:
    return dict(re.findall(r"--([a-z0-9-]+):([^;}]+)", block))


def _blocks() -> dict[str, dict[str, str]]:
    light = re.search(r"^:root\{color-scheme:light dark;(.*?)\}$", SOURCE, re.M).group(1)  # type: ignore[union-attr]
    dark = re.search(r"^:root\[data-theme=dark\]\{color-scheme:dark;(.*?)\}$", SOURCE, re.M).group(1)  # type: ignore[union-attr]
    base = tokens(light)
    return {"light": base, "dark": {**base, **tokens(dark)}}


def rgb(value: str, behind: tuple[float, float, float] | None = None) -> tuple[float, float, float]:
    value = value.strip()
    if value.startswith("#"):
        h = value[1:]
        if len(h) == 3:
            h = "".join(c * 2 for c in h)
        return tuple(int(h[i : i + 2], 16) / 255 for i in (0, 2, 4))  # type: ignore[return-value]
    m = re.match(r"rgba\((\d+),(\d+),(\d+),([\d.]+)\)", value)
    assert m and behind is not None, value
    a = float(m.group(4))
    return tuple(a * int(m.group(i)) / 255 + (1 - a) * behind[i - 1] for i in (1, 2, 3))  # type: ignore[return-value]


def lum(c: tuple[float, float, float]) -> float:
    def f(x: float) -> float:
        return x / 12.92 if x <= 0.03928 else ((x + 0.055) / 1.055) ** 2.4

    r, g, b = (f(x) for x in c)
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def ratio(a: tuple[float, float, float], b: tuple[float, float, float]) -> float:
    la, lb = sorted((lum(a), lum(b)), reverse=True)
    return (la + 0.05) / (lb + 0.05)


THEMES = _blocks()


@pytest.mark.parametrize("theme", ["light", "dark"])
def test_text_pairs_meet_aa(theme: str) -> None:
    t = THEMES[theme]
    pairs = [("ac", "on-ac", "selected nav item and filled buttons"), ("fg", "bg", "body text"), ("fg", "grp", "text in a group"), ("fg", "side", "nav text"),
             ("mut", "bg", "gray text"), ("mut", "grp", "gray text in a group"), ("mut", "side", "gray text in the nav"),
             ("ac", "bg", "links and back button"), ("ac", "grp", "links in a group"), ("ac", "side", "bottom bar current item")]
    for fg, bg, what in pairs:
        got = ratio(rgb(t[fg]), rgb(t[bg]))
        assert got >= 4.5, f"{theme}: {what}: {fg} on {bg} is {got:.2f}:1, needs 4.5:1"


@pytest.mark.parametrize("theme", ["light", "dark"])
def test_hover_keeps_text_readable(theme: str) -> None:
    t = THEMES[theme]
    for under in ("side", "grp", "bg"):
        base = rgb(t[under])
        hovered = rgb(t["hover"], base)
        got = ratio(rgb(t["fg"]), hovered)
        assert got >= 4.5, f"{theme}: text on a hovered row over {under} is {got:.2f}:1"


@pytest.mark.parametrize("theme", ["light", "dark"])
def test_icons_meet_the_three_to_one_rule(theme: str) -> None:
    t = THEMES[theme]
    assert ratio(rgb(t["on-ac"]), rgb(t["ac"])) >= 3.0
    assert ratio(rgb(t["ac"]), rgb(t["side"])) >= 3.0
    assert ratio(rgb(t["mut"]), rgb(t["side"])) >= 3.0


def test_the_selected_nav_item_keeps_its_colors_on_hover_focus_and_press() -> None:
    css = SOURCE
    for state in (":hover", ":focus-visible", ":active"):
        assert re.search(r"\.side \.nv \[aria-current=page\]" + re.escape(state) + r"[^{]*\{[^}]*background:var\(--ac\);color:var\(--on-ac\)", css), f"selected{state} must keep --ac and --on-ac"


# ---- the robot selector and the search field of the left column (settings_ui_p_leftcol.py) ----

LEFTCOL = (Path(__file__).resolve().parents[1] / "maipai_body" / "settings_ui_p_leftcol.py").read_text(encoding="utf-8")


@pytest.mark.parametrize("theme", ["light", "dark"])
def test_the_selector_text_and_dots_are_readable_on_its_button_and_its_list(theme: str) -> None:
    t = THEMES[theme]
    for under in ("grp", "side"):  # the closed button is --grp (and the list too); the column behind it is --side
        for fg, minimum, what in (("fg", 4.5, "robot name"), ("mut", 4.5, "id tail and address"), ("ok", 3.0, "online dot"), ("warn", 3.0, "found but not adopted dot"), ("mut", 3.0, "offline dot")):
            got = ratio(rgb(t[fg]), rgb(t[under]))
            assert got >= minimum, f"{theme}: {what}: {fg} on {under} is {got:.2f}:1, needs {minimum}:1"
    for what, fg in (("robot name", "fg"), ("id tail and address", "mut")):  # a hovered or focused row is --hover over --grp
        hovered = rgb(t["hover"], rgb(t["grp"]))
        got = ratio(rgb(t[fg]), hovered)
        assert got >= 4.5, f"{theme}: {what} on a hovered selector row is {got:.2f}:1"
    assert ratio(rgb(t["on-ac"]), rgb(t["ac"])) >= 4.5  # the Adopt label chip
    assert ratio(rgb(t["ac"]), rgb(t["grp"])) >= 3.0  # the tick of the selected robot and the focus ring


def test_the_selector_only_uses_the_tokens_the_contrast_check_covers() -> None:
    colors = set(re.findall(r"(?:color|background|stroke|box-shadow):([^;}]*)", LEFTCOL))
    tokens_used = set(re.findall(r"var\(--([a-z0-9-]+)", " ".join(colors)))
    assert tokens_used <= {"fg", "mut", "ok", "warn", "ac", "on-ac", "grp", "grp2", "bg", "sep", "hover", "font"}, tokens_used
    assert not re.search(r"(?:color|background):#(?!000)[0-9a-fA-F]{3,6}", LEFTCOL), "no loose colors in the left column: use the tokens"
