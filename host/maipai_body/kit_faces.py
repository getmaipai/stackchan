"""The kit faces the dashboard offers: the list of faces, the default, and the record the install writes.

The names come from the vendored snapshot face_kit_recipes.json (a copy of the playground's golden recipes,
kept honest by host/tests/test_face_kit_snapshot.py). The gallery reads this module, never a list typed in
code. The record is small and self-contained: the recipe name is the identity, and the part ids and the
palette let the robot draw the face without any table (the firmware's mk_parse_recipe reads the same two
strings).
"""

from __future__ import annotations

import json
import os
import re
from pathlib import Path
from urllib.parse import quote

PACK_VERSION = 10
SNAPSHOT_PATH = Path(__file__).with_name("face_kit_recipes.json")
# a recipe ids list carries 14 slots (the 13 shelves plus the mood props); the record carries the 13 part shelves
PART_ID_COUNT = 13
POSES = ["neutral", "happy", "thinking", "surprised", "sleepy", "speaking", "listening", "muted", "camera_off", "quiet", "error", "blink"]
PREVIEW_DEFAULT_BASE = "http://127.0.0.1:8795"


class KitFaceError(Exception):
    """A face the kit does not have; the message is what the dashboard shows."""


def _snapshot() -> dict:
    """The Classic snapshot plus the face lists of every themed pack file (face_kit_recipes_<pack>.json, same shape, only recipes, calm and ladder are read)."""
    data = json.loads(SNAPSHOT_PATH.read_text())
    for extra in sorted(SNAPSHOT_PATH.parent.glob("face_kit_recipes_*.json")):
        more = json.loads(extra.read_text())
        for key in ("recipes", "calm", "ladder"):
            data[key] = list(data.get(key, [])) + list(more.get(key, []))
        data["palettes"] = {**data.get("palettes", {}), **more.get("palettes", {})}
    return data


def _character_face(entry: dict) -> dict:
    """A character: its own recipe (no level) or one ladder variant (the entry has `character` and `level`)."""
    character = entry.get("character") or entry["name"]
    return {"id": entry["name"], "name": character, "kind": "character", "character": character,
            "level": entry.get("level"), "palette": entry["palette"]}


def _calm_face(entry: dict) -> dict:
    return {"id": entry["name"], "name": entry["name"], "kind": "calm", "character": None, "level": None,
            "palette": entry["palette"]}


TABS_PATH = Path(__file__).with_name("face_tabs.json")


def tab_list(path: Path | None = None) -> list[dict]:
    """The tabs from the data file: id, label, pack and the face ids each holds."""
    return json.loads((path or TABS_PATH).read_text())["tabs"]


def tab_of(face_id: str, tabs: list[dict] | None = None) -> str:
    """The tab id a face is listed under; a face in no list is in the first tab."""
    tabs = tabs if tabs is not None else tab_list()
    for tab in tabs:
        if face_id in tab["faces"] or LEVEL_SUFFIX.sub("", face_id) in tab["faces"]:
            return tab["id"]
    return tabs[0]["id"]


LEVEL_SUFFIX = re.compile(r"-L\d$")


def pack_of(recipe: str, tabs: list[dict] | None = None) -> str:
    """The pack name a recipe lives in ("classic" for the first tab); a level recipe like "x-L2" follows its face."""
    tabs = tabs if tabs is not None else tab_list()
    base = LEVEL_SUFFIX.sub("", recipe)
    for name in (recipe, base):
        for tab in tabs:
            if name in tab["faces"]:
                return str(tab["pack"])
    return str(tabs[0]["pack"])


def tabs_for_page(items: list[dict]) -> list[dict]:
    """Tabs the page shows: only those that hold at least one of the given faces, with a `tab` field added to each face."""
    tabs = tab_list()
    for item in items:
        item["tab"] = tab_of(item["id"], tabs)
    used = {item["tab"] for item in items}
    return [{"id": t["id"], "label": t["label"], "pack": t["pack"]} for t in tabs if t["id"] in used]


def faces() -> list[dict]:
    """The default view: each character as its OWN recipe (its full look; the ladder levels are optional variants), then every calm face."""
    data = _snapshot()
    out: list[dict] = []
    for entry in data["recipes"]:
        if entry.get("kind") == "character":
            out.append(_character_face(entry))
    for entry in data["calm"]:
        out.append(_calm_face(entry))
    return out


