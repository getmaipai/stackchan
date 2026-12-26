# ruff: noqa: E501
"""Face settings per unit, and how they reach the unit (firmware patches F01 to F06).

The face is neutral by default: white on black, the classic look, no captions, no time-of-day
change, no clock by itself. Style, color, captions, the time-of-day schedule, the thinking tone,
the language of the clock face and the clock are saved settings. This module holds them per unit
(keyed by the unit's Device-Id), checks them with the same rules the firmware uses, and sends them
through the unit's ``self.face.*`` tools. The unit keeps its own copy in its flash, so the face
looks right with this host off; the host copy is what the settings page shows and what it pushes
again after a reconnect or a unit reset.

The functions at the bottom (``settings_view``, ``apply_settings``) are what the settings page
calls; the page itself lives elsewhere.
"""

from __future__ import annotations

import json
import logging
import os
import re
import tempfile
import threading
import time
from collections.abc import Callable, Mapping
from dataclasses import dataclass, replace
from pathlib import Path
from typing import Any

from maipai_bot_host.hal.errors import BodyLost
from maipai_body import kit_faces, kit_assets
from maipai_bot_host.settings_keys import face_options
from maipai_bot_host.i18n import normalize
from maipai_bot_host.spelling_aliases import to_unit_keys, upgrade_keys

logger = logging.getLogger("maipai_body.faces")

CAPTION_SIZES = ("small", "medium", "large")
CLOCK_STYLES = ("digits", "ring", "desk", "flip")  # the unit's clock page styles 0 to 3 (the first swipe page)
CLOCK_COLORS = ("white", "amber", "green", "cyan", "blue", "pink", "red", "violet")  # the unit's clock colors 0 to 7
CLOCK_FONTS = ("segments", "round", "slim")  # the unit's digit shapes 0 to 2
LANGS = ("en", "es", "fr", "de", "pt", "it")  # screen words; the host page has the same six
BANDS = ("morning", "day", "evening", "night")
DEFAULT_HOURS = (6, 9, 18, 21)
MAX_CLOCK_IDLE_S = 3600
MAX_SHOW_CLOCK_S = 3600
PALETTE = ("mint", "sky", "amber", "rose", "lilac", "lime", "coral")  # the named colors a person can have
MIN_LUMA = 60  # of 255: a color darker than this cannot be seen on the black screen
_HEX = re.compile(r"^#[0-9a-fA-F]{6}$")
_NEED = {  # firmware feature word a setting needs; a unit without it ignores the setting
    "emotion_tint": "tint",
    "captions": "captions",
    "tod": "tod",
    "tod_hours": "tod",
    "clock_style": "clock",
    "clock_color": "clock",
    "clock_font": "clock",
    "clock_idle_s": "clock",
    "clock24": "clock",
    "thinking_tone": "thinking",
    "caption_size": "packs",
}

# Plain words, English and Spanish: what went wrong, then what to do.
_MESSAGES: dict[str, dict[str, str]] = {
    "en": {
        "color": "The color {value!r} is not one I know. Choose none, a name (mint, sky, amber, rose, lilac, lime, coral) or a code like #40c0ff.",
        "dark": "That color is too dark to see on the black screen. Choose a lighter color.",
        "caption_size": "The caption size {value!r} does not exist. Choose small, medium or large.",
        "hours": "The day bands must be four hours from 0 to 23 that rise: morning, day, evening, night. Fix the hours and save again.",
        "lang": "The language {value!r} is not supported. Choose en, es, fr, de, pt or it.",
        "clock_style": "The clock style {value!r} does not exist. Choose digits, ring, desk or flip.",
        "clock_color": "The clock color {value!r} does not exist. Choose white, amber, green, cyan, blue, pink, red or violet.",
        "clock_font": "The clock font {value!r} does not exist. Choose segments, round or slim.",
        "clock_idle": "The idle time for the clock must be 0 (never) to 3600 seconds. Type a number in that range.",
        "flag": "{field} must be on or off. Turn it on or off and save again.",
        "unknown": "{field} is not a face setting. Remove it and save again.",
        "seconds": "The clock can show for 1 to 3600 seconds, or 0 to hide it. Type a number in that range.",
        "no_feature": "This unit's firmware does not have {what}. Update the unit's firmware, then try again.",
        "offline": "The unit is not connected. The setting is saved here and goes to the unit when it reconnects.",
        "refused": "The unit refused the face setting: {why}. Fix that and save again.",
        "no_unit": "No unit is selected. Choose a unit, then try again.",
        "bad_file": "The face settings file {path} could not be read. Fix or remove it; the plain face is used meanwhile.",
    },
    "es": {
        "color": "No conozco el color {value!r}. Elige none, un nombre (mint, sky, amber, rose, lilac, lime, coral) o un codigo como #40c0ff.",
        "dark": "Ese color es demasiado oscuro para verse en la pantalla negra. Elige un color mas claro.",
        "caption_size": "El tamano de subtitulos {value!r} no existe. Elige small, medium o large.",
        "hours": "Las franjas del dia son cuatro horas de 0 a 23 que suben: manana, dia, tarde, noche. Corrige las horas y guarda otra vez.",
        "lang": "El idioma {value!r} no esta disponible. Elige en, es, fr, de, pt o it.",
        "clock_style": "El estilo de reloj {value!r} no existe. Elige digits, ring, desk o flip.",
        "clock_color": "El color de reloj {value!r} no existe. Elige white, amber, green, cyan, blue, pink, red o violet.",
        "clock_font": "La letra de reloj {value!r} no existe. Elige segments, round o slim.",
        "clock_idle": "El tiempo de reposo del reloj va de 0 (nunca) a 3600 segundos. Escribe un numero en ese rango.",
        "flag": "{field} debe estar activado o desactivado. Cambialo y guarda otra vez.",
        "unknown": "{field} no es un ajuste de la cara. Quitalo y guarda otra vez.",
        "seconds": "El reloj puede verse de 1 a 3600 segundos, o 0 para ocultarlo. Escribe un numero en ese rango.",
        "no_feature": "El firmware de esta unidad no tiene {what}. Actualiza el firmware de la unidad y vuelve a intentarlo.",
        "offline": "La unidad no esta conectada. El ajuste se guarda aqui y llega a la unidad cuando se reconecte.",
        "refused": "La unidad rechazo el ajuste de la cara: {why}. Corrigelo y guarda otra vez.",
        "no_unit": "No hay ninguna unidad elegida. Elige una unidad y vuelve a intentarlo.",
        "bad_file": "No se pudo leer el archivo de ajustes de la cara {path}. Corrigelo o quitalo; mientras tanto se usa la cara simple.",
    },
}

