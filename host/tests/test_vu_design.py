from __future__ import annotations

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
VU = ROOT / "scripts" / "virtual-unit"
HTML = (VU / "view.html").read_text()
CSS = (VU / "view.css").read_text()


def _color(css: str, token: str) -> str:
    match = re.search(rf"{re.escape(token)}\s*:\s*(#[0-9a-fA-F]{{6}})", css)
    assert match, f"missing six digit color token {token}"
    return match.group(1)


def _luminance(value: str) -> float:
    channels = [int(value[i : i + 2], 16) / 255 for i in (1, 3, 5)]
    linear = [v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4 for v in channels]
    return 0.2126 * linear[0] + 0.7152 * linear[1] + 0.0722 * linear[2]


def _contrast(a: str, b: str) -> float:
    hi, lo = sorted((_luminance(a), _luminance(b)), reverse=True)
    return (hi + 0.05) / (lo + 0.05)


def _theme_tokens(css: str, selector: str) -> dict[str, str]:
    block = re.search(re.escape(selector) + r"\s*\{([^}]*)\}", css)
    assert block, f"missing theme tokens for {selector}"
    return dict(re.findall(r"(--[\w-]+)\s*:\s*(#[0-9a-fA-F]{6})", block.group(1)))


def test_token_contrast_meets_aa_in_both_themes() -> None:
    dark = _theme_tokens(CSS, ":root")
    light = {**dark, **_theme_tokens(CSS, "html[data-theme=light]")}
    themes = [dark, light]
    for tokens in themes:
        for foreground, background in (
            ("--text", "--surface"),
            ("--muted", "--surface"),
            ("--accent", "--surface"),
            ("--on-accent", "--accent"),
        ):
            assert _contrast(tokens[foreground], tokens[background]) >= 4.5, (foreground, background)
        assert _contrast(tokens["--line"], tokens["--surface"]) >= 3.0


def test_single_root_token_block_and_no_hex_in_markup_styles() -> None:
    assert len(re.findall(r"(?<![\w-]):root\s*\{", CSS)) == 1
    assert not re.search(r"<style\b", HTML, re.I)
    style_markup = re.sub(r"<script\b.*?</script>", "", HTML, flags=re.S | re.I)
    style_markup = re.sub(r"<svg\b.*?</svg>", "", style_markup, flags=re.S | re.I)
    assert not re.search(r"#[0-9a-fA-F]{3,8}", style_markup)


def test_tabs_have_original_inline_icons_and_accessible_names() -> None:
    for key, label in (("robot", "Robot"), ("faces", "Faces"), ("voice", "Voice"),
                       ("games", "Games"), ("scenarios", "Scenarios"),
                       ("utilization", "Utilization"), ("faults", "Faults")):
        button = re.search(rf'<button[^>]*id="tab-{key}"[^>]*>(.*?)</button>', HTML, re.S)
        assert button and "<svg" in button.group(1)
        assert f">{label}</span>" in button.group(1)


def test_theme_query_hash_motion_and_focus_hooks_exist() -> None:
    assert "get('theme')" in HTML and "location.search" in HTML
    assert "location.hash" in (VU / "tabs.js").read_text()
    assert "prefers-reduced-motion:reduce" in CSS
    assert ":focus-visible" in CSS


def test_script_referenced_ids_exist_in_page() -> None:
    source = "\n".join((VU / name).read_text() for name in ("tabs.js", "face_picker.js", "talk.js", "view3d.js"))
    refs = set(re.findall(r"getElementById\(['\"]([^'\"]+)['\"]\)", source))
    refs.update(re.findall(r"querySelector\(['\"]#([A-Za-z][\w-]*)['\"]\)", source))
    refs.update(re.findall(r"\$\(['\"]([A-Za-z][\w-]*)['\"]\)", source))
    ids = set(re.findall(r'\bid="([^"]+)"', HTML))
    ids.update(re.findall(r'\bid="([^"]+)"', source))  # face and Talk controls are generated from their owned markup templates
    assert refs <= ids, f"script references missing page ids: {sorted(refs - ids)}"


def test_status_strip_has_live_metric_and_animation_ids() -> None:
    ids = set(re.findall(r'\bid="([^"]+)"', HTML))
    assert {"status-strip", "stat-fps", "stat-fps-3d", "stat-memory", "stat-psram", "stat-pose", "stat-face", "stat-animating", "stat-animating-label", "stat-lab", "stat-voice"} <= ids
    assert "prefers-reduced-motion:reduce" in CSS
