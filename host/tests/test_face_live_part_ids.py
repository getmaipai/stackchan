"""The live part ids the firmware core names are the Big eyes eyes part and the cute mouth part of the face pack (patch FP02): a reordered shelf fails here, not on the glass."""

from __future__ import annotations

import importlib.util
import json
import re
from pathlib import Path

from firmware_order_cores import cores_dir

ROOT = Path(__file__).resolve().parents[2]


def _pack_module():
    spec = importlib.util.spec_from_file_location("face_kit_pack", ROOT / "scripts" / "face-kit-pack.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_the_core_live_ids_are_the_bigeye_eyes_and_the_cute_mouth_of_the_pack(tmp_path_factory):
    pack = _pack_module()
    text = (cores_dir(tmp_path_factory) / "maipai_kitface_core.h").read_text()
    ids = {name: int(value) for name, value in re.findall(r"#define (MKF_LIVE_(?:EYES|MOUTH)_ID) (\d+)", text)}
    assert ids == {"MKF_LIVE_EYES_ID": pack.part_id("eyes", "bigeye"), "MKF_LIVE_MOUTH_ID": pack.part_id("mouth", "cute")}, (
        "The firmware core's live part ids no longer match the pack: set MKF_LIVE_EYES_ID and MKF_LIVE_MOUTH_ID in maipai_kitface_core.h to the ids of the bigeye eyes part and the cute mouth part."
    )


def test_a_shipped_recipe_still_uses_the_live_pair():
    pack = _pack_module()
    recipes = json.loads((ROOT / "host/maipai_body/face_kit_recipes.json").read_text())
    rows = [row for kind in ("calm", "ladder") for row in recipes.get(kind, [])]
    eyes, mouth = pack.part_id("eyes", "bigeye"), pack.part_id("mouth", "cute")
    assert [row for row in rows if row["ids"][0] == eyes and row["ids"][2] == mouth], (
        "No shipped recipe uses the live Big eyes pair, so the live path would never run. Check the recipe snapshot against the pack."
    )
