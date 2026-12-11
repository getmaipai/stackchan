"""Variety rule for the themed face packs (Jesse, 2026-12-01): no two faces in a pack share eyes, mouth and nose,
and no part id is used by more than 3 faces. Also: every part id exists and every sheet is current."""
import importlib
import pathlib
import subprocess
import sys

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))
parts = importlib.import_module("face_parts")
specs = importlib.import_module("face_pack_specs")


@pytest.mark.parametrize("pack", sorted(specs.PACKS))
def test_pack_passes_variety_rule(pack):
    problems, line = parts.variety(specs.PACKS[pack]["faces"])
    assert not problems, line + "\n" + "\n".join(problems)


@pytest.mark.parametrize("pack", sorted(specs.PACKS))
def test_pack_part_ids_exist_and_ids_unique(pack):
    faces = specs.PACKS[pack]["faces"]
    assert len({f["id"] for f in faces}) == len(faces)
    for f in faces:
        if f.get("draw"):
            continue
        assert f["eyes"] in parts.EYES and f["mouth"] in parts.MOUTHS
        assert f.get("nose", "none") in parts.NOSES and f.get("brow", "none") in parts.BROWS
        assert f.get("head", "full") in parts.HEADS
        assert all(x in parts.EXTRAS for x in f.get("extras", []))


def test_the_rule_catches_a_repeat():
    a = dict(id="a", eyes="x", mouth="flat", nose="dot", pal={})
    b = dict(id="b", eyes="x", mouth="flat", nose="dot", pal={})
    assert parts.variety([a, b])[0]
    many = [dict(id=str(i), eyes="e%d" % i, mouth="m%d" % i, nose="dot", pal={}) for i in range(4)]
    assert any("nose dot" in p for p in parts.variety(many)[0])


def test_sheets_are_current():
    rc = subprocess.run([sys.executable, str(ROOT / "scripts" / "face-pack-sheet.py"), "--check"]).returncode
    assert rc == 0, "run: python3 scripts/face-pack-sheet.py"
