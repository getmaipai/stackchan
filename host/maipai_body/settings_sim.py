# ruff: noqa: E501
"""``python -m maipai_body.settings_sim``: the settings page against simulated units, for looking and testing.

No real unit and no hub: two stand-in units answer the same tools the firmware does (face, reactions,
clock, network test, details, games, pictures, travel key), keep what they are sent, and can be read back.
Everything the page saves lands in a scratch folder, never in the real settings. Loopback only, like the
real page.
"""

from __future__ import annotations

import argparse
import dataclasses
import json
import signal
import tempfile
import threading
import types
from pathlib import Path
from typing import Any

from maipai_body import faces as face_settings
from maipai_body import picture_faces as picture_mod
from maipai_body import remote_activity as activity_mod
from maipai_body import tailnet_seal
from maipai_body import unit_device as device_mod
from maipai_body import unit_extras as extras_mod
from maipai_body import unit_remote as remote_mod
from maipai_bot_host.hal.errors import BodyLost
from maipai_body.settings_page import SettingsBackend
from maipai_bot_host.settings_server import SettingsServer
from maipai_body.unit_polish import Polish
from maipai_body.unit_settings import UnitSettingsStore

KITCHEN = "aa:bb:cc:00:10:01"
DEN = "aa:bb:cc:00:10:02"
ATTIC = "aa:bb:cc:00:10:03"  # the third stand-in (build(robots=3), --robots 3): online, for the left column's three-robot selector
SIM_HOST = {"host_lan_address": "192.0.2.10:8765", "host_name": "lab-host.local:8765"}  # the stand-in's computer (build(): backend.host_lookup)
FOUND = "aa:bb:cc:dd:4f:2a"  # a unit that knocked and is not approved: a pending request, never a robot (build(found=...))
FEATURES = ["config", "captions", "tod", "clock", "thinking", "timers", "packs"]
SIM_LINK_KEY = bytes(range(0x40, 0x60))  # the pairing key K of the Kitchen stand-in (a fixed fake, never a real key)
DEN_LINK_KEY = bytes(range(0x60, 0x80))  # the Den stand-in has its own K, so a key sealed for one robot never opens on the other


