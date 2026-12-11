# ruff: noqa: E501
"""Characters on the host: who the robot is (persona, face and voice) as one choice (docs/design/characters.md).

The files: the six that ship with the host (``characters/*.json``, read-only, "signed") and the person's own copies in
``<config dir>/characters/`` ("owner"). Every file is checked against ``schema/character.json`` before use; a bad file is listed with its one
line problem and skipped. A character holds no field for the lock, the child gate, the movement limiter, the privacy marks or the cues,
so choosing one cannot change them.

What reaches the robot depends on the brain route (``ROUTE_SENT``): your own model gets all of it, MaiPai Home gets the face and the
language (Home owns the persona and the voices), a hosted vendor gets the face and the screen language only. The face goes through the
existing face settings (``faces.FaceService``); the persona, speed and pitch go into the unit's saved settings, which the own-model brain
and the speech output already read. The face is one kit recipe name; ``faces.FaceService.set_recipe`` installs the kit when the unit needs it and sets the look.

Placement: host. No Home code, no firmware change, no new unit storage.
"""

from __future__ import annotations

import copy
import json
import os
import re
import tempfile
import threading
import tomllib
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from typing import Any, Protocol

from maipai_body import faces as face_settings
from maipai_body import kit_faces

SHIPPED_DIR = Path(__file__).parent / "characters"
EM_DASH = "\u2014"
ROUTES = ("own", "home", "stock")
ID_PATTERN = re.compile(r"^[a-z][a-z0-9_]{1,11}$")
# What the host sends to the unit and its speech output, by route (docs/design/characters.md, "How a character reaches the robot").
ROUTE_SENT: dict[str, frozenset[str]] = {
    "own": frozenset({"recipe", "lang", "persona", "speed", "pitch", "voice"}),
    "home": frozenset({"recipe", "lang"}),
    "stock": frozenset({"recipe", "lang"}),
}
# What the edit page shows and accepts, by route (dotted paths into the file). The stock vendor owns persona, voice and wake.
_COMMON = {"name", "about", "face.recipe"}
ROUTE_EDIT: dict[str, frozenset[str]] = {
    "own": frozenset(_COMMON | {"lang", "persona", "voice.speed", "voice.pitch", "voice.ids.local", "wake"}),
    "home": frozenset(_COMMON | {"lang", "persona", "voice.speed", "voice.pitch", "voice.ids.home", "wake"}),
    "stock": frozenset({"name", "face.recipe"}),
}
DEFAULT_PERSONA = "You are a helpful robot. Keep spoken replies concise."


class CharacterError(ValueError):
    """A refused character action. The message says what went wrong and what to do."""


# ---- checking a file ----


@lru_cache(maxsize=1)
def _schema() -> dict[str, Any]:
    """The one definition, ``schema/character.json``: the copy packed beside this module in a built wheel, else the repo's."""
    here = Path(__file__).parent
    for path in (here / "schema" / "character.json", here.parents[1] / "schema" / "character.json"):
        if path.is_file():
            return json.loads(path.read_text(encoding="utf-8"))
    raise CharacterError("The character schema file is missing from this install. Reinstall the host, then try again.")


def _type_ok(value: object, kind: str) -> bool:
    if kind == "object":
        return isinstance(value, dict)
    if kind == "string":
        return isinstance(value, str)
    if kind == "integer":
        return (isinstance(value, int) and not isinstance(value, bool)) or (isinstance(value, float) and value.is_integer())
    if kind == "number":
        return isinstance(value, (int, float)) and not isinstance(value, bool)
    return True


