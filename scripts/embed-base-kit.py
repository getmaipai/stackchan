#!/usr/bin/env python3
"""Write firmware/main/hal/maipai_basekit_data.h: the default recipe and the three first frames of the plain face as constant C data (firmware patches SF198, SF208, SF272).

The unit carries NO face kit (SF272): the host installs one pack. docs/design/base-kit.mpk2 is only the source the three small first frames are drawn from at build time; it
is not put in the app image. A robot with no pack installed shows those frames. The default recipe is ONE name, MBK_DEFAULT_RECIPE_NAME: the recipes file's
"recommended_default" (bigeyes), looked up by name in the "recipes" list and then the "calm" list. A name in neither list stops
the script with a plain sentence. The recipes come from docs/design/base-kit-recipes.json, a vendored snapshot of the four keys
recommended_default, calm, recipes and palettes of host/tests/golden/face-kit/recipes.json (a test checks they still agree).

    python3 scripts/embed-base-kit.py --out <tree>/firmware/main/hal/maipai_basekit_data.h   # write the header (the patch carries it)
    python3 scripts/embed-base-kit.py --check --out <that file>   # exit 1 when that header differs
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import struct
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PACK = ROOT / "docs" / "design" / "base-kit.mpk2"
RECIPES = ROOT / "docs" / "design" / "base-kit-recipes.json"
OUT = ROOT / "firmware" / "main" / "hal" / "maipai_basekit_data.h"
MAX_PACK = 65535  # the asset kind "kit" cap


def pick_recipe(recipes: dict) -> dict:
    """The default recipe entry: the recommended_default name, found in the "recipes" list or the "calm" list."""
    want = recipes.get("recommended_default")
    for key in ("recipes", "calm"):
        for r in recipes.get(key, []):
            if r["name"] == want:
                return r
    raise SystemExit(f"The default recipe {want!r} is in neither the recipes list nor the calm list of the recipes file. Add it or change recommended_default, then run this script again.")


def recipe_data(recipes: dict, entry: dict) -> tuple[list[int], list[int]]:
    """The unit's recipe: the first 13 part ids and the 17 RGB565 colors (the entry's own palette565, else the named palette)."""
    ids = list(entry["ids"][:13])
    pal = list(entry["palette565"] if "palette565" in entry else recipes["palettes"][entry["palette"]])
    if len(ids) != 13 or len(pal) != 17:
        raise SystemExit(f"Recipe {entry['name']} needs 13 part ids and a 17 color palette. Fix the recipes file, then run this script again.")
    return ids, pal


def check_pack(pack: bytes) -> None:
    if len(pack) > MAX_PACK:
        raise SystemExit(f"The pack is {len(pack)} bytes and the kit slot holds {MAX_PACK}. Make the pack smaller, then run this script again.")
    if pack[:4] != b"MPK2" or len(pack) < 12 or struct.unpack("<I", pack[8:12])[0] != len(pack):
        raise SystemExit("The file is not a whole MPK2 pack. Rebuild it with scripts/face-kit-pack.py, then run this script again.")


def _palette_hex(palette: list[int]) -> str:
    return ",".join(f"{((c >> 11) & 31) * 255 // 31:02x}{((c >> 5) & 63) * 255 // 63:02x}{(c & 31) * 255 // 31:02x}" for c in palette)


def render_first_frames(pack: bytes, recipes: dict, hal_dir: Path) -> dict[str, bytes]:
    if not hal_dir.is_dir():
        raise SystemExit(f"Firmware headers were not found at {hal_dir}. Set MAIPAI_FW_TREE_ROOT or pass --hal-dir, then rerun scripts/embed-base-kit.py.")
    entry = pick_recipe(recipes)
    ids, palette = recipe_data(recipes, entry)
    with tempfile.TemporaryDirectory(prefix="maipai-base-frames-") as temp:
        work = Path(temp)
        pack_path = work / "base-kit.mpk2"
        pack_path.write_bytes(pack)
        outs = [work / f"frame-{i}.rle" for i in range(3)]
        exe = work / "render-base-frames"
        helper = ROOT / "scripts" / "render-base-frames.c"
        cmd = [os.environ.get("CC", "cc"), "-std=c99", "-O2", f"-I{hal_dir}", str(helper), "-o", str(exe)]
        built = subprocess.run(cmd, text=True, capture_output=True)
        if built.returncode:
            raise SystemExit(f"Could not compile the firmware first-frame renderer. Check --hal-dir {hal_dir}.\n{built.stderr.strip()}")
        run = subprocess.run([str(exe), str(pack_path), ",".join(map(str, ids)), _palette_hex(palette), *(str(x) for x in outs)], text=True, capture_output=True)
        if run.returncode:
            raise SystemExit(f"The firmware first-frame renderer failed: {run.stderr.strip()}")
        return dict(zip(("NEUTRAL", "BLINK", "SLEEPY"), (x.read_bytes() for x in outs)))


def _default_hal_dir() -> Path:
    if os.environ.get("MAIPAI_FW_TREE_ROOT"):
        return Path(os.environ["MAIPAI_FW_TREE_ROOT"]) / "firmware" / "main" / "hal"
    return Path.home() / "esp" / "stackchan-rebuild" / "main-ref" / "firmware" / "main" / "hal"


def render(pack: bytes, recipes: dict, hal_dir: Path | None = None) -> str:
    check_pack(pack)
    hal_dir = hal_dir or _default_hal_dir()
    entry = pick_recipe(recipes)
    ids, pal = recipe_data(recipes, entry)
    first = render_first_frames(pack, recipes, hal_dir)
    out = [
        "/* Generated by scripts/embed-base-kit.py (patches SF198, SF208, SF272). The unit carries no face kit (SF272): only the default recipe and the three first frames of the plain Big eyes face that show when no pack is installed. Do not edit. */",
        "#pragma once",
        "#include <stdint.h>",
        "",
        f'#define MBK_DEFAULT_RECIPE_NAME "{entry["name"]}"   /* the one constant to change: which recipe a fresh robot shows */',
        "",
        "/* the default recipe: 13 part ids (eyes, brows, mouth, nose, top, glasses, cheeks, hat, facial, ears, neck, phones, head) and 17 RGB565 colors */",
        "static const struct { uint8_t ids[13]; uint16_t pal[17]; } MBK_DEFAULT_RECIPE = {",
        "    {" + ", ".join(str(v) for v in ids) + "},",
        "    {" + ", ".join(str(v) for v in pal) + "},",
        "};",
        "",
    ]
    for key in ("NEUTRAL", "BLINK", "SLEEPY"):
        blob = first[key]
        digest = hashlib.sha256(blob).hexdigest()
        out.extend([
            f"/* Firmware-rendered first frame {key.lower()}; RLE16 SHA-256 {digest}. */",
            f"static const uint8_t MBK_FIRST_{key}[{len(blob)}] = {{",
            *["    " + ", ".join(f"0x{b:02x}" for b in blob[i:i + 16]) + "," for i in range(0, len(blob), 16)],
            "};",
            f"#define MBK_FIRST_{key}_LEN {len(blob)}u",
            f'#define MBK_FIRST_{key}_SHA256 "{digest}"',
            "",
        ])
    return "\n".join(out)


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--pack", type=Path, default=PACK)
    ap.add_argument("--recipes", type=Path, default=RECIPES)
    ap.add_argument("--out", type=Path, default=OUT)
    ap.add_argument("--hal-dir", type=Path, default=None, help="firmware/main/hal from a replay tree")
    ap.add_argument("--check", action="store_true")
    a = ap.parse_args(argv)
    hal_dir = a.hal_dir or _default_hal_dir()
    text = render(a.pack.read_bytes(), json.loads(a.recipes.read_text()), hal_dir)
    if a.check:
        if not a.out.exists() or a.out.read_text() != text:
            print(f"{a.out} is out of date. Run python3 scripts/embed-base-kit.py.")
            return 1
        return 0
    a.out.write_text(text)
    print(f"wrote {a.out}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
