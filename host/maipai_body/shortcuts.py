# ruff: noqa: E501
# Placement: host (the robot holds only the button layout; the dashboard host looks up and runs the action)
"""The Shortcuts page, host side (firmware patch SC01): a Stream Deck style grid on the robot's right swipe page.

The unit draws four or six buttons and sends the id of the one that was pressed. It does not know what a button does. This module
keeps the owner's layout per unit, checks it with the rules of the unit, sends it and runs the action when a press arrives:

    self.shortcuts.set {"n": 4|6, "buttons": [{"id","label","color","icon","on"}]}   -> {"ok": true}   (n 0 clears; also the probe)
    device event       {"kind": "shortcut", "id": "<button id>"}                     (polled with the other device events)

A button's action is one of three kinds, each tied to something that already exists: start a game (the unit's own games), toggle a Home
Assistant light, switch, fan or input boolean (only while the Home Assistant package is on) and a dance. A button whose action is missing or
cannot run right now (package off, game not on the unit) is sent with ``on`` 0: the unit draws it gray and ignores a press. The layout goes
out on save and on every connect. A unit without the tool keeps the choice and the page says it comes with the next unit update.

With the own-model brain nothing more is needed. With the Home brain the same press, the same lookup and the same actions run: nothing here
reads the brain."""

from __future__ import annotations

import logging
import re
import threading
import time
from collections.abc import Callable
from typing import Any

from maipai_body import swipe_pages
from maipai_bot_host.hal.errors import BodyLost
from maipai_body.unit_tools import ToolProbe, is_unknown_tool, unwrap

logger = logging.getLogger("maipai_body.shortcuts")

KEY = "shortcuts"
SIZES = (4, 6)
ID_RE = re.compile(r"^[a-z0-9_-]{1,16}$")
COLOR_RE = re.compile(r"^#[0-9a-fA-F]{6}$")
LABEL_MAX = 12
ID_MAX = 16
KINDS = ("game", "ha_toggle", "dance")
HA_DOMAINS = ("light", "switch", "fan", "input_boolean")
HA_ENTITY_RE = re.compile(r"^(light|switch|fan|input_boolean)\.[a-z0-9_]{1,60}$")
REPEAT_S = 0.3  # one press per id in this time; a second one is a bounce or a double tap
DEFAULT_COLOR = "#2a6fd6"
TOOL = "self.shortcuts.set"

DEFAULTS: dict[str, Any] = {"n": 4, "buttons": []}

ERR_N = "The Shortcuts page holds 4 or 6 buttons. Send 4 or 6."
ERR_LIST = "The buttons must be a list. Send up to as many buttons as the page holds, each with a label."
ERR_FULL = "There are more buttons than the page holds. Remove some buttons or choose 6 buttons, then save again."
ERR_BUTTON = "Each button is an object with a label. Fix the button and save again."
ERR_LABEL = "A button label is 1 to 12 plain characters. Shorten the label and save again."
ERR_ID = "A button id is 1 to 16 characters from a to z, 0 to 9, - and _. Remove the id and one is made for you."
ERR_DUP = "Two buttons share one id. Remove the id from one of them and save again."
ERR_COLOR = "A button color is a code like #2a6fd6. Pick a color and save again."
ERR_ICON = "A button icon is one of none, sun, cloud, rain, home, bell, heart, lamp, temp or check. Pick one and save again."
ERR_ACTION = "A button action is a game, a Home Assistant switch or a dance. Pick one of those, or leave it empty, and save again."
ERR_GAME = "That game is not one this robot knows. Pick a game from the list and save again."
ERR_ENTITY = "A Home Assistant switch looks like light.kitchen (a light, switch, fan or input_boolean). Fix the name and save again."
ERR_DANCE = "That dance is not one this robot knows. Pick a dance from the list and save again."

SAY: dict[str, tuple[str, str]] = {
    "soon": (
        "Saved. This unit gets the Shortcuts page with its next update; nothing was sent yet.",
        "Guardado. Esta unidad recibe la página de Atajos con su próxima actualización; todavía no se envió nada.",
    ),
    "sent": ("Saved and sent to the unit.", "Guardado y enviado a la unidad."),
    "kept": (
        "Saved. The unit is not connected; it gets the buttons when it connects.",
        "Guardado. La unidad no está conectada; recibe los botones cuando se conecte.",
    ),
}


def say(lang: str | None, code: str) -> str:
    english, spanish = SAY[code]
    return spanish if (lang or "").lower().startswith("es") else english


def _plain(text: object, limit: int) -> str:
    return swipe_pages._plain(text, limit)


