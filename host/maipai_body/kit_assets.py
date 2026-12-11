# ruff: noqa: E501
# Placement: host (builds, signs and installs the face kit pack; the robot checks the signature itself)
"""The face kit pack as an installable asset (asset kind ``kit``): one pack item (MPK2, built by ``scripts/face-kit-pack.py`` from the playground's kit.json) signed the way every asset is (``asset_signing``: Ed25519 over the 128 byte header, which holds the SHA-256 of the pack), sent over the existing link with ``asset_transport`` and followed by the
character recipe through the robot tool ``self.character.set``.

Not decided by this host, so not invented here: the kind's number (it is the place of ``kit`` in ``schema/asset-kinds.json``; until the firmware's patch adds that row, ``install_kit``
says so in plain words) and the arguments of ``self.character.set`` (``set_character`` passes the recipe through as the firmware defines it: 13 part ids, 17 colors, a state).
"""

from __future__ import annotations

import importlib.util
from collections.abc import Callable
from pathlib import Path
from typing import Any

from maipai_body import asset_signing
from maipai_body.asset_transport import KINDS, AssetTransport, build_header

CHARACTER_TOOL = "self.character.set"
PACK_SCRIPT = Path(__file__).resolve().parents[2] / "scripts" / "face-kit-pack.py"
MAX_PACK = 65535  # the pack format's own cap (offsets are 16 bit); the unit's kind row can be smaller


class KitError(ValueError):
    """One plain sentence for the person."""


# A pack carries its own version (a 16 bit little endian number at byte 6 of the MPK2 header). The robot reports the newest version it can show as ``kit_max_version``;
# a pack above it gets nothing sent.
UNSUPPORTED_PACK = "This robot's software cannot show this face pack yet. Update the robot's software first."


def pack_version(pack: bytes) -> int:
    """The pack's own version, or 0 when the bytes are not an MPK2 pack."""
    if len(pack) < 8 or not pack.startswith(b"MPK2"):
        return 0
    return int.from_bytes(pack[6:8], "little")


def _answer(call: Callable[[str, str, dict], Any], unit: str, tool: str) -> dict[str, Any]:
    try:
        reply = call(unit, tool, {})
    except Exception:  # a robot that does not answer is "unknown", never a crash of the install page
        return {}
    return reply if isinstance(reply, dict) else {}


def unit_facts(call: Callable[[str, str, dict], Any], unit: str) -> dict[str, Any]:
    """What the robot says about its kit support: ``kit_max_version`` (when its software has the field) and the build number."""
    status, version = _answer(call, unit, "self.character.status"), _answer(call, unit, "self.version.get")
    facts: dict[str, Any] = {"tag": str(version.get("tag") or ""), "fw_build": version.get("fw_build")}
    for source in (status, version):
        if isinstance(source.get("kit_max_version"), int):
            facts["kit_max_version"] = source["kit_max_version"]
            break
    for source in (status, version):
        if isinstance(source.get("kit_version"), int):
            facts["kit_version"] = source["kit_version"]
            break
    return facts


def check_pack_supported(pack: bytes, facts: dict[str, Any]) -> None:
    """Refuse a pack newer than the robot can show. Raises ``KitError`` with one plain sentence."""
    version = pack_version(pack)
    if version == 0:
        return  # not a pack this host can read: the signing step says so
    limit = facts.get("kit_max_version")
    if isinstance(limit, int) and version > limit:
        raise KitError(UNSUPPORTED_PACK)   # a robot that does not report a limit refuses a pack it cannot show itself


NO_ROOM = "The robot has no room left for the face pictures, so the face was not changed. Remove a pack on the Packs page to free space, then pick the face again."
NO_KIT = "This robot's software has no kit faces yet, so it cannot show a face from the kit. Update the robot's software (System, then Updates), then pick the face again."