def _walk(value: object, schema: Mapping[str, Any], path: str, out: list[str]) -> None:
    """One value against one schema node; plain-words problems are appended to ``out`` (same words as scripts/character-check.py)."""
    where = path or "the file"
    if "const" in schema and value != schema["const"]:
        out.append(f"{where} must be {schema['const']!r} but is {value!r}. Set it to {schema['const']!r}.")
        return
    if "enum" in schema and value not in schema["enum"]:
        out.append(f"{where} is {value!r}, which is not allowed. Use one of: {', '.join(str(v) for v in schema['enum'])}.")
        return
    kind = schema.get("type")
    if kind and not _type_ok(value, kind):
        out.append(f"{where} must be a {kind}. Change its value to a {kind}.")
        return
    if isinstance(value, str):
        if "minLength" in schema and len(value) < schema["minLength"]:
            out.append(f"{where} is shorter than {schema['minLength']} characters. Make it at least {schema['minLength']} long.")
        if "maxLength" in schema and len(value) > schema["maxLength"]:
            out.append(f"{where} is {len(value)} characters, over the limit of {schema['maxLength']}. Shorten it to {schema['maxLength']} or fewer.")
        if "pattern" in schema and not re.search(schema["pattern"], value):
            out.append(f"{where} is {value!r}, which does not match {schema['pattern']}. Rewrite it to fit that pattern.")
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        if "minimum" in schema and value < schema["minimum"]:
            out.append(f"{where} is {value}, below the minimum of {schema['minimum']}. Raise it to {schema['minimum']} or more.")
        if "maximum" in schema and value > schema["maximum"]:
            out.append(f"{where} is {value}, above the maximum of {schema['maximum']}. Lower it to {schema['maximum']} or less.")
    if isinstance(value, dict):
        props = schema.get("properties", {})
        for key in schema.get("required", []):
            if key not in value:
                out.append(f"{where} is missing the key {key!r}. Add {key!r}.")
        if schema.get("additionalProperties") is False:
            for key in value:
                if key not in props:
                    out.append(f"{where} has the unknown key {key!r}. Remove it.")
        for key, sub in props.items():
            if key in value:
                _walk(value[key], sub, f"{path}.{key}" if path else key, out)


def _strings(value: object, path: str = ""):
    if isinstance(value, str):
        yield path or "the file", value
    elif isinstance(value, dict):
        for key, sub in value.items():
            yield from _strings(key, f"{path}.{key}" if path else key)
            yield from _strings(sub, f"{path}.{key}" if path else key)
    elif isinstance(value, list):
        for i, sub in enumerate(value):
            yield from _strings(sub, f"{path}[{i}]")


def migrate(data: object) -> object:
    """A stored character with the old face block (style, color, background) takes the default kit recipe; no old key is kept."""
    if isinstance(data, dict) and isinstance(data.get("face"), dict) and "recipe" not in data["face"]:
        data = {**data, "face": {"recipe": str(kit_faces.default_face()["id"])}}
    return data


def validate(data: object) -> list[str]:
    """The problems of one character as plain sentences (empty when it is fine): schema, size, based_on and the plain-text rule."""
    if not isinstance(data, dict):
        return ["the file is not a JSON object. Make the top level one object with the character's keys."]
    schema = _schema()
    out: list[str] = []
    _walk(data, schema, "", out)
    limit = schema.get("x-max-bytes")
    if limit:
        size = len(json.dumps(data, separators=(",", ":"), ensure_ascii=False).encode("utf-8"))
        if size > limit:
            out.append(f"the file is {size} bytes as compact UTF-8, over the limit of {limit}. Shorten the persona or the about line.")
    if "based_on" in data and data["based_on"] == data.get("id"):
        out.append(f"based_on is the same as id ({data['id']!r}). Set based_on to the id of the original, or remove it.")
    for path, text in _strings(data):
        if EM_DASH in text:
            out.append(f"{path} has an em dash. Replace it with a comma, a colon or a new sentence.")
    return out


def check_file(path: Path) -> list[str]:
    """The problems of one file, each as ``NAME: what is wrong. what to do.``."""
    name = path.name
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except OSError as exc:
        return [f"{name}: the file cannot be read ({exc.strerror or exc}). Check the file and its permissions."]
    except ValueError as exc:
        return [f"{name}: the file is not valid JSON ({exc}). Fix the syntax or delete the file."]
    data = migrate(data)
    problems = validate(data)
    if isinstance(data, dict) and isinstance(data.get("id"), str) and data["id"] != path.stem:
        problems.append(f"the file name {path.stem!r} does not match id {data['id']!r}. Rename the file to {data['id']}.json or change the id.")
    return [f"{name}: {p}" for p in problems]


def route_from_config(config_path: Path | str | None) -> str:
    """``stock``, ``home`` or ``own`` from robot.toml (no file or an unreadable one: your own model)."""
    if not config_path:
        return "own"
    try:
        raw = tomllib.loads(Path(config_path).read_text(encoding="utf-8"))
    except (OSError, tomllib.TOMLDecodeError):
        return "own"
    if raw.get("brain_route") == "stock":
        return "stock"
    return "home" if raw.get("brain") == "home" else "own"