def clean_action(action: object, error: type[Exception]) -> dict[str, str] | None:
    """One action in its stored shape, or None for a button with no action yet."""
    if action is None or action == {}:
        return None
    if not isinstance(action, dict):
        raise error(ERR_ACTION)
    kind = action.get("kind")
    if kind == "game":
        from maipai_body.bodies.stackchan.games import find_game

        game = find_game(action.get("game"))
        if game is None:
            raise error(ERR_GAME)
        return {"kind": "game", "game": game.id}
    if kind == "ha_toggle":
        entity = action.get("entity")
        if not isinstance(entity, str) or not HA_ENTITY_RE.match(entity.strip().lower()):
            raise error(ERR_ENTITY)
        return {"kind": "ha_toggle", "entity": entity.strip().lower()}
    if kind == "dance":
        from maipai_body.bodies.stackchan.companion import DANCES

        name = action.get("name")
        if not isinstance(name, str) or name not in DANCES:
            raise error(ERR_DANCE)
        return {"kind": "dance", "name": name}
    raise error(ERR_ACTION)


def clean_buttons(buttons: object, n: int, error: type[Exception]) -> list[dict[str, Any]]:
    if not isinstance(buttons, list):
        raise error(ERR_LIST)
    if len(buttons) > n:
        raise error(ERR_FULL)
    out: list[dict[str, Any]] = []
    for index, button in enumerate(buttons):
        if not isinstance(button, dict):
            raise error(ERR_BUTTON)
        label = _plain(button.get("label", ""), LABEL_MAX)
        if not label:
            raise error(ERR_LABEL)
        raw_id = button.get("id")
        if raw_id in (None, ""):
            raw_id = f"b{index + 1}"
        if not isinstance(raw_id, str) or not ID_RE.match(raw_id):
            raise error(ERR_ID)
        color = button.get("color", DEFAULT_COLOR)
        if not isinstance(color, str) or not COLOR_RE.match(color):
            raise error(ERR_COLOR)
        icon = button.get("icon", "none")
        if icon not in swipe_pages.ICONS:
            raise error(ERR_ICON)
        out.append({"id": raw_id, "label": label, "color": color.lower(), "icon": icon, "action": clean_action(button.get("action"), error)})
    if len({b["id"] for b in out}) != len(out):
        raise error(ERR_DUP)
    return out


def clean(values: dict[str, Any], current: dict[str, Any] | None, error: type[Exception]) -> dict[str, Any]:
    """The whole choice: ``current`` (or the defaults) with ``values`` laid over it, every rule applied."""
    base = {**DEFAULTS, **(current or {})}
    n = values.get("n", base["n"])
    if isinstance(n, bool) or n not in SIZES:
        raise error(ERR_N)
    buttons = values["buttons"] if "buttons" in values else base["buttons"]
    return {"n": n, "buttons": clean_buttons(buttons, n, error)}


def wire(values: dict[str, Any], available: Callable[[dict[str, Any] | None], bool]) -> dict[str, Any]:
    """What the unit is sent: the layout with an ``on`` flag per button. The action itself never leaves the host."""
    buttons = [
        {"id": b["id"], "label": b["label"], "color": b["color"], "icon": b["icon"], "on": 1 if b.get("action") and available(b["action"]) else 0}
        for b in values["buttons"]
    ]
    return {"n": values["n"], "buttons": buttons}


def table() -> dict[str, Any]:
    """What the dashboard needs to draw the editor: sizes, limits, icons and the action kinds."""
    from maipai_body.bodies.stackchan.companion import DANCES
    from maipai_body.bodies.stackchan.games import GAMES

    return {
        "sizes": list(SIZES),
        "label_max": LABEL_MAX,
        "icons": list(swipe_pages.ICONS),
        "kinds": list(KINDS),
        "ha_domains": list(HA_DOMAINS),
        "default_color": DEFAULT_COLOR,
        "games": [{"id": g.id, "title": dict(g.title)} for g in GAMES],
        "dances": sorted(DANCES),
    }


