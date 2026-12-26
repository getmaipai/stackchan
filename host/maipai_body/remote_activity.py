# ruff: noqa: E501
"""Nobody acts on the robot without the robot showing it.

Every remote action (a Remote page button, a paired controller's request) goes through ``RemoteActivity.act``:

1. the unit is told a remote session is open (``self.remote.session``, repeated every 10 s so a crashed host clears it);
2. the unit is told what is about to happen (``self.remote.action`` with a cue token), so it shows its banner;
3. only then does the action itself run.

A unit that lacks those tools shows nothing, so the host refuses remote speech and remote photos on it (and every
controller action) unless the owner turned on "Allow remote actions on units without a remote cue". The Remote page
on this machine is local control: it needs no cue, except Say and Photo.

Every action, allowed or refused, is written to a log file that this code never shortens or clears.
"""

from __future__ import annotations

import hashlib
import json
import logging
import secrets
import threading
import time
from collections import deque
from collections.abc import Callable, Mapping
from datetime import datetime
from pathlib import Path
from typing import Any

from maipai_bot_host import service_threads
from maipai_bot_host.hal.errors import BodyLost
from maipai_bot_host.i18n import normalize

from maipai_body import remote_trust, unit_remote
from maipai_body.remote_trust import gated_kind
from maipai_body.unit_extras import ExtrasError, _JsonFile, _reply, say

logger = logging.getLogger(__name__)

MAX_SAY = 200
SAY_PER_MINUTE = 3  # the same limit the unit applies
SAY_WINDOW_S = 60.0
HEARTBEAT_S = 10.0  # the unit drops the remote glyph when it hears nothing for longer than this
SESSION_IDLE_S = 120.0  # a page that did nothing for this long is no longer "connected"
SAY_NOTICE_S = 0.8  # the unit shows the words before it speaks; the host waits this long
PHOTO_COUNTDOWN_S = 3.0  # the unit counts down on screen before the camera is used
ASK_TIMEOUT_S = 20.0  # how long the person at the robot has to tap "allow" on a remote message
SPEAKING = ("off", "ask", "on")
LOG_READ_MAX = 500
LOG_NOTE_MAX = 300  # a log row never holds more than this much note, or MAX_SAY of text
PAIR_PER_MINUTE = 5  # pairing requests the host accepts in a minute from one address (a global ceiling of five times this)
MAX_WAITING = 10  # waiting requests kept; a new one is refused, the oldest is never pushed out
MAX_WAITING_PER_SOURCE = 3  # of those, the most one address may hold, so one device cannot use up the room
MAX_SOURCES = 200  # addresses the rate limit remembers at once
WAITING_EXPIRES_S = 900.0  # a request nobody allowed in 15 minutes is dropped, so a flood cannot hold the waiting slots
MAX_CONTROLLERS = 50  # waiting and paired together, so the file stays small

SESSION_TOOL = "self.remote.session"
ACTION_TOOL = "self.remote.action"
LOCAL_LABEL = "Settings"
SESSION_LABEL_MAX = 12  # the unit shows "Remote: <label>" in a fixed 312 px row, whole, with no dots: a short plain name ("Settings", "Phone", "Home hub")

# Remote page button -> (kind sent to the unit, banner words). A stop button needs no cue and is not listed.
KINDS: dict[str, tuple[str, str]] = {
    "head": ("move", "moving"), "center": ("move", "moving"), "look": ("move", "moving"), "nod": ("move", "moving"), "shake": ("move", "moving"),
    "find": ("find", "finding me"), "photo": ("photo", "photo"), "dance": ("dance", "dance"), "game": ("game", "game"),
    "say": ("say", ""), "beep": ("sound", "sound"), "flash": ("light", "lights"), "mute": ("setting", "setting"),
    "overlay": ("look", "look"),
}  # fmt: skip
ALWAYS_REFUSED_WITHOUT_CUE = frozenset({"say", "photo"})
# A paired controller may do the actions in KINDS (each with a cue) and these stops, which need no cue but are always logged.
# Everything else a controller sends is refused (default deny); `scene` is the owner's test tool.
CONTROLLER_STOPS = frozenset({"stop_dance", "overlay_clear"})
# How long the unit keeps a cue's kind open after its token passed the gate (the banner seconds): a find, a nod or a game
# start makes several tool calls, and each one that is marked source remote needs the cue to be open (patch TC01).
CUE_SECONDS = {"move": 6, "find": 30, "dance": 15, "game": 6, "photo": 4, "listen": 4, "say": 4}
FIND_RENEW_S = 20.0  # a find runs 90 s: the loop asks the unit for a fresh cue before the 30 s window closes

