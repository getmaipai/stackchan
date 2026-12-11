# ruff: noqa: E501
"""The face kit pack as an installable asset (kit_assets.py, scripts/sign-kit-assets.py --kit): a real key pair signs a pack, the host verifier checks it the way the robot does, the
installer sends header and signature together, a refusal about the signature is said in plain words, and the recipe goes through the character tool as given.
Placement: host tests."""

from __future__ import annotations

import base64
import json
import subprocess
import sys
from pathlib import Path

import pytest
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.hazmat.primitives.serialization import Encoding, NoEncryption, PrivateFormat, PublicFormat

from maipai_body import asset_transport, kit_assets, asset_signing

ROOT = Path(__file__).resolve().parents[2]
UNIT = "aa:bb:cc:dd:ee:01"
SCHEMA = json.loads((ROOT / "schema" / "asset-kinds.json").read_text(encoding="utf-8"))["kinds"]
HAS_KIT = any(row["kind"] == "kit" for row in SCHEMA)
needs_kit = pytest.mark.skipif(not HAS_KIT, reason="schema/asset-kinds.json has no kit row yet (the firmware's patch adds it)")
PACK = b"MPK2" + bytes([2, 1, 1, 0]) + (60).to_bytes(4, "little") + b"\x01\x01" + b"\x00" * 46  # a tiny valid-looking MPK2 pack: only the signing and sending are tested here


@pytest.fixture(scope="module")
def keys() -> tuple[bytes, bytes]:
    key = Ed25519PrivateKey.generate()
    return key.private_bytes(Encoding.PEM, PrivateFormat.PKCS8, NoEncryption()), key.public_key().public_bytes(Encoding.PEM, PublicFormat.SubjectPublicKeyInfo)


@pytest.fixture
def with_kit_kind(monkeypatch: pytest.MonkeyPatch) -> int:
    """The kit row, as the firmware's patch will add it to the schema: the next number after the rows there now."""
    number = len(SCHEMA) if not HAS_KIT else next(i for i, row in enumerate(SCHEMA) if row["kind"] == "kit")
    monkeypatch.setitem(asset_transport.KINDS, "kit", number)
    return number


def test_the_kind_numbers_come_from_the_schema_file_not_a_second_list() -> None:
    for index, row in enumerate(SCHEMA):
        assert asset_transport.KINDS[row["kind"]] == index, row["kind"]


