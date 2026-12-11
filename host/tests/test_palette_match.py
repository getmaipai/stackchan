"""One palette for the top-row icons and the light ring: an icon color and the ring color of the same state must be the same color.

schema/palette.json is the list. The ring side is host/maipai_body/bodies/stackchan/ring.py (RING_RGB, the one place the ring colors are numbers); the icon side is
the pure core of patches HS01 to HS04 (mhs_color, mhs_dot_color). Red and blue stay out of the icons; the dot's "down" is the one allowed red and has no ring look.
"""

from __future__ import annotations

import json
import re
from pathlib import Path

from maipai_body.bodies.stackchan.ring import RING_RGB
from maipai_bot_host.hal.seam import Palette

ROOT = Path(__file__).resolve().parent.parent.parent
PALETTE = json.loads((ROOT / "schema" / "palette.json").read_text())["tokens"]
PATCHES = ROOT / "firmware" / "patches"


def _core_text() -> str:
    """The core as the replay builds it: HS01 adds the file, HS02 to HS04 edit it; the colors live in the added lines of the last patch that names them."""
    text = ""
    for name in ("HS01-hearing-and-speaking-icons-in-the-status-row.patch", "HS02-four-colored-top-icons-camera-face-mic-speaker.patch", "HS04-icon-colors-are-the-ring-colors.patch", "HS05-brain-icon-green-listening-amber-battery.patch"):
        text += "\n".join(line[1:] for line in (PATCHES / name).read_text().splitlines() if line.startswith("+") and not line.startswith("+++")) + "\n"
    return text


def _icon_hex(icon: str) -> str:
    text = _core_text()
    if icon in ("MHS_BRAIN_THINKING", "MHS_BRAIN_DATA"):
        data, thinking = re.findall(r"return sub == MHS_BRAIN_DATA \? 0x([0-9A-Fa-f]{6})u : 0x([0-9A-Fa-f]{6})u", text)[-1]
        return (data if icon == "MHS_BRAIN_DATA" else thinking).upper()
    if icon == "MHS_ICON_SPEAK":  # the speaker is the default branch of mhs_color
        return re.findall(r"default: return 0x([0-9A-Fa-f]{6})u", text)[-1].upper()
    if icon.startswith("MHS_ICON_"):
        return re.findall(rf"case {icon}: return 0x([0-9A-Fa-f]{{6}})u", text)[-1].upper()
    line = re.findall(r"static inline uint32_t mhs_dot_color\(int s\) \{ return s == MHS_DOT_RED \? 0x([0-9A-Fa-f]{6})u : \(s == MHS_DOT_ORANGE \? 0x([0-9A-Fa-f]{6})u : 0x([0-9A-Fa-f]{6})u\)", text)[-1]
    return {"MHS_DOT_RED": line[0], "MHS_DOT_ORANGE": line[1], "MHS_DOT_GREEN": line[2]}[icon].upper()


def _ring_hex(member: str) -> str:
    r, g, b = RING_RGB[Palette[member]]
    return "%02X%02X%02X" % (round(r * 255), round(g * 255), round(b * 255))


def test_every_icon_color_is_the_palette_token() -> None:
    for name, token in PALETTE.items():
        assert _icon_hex(token["icon"]) == token["hex"], f"{name}: the icon code has {_icon_hex(token['icon'])}, schema/palette.json says {token['hex']}"


def test_an_icon_color_and_its_ring_color_are_the_same_color() -> None:
    for name, token in PALETTE.items():
        if token["ring"] is None:
            continue
        assert _ring_hex(token["ring"]) == token["hex"], f"{name}: the ring ({token['ring']}) is {_ring_hex(token['ring'])}, the icon is {token['hex']}"


def test_no_icon_is_blue_and_only_the_dot_down_state_is_red() -> None:
    for name, token in PALETTE.items():
        r, g, b = (int(token["hex"][i : i + 2], 16) for i in (0, 2, 4))
        assert not (b > 150 and r < 80 and g < 150), f"{name} is blue, which is kept for security alerts"
        if name != "down":
            assert not (r > 150 and g < 90 and b < 90), f"{name} is red, which is kept for security alerts"


def _hs05_added() -> str:
    patch = (PATCHES / "HS05-brain-icon-green-listening-amber-battery.patch").read_text()
    return "\n".join(line[1:] for line in patch.splitlines() if line.startswith("+") and not line.startswith("+++"))


def test_the_units_own_ring_uses_the_same_colors_as_the_icons() -> None:
    added = _hs05_added()
    listening = PALETTE["listening"]["hex"]
    assert re.search(r"p->r\s*=\s*0x%s;.*\n\s*p->g\s*=\s*0x%s;.*\n\s*p->b\s*=\s*0x%s;" % (listening[0:2], listening[2:4], listening[4:6]), added, re.I), "the listening light default is not the listening token"
    speaking = PALETTE["speaking"]["hex"]
    assert re.search(r"cr = 0x%s;.*\n\s*cg = 0x%s;.*\n\s*cb = 0x%s;" % (speaking[0:2], speaking[2:4], speaking[4:6]), added, re.I), "the speaking glow is not the speaking token"
    thinking = PALETTE["thinking"]["hex"]
    assert re.search(r"\*tr = 0x%s;\s*\n\s*\*tg = 0x%s;\s*\n\s*\*tb = 0x%s;" % (thinking[0:2], thinking[2:4], thinking[4:6]), added, re.I), "the thinking pulse is not the thinking token"


def test_the_battery_is_amber_never_red() -> None:
    added = _hs05_added()
    assert "lv_color_make(0xFF, 0x73, 0x00)" in added and "255, 90, 80" not in added


def test_every_ring_row_of_the_standard_with_a_palette_token_is_that_color() -> None:
    """The vendored standard's palette table (commons spec 0.1.485) says the same hex as schema/palette.json, and each ring row's color is the ring color of its token."""
    text = (ROOT / "host" / "spec-vendor" / "indicator-standard.md").read_text()
    section = text.split("## The palette", 1)[1].split("\n## ", 1)[0]
    rows = [[c.strip().strip("`") for c in line.strip().strip("|").split("|")] for line in section.splitlines() if line.startswith("| `")]
    assert {row[0] for row in rows} == set(PALETTE) - set(), "the standard and schema/palette.json list different tokens"
    for token, hex_, ring_row, _ in rows:
        assert PALETTE[token]["hex"] == hex_, f"{token}: the standard says {hex_}, schema/palette.json says {PALETTE[token]['hex']}"
        assert (PALETTE[token]["ring"] is None) == (ring_row == "none"), token