class ShortcutsService:
    def __init__(
        self,
        probe: ToolProbe,
        get: Callable[[str], dict[str, Any]],
        put: Callable[[str, dict[str, Any]], dict[str, Any]],
        *,
        clock: Callable[[], float] = time.monotonic,
        spawn: Callable[[Callable[[], None]], object] | None = None,
    ) -> None:
        self.probe, self._get, self._put, self._clock = probe, get, put, clock
        # The Home Assistant half is set by the host app only while the package is on (maipai_packages/home_assistant/shortcut.py).
        self.ha_enabled: Callable[[], bool] = lambda: False
        self.ha_toggle: Callable[[str], str] | None = None
        self._spawn = spawn or self._thread
        self._last: dict[tuple[str, str], float] = {}
        self._lock = threading.Lock()

    @staticmethod
    def _thread(job: Callable[[], None]) -> object:
        thread = threading.Thread(target=job, name="stackchan-shortcut", daemon=True)
        thread.start()
        return thread

    # ---- the choice ----

    def values(self, device_id: str) -> dict[str, Any]:
        saved = self._get(device_id).get(KEY)
        try:
            return clean(saved if isinstance(saved, dict) else {}, None, ValueError)
        except ValueError:  # a damaged saved choice never breaks the page: the defaults come back
            return {"n": DEFAULTS["n"], "buttons": []}

    def _available(self, device_id: str) -> Callable[[dict[str, Any] | None], bool]:
        installed = self._installed_games(device_id)

        def check(action: dict[str, Any] | None) -> bool:
            if not action:
                return False
            kind = action.get("kind")
            if kind == "game":
                return installed is None or action.get("game") in installed
            if kind == "ha_toggle":
                return bool(self.ha_toggle is not None and self.ha_enabled())
            return kind == "dance"

        return check

    def _installed_games(self, device_id: str) -> set[str] | None:
        """The game ids on the unit, or None when it cannot say right now (the button then stays on)."""
        from maipai_body.bodies.stackchan.games import GameService

        try:
            listing = GameService(lambda name, args: self.probe.call(device_id, name, args)).list()
        except (BodyLost, OSError, TimeoutError):
            return None
        if listing.get("ok") is not True:
            return None
        return {str(g["id"]) for g in listing.get("games", []) if g.get("id")}

    def view(self, device_id: str, lang: str | None = None) -> dict[str, Any]:
        ready = self.probe.has(device_id, "shortcuts")
        values = self.values(device_id)
        flags = wire(values, self._available(device_id))["buttons"] if ready is True else [{"on": 1 if b.get("action") else 0} for b in values["buttons"]]
        return {
            "values": values,
            "on": [f["on"] for f in flags],
            "saved": isinstance(self._get(device_id).get(KEY), dict),
            "defaults": {"n": DEFAULTS["n"], "buttons": []},
            "table": table(),
            "ha_enabled": bool(self.ha_toggle is not None and self.ha_enabled()),
            "unit_ready": ready is True,
            "reachable": ready is not None,
            "features": {"shortcuts": ready is True},
        }

    def save(self, device_id: str, values: dict[str, Any], lang: str | None = None) -> dict[str, Any]:
        class _Bad(ValueError):
            pass

        try:
            merged = clean(values, self.values(device_id), _Bad)
        except _Bad as exc:
            return {"ok": False, "error": str(exc)}
        self._put(device_id, {KEY: merged})
        return {**self._send(device_id, merged, lang), "values": merged}

    def _send(self, device_id: str, merged: dict[str, Any], lang: str | None) -> dict[str, Any]:
        have = self.probe.has(device_id, "shortcuts")
        if have is None:
            return {"ok": True, "pushed": False, "pending": False, "message": say(lang, "kept")}
        if have is False:
            return {"ok": True, "pushed": False, "pending": True, "message": say(lang, "soon")}
        payload = wire(merged, self._available(device_id))
        try:
            reply = unwrap(self.probe.call(device_id, TOOL, payload))
        except (BodyLost, OSError, TimeoutError):
            return {"ok": True, "pushed": False, "pending": False, "message": say(lang, "kept")}
        if reply.get("ok") is not True:
            if is_unknown_tool(reply):
                return {"ok": True, "pushed": False, "pending": True, "message": say(lang, "soon")}
            return {"ok": False, "pushed": False, "message": str(reply.get("error") or say(lang, "soon"))}
        return {"ok": True, "pushed": True, "pending": False, "message": say(lang, "sent")}

    def sync(self, device_id: str) -> None:
        """A unit connected: send the saved layout when the person made one and the unit can take it."""
        self.probe.forget(device_id)
        if isinstance(self._get(device_id).get(KEY), dict):
            self._send(device_id, self.values(device_id), None)

    # ---- a press ----

    def on_events(self, device_id: str, events: list) -> None:
        """Every device event of one unit: run the action of each ``shortcut`` press."""
        for event in events:
            if getattr(event, "kind", None) != "shortcut":
                continue
            extra = getattr(event, "extra", None) or {}
            self.press(device_id, extra.get("id"))

    def press(self, device_id: str, shortcut_id: object) -> bool:
        """Run the action of one pressed button. True when an action was started; an unknown id, a repeat or a gray button does nothing."""
        if not device_id or not isinstance(shortcut_id, str) or not ID_RE.match(shortcut_id):
            return False
        now = self._clock()
        with self._lock:
            last = self._last.get((device_id, shortcut_id))
            if last is not None and now - last < REPEAT_S:
                return False
            self._last[(device_id, shortcut_id)] = now
        button = next((b for b in self.values(device_id)["buttons"] if b["id"] == shortcut_id), None)
        if button is None or not button.get("action"):
            return False
        action = button["action"]
        if not self._available(device_id)(action):
            logger.info("a shortcut press was ignored: its action is not available")
            return False
        self._spawn(lambda: self._run(device_id, action))
        return True

    def _run(self, device_id: str, action: dict[str, Any]) -> None:
        kind = action.get("kind")
        try:
            if kind == "game":
                from maipai_body.bodies.stackchan.games import GameService

                GameService(lambda name, args: self.probe.call(device_id, name, args)).start(action.get("game"))
            elif kind == "ha_toggle" and self.ha_toggle is not None:
                self.ha_toggle(str(action.get("entity")))
            elif kind == "dance":
                self.probe.call(device_id, "self.robot.dance", {"name": action.get("name")})
            logger.info("a shortcut ran: %s", kind)
        except Exception as error:  # a failed action is one log line; the person presses again
            logger.warning("a shortcut action failed (%s): %s", kind, error)
