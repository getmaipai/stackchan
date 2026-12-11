# ruff: noqa: E501
"""The Icons face pack (host/maipai_body/face_packs/icons.mpk2): twelve flat faces built by scripts/face-kit-pack.py --pack icons.

Checks the committed files are current, the pack is inside the unit's limits, every recipe id points at a part the pack holds, every palette passes the kit's
contrast rules, no part reaches into the status row, and the unit's own parser composes every face in every frame."""

from __future__ import annotations

import importlib.util
import json
import shutil
import struct
import subprocess
from pathlib import Path

import pytest
from firmware_order_cores import cores_dir

ROOT = Path(__file__).resolve().parents[2]
needs_cc = pytest.mark.skipif(shutil.which("cc") is None, reason="no C compiler on this machine")
PACK = ROOT / "host" / "maipai_body" / "face_packs" / "icons.mpk2"
RECIPES = ROOT / "host" / "maipai_body" / "face_kit_recipes_icons.json"


def _load(name, rel):
    spec = importlib.util.spec_from_file_location(name, ROOT / "scripts" / rel)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


@pytest.fixture(scope="module")
def builder():
    return _load("face_kit_pack", "face-kit-pack.py")


@pytest.fixture(scope="module")
def art():
    return _load("face_kit_icons_art", "face-kit-icons-art.py")


def _index(pack: bytes):
    n = pack[5]
    out = set()
    for i in range(n):
        shelf, pid, _off, _ln, _a, _b = struct.unpack_from("<BBHHBB", pack, 12 + 8 * i)
        out.add((shelf, pid))
    return out


def test_committed_files_are_current(builder):
    pack, recipes = builder.build_icons()
    assert PACK.read_bytes() == pack, "run python3 scripts/face-kit-pack.py --pack icons and commit host/maipai_body/face_packs/icons.mpk2"
    assert RECIPES.read_text() == recipes, "run python3 scripts/face-kit-pack.py --pack icons and commit host/maipai_body/face_kit_recipes_icons.json"


def test_the_pack_is_inside_the_size_and_version_limits():
    pack = PACK.read_bytes()
    assert pack[:4] == b"MPK2" and pack[4] == 2
    assert len(pack) <= 65535, f"the Icons pack is {len(pack)} bytes, the asset kind holds 65,535"
    assert pack[6] <= 14, "the robot reader accepts kit version 14 at most (MPP_KIT_MAX_VERSION)"
    assert struct.unpack_from("<I", pack, 8)[0] == len(pack)


def test_every_recipe_id_points_at_a_part_the_pack_holds(builder):
    held = _index(PACK.read_bytes())
    data = json.loads(RECIPES.read_text())
    entries = data["recipes"] + data["ladder"]
    assert len(data["recipes"]) == 12 and len(data["ladder"]) == 48
    for entry in entries:
        assert len(entry["ids"]) == 14 and all(0 <= v <= 255 for v in entry["ids"])
        for shelf, num in builder.SHELF_NUM.items():
            pid = entry["ids"][num]
            if pid:
                assert (num, pid) in held, f"{entry['name']}: shelf {shelf} id {pid} is not in the pack. Rebuild the pack."
        assert (builder.PROPS_SHELF, 1) in held and entry["ids"][builder.SHELF_NUM["head"]] == 1, f"{entry['name']}: the head id must be 1 so the robot does not shrink the face"
        assert entry["palette"] in data["palettes"] and len(data["palettes"][entry["palette"]]) == 17


def test_ladder_levels_add_parts_and_level_three_is_the_full_look(art):
    for face in art.FACES:
        sizes = [len(art.level_look(face, lv)) for lv in range(4)]
        assert sizes == sorted(sizes) and sizes[0] >= 2, f"{face}: levels must only add parts, got {sizes}"
        assert art.level_look(face, 3) == art.LOOKS[face]


def test_every_palette_passes_the_contrast_rules(art):
    assert art.check_palettes() == []