_WORDS = {
    "en": {
        "off": "Remote access is off. Turn on Remote access in the Remote activity settings, then try again.",
        "no_controller": "That controller is not paired, or it was revoked. Pair it again from the Remote activity settings.",
        "pending": "That controller is waiting to be allowed. Press Allow next to it in the Remote activity settings, then try again.",
        "no_cue": "This unit shows no remote cue yet, so a remote {kind} is refused. Update the unit firmware, or turn on Allow without remote cue.",
        "cue_failed": "The unit did not accept the remote cue, so nothing was done. Check that it is on and near the router, then try again.",
        "say_off": "Remote speaking is off. Turn it on, or set it to Ask first on the robot, in the Remote activity settings.",
        "say_rate": "That is {n} remote messages in a minute. Wait a few seconds, then say it again.",
        "say_denied": "The person at the robot did not allow that message, so nothing was said.",
        "say_filtered": "That message was not sent: {why}. Change the words and try again.",
        "bad_setting": "{what} is not a choice this setting has. Pick one from the list.",
        "bad_label": "Give the controller a name of 1 to 40 characters.",
        "no_such": "That controller is not in the list. Reload the page.",
        "pair_rate": "Too many pairing requests in a minute. Wait a minute, then ask again.",
        "pair_full": "Ten controllers are already waiting. Allow or remove one in the Remote activity settings, then ask again.",
        "pair_source": "This device already has requests waiting. Ask the owner to allow or remove one, then ask again.",
        "pair_max": "The list of controllers is full. Remove one in the Remote activity settings, then ask again.",
        "failed": "That did not work. Try again; if it keeps failing, check that the robot is on and near the router.",
        "revoked": "That controller was removed or Remote access was turned off, so the action was stopped.",
        "no_cue_note": "this unit shows no remote cue yet",
        "no_unmute": "A remote controller can mute the microphone but not unmute it. Unmute on the robot, or from the settings page on the host computer.",
        "not_for_controllers": "A remote controller cannot do {action}. Use one of the Remote page buttons.",
        "reserved": "The request names {names}, which only the host may set. Remove it and send the action again.",
    },
    "es": {
        "off": "El acceso remoto esta apagado. Activalo en los ajustes de Actividad remota y vuelve a intentarlo.",
        "no_controller": "Ese control no esta emparejado o se revoco. Vuelve a emparejarlo en los ajustes de Actividad remota.",
        "pending": "Ese control espera permiso. Pulsa Permitir junto a el en los ajustes de Actividad remota y vuelve a intentarlo.",
        "no_cue": "Esta unidad aun no muestra aviso remoto, asi que se rechaza {kind} remoto. Actualiza el firmware o activa Permitir acciones remotas en unidades sin aviso remoto.",
        "cue_failed": "La unidad no acepto el aviso remoto, asi que no se hizo nada. Comprueba que este encendida y cerca del router, y vuelve a intentarlo.",
        "say_off": "Hablar en remoto esta apagado. Activalo, o ponlo en Preguntar primero en el robot, en los ajustes de Actividad remota.",
        "say_rate": "Son {n} mensajes remotos en un minuto. Espera unos segundos y vuelve a decirlo.",
        "say_denied": "La persona junto al robot no permitio ese mensaje, asi que no se dijo nada.",
        "say_filtered": "No se envio el mensaje: {why}. Cambia las palabras y vuelve a intentarlo.",
        "bad_setting": "{what} no es una opcion de este ajuste. Elige una de la lista.",
        "bad_label": "Dale al control un nombre de 1 a 40 caracteres.",
        "no_such": "Ese control no esta en la lista. Recarga la pagina.",
        "pair_rate": "Demasiadas peticiones de emparejamiento en un minuto. Espera un minuto y vuelve a pedirlo.",
        "pair_full": "Ya hay diez controles esperando. Permite o quita uno en los ajustes de Actividad remota y vuelve a pedirlo.",
        "pair_source": "Este dispositivo ya tiene peticiones esperando. Pide al dueno que permita o quite una y vuelve a pedirlo.",
        "pair_max": "La lista de controles esta llena. Quita uno en los ajustes de Actividad remota y vuelve a pedirlo.",
        "failed": "Eso no funciono. Vuelve a intentarlo; si sigue fallando, comprueba que el robot este encendido y cerca del router.",
        "revoked": "Ese control se quito o el acceso remoto se apago, asi que se detuvo la accion.",
        "no_cue_note": "esta unidad aun no muestra aviso remoto",
        "no_unmute": "Un control remoto puede silenciar el microfono, pero no activarlo. Activalo en el robot o desde la pagina de ajustes del anfitrion.",
        "not_for_controllers": "Un control remoto no puede hacer {action}. Usa uno de los botones de la pagina Remoto.",
        "reserved": "La peticion nombra {names}, que solo el anfitrion puede fijar. Quitalo y envia la accion otra vez.",
    },
}
_KIND_NAMES = {
    "en": {"say": "message", "photo": "photo", "move": "move", "find": "find", "dance": "dance", "game": "game", "sound": "sound", "light": "light", "setting": "change", "look": "look"},
    "es": {"say": "mensaje", "photo": "foto", "move": "movimiento", "find": "busqueda", "dance": "baile", "game": "juego", "sound": "sonido", "light": "luz", "setting": "cambio", "look": "aspecto"},
}  # fmt: skip