class SimUnit:
    """One stand-in unit: same tool names and reply shapes as the firmware, state kept in memory."""

    def __init__(self, device_id: str, *, online: bool = True, version: str = "1.6.2-maipai.1", next_unit: bool = False, recipes: bool = False) -> None:
        self.device_id, self.online, self.version = device_id, online, version
        # True: the unit has the recipe reader (firmware b116) and says which recipe is on screen and which it holds in the character status response.
        self.recipes = recipes
        self.installed: list[str] = []
        self.fw_build, self.image_kind = 116, "core"   # what self.version.get adds to version, tag, image and slot
        # True: this stand-in has the tools of the next unit update (overlays, packs, fillers, prefs).
        self.next_unit = next_unit
        self.overlay: dict[str, Any] = {}
        self.pack_held: dict[str, dict[str, Any]] = {}
        self.pack_buffer: dict[str, Any] = {}
        self.prefs: dict[str, Any] = {}
        self.pages: dict[str, Any] = {}  # swipe pages (firmware patches P10 to P13)
        self.shortcuts: dict[str, Any] = {"n": 0, "buttons": []}  # the Shortcuts page layout, the only thing the unit holds of it (firmware patch SC01)
        # The passcode lock as the unit keeps it (unit_lock.py): the code lives only here, like the unit's hash; the host never sees it.
        self.lock_code: str | None = None
        self.locked = False
        self.lock_auto = 0
        self.shown = ""
        self.tiles: list[dict[str, Any]] = []
        self.face = face_settings.FaceConfig().to_wire()
        self.table: list[dict[str, str]] | None = None
        self.zone, self.epoch = "utc", 0
        # The time source tools (firmware SF135): time_source False is firmware without them (Unknown tool, no feature word); time_status_tool False has the word but no
        # self.time.status; time_error is the word the unit refuses a source with; time_status holds the fields the status adds.
        self.time_source, self.time_status_tool, self.time_error = False, True, ""
        self.time_src = "host"
        self.time_status: dict[str, Any] = {"last_sync_age_s": None, "offset_ms": None, "error": "none"}
        self.travel: dict[str, Any] = {"compiled": True, "enabled": False, "key_saved": False, "peer_saved": False, "joined": False, "state": "off", "ip": "", "ready": False, "route": "home", "fails": 0, "refusal": 0}
        # True: the unit has the sealed-key tools (wire shape v1) and says so in self.tailnet.status. It opens a seal with its own K.
        self.sealed = False
        self.seal_k: bytes | None = SIM_LINK_KEY
        # The pairing truth (lane pairtruth): host_k is the key this host would hold for the unit and host_holds says whether it does. reports_paired False is
        # firmware that does not put `paired` in self.tailnet.status (the host then asks self.tailnet.seal_challenge). The pair tool is self.link.pair:
        # link_pair_tool False is older firmware (unknown tool), link_pair_error is the word the unit refuses with, pair_started counts the starts.
        self.host_k: bytes = SIM_LINK_KEY
        self.host_holds = True
        self.reports_paired = True
        self.link_pair_tool = True
        self.link_pair_error = ""
        self.pair_started = 0
        # Firmware b129: self.link.pair answers {ok:true} at once (no digits), the unit shows them on its screen, and after the host's approval the owner taps Keep
        # (tap_keep). self.link.forget erases K (link_forget_tool False is older firmware, link_forget_error the word it refuses with). events holds what the unit
        # would push (link_paired); pair_url is the address the last start carried; host_key_clears counts how often the host dropped its own copy of K.
        self.keep_pending = False
        self.link_forget_tool = True
        self.link_forget_error = ""
        self.events: list[dict[str, Any]] = []
        self.pair_url: str | None = None
        self.host_key_clears = 0
        self.battery, self.charging = 78, True  # what self.battery.get_status says (the Home page shows it on the robot's card)
        self.reports_pairing = True  # False: older firmware leaves pairing out of self.tailnet.status (only the link_pair_waiting event says the digits are on screen)
        self.pair_expires_s = 330  # self.tailnet.status says pairing {waiting, expires_s} while the six digits are on the screen (firmware b130)
        self.join_ip = "100.101.12.8"  # the Tailscale address this stand-in gets when it joins
        self.seal_pending: bytes | None = None
        self.sealed_received = 0
        # The encrypted link as a unit setting (firmware SF128): the user-only tool self.link.set_encrypted. link_tool False is older firmware
        # (unknown tool); link_error is the word the unit refuses with.
        self.link_tool = True
        self.link_error = ""
        self.link_encrypted = False
        self.seal_error: dict[str, str] = {}  # {"seal_challenge": "locked"} or {"set_sealed": "expired"}: the unit answers that error
        self.pictures: dict[str, Any] = {"held": False}
        self.privacy: dict[str, Any] = {"muted": False, "vision_off": False, "quiet": False}
        self.device: dict[str, Any] = {}
        self.head = {"yaw": 0, "pitch": 5}
        self.played = 0
        self.remote_allow = True  # the person at the robot taps "allow" on a remote message
        self.accept_head = True  # False: the firmware ignores host head moves (an idle look rule)
        self.actions: list[tuple[str, dict[str, Any]]] = []
        self.calls: list[tuple[str, dict[str, Any]]] = []
        self.lock = threading.Lock()

    def _tailnet_set(self, args: dict[str, Any], has_key: bool) -> dict[str, Any]:
        if args.get("forget"):
            self.travel.update({"enabled": False, "key_saved": False, "peer_saved": False, "joined": False, "state": "off", "ip": "", "route": "home"})
        else:
            if has_key:
                self.travel["key_saved"] = True
            if args.get("peer"):
                self.travel["peer_saved"] = True
                self.travel["peer"] = args["peer"]
            if "enabled" in args:
                self.travel["enabled"] = bool(args["enabled"])
            self.travel["state"] = "idle" if self.travel.get("enabled") else "off"
            if self.travel.get("enabled") and self.travel.get("peer_saved") and has_key:
                # the stand-in joins at once so the page can show the connected state
                self.travel.update({"state": "connected", "joined": True, "key_saved": False, "ip": self.join_ip, "ready": True, "route": "private"})
        return {"ok": True, **self.travel}

    def _sealed(self, name: str, args: dict[str, Any]) -> dict[str, Any]:
        """The sealed-key tools as the firmware answers them (wire shape v1): a fresh challenge, then one seal opened with the unit's own K."""
        import base64
        import binascii
        import os

        if not self.sealed:
            return {"ok": False, "error": f"Unknown tool: {name}"}
        step = "seal_challenge" if name.endswith("seal_challenge") else "set_sealed"
        if step in self.seal_error:
            return {"ok": False, "error": self.seal_error[step]}
        if self.seal_k is None:
            return {"ok": False, "error": "not_paired"}
        if step == "seal_challenge":
            self.seal_pending = os.urandom(tailnet_seal.CHALLENGE_BYTES)
            return {"ok": True, "challenge": base64.b64encode(self.seal_pending).decode(), "expires_s": 120}
        challenge, self.seal_pending = self.seal_pending, None  # a challenge is single use
        if challenge is None:
            return {"ok": False, "error": "no_challenge"}
        try:
            message = base64.b64decode(str(args.get("sealed", "")), validate=True)
        except (binascii.Error, ValueError):
            return {"ok": False, "error": "bad_seal"}
        if tailnet_seal.unseal(self.seal_k, challenge, message, str(args.get("peer", "")), args.get("enabled", True) is True, args.get("now", False) is True) is None:
            return {"ok": False, "error": "bad_seal"}
        peer = args.get("peer")
        if peer is not None and not (isinstance(peer, str) and peer.startswith("100.")):
            return {"ok": False, "error": "bad_address"}
        self.sealed_received += 1
        reply = self._tailnet_set({k: v for k, v in args.items() if k in {"peer", "enabled"}}, True)
        return {"ok": True, "restart": False, **{k: v for k, v in reply.items() if k != "ok"}}

    def tap_keep(self) -> None:
        """The owner taps Keep on the robot after the host approved: the unit now holds K and says so."""
        if self.keep_pending:
            self.seal_k, self.keep_pending = self.host_k, False
            self.events.append({"kind": "link_paired", "paired": True, "link_encrypted": False})

    def _time(self, name: str, args: dict[str, Any]) -> dict[str, Any]:
        """The time source tools as the firmware answers them: {ok, source, last_sync_age_s, offset_ms, error}."""
        if not self.time_source or (name == extras_mod.TIME_STATUS and not self.time_status_tool):
            return {"ok": False, "error": f"Unknown tool: {name}"}
        if name == extras_mod.TIME_SET_SOURCE:
            if self.time_error:
                return {"ok": False, "error": self.time_error}
            self.time_src = str(args.get("source", "host"))
        return {"ok": True, "source": self.time_src, **self.time_status}

    def _features(self) -> list[str]:
        return [*FEATURES, "recipes"] if self.recipes else FEATURES

    def _recipe_report(self) -> dict[str, Any]:
        if not self.recipes:
            return {}
        return {"recipe": "", "installed": list(self.installed)}

    def handle(self, name: str, args: dict[str, Any]) -> dict[str, Any]:
        with self.lock:
            self.calls.append((name, args))
            if name in NEXT_TOOLS:
                if not self.next_unit:
                    return {"ok": False, "error": f"Unknown tool: {name}"}
                return self._next(name, args)
            if name == "self.face.thinking":
                return {"ok": True}
            if name == "self.reaction.set_table":
                self.table = json.loads(args["table"])
                return {"ok": True, "builtin": False, "table": self.table}
            if name == "self.reaction.get_table":
                rows = [{k: (v or "none") for k, v in r.items()} for r in (self.table or [])]
                return {"ok": True, "builtin": self.table is None, "table": rows}
            if name == "self.reaction.reset":
                self.table = None
                return {"ok": True, "builtin": True, "table": []}
            if name in TIME_TOOLS:
                return self._time(name, args)
            if name == "self.clock.set_zone":
                self.zone = args["zone"]
                return {"ok": True, "zone": self.zone, "local": "07:30"}
            if name == "self.clock.set":
                self.epoch = args["epoch"]
                return {"ok": True, "zone": self.zone, "local": "07:30"}
            if name == "self.network.test":
                return {
                    "ok": True,
                    "problems": 0,
                    "summary": "All good. Wi-Fi is strong and this host answers.",
                    "fix": "",
                    "steps": [
                        {"step": "wifi", "state": "ok", "line": "Wi-Fi: connected, strong signal"},
                        {"step": "host", "state": "ok", "line": "This host: answers in 12 ms"},
                        {"step": "private", "state": "ok", "line": "Private network: not needed at home"},
                    ],
                }
            if name == "self.version.get":
                return {
                    "ok": True,
                    "version": self.version,
                    "tag": "v" + self.version,
                    "image": "core",
                    "fw_build": self.fw_build,
                    "image_kind": self.image_kind,
                    "slot": "ota_0",
                    "internal_free": 55000,
                    "internal_min": 39000,
                    **({"features": {"time_source": True}} if self.time_source else {}),
                }
            if name == "self.game.list":
                return {
                    "ok": True,
                    "playing": False,
                    "games": [
                        {"id": "memory", "title": "Color Memory", "lower_is_better": False, "scores": [7, 5, 4]},
                        {"id": "molepop", "title": "Mole Pop", "lower_is_better": False, "scores": []},
                        {"id": "tictactoe", "title": "Tic-Tac-Toe", "lower_is_better": False, "scores": [30, 10]},
                        {"id": "doit", "title": "Do It", "lower_is_better": False, "scores": [9]},
                        {"id": "rps", "title": "Rock Paper Scissors", "lower_is_better": False, "scores": [3]},
                        {"id": "askorb", "title": "Ask the Orb", "lower_is_better": False, "scores": []},
                        {"id": "dice", "title": "Dice and Coin", "lower_is_better": False, "scores": []},
                    ],
                }
            if name == "self.battery.get_status":
                return {"ok": True, "percent": self.battery, "charging": self.charging}
            if name == "self.privacy.get":
                return {"ok": True, **self.privacy}
            if name == "self.privacy.set":
                for key, flag in (("mute", "muted"), ("vision_off", "vision_off"), ("quiet", "quiet")):
                    if key in args:
                        self.privacy[flag] = bool(args[key])
                return {"ok": True, **self.privacy}
            if name == "self.screen.get_ambient_light":
                return {"ok": True, "lux": 180}
            if name in {"self.audio_speaker.set_volume", "self.screen.set_brightness", "self.robot.set_idle_motion", "self.robot.set_led_color"}:
                self.device[name] = dict(args)
                return {"ok": True}
            if name == "self.system.reset":
                return {"ok": False, "error": "Unknown tool: self.system.reset"}
            if name == "self.tailnet.status":
                waiting = bool(self.pair_started and self.seal_k is None and not self.keep_pending)
                return {"ok": True, **self.travel, **({"sealed_key": True} if self.sealed else {}), **({"paired": self.seal_k is not None} if self.reports_paired else {}), **({"pairing": {"waiting": waiting, "expires_s": self.pair_expires_s if waiting else 0}} if self.reports_pairing else {})}
            if name == "self.link.pair":
                if not self.link_pair_tool:
                    return {"ok": False, "error": f"Unknown tool: {name}"}
                if self.link_pair_error:
                    return {"ok": False, "error": self.link_pair_error}
                if self.seal_k is not None:
                    return {"ok": False, "error": "the unit already holds a link key: erase it on the unit first"}
                if "url" in args and not str(args["url"]).startswith("ws://"):
                    return {"ok": False, "error": "the pairing address must be a plain ws:// address"}
                if self.pair_started or self.keep_pending:
                    return {"ok": False, "error": "a pairing is already running"}
                self.pair_started += 1
                self.pair_url = args.get("url")
                self.events.append({"kind": "link_pair_waiting", "waiting": True, "expires_s": self.pair_expires_s})
                return {"ok": True}  # no digits in the answer: the unit shows them on its own screen
            if name == "self.link.forget":
                if not self.link_forget_tool:
                    return {"ok": False, "error": f"Unknown tool: {name}"}
                if self.link_forget_error:
                    return {"ok": False, "error": self.link_forget_error}
                self.seal_k, self.keep_pending, self.pair_started = None, False, 0
                self.events.append({"kind": "link_paired", "paired": False})
                return {"ok": True}
            if name == "self.link.set_encrypted":
                if not self.link_tool:
                    return {"ok": False, "error": f"Unknown tool: {name}"}
                if self.link_error:
                    return {"ok": False, "error": self.link_error}
                self.link_encrypted = args.get("enabled") is True
                return {"ok": True, "enabled": self.link_encrypted}
            if name in {"self.tailnet.seal_challenge", "self.tailnet.set_sealed"}:
                return self._sealed(name, args)
            if name == "self.robot.get_head_angles":
                return {"ok": True, **self.head}
            if name == "self.audio.sound_info":
                return {"ok": True, "played": self.played, "refused": 0, "clips_played": 0, "clips_missing": 0}
            if name == "self.robot.set_head_angles":
                self.actions.append((name, dict(args)))
                if self.accept_head:
                    self.head = {"yaw": args.get("yaw", self.head["yaw"]), "pitch": args.get("pitch", self.head["pitch"])}
                return {"ok": True}
            if name == "self.audio.play_sound":
                self.actions.append((name, dict(args)))
                if self.privacy["muted"] and not args.get("find"):
                    return {"ok": False, "error": "muted"}
                if args.get("find") != 2:
                    self.played += 1
                return {"ok": True}
            if name in {"self.audio.speak", "self.robot.dance", "self.robot.stop_dance", "self.game.start"}:
                self.actions.append((name, dict(args)))
                return {"ok": True}
            if name == "self.robot.dance_list":
                return {"ok": True, "dances": [{"name": n, "seconds": 4} for n in ("happy", "robot", "panic", "look_around", "sway", "nod_yes", "shake_no", "wiggle", "bow", "groove")]}
            if name == "self.tailnet.set":
                return self._tailnet_set(args, bool(args.get("key")))
            return {"ok": True}