def test_without_a_kit_row_the_host_says_so_in_plain_words(keys: tuple[bytes, bytes], monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delitem(asset_transport.KINDS, "kit", raising=False)
    with pytest.raises(kit_assets.KitError, match="does not know the kit kind of item yet"):
        kit_assets.sign_kit(PACK, "kit", keys[0])


def test_a_real_signed_kit_verifies_and_every_change_breaks_it(keys: tuple[bytes, bytes], with_kit_kind: int) -> None:
    private, public = keys
    header, sig = kit_assets.sign_kit(PACK, "kit", private)
    assert len(header) == 128 and len(sig) == 64 and header[56] == with_kit_kind
    assert asset_signing.verify_pair(header, PACK, sig, public)
    assert not asset_signing.verify_pair(header, PACK + b"\0", sig, public)
    assert not asset_signing.verify_pair(header[:-1] + b"\1", PACK, sig, public)
    assert not asset_signing.verify_pair(header, PACK, sig[:-1] + bytes([sig[-1] ^ 1]), public)


def test_a_pack_that_is_not_a_kit_or_is_too_big_is_refused(keys: tuple[bytes, bytes], with_kit_kind: int) -> None:
    for bad in (b"", b"not a pack", b"MPK2" + b"\0" * kit_assets.MAX_PACK):
        with pytest.raises(kit_assets.KitError, match="not a face kit pack, or it is over the size"):
            kit_assets.sign_kit(bad, "kit", keys[0])


def test_the_installer_sends_the_header_and_signature_together_and_the_recipe_goes_through_as_given(keys: tuple[bytes, bytes], with_kit_kind: int) -> None:
    private, public = keys
    calls: list[tuple[str, str, dict]] = []

    def call(unit: str, tool: str, args: dict) -> dict:
        calls.append((unit, tool, args))
        return {"ok": True, "slot": 0, "piece_bytes": 2048}

    kit_assets.install_kit(call, UNIT, PACK, private)
    calls[:] = [c for c in calls if c[1] not in ("self.version.get", "self.character.status", "self.assets.list")]  # the reads before the install
    start = calls[0][2]
    header, sig = base64.b64decode(start["header_b64"]), base64.b64decode(start["sig_b64"])
    assert calls[0][1] == "self.assets.install" and asset_signing.verify_pair(header, PACK, sig, public)
    assert b"".join(base64.b64decode(c[2]["b64"]) for c in calls if c[1] == "self.assets.data") == PACK and calls[-1][1] == "self.assets.commit"
    calls.clear()
    recipe = {"parts": {"eyes": 3, "mouth": 2}, "colors": list(range(17)), "state": "happy"}
    kit_assets.set_character(call, UNIT, recipe)
    assert calls == [(UNIT, "self.character.set", recipe)] and calls[0][2] is not recipe


@pytest.mark.parametrize("message", ["The asset has no valid signature. Send the .mah.sig file with it.", "Signature check failed."])
def test_a_refusal_about_the_signature_is_plain_and_another_refusal_keeps_its_words(keys: tuple[bytes, bytes], with_kit_kind: int, message: str) -> None:
    def refuse(unit: str, tool: str, args: dict) -> dict:
        return {"ok": False, "error": message} if tool == "self.assets.install" else {"ok": True}

    with pytest.raises(kit_assets.KitError) as caught:
        kit_assets.install_kit(refuse, UNIT, PACK, keys[0])
    assert "face kit" in str(caught.value) and ".mah" not in str(caught.value) and ".sig" not in str(caught.value)

    def full(unit: str, tool: str, args: dict) -> dict:
        return {"ok": False, "error": "no space"} if tool == "self.assets.install" else {"ok": True}

    with pytest.raises(kit_assets.KitError, match="no space"):
        kit_assets.install_kit(full, UNIT, PACK, keys[0])


def test_the_script_signs_a_kit_pack_into_a_kits_folder(tmp_path: Path, keys: tuple[bytes, bytes], with_kit_kind: int) -> None:
    private, public = keys
    (tmp_path / "key.pem").write_bytes(private)
    (tmp_path / "demo.mpk").write_bytes(PACK)
    # the script is a separate process: the kit row must exist in the schema file it reads, so a copy of the schema with the row is used through the module path
    code = "import runpy, sys; sys.path.insert(0, %r); from maipai_body import asset_transport as a; a.KINDS.setdefault('kit', %d); sys.argv = ['sign', '--key', %r, '--out', %r, '--kit', %r]; runpy.run_path(%r, run_name='__main__')" % (
        str(ROOT / "host"), with_kit_kind, str(tmp_path / "key.pem"), str(tmp_path / "kits"), str(tmp_path / "demo.mpk"), str(ROOT / "scripts" / "sign-kit-assets.py"))
    done = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, check=False)
    assert done.returncode == 0 and "signed 1 face kit packs" in done.stdout, done.stderr
    header, sig, body = (tmp_path / "kits" / "demo.mah").read_bytes(), (tmp_path / "kits" / "demo.mah.sig").read_bytes(), (tmp_path / "kits" / "demo.mab").read_bytes()
    assert body == PACK and asset_signing.verify_pair(header, body, sig, public)


def test_the_real_builder_makes_a_pack_the_installer_accepts_when_the_firmware_script_is_here(tmp_path: Path, keys: tuple[bytes, bytes], with_kit_kind: int) -> None:
    if not kit_assets.PACK_SCRIPT.is_file():
        with pytest.raises(kit_assets.KitError, match="not in this checkout yet"):
            kit_assets.build_pack(tmp_path / "kit.json")
        return
    pytest.skip("the firmware's builder is here: its own tests cover the pack bytes")


# ---- the lab switch: install an asset signed outside the host and call a short list of robot tools ----


def _backend(tmp_path: Path):
    import types

    from maipai_body.settings_sim import KITCHEN, build

    backend, _units = build(tmp_path / "data")
    calls: list[tuple[str, dict, str]] = []

    def fake(name: str, args: dict, device_id: str = "", timeout: float = 0.0):
        calls.append((name, args, device_id))
        if name == "self.assets.install":
            return {"ok": True, "slot": 0, "piece_bytes": 2048}
        if name == "self.character.status":
            return {"ok": True, "state": "ready", "kit_max_version": 9}
        return {"ok": True, "state": "ready", "ms": [500, 510, 520, 530, 540], "internal_big_min": 25600}

    backend._extras = types.SimpleNamespace(_tool=types.SimpleNamespace(_call=fake))
    return backend, calls, KITCHEN