def suggest_id(name: str, taken: set[str] | frozenset[str] = frozenset()) -> str:
    """An id derived from a name: lower-case letters, digits and underscores, 2 to 12 long, not in ``taken``."""
    base = re.sub(r"[^a-z0-9_]", "", name.lower().replace(" ", "_").replace("-", "_"))
    base = re.sub(r"^[^a-z]+", "", base)[:12] or "mine"
    if len(base) < 2:
        base += "x"
    if base not in taken:
        return base
    for n in range(2, 1000):
        tail = str(n)
        candidate = base[: 12 - len(tail)] + tail
        if candidate not in taken:
            return candidate
    raise CharacterError("Every short name is taken. Delete a copy you do not use, then try again.")


# ---- the files ----


@dataclass(frozen=True)
class Character:
    id: str
    data: dict[str, Any]
    source: str  # "signed" (ships with the host, read-only) or "owner" (the person's own copy)
    path: Path

    @property
    def editable(self) -> bool:
        return self.source == "owner"


def _atomic_write(path: Path, payload: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=path.parent, prefix=".character-")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            handle.write(payload)
        os.replace(tmp, path)
    except OSError:
        Path(tmp).unlink(missing_ok=True)
        raise


def _dotted(changes: Mapping[str, Any], prefix: str = "") -> list[str]:
    paths: list[str] = []
    for key, value in changes.items():
        here = f"{prefix}.{key}" if prefix else str(key)
        if key in ("face", "voice", "ids") and isinstance(value, Mapping):
            paths.extend(_dotted(value, here))
        else:
            paths.append(here)
    return paths


class CharacterStore:
    """The shipped folder plus the person's own folder. Files are read on every call, so an edit by hand shows up at once."""

    def __init__(self, own_dir: Path | str, shipped_dir: Path | str = SHIPPED_DIR) -> None:
        self.own_dir, self.shipped_dir = Path(own_dir), Path(shipped_dir)
        self._lock = threading.Lock()

    def scan(self) -> tuple[dict[str, Character], list[str]]:
        found: dict[str, Character] = {}
        problems: list[str] = []
        for source, folder in (("signed", self.shipped_dir), ("owner", self.own_dir)):
            for path in sorted(folder.glob("*.json")) if folder.is_dir() else []:
                issues = check_file(path)
                if issues:
                    problems.extend(issues)
                    continue
                data = migrate(json.loads(path.read_text(encoding="utf-8")))
                if data["id"] in found:
                    problems.append(f"{path.name}: the id {data['id']!r} is already used by a character that ships with the host. Change the id and the file name, or delete the file.")
                    continue
                found[data["id"]] = Character(data["id"], data, source, path)
        return found, problems

    def list(self) -> list[Character]:
        found, _ = self.scan()
        return sorted(found.values(), key=lambda c: (c.source != "signed", c.data["name"].lower(), c.id))

    def problems(self) -> list[str]:
        return self.scan()[1]

    def get(self, character_id: str) -> Character:
        found, _ = self.scan()
        if character_id not in found:
            raise CharacterError(f"There is no character with the id {character_id!r}. Pick one from the list.")
        return found[character_id]

    def _owner(self, character_id: str, action: str) -> Character:
        character = self.get(character_id)
        if not character.editable:
            past = {"edit": "edited", "delete": "deleted"}[action]
            raise CharacterError(f"{character.data['name']} is signed and read-only, so it cannot be {past}. Copy it first, then {action} the copy.")
        return character

    def copy(self, character_id: str, new_id: str | None = None) -> Character:
        """A new owner file made from ``character_id``; the original is never changed."""
        with self._lock:
            original = self.get(character_id)
            taken = set(self.scan()[0])
            chosen = new_id.strip() if isinstance(new_id, str) and new_id.strip() else suggest_id(original.data["name"], taken)
            if not ID_PATTERN.match(chosen):
                raise CharacterError(f"The short name {chosen!r} is not allowed. Use 2 to 12 lower-case letters, digits or underscores, starting with a letter.")
            if chosen in taken:
                raise CharacterError(f"The short name {chosen!r} is already used. Choose a different one.")
            data = copy.deepcopy(original.data)
            data["id"], data["based_on"] = chosen, original.id
            data["name"] = f"{original.data['name']} copy"[:24]
            problems = validate(data)
            if problems:
                raise CharacterError(" ".join(problems))
            path = self.own_dir / f"{chosen}.json"
            _atomic_write(path, json.dumps(data, indent=1, ensure_ascii=False) + "\n")
            return Character(chosen, data, "owner", path)

    def update(self, character_id: str, changes: Mapping[str, Any], allowed: frozenset[str] | None = None) -> Character:
        """Change fields of an owner copy. ``changes`` has the file's shape (``{"face": {"color": "rose"}}``); an empty string removes an optional text field.
        The result is checked with the schema before anything is written."""
        with self._lock:
            target = self._owner(character_id, "edit")
            data = copy.deepcopy(target.data)
            for path in _dotted(changes):
                if path in ("id", "schema", "based_on"):
                    raise CharacterError(f"{path} cannot be changed here. Copy the character again if you need a different short name.")
                if allowed is not None and path not in allowed:
                    raise CharacterError(f"{path} is not used with this brain, so it cannot be edited here. Choose your own model or MaiPai Home to edit it.")
            _merge(data, changes)
            problems = validate(data)
            if problems:
                raise CharacterError(" ".join(problems))
            _atomic_write(target.path, json.dumps(data, indent=1, ensure_ascii=False) + "\n")
            return Character(character_id, data, "owner", target.path)

    def delete(self, character_id: str) -> None:
        with self._lock:
            target = self._owner(character_id, "delete")
            target.path.unlink(missing_ok=True)