TIME_TOOLS = frozenset({extras_mod.TIME_SET_SOURCE, extras_mod.TIME_GET_SOURCE, extras_mod.TIME_STATUS})
NEXT_TOOLS = frozenset({
    "self.overlay.status", "self.overlay.set", "self.overlay.clear",
    "self.pack.status", "self.pack.begin", "self.pack.data", "self.pack.commit", "self.pack.remove",
    "self.filler.status", "self.filler.play", "self.prefs.get", "self.prefs.set", "self.listen.test",
    "self.remote.session", "self.remote.action",
    "self.look.status", "self.look.claim", "self.look.release",
    "self.pages.status", "self.pages.get", "self.pages.set", "self.page.show", "self.page.tiles", "self.shortcuts.set",
    "self.lock.status", "self.lock.set", "self.lock.clear", "self.lock.now", "self.lock.config",
})  # fmt: skip


def _press_shortcut(self: SimUnit, shortcut_id: str) -> dict[str, Any]:
    """A press on the unit's Shortcuts page, as the unit reports it: a "shortcut" device event with the button's id. A gray button (on 0) sends nothing."""
    button = next((b for b in self.shortcuts["buttons"] if b.get("id") == shortcut_id), None)
    if button is None or not button.get("on"):
        return {}
    event = {"kind": "shortcut", "at_ms": 0, "id": shortcut_id}
    self.events.append(event)
    return event