_FEATURE_WORDS = {
    "en": {
        "captions": "captions",
        "tod": "time-of-day faces",
        "clock": "a clock face",
        "thinking": "the thinking cue",
        "timers": "timer countdowns",
        "config": "face settings",
        "packs": "the caption sizes",
        "tint": "the emotion colors",
        "langs6": "screen words in French, German, Portuguese and Italian",
    },
    "es": {
        "captions": "subtitulos",
        "tod": "caras segun la hora",
        "clock": "cara de reloj",
        "thinking": "la senal de pensar",
        "timers": "cuentas atras de temporizadores",
        "config": "ajustes de la cara",
        "packs": "los tamanos de subtitulos",
        "tint": "los colores de las emociones",
        "langs6": "las palabras en pantalla en frances, aleman, portugues e italiano",
    },
}


ROBOT_NOT_CONNECTED = "The robot is not connected to this host, so the face was not changed. Check it has power and Wi-Fi, then try again."


class FaceError(ValueError):
    """A rejected face setting. The message says what went wrong and what to do, in the page language."""


def _say(lang: str | None, key: str, **values: object) -> str:
    """A message in the page language; a language with no table of its own (fr, de, pt, it) reads English."""
    code = normalize(lang)
    table = _MESSAGES.get(code) or _MESSAGES["en"]
    return (table.get(key) or _MESSAGES["en"][key]).format(**values)


def _feature_word(lang: str | None, name: str) -> str:
    words = _FEATURE_WORDS.get(normalize(lang)) or _FEATURE_WORDS["en"]
    return words.get(name) or _FEATURE_WORDS["en"][name]


def luma(red: int, green: int, blue: int) -> int:
    return (red * 30 + green * 59 + blue * 11) // 100


def valid_color(value: str) -> str | None:
    """None when the color is fine, otherwise "color" (unknown) or "dark" (too dark to see)."""
    if value == "none" or value in PALETTE:
        return None
    if not _HEX.match(value):
        return "color"
    red, green, blue = (int(value[i : i + 2], 16) for i in (1, 3, 5))
    return "dark" if luma(red, green, blue) < MIN_LUMA else None


@dataclass(frozen=True)
class FaceConfig:
    """One unit's face settings. The defaults are the neutral, plain face."""

    emotion_tint: bool = True  # the eyes lean a little toward a color per emotion
    captions: bool = False
    tod: bool = False
    tod_hours: tuple[int, int, int, int] = DEFAULT_HOURS
    thinking_tone: bool = True
    lang: str = "en"
    clock24: bool = False
    clock_style: str = "digits"
    clock_color: str = "white"
    clock_font: str = "segments"
    clock_idle_s: int = 0
    caption_size: str = "medium"

    def to_wire(self) -> dict[str, Any]:
        """The old wire shape, retained only while older saved host preferences migrate."""
        return to_unit_keys(self.to_json())

    def to_json(self) -> dict[str, Any]:
        """The saved and page form, with the host's key names."""
        return {
            "emotion_tint": self.emotion_tint,
            "captions": self.captions,
            "tod": self.tod,
            "tod_hours": list(self.tod_hours),
            "thinking_tone": self.thinking_tone,
            "lang": self.lang,
            "clock24": self.clock24,
            "clock_style": self.clock_style,
            "clock_color": self.clock_color,
            "clock_font": self.clock_font,
            "clock_idle_s": self.clock_idle_s,
            "caption_size": self.caption_size,
        }


def _flag(field: str, value: object, lang: str | None) -> bool:
    if isinstance(value, bool):
        return value
    raise FaceError(_say(lang, "flag", field=field))


def clean(base: FaceConfig, values: Mapping[str, Any], lang: str | None = None) -> FaceConfig:
    """``base`` with ``values`` applied, every field checked with the firmware's own rules.

    Nothing is changed unless every field is valid (the same all-or-nothing rule the unit uses).
    ``lang`` picks the language of the error message; it defaults to the config's own language.
    """
    values = upgrade_keys(values)  # older pages and files use the old key name
    say_lang = lang or values.get("lang") or base.lang
    out = base
    for field, value in values.items():
        if field in ("captions", "tod", "thinking_tone", "clock24", "emotion_tint"):
            out = replace(out, **{field: _flag(field, value, say_lang)})
        elif field == "tod_hours":
            hours = _hours(value)
            if hours is None:
                raise FaceError(_say(say_lang, "hours"))
            out = replace(out, tod_hours=hours)
        elif field == "lang":
            if value not in LANGS:
                raise FaceError(_say(say_lang, "lang", value=value))
            out = replace(out, lang=value)
        elif field == "clock_style":
            if value not in CLOCK_STYLES:
                raise FaceError(_say(say_lang, "clock_style", value=value))
            out = replace(out, clock_style=value)
        elif field == "clock_color":
            if value not in CLOCK_COLORS:
                raise FaceError(_say(say_lang, "clock_color", value=value))
            out = replace(out, clock_color=value)
        elif field == "clock_font":
            if value not in CLOCK_FONTS:
                raise FaceError(_say(say_lang, "clock_font", value=value))
            out = replace(out, clock_font=value)
        elif field == "caption_size":
            if value not in CAPTION_SIZES:
                raise FaceError(_say(say_lang, "caption_size", value=value))
            out = replace(out, caption_size=value)
        elif field == "clock_idle_s":
            if (
                isinstance(value, bool)
                or not isinstance(value, int)
                or not 0 <= value <= MAX_CLOCK_IDLE_S
            ):
                raise FaceError(_say(say_lang, "clock_idle"))
            out = replace(out, clock_idle_s=value)
        else:
            raise FaceError(_say(say_lang, "unknown", field=field))
    return out


