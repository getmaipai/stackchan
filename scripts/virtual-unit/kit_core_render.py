"""Render one kit frame with the firmware kit core (the virtual unit comparison)."""
from __future__ import annotations

import json
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def render(recipe_name: str = "atlas", frame: int = 0):
    catalog = json.loads((ROOT / "host/tests/golden/face-kit/recipes.json").read_text())
    recipe = next(r for r in catalog["recipes"] if r["name"] == recipe_name)
    colors = recipe.get("palette565") or catalog["palettes"][recipe["palette"]]
    palette = ",".join(f"{_rgb565_hex(v):06x}" for v in colors)
    ids = ",".join(str(v) for v in recipe["ids"][:13])
    pack = ROOT / "host/tests/golden/face-kit/kit.mpk2"
    raw = ROOT / ".runs/vu-kit-frame.rgb565"
    subprocess.run([str(ROOT / ".runs/vu-build/kit_render"), str(pack), ids, palette, str(frame)], cwd=ROOT, check=True)
    data = raw.read_bytes()
    values = [data[i] | data[i + 1] << 8 for i in range(0, len(data), 2)]
    rgb = bytearray()
    for px in values:
        rgb.extend((((px >> 11) & 31) * 255 // 31, ((px >> 5) & 63) * 255 // 63, (px & 31) * 255 // 31))
    return (320, 240, bytes(rgb))


def _rgb565_hex(value: int) -> int:
    r, g, b = (value >> 11) & 31, (value >> 5) & 63, value & 31
    return (((r << 3) | (r >> 2)) << 16) | (((g << 2) | (g >> 4)) << 8) | ((b << 3) | (b >> 2))