def _next(self: SimUnit, name: str, args: dict[str, Any]) -> dict[str, Any]:
    """The tools the next unit update brings, as the settings page expects them."""
    self.actions.append((name, dict(args)))
    if name == "self.overlay.status":
        return {"ok": True, "running": self.overlay.get("name"), "names": 16}
    if name == "self.overlay.set":
        self.overlay = dict(args)
        return {"ok": True}
    if name == "self.overlay.clear":
        self.overlay = {}
        return {"ok": True}
    if name == "self.pack.status":
        held = self.pack_held.get(str(args.get("type")), {})
        return {"ok": True, "held": bool(held), "sha256": held.get("sha256", ""), "name": held.get("name", "")}
    if name == "self.pack.begin":
        self.pack_buffer = {"meta": dict(args), "bytes": 0}
        return {"ok": True}
    if name == "self.pack.data":
        self.pack_buffer["bytes"] = int(self.pack_buffer.get("bytes", 0)) + len(str(args.get("b64", ""))) * 3 // 4
        return {"ok": True}
    if name == "self.pack.commit":
        meta = self.pack_buffer.get("meta", {})
        self.pack_held[str(meta.get("type"))] = {"sha256": meta.get("sha256", ""), "name": meta.get("name", "")}
        return {"ok": True}
    if name == "self.pack.remove":
        self.pack_held.pop(str(args.get("type")), None)
        return {"ok": True}
    if name == "self.filler.status":
        return {"ok": True, "clips": 0}
    if name == "self.prefs.get":
        return {"ok": True, **self.prefs}
    if name == "self.remote.action":
        return {"ok": True, "cue": args.get("cue"), "allowed": self.remote_allow, "token": 4242}
    if name == "self.remote.session":
        return {"ok": True, "active": bool(args.get("active"))}
    if name == "self.prefs.set":
        self.prefs.update(json.loads(args.get("json", "{}")))
        return {"ok": True}
    if name in {"self.pages.status", "self.pages.get"}:
        return {"ok": True, "version": 1, "shortcuts": len(self.shortcuts["buttons"]), **self.pages}
    if name == "self.pages.set":
        self.pages.update(json.loads(args.get("json", "{}")))
        return {"ok": True}
    if name == "self.shortcuts.set":
        n = args.get("n")
        if n not in (0, 4, 6) or not isinstance(args.get("buttons"), list) or len(args["buttons"]) > (n or 0):
            return {"ok": False, "error": "The Shortcuts page holds 4 or 6 buttons. Send n as 0, 4 or 6 with up to n buttons."}
        self.shortcuts = {"n": n, "buttons": [dict(b) for b in args["buttons"]]}
        return {"ok": True, "shortcuts": len(self.shortcuts["buttons"])}
    if name == "self.page.show":
        self.shown = str(args.get("name"))
        return {"ok": True}
    if name == "self.page.tiles":
        self.tiles = json.loads(args.get("json", "[]"))
        return {"ok": True, "tiles": len(self.tiles)}
    if name.startswith("self.lock."):
        return self._lock_tool(name, args)
    if name == "self.look.status":
        holder = getattr(self, "look_holder", None)
        return {"ok": True, "owner": "host" if holder else "unit", "lease_owner": holder or ""}
    if name == "self.look.claim":
        holder = getattr(self, "look_holder", None)
        if holder not in (None, args.get("owner")):
            return {"ok": False, "error": f"Face seeking is held by {holder}. Wait for it to be released."}
        self.look_holder = args.get("owner")
        return {"ok": True}
    if name == "self.look.release":
        if getattr(self, "look_holder", None) == args.get("owner"):
            self.look_holder = None
        return {"ok": True}
    return {"ok": True}


def _lock_tool(self: SimUnit, name: str, args: dict[str, Any]) -> dict[str, Any]:
    """The five lock tools with the unit's rules: while locked only status and now answer; a change to an existing code needs the current one."""
    if name == "self.lock.status":
        return {"ok": True, "has_code": self.lock_code is not None, "locked": self.locked, "auto_minutes": self.lock_auto}
    if name == "self.lock.now":
        if self.lock_code is None:
            return {"ok": False, "reason": "no_code"}
        self.locked = True
        return {"ok": True, "locked": True}
    if self.locked:
        return {"ok": False, "reason": "locked"}
    if name == "self.lock.config":
        minutes = args.get("auto_minutes")
        if minutes not in (0, 1, 15) or isinstance(minutes, bool):
            return {"ok": False, "reason": "bad_minutes"}
        self.lock_auto = minutes
        return {"ok": True, "auto_minutes": minutes}
    if name == "self.lock.clear":
        if self.lock_code is None:
            return {"ok": False, "reason": "no_code"}
        if args.get("current") != self.lock_code:
            return {"ok": False, "reason": "wrong_current"}
        self.lock_code = None
        return {"ok": True}
    code = args.get("code")  # self.lock.set
    if not (isinstance(code, str) and code.isascii() and code.isdigit() and 4 <= len(code) <= 6):
        return {"ok": False, "reason": "bad_code"}
    if self.lock_code is not None:
        if "current" not in args:
            return {"ok": False, "reason": "current_needed"}
        if args["current"] != self.lock_code:
            return {"ok": False, "reason": "wrong_current"}
    self.lock_code = code
    return {"ok": True}


SimUnit._lock_tool = _lock_tool  # type: ignore[attr-defined]
SimUnit._next = _next  # type: ignore[attr-defined]
SimUnit.press_shortcut = _press_shortcut  # type: ignore[attr-defined]


def _sim_synth(text: str) -> tuple[Any, int]:
    """A stand-in voice: a soft rising hum whose pitch depends on the text, with quiet before and after."""
    import numpy as np

    rate = 22050
    freq = 180 + (sum(map(ord, text)) % 90)
    t = np.arange(int(0.45 * rate)) / rate
    body = 0.4 * np.sin(2 * np.pi * (freq + 60 * t) * t) * np.sin(np.pi * t / t[-1]) ** 2
    pad = np.zeros(int(0.15 * rate))
    return np.concatenate((pad, body, pad)).astype(np.float32), rate