def levels(character: str) -> list[int]:
    """The optional variants the ladder has for a character, lowest first (level 2 is the character's own recipe)."""
    data = _snapshot()
    return sorted(entry["level"] for entry in data["ladder"] if entry.get("character") == character)


def default_face() -> dict:
    """The calm face named by recommended_default in the snapshot."""
    data = _snapshot()
    for entry in data["calm"]:
        if entry["name"] == data["recommended_default"]:
            return _calm_face(entry)
    raise KitFaceError("That face does not exist. Pick one from the list.")


def _entry(name: str) -> dict:
    data = _snapshot()
    for entry in data["recipes"] + data["ladder"] + data["calm"]:
        if entry["name"] == name and entry.get("kind") != "object":
            return entry
    raise KitFaceError("That face does not exist. Pick one from the list.")


def get(name: str) -> dict:
    """One face by recipe name, or a plain sentence to pick from the list."""
    entry = _entry(name)
    if entry.get("kind") == "calm":
        return _calm_face(entry)
    return _character_face(entry)


def _rgb565_to_hex(value: int) -> str:
    """One 565 value to a six-hex rrggbb: each channel shifts left and its top bits copy into the low bits."""
    r5, g6, b5 = (value >> 11) & 0x1F, (value >> 5) & 0x3F, value & 0x1F
    r, g, b = (r5 << 3) | (r5 >> 2), (g6 << 2) | (g6 >> 4), (b5 << 3) | (b5 >> 2)
    return "%02x%02x%02x" % (r, g, b)


def record(name: str) -> dict:
    """The face_kit object the install writes: {recipe, ids, palette, pack_version}."""
    entry = _entry(name)
    palette565 = entry.get("palette565") or _snapshot()["palettes"].get(entry.get("palette"), [])  # a recipe names its palette
    if len(palette565) != 17:
        raise KitFaceError("That face does not exist. Pick one from the list.")
    return {
        "recipe": name,
        "ids": [int(v) for v in entry["ids"][:PART_ID_COUNT]],
        "palette": ",".join(_rgb565_to_hex(v) for v in palette565),
        "pack_version": PACK_VERSION,
    }


def _emotion_names() -> set[str]:
    """The emotion names the face server knows: the emotions list plus the alias names."""
    data = _snapshot()
    names = {name for name in data["emotions"] if isinstance(name, str)}
    names.update(name for name in data.get("emotion_aliases", {}) if isinstance(name, str))
    return names


def preview_url(recipe: str, pose: str, emotion: str | None = None, base: str | None = None) -> str:
    """The face server's preview URL: <base>/face.png?recipe=&pose=[&emotion=], values URL-encoded.

    ``base`` is the argument, else the MAIPAI_DEV_FACE_URL environment, else 127.0.0.1:8795. The recipe must be a
    face name, the pose one of POSES, and the emotion (optional) one of the snapshot's emotion or alias names."""
    get(recipe)
    if pose not in POSES:
        raise KitFaceError("That pose does not exist. Pick one from the list.")
    if emotion is not None and emotion not in _emotion_names():
        raise KitFaceError("That emotion does not exist. Pick one from the list.")
    root = (base or os.environ.get("MAIPAI_DEV_FACE_URL") or PREVIEW_DEFAULT_BASE).rstrip("/")
    parts = ["recipe=" + quote(recipe, safe=""), "pose=" + quote(pose, safe="")]
    if emotion is not None:
        parts.append("emotion=" + quote(emotion, safe=""))
    return root + "/face.png?" + "&".join(parts)


def kit_record_keys(name: str) -> dict[str, str]:
    """Flat setup-record keys for a non-default recipe; the default recipe is composed by the robot."""
    face = get(name)
    if name == default_face()["id"]:
        return {}
    value = record(name)
    ids = value["ids"]
    if len(ids) != PART_ID_COUNT or any(not 0 <= int(item) <= 255 for item in ids):
        raise KitFaceError("That face does not exist. Pick one from the list.")
    if not re.fullmatch(r"[a-z0-9-]{1,24}", name.lower()):
        raise KitFaceError("That face does not exist. Pick one from the list.")
    palette = value["palette"]
    if len(palette.split(",")) != 17 or any(not re.fullmatch(r"[0-9a-f]{6}", item) for item in palette.split(",")):
        raise KitFaceError("That face does not exist. Pick one from the list.")
    return {"kit_recipe": name.lower(), "kit_ids": ",".join(map(str, ids)), "kit_pal": palette, "kit_ver": str(PACK_VERSION)}