def _hours(value: object) -> tuple[int, int, int, int] | None:
    if not isinstance(value, (list, tuple)) or len(value) != 4:
        return None
    if any(isinstance(h, bool) or not isinstance(h, int) for h in value):
        return None
    morning, day, evening, night = value
    if not (0 <= morning < day < evening < night <= 23):
        return None
    return (morning, day, evening, night)


def from_stored(raw: object) -> FaceConfig:
    """A config read back from the saved file; anything unusable falls back to the plain face."""
    if not isinstance(raw, Mapping):
        return FaceConfig()
    try:
        return clean(
            FaceConfig(), {k: v for k, v in upgrade_keys(raw).items() if k in FaceConfig.__dataclass_fields__}
        )
    except FaceError:
        return FaceConfig()


def band_for_hour(config: FaceConfig, hour: int, minute: int = 0) -> str:
    """The time-of-day band at a local time (what the unit draws), "day" while the setting is off."""
    if not config.tod or not (0 <= hour <= 23 and 0 <= minute <= 59):
        return "day"
    morning, day, evening, night = config.tod_hours
    if hour >= night or hour < morning:
        return "night"
    if hour >= evening:
        return "evening"
    if hour >= day:
        return "day"
    return "morning"


def default_path() -> Path:
    return Path.home() / ".config" / "maipai" / "stackchan-faces.json"


class FaceStore:
    """Face settings per unit, kept in one small JSON file keyed by Device-Id."""

    def __init__(self, path: Path | None = None) -> None:
        self.path = path if path is not None else default_path()
        self._lock = threading.Lock()
        self._units: dict[str, FaceConfig] | None = None
        self.problem: str | None = None  # a plain line when the file could not be read

    def _load(self) -> dict[str, FaceConfig]:
        if self._units is not None:
            return self._units
        units: dict[str, FaceConfig] = {}
        try:
            raw = json.loads(self.path.read_text())
        except FileNotFoundError:
            raw = {}
        except (OSError, ValueError):
            self.problem = _say("en", "bad_file", path=self.path)
            logger.warning(self.problem)
            raw = {}
        if isinstance(raw, Mapping):
            for unit_id, stored in raw.items():
                if isinstance(unit_id, str):
                    units[unit_id] = from_stored(stored)
        self._units = units
        return units

    def get(self, unit_id: str) -> FaceConfig:
        with self._lock:
            return self._load().get(unit_id, FaceConfig())

    def known(self) -> list[str]:
        with self._lock:
            return sorted(self._load())

    def set(self, unit_id: str, config: FaceConfig) -> None:
        with self._lock:
            units = self._load()
            units[unit_id] = config
            self._write(units)

    def reset(self, unit_id: str) -> FaceConfig:
        plain = FaceConfig()
        self.set(unit_id, plain)
        return plain

    def _write(self, units: Mapping[str, FaceConfig]) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        payload = json.dumps({k: v.to_json() for k, v in sorted(units.items())}, indent=2) + "\n"
        fd, tmp = tempfile.mkstemp(dir=self.path.parent, prefix=".faces-")
        try:
            with os.fdopen(fd, "w") as handle:
                handle.write(payload)
            os.replace(tmp, self.path)
        except OSError:
            Path(tmp).unlink(missing_ok=True)
            raise


class LookStore:
    """One active face look per unit, stored beside the face settings."""

    def __init__(self, path: Path) -> None:
        self.path = path.with_name(path.stem + "-looks" + path.suffix)
        self._lock = threading.Lock()
        self._units: dict[str, dict[str, str]] | None = None

    def get(self, unit_id: str, default_label: str, default_recipe: str = "") -> dict[str, str]:
        with self._lock:
            if self._units is None:
                try:
                    raw = json.loads(self.path.read_text(encoding="utf-8"))
                    self._units = raw if isinstance(raw, dict) else {}
                except (OSError, ValueError):
                    self._units = {}
            value = self._units.get(unit_id)
            if isinstance(value, dict) and value.get("mode") == "character" and isinstance(value.get("label"), str):
                recipe = value.get("recipe")
                return {"mode": value["mode"], "label": value["label"], "recipe": recipe if isinstance(recipe, str) and recipe else default_recipe}
            return {"mode": "character", "label": default_label, "recipe": default_recipe}

    def set(self, unit_id: str, mode: str, label: str, recipe: str = "") -> dict[str, str]:
        value = {"mode": mode, "label": label, "recipe": recipe}
        with self._lock:
            if self._units is None:
                try:
                    raw = json.loads(self.path.read_text(encoding="utf-8"))
                    self._units = raw if isinstance(raw, dict) else {}
                except (OSError, ValueError):
                    self._units = {}
            self._units[unit_id] = value
            self.path.parent.mkdir(parents=True, exist_ok=True)
            fd, tmp = tempfile.mkstemp(dir=self.path.parent, prefix=".faces-")
            try:
                with os.fdopen(fd, "w", encoding="utf-8") as handle:
                    json.dump(self._units, handle, indent=2)
                    handle.write("\n")
                os.replace(tmp, self.path)
            except OSError:
                Path(tmp).unlink(missing_ok=True)
                raise
        return value


