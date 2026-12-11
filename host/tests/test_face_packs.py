"""Every themed tab pack file in host/maipai_body/face_packs, and the one-command builder (scripts/face-kit-pack.py --pack <tab>)."""

from __future__ import annotations

import hashlib
import json
import struct
import subprocess
import sys

from pathlib import Path

import pytest

from maipai_body import kit_assets

ROOT = Path(__file__).resolve().parents[2]
PACK_DIR = ROOT / "host" / "maipai_body" / "face_packs"
PACKS = sorted(p.stem for p in PACK_DIR.glob("*.mpk2"))
REGISTRY = json.loads((ROOT / "docs" / "design" / "kit-pack-versions.json").read_text())["packs"]
BUILDER = ROOT / "scripts" / "face-kit-pack.py"


def _index(name):
    data = (PACK_DIR / f"{name}.mpk2").read_bytes()
    return data, {(s, i): (o, n) for s, i, o, n, _a, _b in (struct.unpack_from("<BBHHBB", data, 12 + 8 * k) for k in range(data[5]))}


def test_there_are_themed_packs_to_test():
    assert {"icons", "cartoon"} <= set(PACKS)


@pytest.mark.parametrize("name", PACKS)
def test_pack_size_version_and_registry_row(name):
    data = (PACK_DIR / f"{name}.mpk2").read_bytes()
    assert data[:4] == b"MPK2" and len(data) <= 65535, f"the {name} pack is {len(data)} bytes; the asset kind holds 65,535. Remove a face or simplify one."
    assert struct.unpack_from("<I", data, 8)[0] == len(data)
    version = kit_assets.pack_version(data)
    assert 1 <= version <= 14, f"the {name} pack is version {version}; the robot reads up to 14"
    row = REGISTRY[name]
    assert row["version"] == version and row["sha256"] == hashlib.sha256(data).hexdigest(), f"The {name} pack changed. Run: python3 scripts/face-kit-pack.py --pack {name}"


@pytest.mark.parametrize("name", PACKS)
def test_pack_faces_ladder_and_parts(name):
    _data, index = _index(name)
    more = json.loads((ROOT / "host" / "maipai_body" / f"face_kit_recipes_{name}.json").read_text())
    tab = next(t for t in json.loads((ROOT / "host" / "maipai_body" / "face_tabs.json").read_text())["tabs"] if t["id"] == name)
    assert [e["name"] for e in more["recipes"]] == tab["faces"], f"the {name} tab lists different faces than its recipes"
    for entry in more["recipes"] + more["ladder"]:
        assert len(entry.get("palette565") or more["palettes"][entry["palette"]]) == 17 and len(entry["ids"]) >= 13
        for shelf, pid in enumerate(entry["ids"]):
            assert pid == 0 or (shelf, pid) in index, f"{entry['name']} points at a part ({shelf}, {pid}) the {name} pack does not hold"
    for face in tab["faces"]:
        assert sorted(e["level"] for e in more["ladder"] if e["character"] == face) == [0, 1, 2, 3], f"{face} needs the levels 0 to 3"


@pytest.mark.parametrize("name", PACKS)
def test_pack_is_current(name):
    out = subprocess.run([sys.executable, str(BUILDER), "--pack", name, "--check"], capture_output=True, text=True)
    assert out.returncode == 0, out.stdout + f"run: python3 scripts/face-kit-pack.py --pack {name}"


def test_dry_run_prints_size_and_levels_and_writes_nothing():
    before = {p.name for p in PACK_DIR.glob("*")}
    out = subprocess.run([sys.executable, str(BUILDER), "--pack", "kawaii", "--dry-run"], capture_output=True, text=True)
    assert out.returncode == 0 and "of 65535 bytes" in out.stdout and "[4]" in out.stdout and "nothing written" in out.stdout
    assert {p.name for p in PACK_DIR.glob("*")} == before


def test_a_throwaway_tab_builds_in_a_temp_tree_and_checks_clean(tmp_path):
    base = [sys.executable, str(BUILDER), "--pack", "cartoon", "--out-dir", str(tmp_path), "--as", "testtab"]
    out = subprocess.run(base, capture_output=True, text=True)
    assert out.returncode == 0, out.stdout + out.stderr
    pack = tmp_path / "host" / "maipai_body" / "face_packs" / "testtab.mpk2"
    assert pack.read_bytes() == (PACK_DIR / "cartoon.mpk2").read_bytes()
    reg = json.loads((tmp_path / "docs" / "design" / "kit-pack-versions.json").read_text())["packs"]["testtab"]
    assert reg["sha256"] == hashlib.sha256(pack.read_bytes()).hexdigest()
    assert len(list((tmp_path / "host" / "maipai_body" / "static" / "faces").glob("*.png"))) == 60
    assert subprocess.run(base + ["--check"], capture_output=True, text=True).returncode == 0
    assert not (PACK_DIR / "testtab.mpk2").exists()


def test_an_oversized_pack_stops_with_a_plain_sentence(monkeypatch):
    import importlib.util

    spec = importlib.util.spec_from_file_location("face_kit_svg_t", ROOT / "scripts" / "face-kit-svg.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    monkeypatch.setattr(mod.PK, "encode_part", lambda shelf, poses: b"x" * 5000)
    import io
    import contextlib

    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        rc = mod.main(["kawaii", "--dry-run"])
    assert rc == 1 and "65,535" in buf.getvalue() and "Remove a face" in buf.getvalue()
