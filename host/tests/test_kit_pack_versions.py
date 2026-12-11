# ruff: noqa: E501
"""A face kit pack change needs a new version byte (patch SF240).

The host installs its pack only when the robot's ``kit_version`` is below the pack's, so a pack that changes without a new version is never installed on a robot that holds the same number. These tests fail when the pack bytes change without a new
version and a new row in ``docs/design/kit-pack-versions.json``, and when the places that must agree on the version drift apart."""

from __future__ import annotations

import hashlib
import json
import re

from pathlib import Path

import pytest
from firmware_order_cores import cores_dir
from maipai_body import kit_assets

ROOT = Path(__file__).resolve().parents[2]
PACKS = {
    "docs/design/base-kit.mpk2": ROOT / "docs" / "design" / "base-kit.mpk2",
    "host/maipai_body/face_kit.mpk2": ROOT / "host" / "maipai_body" / "face_kit.mpk2",
    "host/tests/golden/face-kit/kit.mpk2": ROOT / "host" / "tests" / "golden" / "face-kit" / "kit.mpk2",
}
REGISTRY = json.loads((ROOT / "docs" / "design" / "kit-pack-versions.json").read_text())["versions"]


def test_every_copy_of_the_pack_is_the_same_bytes():
    blobs = {name: path.read_bytes() for name, path in PACKS.items()}
    assert len(set(blobs.values())) == 1, f"the packs differ: {sorted(blobs)}. Copy the one scripts/face-kit-pack.py wrote to all three places."


def test_a_changed_pack_has_a_new_version_and_a_registry_row():
    pack = PACKS["docs/design/base-kit.mpk2"].read_bytes()
    version = kit_assets.pack_version(pack)
    assert version == max(int(v) for v in REGISTRY), "the newest row of docs/design/kit-pack-versions.json is not this pack's version. Add the row for the new version."
    assert hashlib.sha256(pack).hexdigest() == REGISTRY[str(version)], (
        f"The face kit pack changed but its version byte is still {version}. Robots that already hold version {version} would never be updated. "
        "Raise KIT_VERSION in scripts/face-kit-pack.py, rebuild the packs, and add the new version with the pack's SHA-256 to docs/design/kit-pack-versions.json."
    )


def test_the_builder_writes_the_version_the_pack_carries():
    text = (ROOT / "scripts" / "face-kit-pack.py").read_text()
    builder = int(re.search(r"^KIT_VERSION = (\d+)", text, re.M).group(1))
    assert builder == kit_assets.pack_version(PACKS["docs/design/base-kit.mpk2"].read_bytes())


def test_the_unit_reads_and_the_provisioning_parser_accepts_this_version(tmp_path_factory):
    cores = cores_dir(tmp_path_factory)
    version = kit_assets.pack_version(PACKS["docs/design/base-kit.mpk2"].read_bytes())
    parts = (cores / "maipai_parts_core.h").read_text()
    prov = (cores / "maipai_prov_kit_core.h").read_text()
    reader = int(re.search(r"#define MPP_KIT_MAX_VERSION (\d+)", parts).group(1))
    parser = int(re.search(r"#define MPK_KIT_MAX_VERSION (\d+)", prov).group(1))
    assert reader == parser, "the reader and the provisioning parser must accept the same newest kit version"
    assert reader >= version, f"the unit's reader stops at kit version {reader} but the pack is {version}: the unit would refuse its own embedded kit. Raise MPP_KIT_MAX_VERSION."


def _vendored_call(answers):
    def call(_unit, tool, _args):
        return answers.get(tool, {})

    return call


def _install_outcome(monkeypatch, tmp_path, status):
    sent = []
    monkeypatch.setattr(kit_assets, "install_kit", lambda call, unit, pack, key, **kw: sent.append(len(pack)))
    key = tmp_path / "key.pem"
    key.write_bytes(b"x")
    out = kit_assets.install_vendored_if_needed(_vendored_call({"self.character.status": status, "self.version.get": {"fw_build": 12500, "tag": "v"}}), "aa:bb:cc:00:00:01", key_path=key, store_path=tmp_path / "installs.json")
    return sent, out


def test_a_robot_holding_the_older_pack_gets_the_new_one(monkeypatch, tmp_path):
    version = kit_assets.pack_version(PACKS["docs/design/base-kit.mpk2"].read_bytes())
    sent, out = _install_outcome(monkeypatch, tmp_path, {"kit_version": version - 1, "kit_max_version": version})
    assert len(sent) == 1 and out == ""


def test_a_robot_on_the_same_version_is_left_alone(monkeypatch, tmp_path):
    version = kit_assets.pack_version(PACKS["docs/design/base-kit.mpk2"].read_bytes())
    sent, _ = _install_outcome(monkeypatch, tmp_path, {"kit_version": version, "kit_max_version": version})
    assert sent == []


def test_a_robot_whose_software_stops_below_the_pack_is_refused_in_plain_words(monkeypatch, tmp_path):
    version = kit_assets.pack_version(PACKS["docs/design/base-kit.mpk2"].read_bytes())
    with pytest.raises(kit_assets.KitError, match="Update the robot's software"):
        _install_outcome(monkeypatch, tmp_path, {"kit_version": version - 2, "kit_max_version": version - 1})





def _themed_packs():
    return sorted((ROOT / "host" / "maipai_body" / "face_packs").glob("*.mpk2"))


def test_every_themed_pack_has_its_own_registry_row():
    rows = json.loads((ROOT / "docs" / "design" / "kit-pack-versions.json").read_text()).get("packs", {})
    assert _themed_packs(), "no themed pack in host/maipai_body/face_packs"
    for path in _themed_packs():
        pack = path.read_bytes()
        row = rows.get(path.stem)
        assert row, f"{path.name} has no row under \"packs\" in docs/design/kit-pack-versions.json. Add its version and SHA-256."
        assert row["version"] == kit_assets.pack_version(pack), f"{path.name} carries version {kit_assets.pack_version(pack)} but its row says {row['version']}. Update the row."
        assert row["sha256"] == hashlib.sha256(pack).hexdigest(), f"{path.name} changed without a new registry row. Rebuild it with scripts/face-kit-pack.py --pack {path.stem} and update the row."


def test_themed_packs_stay_inside_the_units_reader_limits(tmp_path_factory):
    cores = cores_dir(tmp_path_factory)
    reader = int(re.search(r"#define MPP_KIT_MAX_VERSION (\d+)", (cores / "maipai_parts_core.h").read_text()).group(1))
    for path in _themed_packs():
        pack = path.read_bytes()
        assert kit_assets.pack_version(pack) <= reader, f"{path.name} is newer than the unit's reader ({reader}). Lower its version byte or raise MPP_KIT_MAX_VERSION."
        assert len(pack) <= 65535, f"{path.name} is {len(pack)} bytes, the asset kind holds 65,535. Drop parts it does not use."