def test_the_twelve_faces_are_in_the_icons_tab(art):
    tabs = json.loads((ROOT / "host" / "maipai_body" / "face_tabs.json").read_text())["tabs"]
    icons = next(t for t in tabs if t["id"] == "icons")
    assert icons["faces"] == art.FACES and len(art.FACES) == 12


def test_no_part_reaches_into_the_status_row(art):
    K = art.K
    for shelf, names in art.SHELVES.items():
        for name in names:
            if name == "none":
                continue
            for mode in dict.fromkeys(K.POSE_MODES.get(shelf, K.STATES)):
                y = K._top_edge(art.part_els(shelf, name, mode), False)
                need = K.BANNER_H + (K.SWAY_UP if shelf in K.MOVING_LAYERS else 0)
                assert y is None or y >= need - 1e-6, f"{shelf} {name} in pose {mode} reaches y {y:.1f}, must stay at or below {need}"
    for mode in dict.fromkeys(K.POSE_MODES["props"]):
        y = K._top_edge(art.props_els(mode), False)
        assert y is None or y >= K.BANNER_H + K.SWAY_UP - 1e-6, f"props {mode} reaches y {y}"


def test_every_face_draws_in_every_frame_emotion_and_level(art):
    K = art.K
    for face in art.FACES:
        for level in (0, 1, 2, 3, None):
            for frame in K.FRAMES:
                assert art.face_svg(face, level, frame=frame).startswith("<svg")
        for emotion in K.EMOTIONS:
            assert art.emotion_svg(face, emotion).startswith("<svg")


def test_the_faces_keep_their_approved_names_and_no_other_names_appear(art):
    assert [art.NAMES[f] for f in art.FACES] == ["Cracked Bot", "Gold Droid", "Sky Cutie", "Night Glare", "Wise Elder", "Spark Cheeks", "Star Eyes", "Handlebar", "Swamp Pal", "Moon Alien", "Ember Newt", "Mask Hero"]


C = r"""
#include <stdio.h>
#include <stdlib.h>
#include "maipai_kit_core.h"
int main(int argc, char** argv) {
    FILE* f = fopen(argv[1], "rb"); static uint8_t buf[70000]; size_t n = fread(buf, 1, sizeof buf, f); fclose(f);
    mpp_pack_t pk; if (mpp_parse(buf, (uint32_t)n, &pk)) { printf("parse failed\n"); return 1; }
    static uint16_t cv[MPP_FACE_W * MPP_FACE_H];
    for (int a = 2; a + 1 < argc; a += 2) {
        mk_recipe_t r; const char* why = "";
        if (mk_parse_recipe(argv[a], argv[a + 1], &r, &why)) { printf("recipe failed %s\n", why); return 2; }
        for (int fr = 0; fr < MK_FRAMES; fr++) {
            int layers = mk_render_frame(&pk, &r, fr, cv);
            if (layers <= 0) { printf("face %d frame %d layers %d\n", (a - 2) / 2, fr, layers); return 3; }
        }
    }
    printf("ok\n");
    return 0;
}
"""


def _hex565(v: int) -> str:
    r5, g6, b5 = (v >> 11) & 31, (v >> 5) & 63, v & 31
    return "%02x%02x%02x" % ((r5 << 3) | (r5 >> 2), (g6 << 2) | (g6 >> 4), (b5 << 3) | (b5 >> 2))


@needs_cc
def test_the_unit_parses_the_pack_and_composes_every_face_in_every_frame(tmp_path: Path, tmp_path_factory) -> None:
    data = json.loads(RECIPES.read_text())
    args = []
    for entry in data["recipes"]:
        args += [",".join(str(v) for v in entry["ids"][:13]), ",".join(_hex565(v) for v in data["palettes"][entry["palette"]])]
    (tmp_path / "t.c").write_text(C)
    subprocess.run(["cc", "-std=c99", "-Wall", "-Wextra", "-Werror", "-I", str(cores_dir(tmp_path_factory)), "-o", str(tmp_path / "t"), str(tmp_path / "t.c")], check=True)
    out = subprocess.run([str(tmp_path / "t"), str(PACK), *args], capture_output=True, text=True, check=True).stdout
    assert out.strip() == "ok", out