def _reply(result: object) -> dict[str, Any]:
    if isinstance(result, Mapping):
        return dict(result)
    if isinstance(result, (str, bytes)):
        try:
            parsed = json.loads(result)
        except ValueError:
            return {}
        return parsed if isinstance(parsed, dict) else {}
    return {}


_CLOCK_LOOK_KEYS = frozenset({"clock_style", "clock_color", "clock_font"})
FACELESS_RECHECK_S = 15.0  # a unit must look faceless on two checks this far apart before its face is sent again
FACELESS_COOLDOWN_S = 300.0
FACE_KEY_WARNING_S = 3600.0


def unit_faceless(status: object) -> bool:
    """True when the robot's character status shows no face at all: no frame ready, nothing composing, no error to show. A face still being drawn is not faceless."""
    if not isinstance(status, Mapping):
        return False
    try:
        ready = int(status.get("frames_ready"))  # type: ignore[arg-type]
    except (TypeError, ValueError):
        return False
    return ready == 0 and str(status.get("state") or "") == "idle" and not str(status.get("error") or "").strip()


class FaceService:
    """Sets, saves and pushes one unit's face settings.

    ``call`` is the voice server's ``call_device_tool(name, arguments, device_id=..., timeout=...)``
    and may raise ``BodyLost`` while the unit is not connected; the saved setting is then pushed
    by ``sync`` when the unit comes back.
    """

    def __init__(
        self,
        call: Callable[..., object],
        store: FaceStore | None = None,
        *,
        timeout: float = 5.0,
    ) -> None:
        self._call = call
        self.store = store if store is not None else FaceStore()
        self.looks = LookStore(self.store.path)
        self._timeout = timeout
        self._features: dict[str, set[str]] = {}
        self._status_cache: dict[str, tuple[float, dict[str, Any] | None]] = {}
        self._pending: set[str] = set()
        self._pending_looks: dict[str, dict[str, str]] = {}
        self._faceless_since: dict[str, float] = {}
        self._face_key_missing: set[str] = set()
        self._face_key_warned_at = float("-inf")
        self._face_held: set[str] = set()
        self._clock_synced: set[str] = set()   # units that were sent the saved clock look since this host started
        self._healed_at: dict[str, float] = {}
        self._lock = threading.Lock()
        # Called after a change is saved, with the unit and the names of the settings that changed ("lang" decides which language
        # pack the unit holds); a failing listener never fails the save.
        self.listeners: list[Callable[[str, set[str]], None]] = []

    def _notify(self, unit_id: str, keys: set[str]) -> None:
        for listener in list(self.listeners):
            try:
                listener(unit_id, keys)
            except Exception:
                logger.debug("a face listener failed", exc_info=True)

    # ---- reading ----

    def config(self, unit_id: str) -> FaceConfig:
        if not unit_id:
            raise FaceError(_say("en", "no_unit"))
        return self.store.get(unit_id)

    def look(self, unit_id: str) -> dict[str, str]:
        default = kit_faces.default_face()
        return self.looks.get(unit_id, str(default["name"]).capitalize(), str(default["id"]))

    def add_health(self, document: dict[str, Any]) -> dict[str, Any]:
        """Add the face check's latest held-face fact and a plain failure part when its signing key is missing."""
        with self._lock:
            held = bool(self._face_held)
            missing_key = bool(self._face_key_missing)
        document["face"] = {"held": held}
        if missing_key:
            from maipai_bot_host.part_labels import part_for

            label = part_for("face-key")
            part = {
                "part": "face-key", "unit": "", "state": "failed", "label": label.plain,
                "short": label.short, "banner": label.banner,
                "message": "The face key is missing.", "advice": label.advice,
            }
            document["parts"].append(part)
            document["state"] = "failed"
            document["summary"] = "Something needs you: " + part["message"]
            document["advice"] = [part["advice"], *document.get("advice", [])][:3]
        return document

    def _character_status(self, unit_id: str, *, refresh: bool = False) -> dict[str, Any] | None:
        now = time.monotonic()
        with self._lock:
            cached = self._status_cache.get(unit_id)
            if not refresh and cached is not None and now - cached[0] < 5.0:
                return None if cached[1] is None else dict(cached[1])
        try:
            status = self._tool(unit_id, "self.character.status", {})
        except (BodyLost, OSError, TimeoutError, ConnectionError):
            status = None
        with self._lock:
            self._status_cache[unit_id] = (time.monotonic(), None if status is None else dict(status))
        return status

    def readback(self, unit_id: str, recipe: str) -> dict[str, Any]:
        """One poll of the robot after a face pick: ``result`` is drawing, ready or failed, with the plain words to show and the look the page should now display."""
        status = self._character_status(unit_id, refresh=True)
        if status is None:
            return {"result": "failed", "state": "offline", "error": ROBOT_NOT_CONNECTED}
        error = str(status.get("error") or "").strip()
        state = str(status.get("state") or "")
        if error or state == "failed":
            with self._lock:
                self._pending_looks.pop(unit_id, None)
            return {"result": "failed", "state": state, "error": error or "The robot could not draw this face. Pick it again, or pick another face."}
        if state == "composing" and status.get("first_shown") is True:
            # The robot shows the new face from its first frame on; the other frames are drawn behind it, which takes 30 s or more.
            return {"result": "ready", "state": state, "recipe": recipe, "look": self.page_look(unit_id),
                    "message": "The robot shows the new face. It finishes the rest in the background."}
        if state != "ready":
            return {"result": "drawing", "state": state}
        got = str(status.get("recipe") or "")
        with self._lock:
            pending = self._pending_looks.get(unit_id)
        # a robot showing a tab-pack face reports an empty recipe name: match it by the part ids and palette it reports instead
        if recipe and not got and pending is not None and pending["recipe"] == recipe and pending["ids"] and self._ids_of(status) == pending["ids"]:
            got = recipe
        if recipe and got != recipe:
            return {"result": "failed", "state": state, "recipe": got,
                    "error": "The robot shows a different face than the one you picked. Pick the face again."}
        return {"result": "ready", "state": state, "recipe": got, "look": self.page_look(unit_id)}

    @staticmethod
    def _ids_of(status: dict[str, Any]) -> str:
        got_ids = str(status.get("ids") or "")
        try:
            return ",".join(str(int(value.strip())) for value in got_ids.split(",") if value.strip())
        except ValueError:
            return got_ids

    def page_look(self, unit_id: str) -> dict[str, str]:
        """The robot's visible face when online, with the host's saved label as offline fallback."""
        status = self._character_status(unit_id)
        if status is None:
            return self.look(unit_id)
        with self._lock:
            pending_look = self._pending_looks.get(unit_id)
        if pending_look is not None:
            if str(status.get("error") or "").strip():
                with self._lock:
                    self._pending_looks.pop(unit_id, None)
            elif status.get("state") != "ready":
                if status.get("first_shown") is True and status.get("state") == "composing":
                    # The robot shows the new face from its first frame on (the others are drawn behind it), so the pick is on the robot now.
                    self.looks.set(unit_id, "character", pending_look["label"], pending_look["recipe"] or None)
                    return {key: pending_look[key] for key in ("mode", "label", "recipe")} | {
                        "message": "The robot shows the new face. It is still drawing the rest, a few more seconds."
                    }
                return {key: pending_look[key] for key in ("mode", "label", "recipe")} | {
                    "message": "The robot is drawing the new face. It takes a few seconds."
                }
            else:
                got_recipe = str(status.get("recipe") or "")
                normalized_ids = self._ids_of(status)
                matches = (not pending_look["recipe"] or got_recipe == pending_look["recipe"]
                           or (not got_recipe and bool(pending_look["ids"]) and normalized_ids == pending_look["ids"])) and (
                    not pending_look["ids"] or normalized_ids == pending_look["ids"]
                )
                with self._lock:
                    self._pending_looks.pop(unit_id, None)
                if matches:
                    self.looks.set(unit_id, "character", pending_look["label"], pending_look["recipe"] or None)
                    return {key: pending_look[key] for key in ("mode", "label", "recipe")}
        recipe_name = str(status.get("recipe") or "")
        ids = str(status.get("ids") or "")
        try:
            status_ids = ",".join(str(int(value.strip())) for value in ids.split(",") if value.strip())
        except ValueError:
            status_ids = ""
        for face in kit_faces.faces():
            try:
                record = kit_faces.record(str(face["id"]))
            except kit_faces.KitFaceError:
                continue
            if (recipe_name and face["id"] == recipe_name) or (status_ids and ",".join(map(str, record["ids"])) == status_ids):
                look = {"mode": "character", "label": str(face["name"]).capitalize(), "recipe": str(face["id"])}
                break
        else:
            look = self.look(unit_id)
        if status.get("mode") == "kit" and str(status.get("error") or "").strip():
            return {"mode": "character", "label": "Built-in face", "recipe": "bigeyes",
                    "message": "The robot shows its built-in face. Install the newest face kit."}
        return look

    def features(self, unit_id: str) -> set[str] | None:
        """The face features the unit's firmware has, as last read back; None until known."""
        with self._lock:
            known = self._features.get(unit_id)
            return None if known is None else set(known)

    def refresh_features(self, unit_id: str) -> set[str] | None:
        """Face configuration tools were removed; the kit face is controlled through the character tools."""
        with self._lock:
            self._features[unit_id] = set()
        return set()

    def pending(self, unit_id: str) -> bool:
        with self._lock:
            return unit_id in self._pending

    # ---- the unit's tools ----

    def _tool(self, unit_id: str, name: str, arguments: dict[str, object]) -> dict[str, Any]:
        return _reply(self._call(name, arguments, device_id=unit_id, timeout=self._timeout))

    def push(self, unit_id: str, lang: str | None = None, *, user: bool = False, skip_style: bool = False) -> dict[str, Any]:
        """Keep host preferences locally; the kit face has no style configuration tool."""
        with self._lock:
            self._pending.discard(unit_id)
            self._features[unit_id] = set()
        return {"ok": True, "pushed": False, "message": "The kit face is controlled with the character tools."}

    def sync(self, unit_id: str) -> dict[str, Any]:
        """Face settings remain local; a connected unit accepts kit recipes through self.character.set.

        The clock look chosen on the settings page also goes out once per host run for each unit (patch SF314: the robot never changes it by touch, so this host is the one place it is chosen)."""
        result = self.push(unit_id)
        with self._lock:
            first = unit_id not in self._clock_synced
            self._clock_synced.add(unit_id)
        if first:
            self._push_clock_look(unit_id, self.config(unit_id))
        return result

    def _remember_features(self, unit_id: str, reply: Mapping[str, Any]) -> None:
        features = reply.get("features")
        with self._lock:
            if isinstance(features, list):
                self._features[unit_id] = {f for f in features if isinstance(f, str)}

    # ---- changing ----

    def update(
        self, unit_id: str, values: Mapping[str, Any], lang: str | None = None
    ) -> dict[str, Any]:
        """Check, save and push a partial change. Nothing is saved unless every field is valid."""
        before = self.config(unit_id)
        after = clean(before, values, lang)
        self.store.set(unit_id, after)
        result = self.push(unit_id, lang)
        if _CLOCK_LOOK_KEYS & set(values):
            self._push_clock_look(unit_id, after)
        self._notify(unit_id, set(values))
        result["config"] = after.to_json()
        result["unsupported"] = self.unsupported(unit_id, values, lang)
        return result

    def set_character(self, unit_id: str, ids: object, palette: object, label: object, *, expected_recipe: str | None = None) -> dict[str, Any]:
        """Validate and send a 13-part character recipe; save its label only after acceptance."""
        if not isinstance(ids, str) or not re.fullmatch(r"\s*\d+(?:\s*,\s*\d+){12}\s*", ids):
            raise FaceError("Character ids must be 13 comma-separated integers from 0 to 255. Fix the ids, then try again.")
        numbers = [int(x.strip()) for x in ids.split(",")]
        if any(x > 255 for x in numbers):
            raise FaceError("Character ids must be 13 comma-separated integers from 0 to 255. Fix the ids, then try again.")
        if not isinstance(palette, str) or not re.fullmatch(r"\s*[0-9a-fA-F]{6}(?:\s*,\s*[0-9a-fA-F]{6}){16}\s*", palette):
            raise FaceError("Character palette must be 17 comma-separated six-digit hex colors without #. Fix the palette, then try again.")
        if not isinstance(label, str) or not label.strip():
            raise FaceError("Character label is missing. Send its name, then try again.")
        try:
            reply = self._tool(unit_id, "self.character.set", {"ids": ",".join(str(x) for x in numbers), "palette": ",".join(x.strip().lower() for x in palette.split(",")), "save": True})
        except BodyLost:
            raise
        if reply.get("ok") is True:
            status = self._character_status(unit_id, refresh=True)
            if status is None:
                raise FaceError(ROBOT_NOT_CONNECTED)
            robot_error = str(status.get("error") or "").strip()
            if robot_error:
                with self._lock:
                    self._pending_looks.pop(unit_id, None)
                raise FaceError(robot_error)
            got_ids = str(status.get("ids") or "").strip()
            expected_ids = ",".join(str(x) for x in numbers)
            try:
                normalized_ids = ",".join(str(int(x.strip())) for x in got_ids.split(",") if x.strip())
            except ValueError:
                normalized_ids = got_ids
            pending_look = {
                "mode": "character",
                "label": label.strip(),
                "recipe": expected_recipe or "",
                "ids": expected_ids,
            }
            if status.get("state") != "ready":
                with self._lock:
                    self._pending_looks[unit_id] = pending_look
                return {**reply, "ok": True, "pending": True,
                        "message": "The robot is drawing this face now. It takes a few seconds."}
            if normalized_ids != expected_ids or (expected_recipe and status.get("recipe") != expected_recipe):
                with self._lock:
                    self._pending_looks.pop(unit_id, None)
                raise FaceError("The robot did not show the face it accepted. Check the face kit, then pick the face again.")
            with self._lock:
                self._pending_looks.pop(unit_id, None)
            self.looks.set(unit_id, "character", label.strip())
        return reply

    def set_recipe(self, unit_id: str, recipe_name: str) -> dict[str, Any]:
        """Install the kit when required, then set and remember one snapshot recipe."""
        try:
            face = kit_faces.get(recipe_name)
            recipe = kit_faces.record(recipe_name)
        except kit_faces.KitFaceError as error:
            raise FaceError(str(error)) from error
        def call(unit: str, tool: str, arguments: dict) -> object:
            return self._call(tool, arguments, device_id=unit, timeout=self._timeout)
        try:
            call(unit_id, "self.version.get", {})  # a robot that is not connected must say so, not look like old software
            status = kit_assets.install_face_if_needed(call, unit_id, recipe_name)
        except kit_assets.KitError as error:
            raise FaceError(str(error)) from error
        except (BodyLost, OSError) as error:  # BodyLost, ConnectionError, TimeoutError: the link is down
            raise FaceError(ROBOT_NOT_CONNECTED) from error
        if status.startswith("This robot's software has no kit faces yet"):
            return {"ok": True, "message": status, "skipped": True}
        shown = self._character_status(unit_id, refresh=True)
        if (shown and shown.get("state") == "ready" and not str(shown.get("error") or "").strip() and shown.get("layers_on") is True
                and shown.get("recipe") == str(face["id"]) and self._ids_of(shown) == ",".join(map(str, recipe["ids"]))):
            # Already on screen with its layers up: sending it again makes the robot rebuild its frames and show a flip-book face.
            self.looks.set(unit_id, "character", self.look(unit_id)["label"] if self.look(unit_id).get("recipe") == str(face["id"]) else (str(face["name"]).capitalize() + (" full look" if face.get("kind") == "character" and face.get("level") == 3 else "")), str(face["id"]))
            return {"ok": True, "unchanged": True, "message": status} if status else {"ok": True, "unchanged": True}
        try:
            answer = self.set_character(unit_id, ",".join(map(str, recipe["ids"])), recipe["palette"],
                                        (str(face["name"]).capitalize() + (" full look" if face.get("kind") == "character" and face.get("level") == 3 else "")),
                                        expected_recipe=str(face["id"]))
        except (BodyLost, OSError) as error:
            raise FaceError(ROBOT_NOT_CONNECTED) from error
        if isinstance(answer, dict) and answer.get("ok") is True and not answer.get("pending"):
            self.looks.set(unit_id, "character", self.look(unit_id)["label"], str(face["id"]))
        if status and isinstance(answer, dict) and not answer.get("pending"):
            answer = dict(answer)
            answer["message"] = status
        return answer

    def _push_clock_look(self, unit_id: str, config: FaceConfig) -> None:
        """Send the clock page's style, color and digit shape the person just chose; the unit keeps them across restarts and does not open its clock page for it.

        A change made on the settings page goes out at once, and the saved look goes out once when a unit first connects to this host (the robot has no way to change it by touch). A unit that is offline or has older software keeps the choice here only. Never raises."""
        try:
            self._tool(unit_id, "self.page.clock_style", {
                "style": CLOCK_STYLES.index(config.clock_style),
                "color": CLOCK_COLORS.index(config.clock_color),
                "font": CLOCK_FONTS.index(config.clock_font),
                "save": 1,
                "show": 0,
            })
        except (BodyLost, OSError, TimeoutError, ConnectionError):
            logger.debug("the clock look stays on the host for now: unit %s did not take it", unit_id[-5:], exc_info=True)

    def heal_faceless(self, unit_id: str, *, now: float | None = None) -> bool:
        """One look at a unit that may have lost its face; True when it sent the face again.

        The robot can hold its face in flash and still show none: no face is composed and nothing is drawing (after a restart or an update that dropped its saved look).
        This host used to see "the robot holds this face" and send nothing. A unit seen faceless twice in a row, at least FACELESS_RECHECK_S apart, gets its recorded face sent again
        (the default face when none is recorded), at most once every FACELESS_COOLDOWN_S. Only the face is sent: no page, clock or sheet on the glass is touched. Never raises."""
        stamp = time.monotonic() if now is None else now
        try:
            status = self._character_status(unit_id, refresh=True)
            if not unit_faceless(status):
                with self._lock:
                    self._faceless_since.pop(unit_id, None)
                    if status is not None:
                        self._face_held.add(unit_id)
                        self._face_key_missing.discard(unit_id)
                return False
            with self._lock:
                self._face_held.discard(unit_id)
                first = self._faceless_since.setdefault(unit_id, stamp)
                last_heal = self._healed_at.get(unit_id)
                if stamp - first < FACELESS_RECHECK_S or (last_heal is not None and stamp - last_heal < FACELESS_COOLDOWN_S):
                    return False
                self._healed_at[unit_id] = stamp
                self._faceless_since.pop(unit_id, None)
            recipe = str(self.look(unit_id).get("recipe") or "") or str(kit_faces.default_face()["id"])
            logger.info("unit %s shows no face; sending %s again", unit_id[-5:], recipe)
            self.set_recipe(unit_id, recipe)
            with self._lock:
                self._face_held.add(unit_id)
                self._face_key_missing.discard(unit_id)
            return True
        except Exception as error:
            if "No kit signing key is configured" in str(error):
                with self._lock:
                    self._face_key_missing.add(unit_id)
                    self._face_held.discard(unit_id)
                    should_warn = stamp - self._face_key_warned_at >= FACE_KEY_WARNING_S
                    if should_warn:
                        self._face_key_warned_at = stamp
                if should_warn:
                    logger.warning("The face could not be installed because this host has no kit signing key. Set MAIPAI_DEV_KIT_SIGNING_KEY or use a release image.")
            else:
                logger.warning("could not heal the missing face of unit %s", unit_id[-5:], exc_info=True)
            return False

    def reset(self, unit_id: str, lang: str | None = None) -> dict[str, Any]:
        """Back to the plain face."""
        self.config(unit_id)
        with self._lock:
            self._pending_looks.pop(unit_id, None)
        self.store.reset(unit_id)
        try:
            reply = self._tool(unit_id, "self.character.clear", {})
            if reply.get("ok") is False:
                logger.warning("unit refused self.character.clear during face reset")
        except BodyLost:
            logger.warning("unit disconnected during self.character.clear during face reset")
        result = self.push(unit_id, lang)
        default = kit_faces.default_face()
        self.looks.set(unit_id, "character", str(default["name"]).capitalize(), str(default["id"]))
        self._notify(unit_id, {"lang"})
        result["config"] = FaceConfig().to_json()
        result["look"] = self.look(unit_id)
        return result

    def unsupported(
        self, unit_id: str, values: Mapping[str, Any], lang: str | None = None
    ) -> list[str]:
        """Plain lines for each changed setting the unit's firmware does not have (empty while unknown)."""
        known = self.features(unit_id)
        if known is None:
            return []
        say_lang = normalize(lang or self.config(unit_id).lang)
        lines: list[str] = []
        for field, value in values.items():
            need = _NEED.get(field)
            if field == "lang" and value not in ("en", "es"):
                need = "langs6"
            if need is not None and need not in known:
                lines.append(_say(say_lang, "no_feature", what=_feature_word(say_lang, need)))
        return lines

    # ---- the cues the host can start ----

    def show_clock(
        self, unit_id: str, seconds: int = 30, lang: str | None = None
    ) -> dict[str, Any]:
        """Show the clock face for ``seconds`` (1 to 3600), or 0 to go back to the face."""
        say_lang = lang or self.config(unit_id).lang
        if (
            isinstance(seconds, bool)
            or not isinstance(seconds, int)
            or not 0 <= seconds <= MAX_SHOW_CLOCK_S
        ):
            raise FaceError(_say(say_lang, "seconds"))
        self._require(unit_id, "clock", say_lang)
        reply = self._tool(unit_id, "self.face.show_clock", {"seconds": seconds})
        if reply.get("ok") is False:
            raise FaceError(
                _say(say_lang, "refused", why=str(reply.get("error", "no reason given")))
            )
        return {"ok": True}

    def thinking(self, unit_id: str, on: bool, lang: str | None = None) -> dict[str, Any]:
        """Start or end the thinking cue (dots and a quiet tone)."""
        say_lang = lang or self.config(unit_id).lang
        self._require(unit_id, "thinking", say_lang)
        reply = self._tool(unit_id, "self.face.thinking", {"on": bool(on)})
        if reply.get("ok") is False:
            raise FaceError(
                _say(say_lang, "refused", why=str(reply.get("error", "no reason given")))
            )
        return {"ok": True}

    def set_options(self, unit_id: str, values: object, lang: str | None = None) -> dict[str, Any]:
        """Send the live face options (the tall eyes or the Big eyes, the mouth, the brows, the night palette) from the settings values (patch SF250, tool self.face.set)."""
        say_lang = lang or self.config(unit_id).lang
        reply = self._tool(unit_id, "self.face.set", face_options(values))
        if reply.get("ok") is False:
            raise FaceError(_say(say_lang, "refused", why=str(reply.get("error", "no reason given"))))
        return {"ok": True, **{k: v for k, v in reply.items() if k in ("variant", "mouth", "brows", "night")}}

    def _require(self, unit_id: str, feature: str, lang: str) -> None:
        known = self.features(unit_id)
        if known is not None and feature not in known:
            raise FaceError(_say(lang, "no_feature", what=_feature_word(lang, feature)))