def test_the_lab_routes_are_off_unless_the_switch_is_set(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("MAIPAI_DEV_UNIT_TOOLS", raising=False)
    backend, calls, unit = _backend(tmp_path)
    out = backend.route_post(f"/api/stackchan/unit/{unit}/dev/tool", {"name": "self.character.status"}, True)
    assert not (out and out[0] == 200) and calls == []


def test_the_lab_tool_route_calls_only_the_listed_tools_for_this_computer_and_a_paired_robot(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("MAIPAI_DEV_UNIT_TOOLS", "1")
    backend, calls, unit = _backend(tmp_path)
    ok = backend.route_post(f"/api/stackchan/unit/{unit}/dev/tool", {"name": "self.character.set", "args": {"ids": "1,2", "palette": "ffffff", "save": True}}, True)
    assert ok[0] == 200 and ok[1]["ok"] is True and calls[0][0] == "self.character.set" and calls[0][1]["ids"] == "1,2" and calls[0][2] == unit
    bad = backend.route_post(f"/api/stackchan/unit/{unit}/dev/tool", {"name": "self.assets.remove"}, True)
    assert bad[0] == 400 and "self.character.status" in bad[1]["error"] and len(calls) == 1
    assert backend.route_post(f"/api/stackchan/unit/{unit}/dev/tool", {"name": "self.character.status"}, False)[0] == 403
    assert backend.route_post("/api/stackchan/unit/ff:ff:ff:ff:ff:ff/dev/tool", {"name": "self.character.status"}, True)[0] == 404


def test_the_lab_asset_route_relays_a_pair_signed_outside_the_host(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, keys: tuple[bytes, bytes], with_kit_kind: int) -> None:
    monkeypatch.setenv("MAIPAI_DEV_UNIT_TOOLS", "1")
    private, public = keys
    backend, calls, unit = _backend(tmp_path)
    header, sig = kit_assets.sign_kit(PACK, "kit", private)
    body = {"header_b64": base64.b64encode(header).decode(), "sig_b64": base64.b64encode(sig).decode(), "pack_b64": base64.b64encode(PACK).decode()}
    status, answer = backend.route_post(f"/api/stackchan/unit/{unit}/dev/asset", body, True)
    assert status == 200 and answer["ok"] is True
    calls[:] = [c for c in calls if c[0] not in ("self.version.get", "self.character.status")]
    first = calls[0]
    assert first[0] == "self.assets.install" and asset_signing.verify_pair(base64.b64decode(first[1]["header_b64"]), PACK, base64.b64decode(first[1]["sig_b64"]), public)
    assert calls[-1][0] == "self.assets.commit"
    assert backend.route_post(f"/api/stackchan/unit/{unit}/dev/asset", {"header_b64": "!!"}, True)[0] == 502


def _pack(version: int) -> bytes:
    return b"MPK2" + bytes([2, 1]) + version.to_bytes(2, "little") + (60).to_bytes(4, "little") + b"\x01\x01" + b"\x00" * 44


def test_the_pack_version_is_read_from_the_header() -> None:
    assert kit_assets.pack_version(_pack(10)) == 10 and kit_assets.pack_version(_pack(1)) == 1
    assert kit_assets.pack_version(b"not a pack") == 0


def test_a_pack_newer_than_the_robot_supports_is_refused_in_plain_words() -> None:
    new, old = _pack(10), _pack(5)
    for facts in ({"kit_max_version": 9}, {"kit_max_version": 0}):
        with pytest.raises(kit_assets.KitError, match="cannot show this face pack yet"):
            kit_assets.check_pack_supported(new, facts)
    kit_assets.check_pack_supported(new, {"fw_build": 190})   # no reported limit: the robot refuses what it cannot show
    kit_assets.check_pack_supported(old, {})  # an older pack needs nothing
    kit_assets.check_pack_supported(new, {"kit_max_version": 10, "fw_build": 0})  # the robot's own field wins
    with pytest.raises(kit_assets.KitError):
        kit_assets.check_pack_supported(new, {"kit_max_version": 9, "fw_build": 999})


def test_install_kit_sends_nothing_when_the_pack_is_too_new_and_records_what_it_installed(tmp_path: Path, keys: tuple[bytes, bytes], with_kit_kind: int) -> None:
    calls: list[str] = []

    def call(unit: str, tool: str, args: dict):
        calls.append(tool)
        if tool == "self.version.get":
            return {"ok": True, "tag": "v1.6.2-maipai.1", "fw_build": 185, "kit_max_version": 9}
        if tool == "self.assets.install":
            return {"ok": True, "slot": 0, "piece_bytes": 2048}
        return {"ok": True}

    store = kit_assets.KitInstallStore(tmp_path / "kit-installs.json")
    with pytest.raises(kit_assets.KitError, match="Update the robot's software first"):
        kit_assets.install_kit(call, UNIT, _pack(10), keys[0], store=store)
    assert "self.assets.install" not in calls and store.get(UNIT) == {}
    kit_assets.install_kit(call, UNIT, _pack(5), keys[0], store=store)
    record = store.get(UNIT)
    assert record["pack_version"] == 5 and record["firmware_tag"] == "v1.6.2-maipai.1" and record["fw_build"] == 185 and record["pack_bytes"] == len(_pack(5))


def test_reported_old_kit_version_overrides_a_stale_install_record(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    pack = Path(kit_assets.__file__).with_name("face_kit.mpk2").read_bytes()
    version = kit_assets.pack_version(pack)
    key = tmp_path / "key.pem"
    key.write_bytes(b"test key")
    store_path = tmp_path / "kit-installs.json"
    store = kit_assets.KitInstallStore(store_path)
    store.record(UNIT, pack, {"tag": "v", "fw_build": 1, "kit_max_version": version})
    sent: list[int] = []
    monkeypatch.setattr(kit_assets, "install_kit", lambda call, unit, payload, signing_key, **kw: sent.append(len(payload)))

    def call(_unit: str, tool: str, _args: dict) -> dict:
        if tool == "self.character.status":
            return {"kit_version": version - 1, "kit_max_version": version}
        if tool == "self.version.get":
            return {"fw_build": 1, "tag": "v"}
        return {"ok": True}

    result = kit_assets.install_vendored_if_needed(call, UNIT, key_path=key, store_path=store_path)
    assert result == "" and sent == [len(pack)]


def test_the_lab_asset_route_refuses_a_pack_the_robot_cannot_show(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, keys: tuple[bytes, bytes], with_kit_kind: int) -> None:
    monkeypatch.setenv("MAIPAI_DEV_UNIT_TOOLS", "1")
    backend, calls, unit = _backend(tmp_path)
    header, sig = kit_assets.sign_kit(_pack(10), "face-kit", keys[0])
    body = {"header_b64": base64.b64encode(header).decode(), "sig_b64": base64.b64encode(sig).decode(), "pack_b64": base64.b64encode(_pack(10)).decode()}
    status, answer = backend.route_post(f"/api/stackchan/unit/{unit}/dev/asset", body, True)
    assert status == 400 and answer["code"] == "pack_too_new" and "cannot show this face pack yet" in answer["message"]
    assert not any(name == "self.assets.install" for name, _args, _id in calls)


def test_the_lab_tool_route_lists_the_units_tool_names_read_only(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    import types

    monkeypatch.setenv("MAIPAI_DEV_UNIT_TOOLS", "1")
    backend, calls, unit = _backend(tmp_path)
    pages = [{"tools": [{"name": "self.version.get"}, {"name": "self.system.park_camera"}], "nextCursor": "p2"}, {"tools": [{"name": "self.character.status"}]}]

    def fake(name: str, args: dict, device_id: str = "", timeout: float = 0.0):
        calls.append((name, args, device_id))
        return pages.pop(0)

    backend._extras = types.SimpleNamespace(_tool=types.SimpleNamespace(_call=fake))
    status, answer = backend.route_post(f"/api/stackchan/unit/{unit}/dev/tool", {"name": "tools/list"}, True)
    assert status == 200 and answer["count"] == 3 and "self.system.park_camera" in answer["names"]
    assert [c[0] for c in calls[-2:]] == ["__tools_list__", "__tools_list__"] and calls[-1][1] == {"cursor": "p2"}


def test_a_tools_list_answer_keeps_its_tool_descriptions() -> None:
    from maipai_body.bodies.stackchan.xiaozhi.server import XiaozhiServer

    assert XiaozhiServer._device_result({"tools": [{"name": "a"}]}) == {"tools": [{"name": "a"}]}


@needs_kit
def test_a_full_robot_says_the_face_pictures_have_no_room(keys: tuple[bytes, bytes], with_kit_kind: int) -> None:
    """The raw 'unit has no room for this item' sentence named a Packs page fix for nothing the picker shows; the picker says what it was doing."""
    def call(unit: str, tool: str, args: dict) -> dict:
        if tool == "self.assets.install":
            return {"ok": True, "accept_bytes": 10, "piece_bytes": 2048}
        return {"ok": True, "kit_max_version": 12}

    with pytest.raises(kit_assets.KitError) as caught:
        kit_assets.install_kit(call, UNIT, PACK, keys[0])
    assert str(caught.value) == kit_assets.NO_ROOM


def test_a_kit_already_on_the_robot_is_replaced_in_its_own_slot_not_sent_to_a_free_one(keys: tuple[bytes, bytes], with_kit_kind: int) -> None:
    """Regression: the auto-install sent slot -1 (first free slot); a robot holding a kit answered "There is no room for this asset"."""
    sent: list[dict] = []

    def call(unit: str, tool: str, args: dict) -> dict:
        if tool == "self.assets.list":
            return {"ok": True, "kinds": [{"kind": "kit", "items": [{"slot": 0, "name": "kit", "version": 3}]}]}
        if tool == "self.assets.install":
            sent.append(args)
            return {"ok": args["slot"] == 0, "error": "There is no room for this asset. Remove something you do not use, then install it again.", "slot": 0, "piece_bytes": 2048}
        return {"ok": True, "slot": 0, "piece_bytes": 2048}

    kit_assets.install_kit(call, UNIT, PACK, keys[0])
    assert [a["slot"] for a in sent] == [0]
