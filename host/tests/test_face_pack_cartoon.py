"""The Cartoon tab pack: built from the contact-sheet faces by scripts/face-kit-svg.py (also called as face-kit-pack.py --pack cartoon)."""

from __future__ import annotations

import hashlib
import json
import struct
import subprocess
import sys

from pathlib import Path

from maipai_body import kit_assets, kit_faces

ROOT = Path(__file__).resolve().parents[2]
PACK = ROOT / "host" / "maipai_body" / "face_packs" / "cartoon.mpk2"
SHELF = {"eyes": 0, "mouth": 2, "nose": 3, "top": 4, "cheeks": 6, "head": 12, "props": 13}


def _index():
    data = PACK.read_bytes()
    n = data[5]
    return data, {(shelf, pid): (off, ln) for shelf, pid, off, ln, _a, _b in (struct.unpack_from("<BBHHBB", data, 12 + 8 * i) for i in range(n))}


def test_the_pack_is_small_enough_and_readable_by_the_robot():
    data = PACK.read_bytes()
    assert data[:4] == b"MPK2" and len(data) <= 65535, f"the Cartoon pack is {len(data)} bytes; the asset kind holds 65,535. Draw fewer shapes."
    assert kit_assets.pack_version(data) <= 14
    assert struct.unpack_from("<I", data, 8)[0] == len(data)


def test_the_registry_row_matches_the_pack():
    row = json.loads((ROOT / "docs" / "design" / "kit-pack-versions.json").read_text())["packs"]["cartoon"]
    data = PACK.read_bytes()
    assert row["version"] == kit_assets.pack_version(data)
    assert row["sha256"] == hashlib.sha256(data).hexdigest(), "The Cartoon pack changed. Add its new SHA-256 to docs/design/kit-pack-versions.json."


def test_every_face_has_its_parts_in_the_pack_and_a_listing():
    _data, index = _index()
    entries = json.loads((ROOT / "host" / "maipai_body" / "face_kit_recipes_cartoon.json").read_text())["recipes"]
    tab = next(t for t in kit_faces.tab_list() if t["id"] == "cartoon")
    assert [e["name"] for e in entries] == tab["faces"] and len(entries) == 12
    assert (SHELF["head"], 1) in index and (SHELF["props"], 1) in index
    for e in entries:
        for shelf in ("eyes", "mouth"):
            assert (SHELF[shelf], e["ids"][SHELF[shelf]]) in index, f"{e['name']} lacks its {shelf} part"
        for shelf in ("nose", "cheeks", "top"):   # a face may have none of these (id 0)
            assert e["ids"][SHELF[shelf]] == 0 or (SHELF[shelf], e["ids"][SHELF[shelf]]) in index, f"{e['name']} lacks its {shelf} part"
        assert len(e["palette565"]) == 17
        assert kit_faces.pack_of(e["name"]) == "cartoon"
        assert kit_faces.get(e["name"])["id"] == e["name"]


def test_every_part_has_the_poses_the_frame_table_reads():
    data, index = _index()
    for (shelf, pid), (off, _ln) in index.items():
        if shelf in (SHELF["eyes"], SHELF["mouth"]):
            assert data[off + 1] == 16, "eyes and mouth parts carry 16 poses"


def test_the_pack_is_current_and_keeps_the_status_row_clear():
    out = subprocess.run([sys.executable, str(ROOT / "scripts" / "face-kit-pack.py"), "--pack", "cartoon", "--check"], capture_output=True, text=True)
    assert out.returncode == 0, out.stdout + "run: python3 scripts/face-kit-pack.py --pack cartoon"
    assert "status row" not in out.stdout


def test_every_face_has_the_four_detail_levels_and_the_full_look_is_level_3():
    data = json.loads((ROOT / "host" / "maipai_body" / "face_kit_recipes_cartoon.json").read_text())
    _blob, index = _index()
    own = {e["name"]: e["ids"] for e in data["recipes"]}
    for name, ids in own.items():
        by_level = {e["level"]: e["ids"] for e in data["ladder"] if e["character"] == name}
        assert sorted(by_level) == [0, 1, 2, 3], f"{name} needs levels 0 to 3"
        assert by_level[3] == ids, f"{name}: level 3 is the full look"
        bare = by_level[0]
        assert bare[3] == bare[4] == bare[6] == 0, f"{name}: level 0 is eyes and mouth only"
        for level in (1, 2, 3):   # each level only adds parts
            assert all(a == 0 or a == b for a, b in zip(by_level[level - 1], by_level[level])), f"{name}: level {level} drops a part"
        for level, got in by_level.items():
            for shelf in ("nose", "cheeks", "top"):
                num = {"nose": 3, "cheeks": 6, "top": 4}[shelf]
                assert got[num] == 0 or (num, got[num]) in index, f"{name} L{level} points at a missing {shelf} part"