_OPTIONAL_WIRE = {  # keys older firmware does not report; the saved value being the plain one counts as equal
    "caption_size": "medium",
    "emotion_tint": True,
}


def _wire_equal(config: FaceConfig, reply: Mapping[str, Any]) -> bool:
    """Whether the unit's read-back already holds what the host saved."""
    wire = config.to_wire()
    for key, value in wire.items():
        if key not in reply:
            if key in _OPTIONAL_WIRE and value == _OPTIONAL_WIRE[key]:
                continue  # an older unit does not report it, and the saved value is the plain one
            return False
        got = reply[key]
        if key == "tod_hours":
            if list(got) != list(value):
                return False
        elif got != value:
            return False
    return True


# ---- for the settings page ----


def settings_view(service: FaceService, unit_id: str, lang: str | None = None) -> dict[str, Any]:
    """Everything the page needs to draw the face section for one unit."""
    config = service.config(unit_id)
    say_lang = normalize(lang or config.lang)
    known = service.features(unit_id)
    return {
        "unit": unit_id,
        "values": config.to_json(),
        "choices": {
            "clock_style": list(CLOCK_STYLES),
            "clock_color": list(CLOCK_COLORS),
            "clock_font": list(CLOCK_FONTS),
            "caption_size": list(CAPTION_SIZES),
            "lang": list(LANGS),
            "bands": list(BANDS),
        },
        "limits": {
            "clock_idle_s": [0, MAX_CLOCK_IDLE_S],
            "show_clock_s": [0, MAX_SHOW_CLOCK_S],
        },
        "features": None if known is None else sorted(known),
        "unavailable": []
        if known is None
        else [
            _feature_word(say_lang, name)
            for name in ("captions", "tod", "clock", "thinking", "timers")
            if name not in known
        ],
        "pending": service.pending(unit_id),
        "look": service.page_look(unit_id),
        "problem": service.store.problem,
    }