def _sim_photo(_unit: str) -> bytes:
    """A small gradient PNG, made with the standard library, standing in for the camera."""
    import struct
    import zlib

    width, height = 160, 120
    rows = b"".join(
        b"\x00" + bytes(v for x in range(width) for v in (40 + x // 2, 80 + y, 160 - y))
        for y in range(height)
    )

    def chunk(kind: bytes, data: bytes) -> bytes:
        body = kind + data
        return struct.pack(">I", len(data)) + body + struct.pack(">I", zlib.crc32(body))

    header = struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)
    return b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", header) + chunk(b"IDAT", zlib.compress(rows)) + chunk(b"IEND", b"")


class SimExchange:
    """The voice server's side of the six-digit pairing for the stand-ins (waiting_exchanges, approve_exchange): a unit that was told to pair shows ``DIGITS``;
    the right digits give the unit and this host the same key, so the next read of the pairing state says paired."""

    DIGITS = "123456"

    def __init__(self, units: dict[str, SimUnit], keep: bool = False) -> None:
        """``keep`` True is firmware b129: after the approval the host holds K and the unit holds it only once its owner taps Keep (SimUnit.tap_keep)."""
        self.units = units
        self.keep = keep

    def waiting_exchanges(self) -> list[str]:
        return [d for d, u in self.units.items() if u.pair_started and u.seal_k is None and not u.keep_pending]

    def approve_exchange(self, device_id: str, code: str, source: str = "", reserved: bool = True) -> None:
        from maipai_body.bodies.stackchan.xiaozhi.link_exchange import ExchangeError

        unit = self.units.get(device_id)
        if unit is None or not unit.pair_started or unit.seal_k is not None:
            raise ExchangeError("No pairing is waiting for this robot. Restart pairing on the robot.")
        if code != self.DIGITS:
            raise ExchangeError("The code did not match. Nothing was paired.")
        unit.host_holds, unit.pair_started = True, 0
        if self.keep:
            unit.keep_pending = True
        else:
            unit.seal_k = unit.host_k


class SimBrain:
    """The stand-in for ``BrainSetup`` in the demo: the brain is not set (``mode`` none) until a route is applied, a test answers yes and nothing is written to disk.

    It also stands in for the local stack: ``overview`` (four bundles, the sites, this computer's memory and detected backend), ``install`` (a few polls of progress, then ready), ``stop`` and ``remove``.
    Nothing is downloaded. ``memory_mb`` decides which size is suggested, ``supported`` False plays a computer the pinned runtime does not cover."""

    def __init__(self, mode: str = "none", *, memory_mb: int = 16000, supported: bool = True) -> None:
        self.mode = mode
        self.applied: list[tuple[str, dict[str, Any]]] = []
        self.memory_mb = memory_mb
        self.supported = supported
        self.installs: list[str] = []
        self.polls = 0
        self.state = "idle"
        self.installer = types.SimpleNamespace(stop=self._stop)

    def _overview(self) -> dict[str, Any]:
        if not self.supported:
            return {"supported": False, "message": "This computer type is not supported by the local stack yet. Use your own stack or MaiPai Home."}
        sites = ["github.com", "huggingface.co", "pypi.org"]
        return {"supported": True, "platform": "macos-arm64", "recommended": "better" if self.memory_mb >= 8000 else "small", "memory_mb": self.memory_mb, "free_disk_bytes": 50 * 10**9, "folder": "/sim/local-stack", "installed": self.state == "ready",
                "options": {"small": {"download_bytes": 637_000_000, "disk_bytes": 1_000_000_000, "memory_mb": 1400, "label": "Language model (Qwen2.5 0.5B, small and quick)", "addresses": sites, "files": []},
                            "better": {"download_bytes": 1_264_000_000, "disk_bytes": 1_800_000_000, "memory_mb": 2400, "label": "Language model (Qwen2.5 1.5B, better answers, slower)", "addresses": sites, "files": []}}}

    def _install_state(self) -> dict[str, Any]:
        if self.state == "downloading":
            self.polls += 1
            if self.polls >= 3:
                self.state = "ready"
                self.mode = "local"
        if self.state == "downloading":
            return {"state": "downloading", "percent": 30 * self.polls, "file": "Language model", "message": f"Downloading the language model ({self.polls} of 4) from github.com."}
        if self.state == "ready":
            return {"state": "ready", "percent": 100, "message": "Ready. A test question took 1.2 seconds on this computer."}
        return {"state": self.state, "message": "Stopped. The downloaded parts are kept. Press Download to continue." if self.state == "stopped" else ""}

    def install(self, choice: str) -> dict[str, Any]:
        if choice not in ("small", "better"):
            return {"ok": False, "error": "Pick the small or the better model."}
        self.installs.append(choice)
        self.state, self.polls = "downloading", 0
        return {"ok": True, "state": "downloading"}

    def _stop(self) -> None:
        if self.state == "downloading":
            self.state = "stopped"

    def remove(self) -> dict[str, Any]:
        self.state, self.mode = "idle", "none"
        return {"ok": True, "message": "The local stack was removed."}

    def mini_ai(self) -> dict[str, Any]:
        """The light read the AI page polls while an install runs."""
        return {"status": {"installed": False}, "chip": {"show": False}, "install": self._install_state()}

    def view(self) -> dict[str, Any]:
        return {"mode": self.mode, "route": "custom", "stock_proven": False, "home_url": "", "llm_url": "", "model": "", "stt_url": "", "tts_url": "", "api_key_env": "", "install": self._install_state(), "overview": self._overview(), "running": self.state == "ready"}

    def test(self, kind: str, url: str, model: str = "", api_key: str = "") -> dict[str, Any]:
        return {"ok": True, "message": "The model server answered."}

    def apply(self, mode: str, body: dict[str, Any]) -> dict[str, Any]:
        self.applied.append((mode, dict(body)))
        self.mode = mode
        return {"ok": True, "message": "Saved."}


USB_DEMO_STATES = ("none", "new", "known", "other", "bootloader", "unreadable")
USB_DEMO_CHIP = "aa:bb:cc:dd:4f:2a"


class SimInstall:
    """The stand-in for ``install_flash.FlashService`` (``--usb-demo``): the watch always answers ``state``, the install job walks its stages in a few calls and never touches a port.

    It also answers ``ports``, ``records`` (one record for the known robot) and ``release``, remembers every ``flash`` body in ``posts`` (never the password in a log), and can
    play a failure: ``refuse`` is the body of a refused start, ``script`` replaces the views of the job (a list of ``GET flash/demo`` answers, the last one repeats)."""

    STAGES = (("Preparing", 5), ("Erasing", 12), ("Writing settings", 20), ("Writing software", 60), ("Restarting", 95), ("Connecting", 97), ("Setting up", 98), ("Hello", 100))

    def __init__(self, state: str = "new", *, dev: bool = False) -> None:
        self.state = state
        self.dev = dev
        self.step = 0
        self.posts: list[dict[str, Any]] = []
        self.calls: list[tuple[str, str]] = []
        self.refuse: dict[str, Any] | None = None
        self.script: list[dict[str, Any]] | None = None
        self.release: dict[str, Any] = {"version": "1.6.0-maipai.1", "ok": True, **({"dev": True, "note": "Development build, signed with a test key"} if dev else {})}
        self.record: dict[str, Any] = {
            "device_id": USB_DEMO_CHIP, "name": "Kitchen", "name_index": 6, "character": "atlas", "lang": "en", "brain": "home", "away": False,
            "ssids": ["Home Net"], "host": "192.0.2.10:8051", "version": "1.6.0-maipai.1", "time": 1790000000, "remember_wifi": False,
        }

    def watch(self) -> dict[str, Any]:
        if self.state == "none":
            return {"state": "none"}
        if self.state == "other":
            return {"state": "other", "port": "/dev/sim-other", "description": "USB serial adapter"}
        view: dict[str, Any] = {"state": self.state, "port": "/dev/sim-robot", "description": "USB JTAG/serial debug unit"}
        if self.state != "unreadable":
            view["chip_id"] = USB_DEMO_CHIP
        if self.state == "known":
            view["robot"] = {"device_id": USB_DEMO_CHIP, "name": "Kitchen"}
        return view

    def ports(self) -> dict[str, Any]:
        if self.state == "none":
            return {"ports": [], "error": {"message": "No robot port was found.", "fix": "Plug the robot into this computer with a USB-C data cable."}}
        return {"ports": [{"path": "/dev/sim-robot", "description": "USB JTAG/serial debug unit", "vid": 0x303A, "pid": 0x1001, "likely_robot": True}]}

    def handle(self, method: str, rest: str, body: dict[str, Any]) -> tuple[int, dict[str, Any]]:
        self.calls.append((method, rest))
        if method == "GET" and rest == "watch":
            return 200, self.watch()
        if method == "GET" and rest == "ports":
            return 200, self.ports()
        if method == "GET" and rest == "release":
            return 200, dict(self.release)
        if method == "GET" and rest == "records":
            return 200, {"robots": [dict(self.record)] if self.state == "known" else []}
        if method == "GET" and rest == "tailscale":
            return 200, {"ok": True, "reason": "", "devices": [
                {"name": "maipai-studio.cow-tint.ts.net", "short": "maipai-studio", "ip": "100.101.102.103", "online": True, "self": True},
                {"name": "laptop.cow-tint.ts.net", "short": "laptop", "ip": "100.101.102.104", "online": True, "self": False},
                {"name": "old-phone.cow-tint.ts.net", "short": "old-phone", "ip": "100.101.102.105", "online": False, "self": False}]}
        if method == "GET" and rest == "wifi":
            return 200, {"ok": True, "source": "computer", "current": "Home-5G", "current_ok": False, "suggest": "Home", "networks": [
                {"ssid": "Cafe", "rssi": -58, "bars": 3, "secure": False, "ok": True, "bands": ["2.4"]},
                {"ssid": "Home", "rssi": -63, "bars": 3, "secure": True, "ok": True, "bands": ["2.4", "5"]},
                {"ssid": "Garage", "rssi": -81, "bars": 1, "secure": True, "ok": True, "bands": ["2.4"]},
                {"ssid": "Home-5G", "rssi": -44, "bars": 4, "secure": True, "ok": False, "bands": ["5"]}]}
        if method == "POST" and rest == "flash":
            self.posts.append(dict(body))
            if self.refuse:
                return 400, dict(self.refuse)
            self.step = 0
            return 200, {"job": "demo"}
        if method == "GET" and rest == "flash/demo":
            if self.script is not None:
                view = self.script[min(self.step, len(self.script) - 1)]
                self.step += 1
                return 200, dict(view)
            stage, percent = self.STAGES[min(self.step, len(self.STAGES) - 1)]
            self.step += 1
            view = {"stage": stage, "percent": percent, "done": percent == 100, "version": "1.6.0-maipai.1"}
            if view["done"]:
                view["device_id"] = USB_DEMO_CHIP
            return 200, view
        if method == "POST" and rest == "flash/demo/cancel":
            return 200, {"stage": "Preparing", "percent": 0, "done": True, "canceled": True}
        return 404, {"error": "not found"}


def build(data_dir: Path, *, robots: int = 2, ips: dict[str, str] | None = None, language: str = "en", next_unit: bool = False, link_secure: Any = True, recipes: bool = False, kitchen_version: str | None = None, travel: dict[str, Any] | None = None, host_tailnet: Any = None, sealed: bool = False, paired: bool = True, den_online: bool = False, den_travel: dict[str, Any] | None = None, den_sealed: bool = False, den_paired: bool | None = None, link: Any = None, unit_paired: bool = True, den_unit_paired: bool | None = None, unit_reports_paired: bool = True, now: Any = None, batteries: dict[str, int] | None = None, faces: dict[str, dict[str, Any]] | None = None, approved: tuple[str, ...] | None = None, found: tuple[str, ...] = (), last_seen: dict[str, float] | None = None, brain: str | None = None, time_source: bool = False) -> tuple[SettingsBackend, dict[str, SimUnit]]:
    """A backend wired to two stand-in units, with every store in ``data_dir``.

    ``recipes``: the Kitchen stand-in has the recipe reader and reports which recipe styles it holds and which is on screen (the page then shows each style as Active,
    Installed or Not installed). ``kitchen_version``: the firmware version the Kitchen stand-in reports (an old one shows the older-than-the-host line).
    ``travel``: fields the Kitchen stand-in's self.tailnet.status starts with (key_saved, joined, route, ip, state, enabled, peer). ``link_secure``: True is the
    encrypted unit link (the page shows the key field), False or None the plain one. ``host_tailnet``: a callable standing in for this computer's own Tailscale address.
    ``sealed``: the Kitchen stand-in has the sealed-key tools and says so. ``paired``: this host holds the stand-in's pairing key (False: not paired, so nothing is sent).
    ``den_online``, ``den_travel``, ``den_sealed``, ``den_paired``: the same for the Den stand-in (offline and plain by default), which has its own pairing key and its
    own Tailscale address when it joins, so a second online robot can be in a different travel state from the Kitchen.
    ``unit_paired``: the Kitchen stand-in holds a pairing key (False: it says ``paired: false`` and answers not_paired, whatever this host's old record says); ``den_unit_paired``
    the same for the Den. ``unit_reports_paired`` False: the Kitchen stand-in leaves ``paired`` out of its status, as older firmware does.
    ``batteries``: a battery percent per unit id (the Home page cards show it); ``faces``: face settings per unit id (style, color, background), so two robots can look different.
    ``approved``: the units with an approved record in the pairing file (default both; ``()`` is a host with no robot). ``found``: Device-Ids of units that knocked and are only
    pending requests (the Home page shows a Found a robot card for each, never a robot). ``last_seen``: epoch seconds per unit id for the record's last_seen (an offline
    robot over 30 days old is listed under Previously seen). ``brain``: a brain mode the Brain page reports ("home", "own"; default none, so Get started has the brain step open).
    ``robots``: 2 (the Kitchen and the Den) or 3 (the Attic too, online). ``ips``: the LAN address each unit row carries as ``ip`` (default: a fixed documentation address per online unit and
    none for an offline one; the real host does not send ``ip`` yet, the left column shows it when a row has it). ``time_source``: the Kitchen stand-in has the time source tools and says so (False: old firmware, Unknown tool). ``now``: a clock for the pairing window (seconds). ``link``: a LinkSecurity (xiaozhi/link_security.py) for the Security section's encrypted-link card; None leaves the card out."""
    units = {KITCHEN: SimUnit(KITCHEN, next_unit=next_unit, recipes=recipes, **({"version": kitchen_version} if kitchen_version else {})), DEN: SimUnit(DEN, online=False, version="1.5.0-maipai.2")}
    if robots >= 3:
        units[ATTIC] = SimUnit(ATTIC, version="1.6.2-maipai.1")

    def call(name: str, arguments: dict[str, Any], *, device_id: str | None = None, timeout: float = 5.0) -> object:
        unit = units.get(device_id or "")
        if unit is None or not unit.online:
            raise BodyLost("the unit is not connected")
        return unit.handle(name, arguments)

    def clear_host_key(unit_id: str) -> bool:
        """What PairingStore.clear_link_key does for the stand-ins: the host forgets K, the unit and its settings are untouched."""
        unit = units.get(unit_id)
        if unit is None or not unit.host_holds:
            return False
        unit.host_holds = False
        unit.host_key_clears += 1
        return True

    units[KITCHEN].travel.update(travel or {})
    units[KITCHEN].sealed = sealed
    units[KITCHEN].time_source = time_source
    units[DEN].online, units[DEN].sealed, units[DEN].seal_k, units[DEN].join_ip = den_online, den_sealed, DEN_LINK_KEY, "100.101.12.9"
    units[DEN].travel.update(den_travel or {})
    units[DEN].host_k = DEN_LINK_KEY
    units[KITCHEN].reports_paired = unit_reports_paired
    for unit, unit_has, host_has in ((units[KITCHEN], unit_paired, paired), (units[DEN], unit_paired if den_unit_paired is None else den_unit_paired, paired if den_paired is None else den_paired)):
        unit.seal_k = unit.host_k if unit_has else None
        unit.host_holds = host_has
    for unit_id, percent in (batteries or {}).items():
        units[unit_id].battery = percent
    units[DEN].charging = False
    store = UnitSettingsStore(data_dir / "units.json")
    store.update(KITCHEN, {"name": "Kitchen"})
    store.update(DEN, {"name": "Den"})
    if ATTIC in units:
        store.update(ATTIC, {"name": "Attic"})
    live = lambda d: {  # noqa: E731
        "online": units[d].online,
        "firmware_version": units[d].version,
        "wifi_configured": True,
        "muted": False,
    }
    polish = Polish(call, store.get, store.update, data_dir=data_dir, synth=_sim_synth, background=False)
    backend = SettingsBackend(
        devices=lambda: {d: ({"last_seen": last_seen[d]} if d in (last_seen or {}) else {}) for d in units if approved is None or d in approved},
        store=store,
        live=live,
        host_address="this computer",
        language=language,
        link=link,
        faces=face_settings.FaceService(call, face_settings.FaceStore(data_dir / "faces.json")),
        extras=extras_mod.UnitExtras(
            call,
            reactions=extras_mod.ReactionStore(data_dir / "reactions.json"),
            clock=extras_mod.ClockStore(data_dir / "clock.json"),
            link_secure=(link_secure if callable(link_secure) else None if link_secure is None else (lambda _u, v=bool(link_secure): v)),
            link_key=lambda unit_id: units[unit_id].host_k if unit_id in units and units[unit_id].host_holds else None,
            link_key_clear=clear_host_key,
            **({"now": now} if now is not None else {}),
            **({"host_tailnet": host_tailnet} if host_tailnet is not None else {}),
        ),
        people=extras_mod.PeopleStore(data_dir / "people.json"),
        device=device_mod.UnitDevice(call),
        remote=remote_mod.UnitRemote(call, photo=_sim_photo, sleep=lambda _s: None),
        pictures=picture_mod.PictureService(call, picture_mod.PictureStore(data_dir / "pictures")),
        polish=polish,
        activity=activity_mod.RemoteActivity(
            call,
            polish.probe,
            activity_mod.RemoteStore(data_dir / "remote-access.json"),
            activity_mod.RemoteLog(data_dir / "remote-activity.jsonl"),
            sleep=lambda _s: None,  # the notice and countdown are the unit's; the stand-in does not wait
        ),
    )
    sim_ips = {KITCHEN: "192.0.2.41", DEN: "192.0.2.42", ATTIC: "192.0.2.43"} if ips is None else dict(ips)
    plain_state = backend.state

    def state_with_ips(lang: str | None = None) -> dict[str, Any]:
        out = plain_state(lang)
        for row in out["units"]:
            unit = units.get(row["device_id"])
            if unit is not None and unit.online and sim_ips.get(row["device_id"]):
                row["ip"] = sim_ips[row["device_id"]]
        return out

    backend.state = state_with_ips  # type: ignore[method-assign]
    backend.host_lookup = lambda: dict(SIM_HOST)  # this computer's address for the robot: a fixed one, so the page never reads the real interfaces
    if found:
        backend.found_units = lambda: [{"device_id": d, "name": ""} for d in found]
    if brain:
        backend.brain_setup = types.SimpleNamespace(view=lambda: {"mode": brain})
    from maipai_body.game_scores import ScoreBook

    book = ScoreBook(data_dir / "game-scores.json")  # demo scores for the Games page: named players come from MaiPai Home or the notes passphrase
    for person, game, score in (("nadia", "memory", 9), ("nadia", "memory", 6), ("nadia", "doit", 7), ("atlas", "memory", 5), ("atlas", "rps", 2), ("Someone", "memory", 3)):
        book.record(KITCHEN, person, game, score)
    backend.score_book = book
    from maipai_packages.pantry import Pantry
    from maipai_packages.pantry.record import Record

    def demo_model(prompt: str) -> str:  # the stand-in model: says yes to kid checks and writes one new joke
        if "suitable for a six year old" in prompt:
            return "Yes"
        return '[{"text": "What do you call a bear with no teeth? | A gummy bear."}]'

    pantry = Pantry(data_dir / "pantry", demo_model)
    pantry.library.add([
        Record("joke", "en", "kid", "Why did the cat sit on the computer? | To keep an eye on the mouse."),
        Record("joke", "en", "kid", "What do you call a sleeping bull? | A bulldozer."),
        Record("riddle", "en", "kid", "What has hands but cannot clap?", "a clock"),
        Record("trivia", "en", "kid", "What is the largest planet in our solar system?", "Jupiter", "Mars|Venus"),
    ])
    backend.pantry = pantry
    for unit_id, wanted in (faces or {}).items():
        fields = {f.name for f in dataclasses.fields(face_settings.FaceConfig)}
        backend.faces.store.set(unit_id, dataclasses.replace(backend.faces.config(unit_id), **{k: v for k, v in wanted.items() if k in fields}))
    return backend, units


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="maipai_body.settings_sim", description=__doc__)
    parser.add_argument("--port", type=int, default=9781)
    parser.add_argument("--data", type=Path, default=None, help="scratch folder (default: a new temporary one)")
    parser.add_argument("--lang", default="en")
    parser.add_argument("--recipes", action="store_true", help="the Kitchen stand-in has the recipe reader and reports installed and active styles")
    parser.add_argument("--old-firmware", default=None, metavar="VERSION", help="the firmware version the Kitchen stand-in reports (an old one shows the older-than-the-host line)")
    parser.add_argument("--next-unit", action="store_true", help="the Kitchen stand-in has the tools of the next unit update")
    parser.add_argument("--sealed", action="store_true", help="the Kitchen stand-in can take a sealed Tailscale key (the Away page shows Send to robot)")
    parser.add_argument("--unpaired", action="store_true", help="this host holds no pairing key for the Kitchen stand-in (with --sealed, the Away page says to pair first)")
    parser.add_argument("--unit-unpaired", action="store_true", help="the Kitchen stand-in holds no pairing key (it says paired false; Pair now starts the six-digit exchange, the digits are 123456)")
    parser.add_argument("--robots", type=int, choices=(2, 3), default=2, help="how many stand-in robots: 2 (Kitchen online, Den offline) or 3 (the Attic too, online)")
    parser.add_argument("--empty", action="store_true", help="a host with no robot (the first-run Home card and the Add a robot wizard; with --found-unit a pending request shows too)")
    parser.add_argument("--found-unit", action="store_true", help="a unit that knocked and is not paired is a pending request (a Found a robot card; the digits are 123456)")
    parser.add_argument("--usb-demo", nargs="?", const="new", choices=USB_DEMO_STATES, metavar="STATE", help="the USB watch always answers STATE (new, known, other, bootloader, unreadable or none; default new): Home shows the unadopted robot card, and the install wizard runs a pretend install that touches no port")
    parser.add_argument("--wizard-demo", action="store_true", help="the Away wizard states: the Kitchen is paired and takes a sealed key, the Den is online but not paired (Pair now, digits 123456)")
    args = parser.parse_args(argv)
    data = args.data or Path(tempfile.mkdtemp(prefix="stackchan-settings-sim-"))
    data.mkdir(parents=True, exist_ok=True)
    opts: dict[str, Any] = {"robots": args.robots, "next_unit": args.next_unit, "recipes": args.recipes, "kitchen_version": args.old_firmware, "sealed": args.sealed, "paired": not args.unpaired, "unit_paired": not args.unit_unpaired}
    if args.empty:
        opts["approved"] = ()
    if args.found_unit:
        opts["found"] = (FOUND,)
    if args.wizard_demo:
        opts.update(sealed=True, link_secure=False, den_online=True, den_sealed=True, den_paired=False, den_unit_paired=False)
    backend, _units = build(data, language=args.lang, **opts)
    if args.usb_demo:
        backend.install_service = SimInstall(args.usb_demo)
        backend.brain_setup = SimBrain()  # the install wizard's brain step has something to ask
    backend.pair_exchange = SimExchange(_units)  # the six digits in the stand-in are 123456
    from maipai_body.bodies.stackchan.xiaozhi.pairing import PairingStore
    from maipai_bot_host.local_guard import SettingsAuth

    pairing = PairingStore(data / "pairing.json")
    auth = SettingsAuth(data / "settings-token")
    from maipai_packages.wake_word_maker import WakeStore, WakeWordMaker

    backend.wakeword = WakeWordMaker(WakeStore(data / "wakeword"))  # the wake word maker card shows in the stand-in too
    backend.pair_code = pairing.create_pair_code  # the pairing code button and the phone code work in the stand-in too
    backend.phone_link = lambda: {"lan": True, "base": f"http://192.0.2.10:{args.port}", "token": auth.token}
    server = SettingsServer(backend, "127.0.0.1", args.port, auth=auth)
    server.start()
    print(f"settings page (simulated units) on http://127.0.0.1:{server.port}/settings  data: {data}", flush=True)
    done = threading.Event()
    signal.signal(signal.SIGINT, lambda *_: done.set())
    signal.signal(signal.SIGTERM, lambda *_: done.set())
    done.wait()
    server.stop()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
