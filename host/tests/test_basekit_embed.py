"""The face data in the app image (firmware patches SF198, SF208, SF272, SF273): the unit carries NO face kit, only the default recipe and the plain first frames; the generated header matches the recipe, the default recipe is bigeyes and its parts are in the source pack, and the boot rule holds."""

from __future__ import annotations

import importlib.util
import json
import os
import re
import shutil
import struct
import subprocess
import tempfile
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
PATCHES = ROOT / "firmware" / "patches"
PACK = ROOT / "docs" / "design" / "base-kit.mpk2"
RECIPES = ROOT / "docs" / "design" / "base-kit-recipes.json"
GOLDEN_RECIPES = ROOT / "host" / "tests" / "golden" / "face-kit" / "recipes.json"
HDR = "firmware/main/hal/maipai_basekit_data.h"
CORE = "firmware/main/hal/maipai_basekit_core.h"


def _script():
    spec = importlib.util.spec_from_file_location("embed_base_kit", ROOT / "scripts" / "embed-base-kit.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _header_patches(path: str = HDR) -> list[Path]:
    names = [line.strip() for line in (PATCHES / "ORDER").read_text().splitlines() if line.strip() and not line.startswith("#")]
    return [PATCHES / name for name in names if f"b/{path}" in (PATCHES / name).read_text(errors="replace")]


def _final(path: str) -> str:
    """Read the firmware tree when supplied, else reconstruct through the last ORDER patch touching the header."""
    tree = os.environ.get("MAIPAI_FW_TREE_ROOT")
    if tree:
        candidate = Path(tree) / path
        if candidate.is_file():
            return candidate.read_text()
    if shutil.which("git") is None:
        pytest.skip("git is not installed")
    with tempfile.TemporaryDirectory() as tmp:
        subprocess.run(["git", "init", "-q", tmp], check=True)
        for patch in _header_patches(path):
            run = subprocess.run(["git", "-C", tmp, "apply", f"--include={path}", str(patch)], capture_output=True, text=True)
            assert run.returncode == 0, run.stderr
        return (Path(tmp) / path).read_text()


def _pack_parts(pack: bytes) -> set[tuple[int, int]]:
    """The (shelf, id) pairs of the MPK2 index: a 12 byte header (count at byte 5), then 8 byte entries {shelf, id, offset u16, length u16, 0 u16}."""
    return {(pack[12 + 8 * i], pack[13 + 8 * i]) for i in range(pack[5])}


def test_the_header_carries_no_face_kit_only_the_plain_first_frames():
    text = _final(HDR)
    for gone in ("MBK_KIT_DATA", "MBK_KIT_SIZE", "MBK_KIT_SHA256"):
        assert gone not in text, f"{gone} is back in maipai_basekit_data.h: the unit has no built-in face pack (SF273). Remove it."
    sizes = [int(n) for n in re.findall(r"MBK_FIRST_(?:NEUTRAL|BLINK|SLEEPY)\[(\d+)\]", text)]
    assert len(sizes) == 3 and sum(sizes) < 12 * 1024, "the plain first frames grew past 12 KB; the app image must not carry a face pack"
    assert len(PACK.read_bytes()) <= 65535


def test_pack_is_a_whole_mpk2_pack():
    pack = PACK.read_bytes()
    assert pack[:4] == b"MPK2"
    assert struct.unpack("<I", pack[8:12])[0] == len(pack)


def test_default_recipe_is_bigeyes_and_equals_the_recipe_entry():
    recipes = json.loads(RECIPES.read_text())
    assert recipes["recommended_default"] == "bigeyes"
    entry = _script().pick_recipe(recipes)
    assert entry["name"] == "bigeyes" and entry["kind"] == "calm"
    text = _final(HDR)
    assert '#define MBK_DEFAULT_RECIPE_NAME "bigeyes"' in text
    block = re.search(r"MBK_DEFAULT_RECIPE = \{\s*\{([^}]*)\},\s*\{([^}]*)\},", text)
    ids = [int(v) for v in block.group(1).split(",")]
    pal = [int(v) for v in block.group(2).split(",")]
    assert ids == entry["ids"][:13]
    assert pal == entry["palette565"]  # the entry's own 17 RGB565 colors, the unit's mk_rgb565 form
    assert len(ids) == 13 and len(pal) == 17 and all(0 <= c <= 0xFFFF for c in pal)


def test_every_part_of_the_default_recipe_is_in_the_pack():
    entry = _script().pick_recipe(json.loads(RECIPES.read_text()))
    parts = _pack_parts(PACK.read_bytes())
    missing = [(shelf, pid) for shelf, pid in enumerate(entry["ids"][:13]) if pid != 0 and (shelf, pid) not in parts]
    assert not missing, f"the pack lacks (shelf, id) {missing} that the default recipe needs. Rebuild docs/design/base-kit.mpk2 with them."


def test_vendored_recipes_agree_with_the_golden_file_when_it_exists():
    if not GOLDEN_RECIPES.exists():
        pytest.skip("no golden recipes file here")
    mine, golden = json.loads(RECIPES.read_text()), json.loads(GOLDEN_RECIPES.read_text())
    for key in ("recommended_default", "calm", "recipes", "palettes"):
        assert mine[key] == golden[key], f"docs/design/base-kit-recipes.json differs from the golden recipes file in {key}. Copy the four keys over and run scripts/embed-base-kit.py."


def test_generator_output_equals_the_committed_header():
    text = _script().render(PACK.read_bytes(), json.loads(RECIPES.read_text()))
    assert text.rstrip("\n") == _final(HDR).rstrip("\n"), "run scripts/embed-base-kit.py and rebuild the patch"


def test_oversized_pack_fails_with_a_plain_sentence():
    with pytest.raises(SystemExit) as err:
        _script().check_pack(b"MPK2" + bytes(70000))
    assert "kit slot holds" in str(err.value)


def test_default_is_found_in_the_calm_list_and_a_missing_name_fails_plainly():
    mod = _script()
    recipes = {"recommended_default": "quiet", "recipes": [{"name": "bruno"}], "calm": [{"name": "quiet", "kind": "calm"}]}
    assert mod.pick_recipe(recipes)["name"] == "quiet"
    with pytest.raises(SystemExit) as err:
        mod.pick_recipe({"recommended_default": "nope", "recipes": [{"name": "bruno"}], "calm": []})
    assert "neither the recipes list nor the calm list" in str(err.value)


def test_recipe_colors_come_from_the_entry_else_the_named_palette():
    mod = _script()
    base = {"name": "x", "ids": list(range(13)), "palette": "p"}
    recipes = {"palettes": {"p": list(range(17))}}
    assert mod.recipe_data(recipes, base)[1] == list(range(17))
    assert mod.recipe_data(recipes, {**base, "palette565": list(range(100, 117))})[1] == list(range(100, 117))


@pytest.mark.skipif(shutil.which("cc") is None or shutil.which("git") is None, reason="no C compiler or git on this machine")
def test_boot_decision_core(tmp_path):
    (tmp_path / "hal").mkdir()
    (tmp_path / "hal" / "maipai_basekit_core.h").write_text(_final(CORE) + "\n")
    binary = tmp_path / "basekit_core_test"
    src = ROOT / "host" / "tests" / "firmware" / "basekit_core_test.c"
    build = subprocess.run(["cc", "-std=c99", "-Wall", "-Wextra", "-Werror", f"-I{tmp_path / 'hal'}", str(src), "-o", str(binary)], capture_output=True, text=True)
    assert build.returncode == 0, build.stderr[-2000:]
    run = subprocess.run([str(binary)], capture_output=True, text=True, timeout=60)
    assert run.returncode == 0, run.stdout + run.stderr