def _w(lang: str | None, key: str, **values: object) -> str:
    table = _WORDS.get(normalize(lang)) or _WORDS["en"]
    return (table.get(key) or _WORDS["en"][key]).format(**values)


# ---------------------------------------------------------------------------------------------
# Settings and the paired controllers
# ---------------------------------------------------------------------------------------------

DEFAULTS: dict[str, Any] = {"enabled": False, "speaking": "ask", "allow_without_cue": False, "controllers": []}


def _hash(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


class RemoteStore:
    """The remote settings and the pairing list, in one small file. Tokens are stored as hashes."""

    def __init__(self, path: Path, forced_off: Callable[[], bool] | None = None, clock: Callable[[], float] = time.monotonic, wall: Callable[[], float] = time.time) -> None:
        self._file = _JsonFile(path)
        self._lock = threading.Lock()
        self._clock = clock
        self._wall = wall
        self._pairs: dict[str, deque[float]] = {}  # per address: when its recent pairing requests arrived
        self._forced_off = forced_off  # robot.toml [remote] enabled = false

    def _read(self) -> dict[str, Any]:
        data = self._file.read()
        merged = {**DEFAULTS, **{k: v for k, v in data.items() if k in DEFAULTS}}
        if merged["speaking"] not in SPEAKING:
            merged["speaking"] = "ask"
        merged["controllers"] = [c for c in merged["controllers"] if isinstance(c, dict) and c.get("id") and self._live(c)]
        return merged

    def _live(self, entry: Mapping[str, Any]) -> bool:
        """A paired controller always; a waiting request only for WAITING_EXPIRES_S after it was made. A missing, invalid or future stamp (the
        clock jumped) counts as expired, so a bad entry can only go away, never stay for good. Every read goes through this."""
        if entry.get("status") == "paired":
            return True
        stamp = entry.get("asked_ts")
        if isinstance(stamp, bool) or not isinstance(stamp, (int, float)) or stamp != stamp:
            return False
        age = self._wall() - stamp
        return -1.0 <= age <= WAITING_EXPIRES_S

    def settings(self) -> dict[str, Any]:
        data = self._read()
        forced = bool(self._forced_off and self._forced_off())
        return {
            "enabled": bool(data["enabled"]) and not forced,
            "speaking": data["speaking"],
            "allow_without_cue": bool(data["allow_without_cue"]),
        }

    def controllers(self) -> list[dict[str, Any]]:
        return [{k: v for k, v in c.items() if k not in ("token_hash", "src")} for c in self._read()["controllers"]]

    def update(self, values: Mapping[str, Any], lang: str | None = None) -> dict[str, Any]:
        with self._lock:
            data = self._read()
            if "speaking" in values:
                if values["speaking"] not in SPEAKING:
                    raise ExtrasError(_w(lang, "bad_setting", what=str(values["speaking"])[:40]))
                data["speaking"] = values["speaking"]
            for key in ("enabled", "allow_without_cue"):
                if key in values:
                    if not isinstance(values[key], bool):
                        raise ExtrasError(_w(lang, "bad_setting", what=str(values[key])[:40]))
                    data[key] = values[key]
            self._file.write(data)
        return self.settings()

    def pair(self, label: object, lang: str | None = None, source: object = None) -> dict[str, Any]:
        """A controller asks to pair. ``source`` is the address the host saw the request come from (set by the server, never by the client);
        it limits how fast and how many waiting requests one device can make, and only a hash of it is kept."""
        text = str(label or "").strip()
        if not 1 <= len(text) <= 40:
            raise ExtrasError(_w(lang, "bad_label"))
        src = hashlib.sha256(str(source or "unknown").encode()).hexdigest()[:12]
        token = secrets.token_urlsafe(24)
        with self._lock:
            now = self._clock()
            for key in [k for k, q in self._pairs.items() if not q or now - q[-1] > 60.0]:
                del self._pairs[key]
            mine = self._pairs.setdefault(src, deque())
            while mine and now - mine[0] > 60.0:
                mine.popleft()
            if len(mine) >= PAIR_PER_MINUTE or sum(len(q) for q in self._pairs.values()) >= PAIR_PER_MINUTE * 5 or len(self._pairs) > MAX_SOURCES:
                raise ExtrasError(_w(lang, "pair_rate"))
            data = self._read()  # expired requests are already gone from it
            if len(data["controllers"]) >= MAX_CONTROLLERS:
                raise ExtrasError(_w(lang, "pair_max"))
            waiting = [c for c in data["controllers"] if c.get("status") != "paired"]
            if len(waiting) >= MAX_WAITING:
                raise ExtrasError(_w(lang, "pair_full"))
            if sum(1 for c in waiting if c.get("src") == src) >= MAX_WAITING_PER_SOURCE:
                raise ExtrasError(_w(lang, "pair_source"))
            mine.append(now)
            entry = {"id": secrets.token_hex(4), "label": text, "token_hash": _hash(token), "status": "waiting", "asked": _stamp(), "asked_ts": self._wall(), "src": src}
            data["controllers"].append(entry)
            self._file.write(data)
        return {"id": entry["id"], "label": text, "token": token, "status": "waiting"}

    def allow(self, controller_id: object, lang: str | None = None) -> None:
        with self._lock:
            data = self._read()
            for entry in data["controllers"]:
                if entry["id"] == controller_id:
                    entry["status"], entry["paired"] = "paired", _stamp()
                    self._file.write(data)
                    return
        raise ExtrasError(_w(lang, "no_such"))

    def revoke(self, controller_id: object, lang: str | None = None) -> None:
        with self._lock:
            data = self._read()
            kept = [c for c in data["controllers"] if c["id"] != controller_id]
            if len(kept) == len(data["controllers"]):
                raise ExtrasError(_w(lang, "no_such"))
            data["controllers"] = kept
            self._file.write(data)

    def find(self, token: object) -> dict[str, Any] | None:
        if not isinstance(token, str) or not token:
            return None
        digest = _hash(token)
        for entry in self._read()["controllers"]:
            if secrets.compare_digest(entry.get("token_hash", ""), digest):
                return {k: v for k, v in entry.items() if k not in ("token_hash", "src")}
        return None


def _stamp(now: float | None = None) -> str:
    return datetime.fromtimestamp(time.time() if now is None else now).astimezone().isoformat(timespec="seconds")


# ---------------------------------------------------------------------------------------------
# The log: append only
# ---------------------------------------------------------------------------------------------


class RemoteLog:
    """Every remote action: when, which controller, what, what was said, and how it ended.

    There is no delete, trim or clear. A page that shows it shows the newest rows first and may filter them."""

    def __init__(self, path: Path) -> None:
        self.path = path
        self._lock = threading.Lock()

    def add(self, *, controller: str, unit: str, action: str, text: str = "", result: str = "done", note: str = "", now: float | None = None) -> None:
        row = {"time": _stamp(now), "controller": controller[:60], "unit": unit[:60], "action": action[:40], "text": text[:MAX_SAY], "result": result, "note": note[:LOG_NOTE_MAX]}
        line = json.dumps(row, ensure_ascii=False, separators=(",", ":")) + "\n"
        with self._lock:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            with self.path.open("a", encoding="utf-8") as handle:
                handle.write(line)

    def rows(self, *, controller: str | None = None, action: str | None = None, unit: str | None = None, limit: int = LOG_READ_MAX) -> list[dict[str, Any]]:
        """Newest first. A damaged line is skipped, never repaired."""
        try:
            lines = self.path.read_text(encoding="utf-8").splitlines()
        except FileNotFoundError:
            return []
        out: list[dict[str, Any]] = []
        for line in reversed(lines):
            try:
                row = json.loads(line)
            except ValueError:
                continue
            if not isinstance(row, dict):
                continue
            if controller and row.get("controller") != controller:
                continue
            if action and row.get("action") != action:
                continue
            if unit and row.get("unit") != unit:
                continue
            out.append(row)
            if len(out) >= limit:
                break
        return out


# ---------------------------------------------------------------------------------------------
# The service
# ---------------------------------------------------------------------------------------------


class RemoteCue:
    """The cue of one controller action, as the unit answered it: marks the action's unit tool calls ``source: remote`` and
    carries the one-use token on the first of them (the unit then keeps the kind open for the banner time).

    A unit that answered no token has no gate: its calls go unmarked, as before."""

    def __init__(self, kind: str, token: object, renew: Callable[[], object] | None = None, clock: Callable[[], float] = time.monotonic) -> None:
        self.kind = kind
        self.token = token if isinstance(token, int) and not isinstance(token, bool) and token > 0 else 0
        self.gated = self.token > 0  # a unit whose cue answer has no token has no gate
        self._renew, self._clock = renew, clock
        self.stopped = False  # set when a renewal fails: no further call of this action reaches the unit
        self._at = clock()

    def marker(self, name: str, arguments: Mapping[str, Any]) -> dict[str, object]:
        if not self.gated:
            return {}
        kind = gated_kind(name, arguments)
        if kind is None or (kind != self.kind and not (kind == "move" and self.kind == "find")):
            return {}
        if self.stopped:
            raise ExtrasError(_w(None, "revoked"))
        token = self.token
        self.token = 0
        if self.kind == "find" and self._renew is not None and self._clock() - self._at > FIND_RENEW_S:
            try:
                fresh = self._renew()
            except Exception:
                fresh = 0
            if isinstance(fresh, int) and not isinstance(fresh, bool) and fresh > 0:
                token, self._at = fresh, self._clock()
            else:
                self.stopped = True  # a renewal that gives no token (the controller was removed, or the unit refused): the action stops here
                raise ExtrasError(_w(None, "revoked"))
        out: dict[str, object] = {"source": "remote", "token": token}
        if kind == "move" and self.kind == "find":
            out["cue_kind"] = "find"
        return out


class RemoteActivity:
    def __init__(
        self,
        call: Callable[..., object],
        probe: Any,
        store: RemoteStore,
        log: RemoteLog,
        *,
        clock: Callable[[], float] = time.monotonic,
        sleep: Callable[[float], None] = time.sleep,
        content_filter: Callable[[str], str | None] | None = None,
        heartbeat: bool = True,
    ) -> None:
        self._call, self._probe, self.store, self.log = call, probe, store, log
        self._clock, self._sleep = clock, sleep
        # Hook: returns None when the words may be said, or a short plain reason when they may not.
        self.content_filter = content_filter
        self._says: dict[str, deque[float]] = {}
        self._sessions: dict[tuple[str, str], float] = {}
        self._lock = threading.Lock()
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None
        self._heartbeat = heartbeat
        # Set by the page: gives the unit tool caller the cue of the action now running (a per-thread marker, or None).
        self.bind_marker: Callable[[Callable[[str, Mapping[str, Any]], dict[str, object]] | None], None] | None = None

    # ---- what the page shows ----

    def has_cue(self, unit_id: str) -> bool | None:
        """True when the unit has the remote tools, False when it does not, None when it cannot be reached."""
        try:
            return self._probe.has(unit_id, "remote")
        except Exception:
            return None

    def state(self, lang: str | None = None, *, unit_id: str | None = None) -> dict[str, Any]:
        cue = self.has_cue(unit_id) if unit_id else None
        return {
            "ok": True,
            **self.store.settings(),
            "controllers": self.store.controllers(),
            "cue": cue,
            "cue_note": _w(lang, "no_cue_note") if cue is False else "",
            "limits": {"say_chars": MAX_SAY, "say_per_minute": SAY_PER_MINUTE},
            "activity": self.log.rows(limit=LOG_READ_MAX),
        }

    # ---- one action ----

    def act(
        self,
        unit_id: str,
        do: str,
        values: Mapping[str, Any],
        run: Callable[[], dict[str, Any]],
        lang: str | None = None,
        *,
        controller: Mapping[str, Any] | None = None,
    ) -> dict[str, Any]:
        """Run ``run`` for the Remote button ``do`` after the unit has shown a cue. ``controller`` is a paired
        controller's row, or None for this machine's own settings page (local control)."""
        kind_banner = KINDS.get(do)
        label = str(controller["label"]) if controller else LOCAL_LABEL
        if controller is not None and not self.store.settings()["enabled"]:
            raise ExtrasError(_w(lang, "off"))
        if controller is not None:
            named = remote_trust.reserved_in(values)
            if named:  # patch FM03: only the host sets these; a controller that names one is refused and the try is logged
                error = ExtrasError(_w(lang, "reserved", names=", ".join(named)))
                self.log.add(controller=label, unit=unit_id, action=str(do), result="refused", note=str(error))
                raise error
            with remote_trust.controller_scope():
                return self._act(unit_id, do, values, run, lang, controller, kind_banner, label)
        return self._act(unit_id, do, values, run, lang, controller, kind_banner, label)

    def _act(
        self,
        unit_id: str,
        do: str,
        values: Mapping[str, Any],
        run: Callable[[], dict[str, Any]],
        lang: str | None,
        controller: Mapping[str, Any] | None,
        kind_banner: tuple[str, str] | None,
        label: str,
    ) -> dict[str, Any]:
        if controller is not None:
            if do == "mute" and values.get("on") is not True:
                error = ExtrasError(_w(lang, "no_unmute"))
                self.log.add(controller=label, unit=unit_id, action="setting", result="refused", note=str(error))
                raise error
            if kind_banner is None and do not in CONTROLLER_STOPS and do != "find":
                error = ExtrasError(_w(lang, "not_for_controllers", action=str(do)))
                self.log.add(controller=label, unit=unit_id, action=str(do), result="refused", note=str(error))
                raise error
        if kind_banner is None or (do == "find" and values.get("on") is not True):
            if controller is not None:  # a stop needs no cue but is never unlogged
                self.log.add(controller=label, unit=unit_id, action=str(do), result="done")
            return run()  # stop buttons and anything that is not an action on the robot need no cue
        kind, banner = kind_banner
        text = str(values.get("text", "")).strip() if do == "say" else ""
        shown = text if do == "say" else (f"Remote: {banner}" if banner else "")
        try:
            self._allowed(unit_id, do, kind, text, label, controller is None, lang)
        except ExtrasError as error:
            self.log.add(controller=label, unit=unit_id, action=kind, text=text, result="refused", note=str(error))
            raise
        try:
            reply = self._cue(unit_id, do, kind, shown, label, lang)
            if controller is not None and reply is not None and self.bind_marker is not None:
                cue = RemoteCue(kind, reply.get("token"), lambda: 0 if self._revoked(controller) else self._renew(unit_id, kind, label), self._clock)
                self.bind_marker(cue.marker)
            if do == "say":
                self._wait_for_say(reply, lang)
            lead = {"say": SAY_NOTICE_S, "photo": PHOTO_COUNTDOWN_S}.get(do, 0.0)
            if reply is not None and lead:
                self._sleep(lead)
            if self._revoked(controller):  # removed, or Remote access turned off, while the cue was shown: do nothing
                raise ExtrasError(_w(lang, "revoked"))
            result = run()
        except ExtrasError as error:
            self.log.add(controller=label, unit=unit_id, action=kind, text=text, result="refused", note=str(error))
            raise
        except Exception:
            logger.warning("remote action %s failed", kind, exc_info=True)
            self.log.add(controller=label, unit=unit_id, action=kind, text=text, result="failed", note="the action failed")
            raise
        finally:
            if self.bind_marker is not None:
                self.bind_marker(None)
        self.log.add(controller=label, unit=unit_id, action=kind, text=text, result="done")
        return result

    def _revoked(self, controller: Mapping[str, Any] | None) -> bool:
        """True when a paired controller was removed, or Remote access was turned off, since its request was accepted."""
        if controller is None:
            return False
        if not self.store.settings()["enabled"]:
            return True
        return not any(c.get("id") == controller.get("id") and c.get("status") == "paired" for c in self.store.controllers())

    def _allowed(self, unit_id: str, do: str, kind: str, text: str, label: str, local: bool, lang: str | None) -> None:
        settings = self.store.settings()
        if do == "say":
            if settings["speaking"] == "off":
                raise ExtrasError(_w(lang, "say_off"))
            if not text or len(text) > MAX_SAY:
                raise ExtrasError(unit_remote._w(lang, "bad_text", max=MAX_SAY))
            if self.content_filter is not None:
                why = self.content_filter(text)
                if why:
                    raise ExtrasError(_w(lang, "say_filtered", why=why))
            self._rate(unit_id, lang)
        cue = self.has_cue(unit_id)
        if cue is True:
            return
        # No cue on this unit: speech and photos are always refused (even when the owner allowed actions without a cue),
        # and so is everything a controller asks. The owner's own page on this machine may still move, beep or play.
        if do not in ALWAYS_REFUSED_WITHOUT_CUE and settings["allow_without_cue"]:
            return
        if not local or do in ALWAYS_REFUSED_WITHOUT_CUE:
            if cue is None:
                raise ExtrasError(say(lang, "unreachable"))
            kind_name = (_KIND_NAMES.get(normalize(lang)) or _KIND_NAMES["en"]).get(kind, kind)
            raise ExtrasError(_w(lang, "no_cue", kind=kind_name))

    def _rate(self, unit_id: str, lang: str | None) -> None:
        now = self._clock()
        with self._lock:
            window = self._says.setdefault(unit_id, deque())
            while window and now - window[0] > SAY_WINDOW_S:
                window.popleft()
            if len(window) >= SAY_PER_MINUTE:
                raise ExtrasError(_w(lang, "say_rate", n=len(window) + 1))
            window.append(now)

    def _cue(self, unit_id: str, do: str, kind: str, shown: str, label: str, lang: str | None) -> dict[str, Any] | None:
        """Tell the unit what is about to happen. Returns the unit's reply, or None when the unit has no cue tools
        (and the settings allow going on)."""
        if self.has_cue(unit_id) is not True:
            return None
        self.begin_session(unit_id, label)
        token = secrets.token_hex(8)
        arguments: dict[str, object] = {"kind": kind, "text": shown, "label": label, "cue": token, "seconds": CUE_SECONDS.get(kind, 4)}
        if do == "say":
            arguments["confirm"] = self.store.settings()["speaking"]
        if do == "photo":
            arguments["countdown"] = int(PHOTO_COUNTDOWN_S)
        timeout = ASK_TIMEOUT_S if do == "say" and self.store.settings()["speaking"] == "ask" else 4.0
        try:
            reply = _reply(self._call(ACTION_TOOL, arguments, device_id=unit_id, timeout=timeout))
        except BodyLost:
            raise ExtrasError(_w(lang, "cue_failed")) from None
        if reply.get("ok") is False:
            raise ExtrasError(_w(lang, "cue_failed"))
        return reply

    def _renew(self, unit_id: str, kind: str, label: str) -> object:
        """A fresh cue for a long action (the find loop): the unit's new token, or 0 when it would not give one."""
        reply = _reply(self._call(ACTION_TOOL, {"kind": kind, "text": "", "label": label, "seconds": CUE_SECONDS.get(kind, 4)}, device_id=unit_id, timeout=4.0))
        return reply.get("token") if reply.get("ok") is not False else 0

    def _wait_for_say(self, reply: dict[str, Any] | None, lang: str | None) -> None:
        if reply is None or self.store.settings()["speaking"] != "ask":
            return
        if reply.get("allowed") is not True:  # silence from the robot is never a yes
            raise ExtrasError(_w(lang, "say_denied"))

    # ---- the session, so the robot shows the remote glyph while someone is connected ----

    def session_active(self, unit_id: str) -> bool:
        """A remote controller holds this unit (its cue is open): the command bus lets nothing decorate it."""
        with self._lock:
            return any(unit == unit_id for unit, _label in self._sessions)

    def begin_session(self, unit_id: str, label: str) -> None:
        key = (unit_id, label)
        with self._lock:
            fresh = key not in self._sessions
            self._sessions[key] = self._clock()
        if fresh:
            self._send_session(unit_id, True, label)
        self._ensure_thread()

    def end_session(self, unit_id: str, label: str) -> None:
        with self._lock:
            known = self._sessions.pop((unit_id, label), None) is not None
        if known:
            self._send_session(unit_id, False, label)

    def tick(self) -> None:
        """One heartbeat round: renew every open session, end the idle ones."""
        now = self._clock()
        with self._lock:
            sessions = dict(self._sessions)
        for (unit_id, label), seen in sessions.items():
            if now - seen > SESSION_IDLE_S:
                self.end_session(unit_id, label)
            else:
                self._send_session(unit_id, True, label)

    def _send_session(self, unit_id: str, active: bool, label: str) -> None:
        try:
            self._call(SESSION_TOOL, {"active": active, "label": label.strip()[:SESSION_LABEL_MAX] or LOCAL_LABEL}, device_id=unit_id, timeout=3.0)
        except Exception:
            logger.debug("remote session %s not sent to %s", active, unit_id[-5:], exc_info=True)

    def _ensure_thread(self) -> None:
        if not self._heartbeat:
            return
        with self._lock:
            if self._thread is not None and self._thread.is_alive():
                return
            self._stop.clear()
            self._thread = service_threads.start(self._loop, name="remote-heartbeat", stop=self._stop)

    def _loop(self) -> None:
        while not self._stop.wait(HEARTBEAT_S):
            self.tick()
            with self._lock:
                if not self._sessions:
                    self._thread = None
                    service_threads.finished("remote-heartbeat")  # leaving on purpose, under the lock so a new start is not removed
                    return

    def close(self) -> None:
        """Host shutting down: every open session ends, so the robot clears its glyph at once."""
        self._stop.set()
        for unit_id, label in list(self._sessions):
            self.end_session(unit_id, label)