def _merge(data: dict[str, Any], changes: Mapping[str, Any]) -> None:
    for key, value in changes.items():
        if isinstance(value, Mapping) and key in ("face", "voice", "ids"):
            sub = data.setdefault(key, {})
            if not isinstance(sub, dict):
                data[key] = sub = {}
            _merge(sub, value)
            if not sub and key in ("voice", "ids"):
                del data[key]
        elif value == "" and key in ("about", "persona", "wake", "local", "home", "background", "color"):
            data.pop(key, None)
        else:
            data[key] = value


# ---- which character is active ----


class ActiveStore:
    """One small JSON file: per unit, the active character id (the ``character`` setting)."""

    def __init__(self, path: Path | str) -> None:
        self.path = Path(path)
        self._lock = threading.Lock()

    def _load(self) -> dict[str, Any]:
        try:
            raw = json.loads(self.path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return {}
        return raw if isinstance(raw, dict) else {}

    def _unit(self, unit: str) -> dict[str, Any]:
        entry = self._load().get(unit, {})
        return entry if isinstance(entry, dict) else {}

    def get(self, unit: str) -> str | None:
        with self._lock:
            value = self._unit(unit).get("character")
            return value if isinstance(value, str) and value else None

    def voice_local(self, unit: str) -> str:
        with self._lock:
            return str(self._unit(unit).get("voice_local", ""))

    def put(self, unit: str, **fields: Any) -> None:
        with self._lock:
            data = self._load()
            entry = dict(self._unit(unit))
            for key, value in fields.items():
                if value is None:
                    entry.pop(key, None)
                else:
                    entry[key] = value
            data[unit] = entry
            _atomic_write(self.path, json.dumps(data, indent=1, sort_keys=True) + "\n")

class CharacterService:
    """Choosing, copying, editing and applying characters for one host. ``route`` says which brain route is active now; ``units`` is the unit settings store."""

    def __init__(
        self,
        store: CharacterStore,
        active: ActiveStore,
        faces: face_settings.FaceService,
        units: Any,
        route: Callable[[], str] = lambda: "own",
        base_persona: Callable[[], str] = lambda: DEFAULT_PERSONA,
        voices: Callable[[], Sequence[Any]] = lambda: (),
    ) -> None:
        self.store, self.active, self.faces, self.units = store, active, faces, units
        self.voices = voices  # the voice ids the local speech engine can switch to; none means one voice
        self._route, self._base_persona = route, base_persona

    def voice_entries(self) -> list[dict[str, str]]:
        """The voices as {id, name, description}: the id is what is saved, the name and description are what the page shows."""
        from maipai_bot_host.speech.voice_list import entry

        return [e for e in (entry(v) for v in self.voices()) if e is not None]

    def route(self) -> str:
        value = self._route()
        return value if value in ROUTES else "own"

    # ---- reading ----

    def _shown(self, data: Mapping[str, Any], route: str) -> dict[str, Any]:
        """The character as the page may see it for this route: a hosted vendor never gets persona, voice or wake; Home's list has no local voice id."""
        out = copy.deepcopy(dict(data))
        if route == "stock":
            for key in ("persona", "voice", "wake", "lang"):
                out.pop(key, None)
        elif route == "home":
            out.get("voice", {}).get("ids", {}).pop("local", None)
        else:
            out.get("voice", {}).get("ids", {}).pop("home", None)
        return out

    def view(self, unit: str) -> dict[str, Any]:
        route = self.route()
        found, problems = self.store.scan()
        active = self.active.get(unit)
        taken = set(found)
        rows = []
        for character in self.store.list():
            recipe = character.data["face"]["recipe"]
            rows.append({
                **self._shown(character.data, route),
                "source": character.source,
                "editable": character.editable,
                "active": character.id == active,
                "copy_id": suggest_id(character.data["name"], taken),
                "recipe": recipe,
            })
        schema = _schema()["properties"]
        return {
            "unit": unit,
            "route": route,
            "active": active if active in found else None,
            "editable_paths": sorted(ROUTE_EDIT[route]),
            "characters": rows,
            "problems": problems,
            "choices": {
                "recipe": [{"id": f["id"], "label": f["name"]} for f in kit_faces.faces()],
                "lang": list(schema["lang"]["enum"]),
            },
            "limits": {"name": 24, "about": 80, "persona": 480, "speed": [0.75, 1.5], "pitch": [-12, 12], "voice_id": 40, "wake": 24},
            "voices": {"local": self.voice_entries()},
        }

    # ---- applying ----

    def use(self, unit: str, character_id: str) -> dict[str, Any]:
        """Make ``character_id`` the unit's character and send what this route sends. Nothing is saved unless the face values pass the firmware's own rules."""
        if not unit:
            raise CharacterError("No unit is selected. Choose a unit, then try again.")
        character = self.store.get(character_id)
        data, route = character.data, self.route()
        allowed = ROUTE_SENT[route]
        sent: list[str] = []
        messages: list[str] = []
        recipe = data["face"]["recipe"]
        face_values: dict[str, Any] = {}
        if "lang" in data:
            face_values["lang"] = data["lang"]
        face_values = {k: v for k, v in face_values.items() if k in allowed}
        if face_values:
            face_settings.clean(self.faces.config(unit), face_values)  # all or nothing: check before anything is saved
        unit_values: dict[str, Any] = {}
        if route == "own":
            voice = data.get("voice", {})
            unit_values = {
                "persona": data.get("persona") or self._base_persona(),
                "speech_speed": float(voice.get("speed", 1.0)),
                "speech_pitch": float(voice.get("pitch", 0)),
                "speech_voice": str(voice.get("ids", {}).get("local", "") or ""),
            }
            self.units.update(unit, unit_values)
            sent += ["persona", "speed", "pitch"]
            voice_id = voice.get("ids", {}).get("local", "")
            self.active.put(unit, voice_local=voice_id or None)
            if voice_id and any(v["id"] == voice_id for v in self.voice_entries()):
                sent.append("voice")
        if face_values:
            self.faces.update(unit, face_values)
            sent += [k for k in ("lang",) if k in face_values]
        if "recipe" in allowed:
            try:
                result = self.faces.set_recipe(unit, recipe)
                sent.append("recipe")
                if result.get("skipped") and result.get("message"):
                    messages.append(f"{result['message']} Until then the robot keeps its current face.")
            except face_settings.FaceError as exc:
                messages.append(f"{exc} Until then the robot keeps its current face.")
        self.active.put(unit, character=character_id)
        self.faces.looks.set(unit, "character", str(data.get("name") or character_id), recipe)
        return {"ok": True, "active": character_id, "route": route, "sent": sent, "messages": messages, "recipe": recipe}

    def reset(self, unit: str) -> dict[str, Any]:
        """Back to the plain robot: no character, the plain face, the base persona and the normal voice."""
        if not unit:
            raise CharacterError("No unit is selected. Choose a unit, then try again.")
        route = self.route()
        if route == "own":
            self.units.update(unit, {"persona": self._base_persona(), "speech_speed": 1.0, "speech_pitch": 0.0, "speech_voice": ""})
        self.faces.reset(unit)
        self.active.put(unit, character=None, voice_local=None)
        return {"ok": True, "active": None, "route": route}

    # ---- changing files ----

    def copy(self, character_id: str, new_id: str | None = None) -> Character:
        return self.store.copy(character_id, new_id)

    def edit(self, character_id: str, changes: Mapping[str, Any]) -> Character:
        return self.store.update(character_id, changes, ROUTE_EDIT[self.route()])

    def delete(self, character_id: str) -> None:
        self.store.delete(character_id)