def support(pack: bytes, facts: dict[str, Any]) -> dict[str, Any]:
    """Whether the robot can show this pack, from what it reports: ``{"supported": True | False | None, "message": str}``.

    None means the robot did not answer (unknown, no notice). False carries one plain sentence with the next step."""
    if not facts or (facts.get("fw_build") is None and "kit_max_version" not in facts and "kit_version" not in facts and not facts.get("tag")):
        return {"supported": None, "message": ""}
    try:
        check_pack_supported(pack, facts)
    except KitError as error:
        limit = facts.get("kit_max_version")
        if isinstance(limit, int):
            return {"supported": False, "message": f"{error} It can show kit faces up to version {limit}; this host's pack is version {pack_version(pack)}. Update the robot's software (System, then Updates)."}
        return {"supported": False, "message": NO_KIT}
    if "kit_max_version" not in facts:
        return {"supported": False, "message": NO_KIT}
    return {"supported": True, "message": ""}


class KitInstallStore:
    """Per robot: the pack version this host installed and the robot software it saw, in one small JSON file (atomic write)."""

    def __init__(self, path: Path) -> None:
        self.path = Path(path)

    def _read(self) -> dict[str, Any]:
        import json

        try:
            data = json.loads(self.path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return {}
        return data if isinstance(data, dict) else {}

    def get(self, unit: str) -> dict[str, Any]:
        record = self._read().get(unit.lower())
        return record if isinstance(record, dict) else {}

    def record(self, unit: str, pack: bytes, facts: dict[str, Any]) -> None:
        import json
        import os
        import tempfile
        import time

        data = self._read()
        data[unit.lower()] = {
            "pack_version": pack_version(pack),
            "pack_bytes": len(pack),
            "firmware_tag": facts.get("tag", ""),
            "fw_build": facts.get("fw_build"),
            "kit_max_version": facts.get("kit_max_version"),
            "installed_at": int(time.time()),
        }
        self.path.parent.mkdir(parents=True, exist_ok=True)
        fd, tmp = tempfile.mkstemp(dir=self.path.parent, prefix=".kit-installs-")
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            json.dump(data, handle, indent=2)
            handle.write("\n")
        os.replace(tmp, self.path)


def sign_kit(pack: bytes, name: str, key_pem: bytes, version: int = 1) -> tuple[bytes, bytes]:
    """The header and the signature for a kit pack (kind ``kit``)."""
    if "kit" not in KINDS:
        raise KitError("This host does not know the kit kind of item yet. Update the host, then try again.")
    if not pack.startswith(b"MPK2") or not 0 < len(pack) <= MAX_PACK:
        raise KitError("That is not a face kit pack, or it is over the size a kit can have. Build it again with scripts/face-kit-pack.py.")
    key = asset_signing.load_pem_private_key(key_pem, None)
    if not isinstance(key, asset_signing.Ed25519PrivateKey):
        raise KitError("The signing key is not an Ed25519 key.")
    header = build_header(kind="kit", body=pack, name=name, version=version)
    return header, key.sign(header)


def build_pack(kit_json: Path | str, ids_out: Path | str | None = None) -> bytes:
    """Build the pack from the playground's kit.json with the firmware's own builder (``scripts/face-kit-pack.py``, which lands with the firmware's merge)."""
    if not PACK_SCRIPT.is_file():
        raise KitError("The kit builder (scripts/face-kit-pack.py) is not in this checkout yet. Update the checkout, then try again.")
    spec = importlib.util.spec_from_file_location("face_kit_pack", PACK_SCRIPT)
    module = importlib.util.module_from_spec(spec)  # type: ignore[arg-type]
    spec.loader.exec_module(module)  # type: ignore[union-attr]
    import json

    pack, ids = module.kit_pack(json.loads(Path(kit_json).read_text(encoding="utf-8")))
    if ids_out:
        Path(ids_out).write_text(json.dumps(ids, indent=2), encoding="utf-8")
    return pack


def install_kit(call: Callable[[str, str, dict], Any], unit: str, pack: bytes, key_pem: bytes, *, name: str = "kit", version: int = 1, store: "KitInstallStore | None" = None) -> None:
    """Sign the pack and send it with its signature, like a style. Refuses a pack the robot's software cannot show (nothing is sent). Raises ``KitError`` with a plain message when the robot refuses."""
    facts = unit_facts(call, unit)
    check_pack_supported(pack, facts)
    transport = AssetTransport(call)
    with transport.lock_for(unit):  # read the kit slot and install under one lock
        # The kit store holds one kit. Slot -1 means "first free slot", which a robot that already has a kit
        # answers with "no room"; so a reinstall goes into the slot the held kit sits in and never goes lower.
        held = next((item for item in transport.items(unit) if item["kind"] == "kit" and item["slot"] is not None), None)
        header, sig = sign_kit(pack, name, key_pem, max(version, held["version"]) if held else version)
        result = transport.install(unit, header, pack, slot=int(held["slot"]) if held else -1, sig=sig)
    if not result.ok and result.code in ("no_room", "pool_full"):
        raise KitError(NO_ROOM)
    if not result.ok:
        raise KitError(asset_signing.plain_refusal("face kit", result.message) or f"The face kit was not installed: {result.message} Fix that and try again.")
    if store is not None:
        store.record(unit, pack, facts)


def set_character(call: Callable[[str, str, dict], Any], unit: str, recipe: dict[str, Any]) -> Any:
    """Send the recipe (the part ids, the colors and the state, as the firmware's ``self.character.set`` defines them). The arguments go through as given."""
    return call(unit, CHARACTER_TOOL, dict(recipe))


def install_vendored_if_needed(call: Callable[[str, str, dict], Any], unit: str, key_path: Path | None = None, store_path: Path | None = None) -> str:
    """Install the bundled pack when needed; return a plain status line, or an empty string."""
    import os

    pack_path = Path(__file__).with_name("face_kit.mpk2")
    if not pack_path.is_file():
        raise KitError("The bundled face kit is missing. Restore host/maipai_body/face_kit.mpk2, then try again.")
    pack = pack_path.read_bytes()
    facts = unit_facts(call, unit)
    if "kit_max_version" not in facts:
        return "This robot's software cannot show kit faces yet. Update the robot's software (System, then Updates)."
    check_pack_supported(pack, facts)
    if isinstance(facts.get("kit_version"), int) and facts["kit_version"] >= pack_version(pack):
        return ""
    store = KitInstallStore(store_path or Path(os.environ.get("MAIPAI_BOT_DATA_DIR") or Path.home() / ".maipai") / "kit-installs.json")
    # The robot is authoritative when it reports what is installed. The host record is
    # only useful for older firmware that has no kit_version field.
    if "kit_version" not in facts and store.get(unit).get("pack_version") == pack_version(pack):
        return ""
    configured = key_path or (Path(os.environ["MAIPAI_DEV_KIT_SIGNING_KEY"]) if os.environ.get("MAIPAI_DEV_KIT_SIGNING_KEY") else None)
    if configured is None or not configured.is_file():
        return "No kit signing key is configured on this lab host, so the face kit install was skipped."
    install_kit(call, unit, pack, configured.read_bytes(), store=store)
    return ""


FACE_PREFIX = "face-"   # the install name of the one face the robot holds: "face-<recipe name>", for example "face-gold-droid-L2"
MPK_HEADER = 12
MPK_ENTRY = 8
PROPS_SHELF = 13


def slice_pack(pack: bytes, ids: list[int]) -> bytes:
    """A pack that holds only the parts one face needs: the part each shelf names in ``ids`` (13 shelves, 0 means none) and the mood marks (shelf 13, id ``ids[13]``).

    The robot composes a face only from the parts of its own recipe (the moods and speaking levels are poses inside those parts), so this one face is complete. The parts are
    copied byte for byte and the index is rebuilt. Raises ``KitError`` when the pack lacks a part the face names."""
    if len(pack) < MPK_HEADER or not pack.startswith(b"MPK2"):
        raise KitError("The face pack is not a whole face pack. Update the host, then pick the face again.")
    count = pack[5]
    entries = []
    for i in range(count):
        e = pack[MPK_HEADER + i * MPK_ENTRY : MPK_HEADER + (i + 1) * MPK_ENTRY]
        entries.append((e[0], e[1], int.from_bytes(e[2:4], "little"), int.from_bytes(e[4:6], "little")))
    want = [(shelf, int(pid)) for shelf, pid in enumerate(ids[:PROPS_SHELF]) if pid]
    if len(ids) > PROPS_SHELF and ids[PROPS_SHELF]:
        want.append((PROPS_SHELF, int(ids[PROPS_SHELF])))
    chosen = []
    for key in want:
        found = next((e for e in entries if (e[0], e[1]) == key), None)
        if found is None:
            if key[0] == PROPS_SHELF:
                continue  # a kit without the mood marks still draws
            raise KitError("The face pack lacks a part this face needs. Update the host, then pick the face again.")
        chosen.append(found)
    start = MPK_HEADER + len(chosen) * MPK_ENTRY
    index, body, offset = bytearray(), bytearray(), start
    for shelf, pid, off, length in chosen:
        index += bytes([shelf, pid]) + offset.to_bytes(2, "little") + length.to_bytes(2, "little") + b"\0\0"
        body += pack[off : off + length]
        offset += length
    total = start + len(body)
    header = b"MPK2" + bytes([pack[4], len(chosen), pack[6], 0]) + total.to_bytes(4, "little")
    return bytes(header) + bytes(index) + bytes(body)


def pack_file(pack: str) -> Path:
    """The bundled pack bytes of a face tab: face_kit.mpk2 for Classic, face_packs/<pack>.mpk2 for the others. A face is cut out of it before it is installed."""
    if pack == "classic":
        return Path(__file__).with_name("face_kit.mpk2")
    if not pack.replace("-", "").isalnum():
        raise KitError("That face pack name is not valid. Pick the face again.")
    return Path(__file__).with_name("face_packs") / f"{pack}.mpk2"


def face_slice(recipe_name: str) -> bytes:
    """The one-face kit for a recipe: its tab's pack cut down to the parts of that recipe."""
    from . import kit_faces

    path = pack_file(kit_faces.pack_of(recipe_name))
    if not path.is_file():
        raise KitError(f"The {path.stem} face pack is not in this host yet. Update the host, then pick the face again.")
    return slice_pack(path.read_bytes(), list(kit_faces.record(recipe_name)["ids"]))


def held_face(call: Callable[[str, str, dict], Any], unit: str) -> str | None:
    """The face the robot holds: its recipe name, "" when the robot has no kit installed (a new robot), None when the robot does not answer.

    The robot has no built-in face and keeps the one installed face across reboots. A kit installed before this naming (any name not starting with "face-") is reported as "legacy",
    which never equals a recipe name, so the next pick replaces it."""
    try:
        items = AssetTransport(call).items(unit)
    except Exception:  # a robot that does not answer is "unknown", never "empty": nothing is installed over a robot that could not be asked
        return None
    held = next((item for item in items if item["kind"] == "kit" and item["slot"] is not None), None)
    if held is None:
        return ""
    name = str(held.get("name") or "")
    return name[len(FACE_PREFIX):] if name.startswith(FACE_PREFIX) else "legacy"


def install_face_if_needed(call: Callable[[str, str, dict], Any], unit: str, recipe_name: str, key_path: Path | None = None, store_path: Path | None = None) -> str:
    """Make the robot hold exactly this one face (replacing whatever it held in the same install); return a plain status line or an empty string.

    Nothing is sent when the robot already holds this face at the bundled version or newer (the robot keeps it across reboots)."""
    pack = face_slice(recipe_name)
    facts = unit_facts(call, unit)
    if "kit_max_version" not in facts:
        return "This robot's software cannot show kit faces yet. Update the robot's software (System, then Updates)."
    held_version = facts.get("kit_version")
    if held_face(call, unit) == recipe_name and not (isinstance(held_version, int) and held_version < pack_version(pack)):
        return ""
    _install_named(call, unit, pack, FACE_PREFIX + recipe_name, key_path, store_path)
    return ""


def _install_named(call: Callable[[str, str, dict], Any], unit: str, pack: bytes, name: str, key_path: Path | None, store_path: Path | None) -> None:
    import os

    configured = key_path or (Path(os.environ["MAIPAI_DEV_KIT_SIGNING_KEY"]) if os.environ.get("MAIPAI_DEV_KIT_SIGNING_KEY") else None)
    if configured is None or not configured.is_file():
        raise KitError("No kit signing key is configured on this host, so the face could not be installed. Set it up, then pick the face again.")
    store = KitInstallStore(store_path or Path(os.environ.get("MAIPAI_BOT_DATA_DIR") or Path.home() / ".maipai") / "kit-installs.json")
    install_kit(call, unit, pack, configured.read_bytes(), name=name, store=store)