def apply_settings(
    service: FaceService, unit_id: str, values: Mapping[str, Any], lang: str | None = None
) -> dict[str, Any]:
    """The page's save button: validate, save, push. Raises ``FaceError`` with a plain message."""
    return service.update(unit_id, values, lang)


# ---- for the turn loop and the connect event ----


def offline_call(*_args: object, **_kwargs: object) -> object:
    """A ``call`` for a process with no unit link (the dashboard, the CLI): the unit counts as offline."""
    raise BodyLost("No unit is connected to this process.")


def turn_cue(service: FaceService, devices: Callable[[], list[str]], state: str) -> None:
    """Start or end the thinking cue on every connected unit as a turn moves.

    ``state`` is a turn state from the turn sink: ``thinking`` starts the cue; ``speaking`` and
    ``settle`` end it (the unit also ends it on any other emotion or after 45 s). A cue never fails
    the turn: a unit that is gone or has old firmware is skipped and logged once at debug level.
    """
    if state == "thinking":
        on = True
    elif state in {"speaking", "settle"}:
        on = False
    else:
        return
    for unit_id in devices():
        try:
            service.thinking(unit_id, on)
        except (BodyLost, FaceError, OSError, TimeoutError):
            logger.debug("thinking cue skipped for unit %s", unit_id[-5:], exc_info=True)


def restore_face_on_connect(service: FaceService, unit_id: str) -> None:
    """The robot has no built-in face and keeps the one installed face across reboots, so a reconnect sends nothing when the robot already holds the face this host recorded.

    It installs only when the robot reports no kit (a new robot gets the default face, Classic's Big eyes) or a different face than the recorded one. Never raises."""
    try:
        def call(unit: str, tool: str, args: dict) -> object:
            return service._call(tool, args, device_id=unit, timeout=service._timeout)

        recipe = str(service.look(unit_id).get("recipe") or "") or kit_faces.default_face()["id"]
        held = kit_assets.held_face(call, unit_id)
        if held is None or held == recipe:  # the robot did not answer, or it already holds this face: nothing is sent
            return
        service.set_recipe(unit_id, recipe)  # cuts the face out of its pack, installs it in place of the held one, then sets it
    except Exception:
        logger.warning("could not put the face on unit %s; pick the face again", unit_id[-5:], exc_info=True)


def heal_loop(service: FaceService, devices: Callable[[], list[str]], stop: threading.Event, period_s: float = 10.0) -> None:
    """Look at every connected unit every ``period_s`` seconds until ``stop`` is set and send a face back to one that shows none. Never raises."""
    while not stop.wait(period_s):
        try:
            for unit_id in devices():
                service.heal_faceless(unit_id)
        except Exception:
            logger.warning("the face check failed", exc_info=True)


def sync_on_connect(service: FaceService, unit_id: str) -> None:
    """Session listener: push the saved face settings when a unit connects, never raising."""
    threading.Thread(target=restore_face_on_connect, args=(service, unit_id), name="face-restore", daemon=True).start()  # an install can take a while: never hold the connect
    try:
        service.sync(unit_id)
    except (BodyLost, ConnectionError) as exc:  # the unit left again while its settings were going out: not a program error
        logger.info("the face settings for unit %s wait for it to reconnect: %s", unit_id[-5:], str(exc)[:120])
    except Exception:
        logger.warning(
            "could not send the face settings to unit %s; they go out when it reconnects",
            unit_id[-5:],
            exc_info=True,
        )
