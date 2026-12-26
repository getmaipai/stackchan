# ruff: noqa: E501
"""The core settings page: one small local page, no Home, no household data.

``SettingsBackend`` holds the logic (testable with no server); ``render_page`` makes the HTML.
The dashboard server routes /settings and /api/stackchan/settings* to it, local administrator only.
"""

from __future__ import annotations

import base64
import json
import os
import re
import secrets
import shutil
import threading
import time
import logging
import urllib.request
from collections.abc import Callable
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, unquote

from maipai_body.first_run_name import DEFAULT_NAME
from maipai_body import character_pack as character_pack_mod
from maipai_body import characters_store as characters_mod
from maipai_body import faces as face_settings
from maipai_body import kit_faces as kit_faces_mod
from maipai_body import kit_assets as kit_assets_mod
from maipai_body import overlays as overlays_mod
from maipai_body import packs as packs_mod
from maipai_body import phrase_packs as phrase_packs_mod
from maipai_body import picture_faces as picture_mod
from maipai_body import remote_activity as activity_mod
from maipai_body import scenes as scenes_mod
from maipai_body import unit_device as device_mod
from maipai_body import unit_extras as extras_mod
from maipai_body import unit_remote as remote_mod
from maipai_body.bodies.stackchan import updater
from maipai_bot_host import identity
from maipai_bot_host.i18n import catalog, normalize, t
from maipai_bot_host.settings_backend import HTML, JSON, TOKEN_ACCESS, BackendDeps, SettingsBackendBase, StreamingRoute
from maipai_body.unit_polish import Polish
from maipai_body.unit_settings import SettingsError, UnitSettingsStore

Live = Callable[[str], dict[str, Any]]

MOVED_PAGE = (
    "<!doctype html><meta charset=utf-8><meta name=viewport content='width=device-width,initial-scale=1'><title>Moved</title>"
    "<body style='font:16px system-ui;margin:2rem auto;max-width:32rem;padding:0 16px'><p>Moved: use the 3D playground.</p>"
    "<p><a href='http://127.0.0.1:8780/'>http://127.0.0.1:8780/</a></p></body>"
)

class _NoRedirectHandler(urllib.request.HTTPRedirectHandler):
    """The preview fetch follows no redirect: anything but a direct PNG answer is a refusal."""

    def redirect_request(self, *args: Any) -> None:
        return None



def _remote_forced_off() -> bool:
    """robot.toml [remote] enabled = false keeps remote access off whatever the page says."""
    try:
        from maipai_body.config import load_config

        return load_config().remote.enabled is False
    except Exception:
        return False


def _deps(backend: SettingsBackend) -> BackendDeps:
    """What this bot hands the shared backend: its config reader, its voice picker (with the voice link) and the folder of its pictures."""
    from maipai_body import config as config_mod  # looked up on every call: a test may patch the reader or the path

    def picker(llm: Callable[[], Any | None]) -> Any:
        from maipai_bot_host.voice_picker import VoicePicker

        return VoicePicker(llm=llm, voice_link=lambda: backend.pair_exchange)

    return BackendDeps(
        load_config=lambda: config_mod.load_config(),
        load_config_at=lambda path: config_mod.load_config(path),
        config_path=lambda: config_mod.example_config_path(),
        voice_picker_factory=picker,
        assets_dir=Path(__file__).parent / "assets",
    )


class SettingsBackend(SettingsBackendBase):
    ASSET_KINDS = {**SettingsBackendBase.ASSET_KINDS, "firstrun": {".svg": "image/svg+xml; charset=utf-8", ".png": "image/png"}}  # brand: the org's PNGs; firstrun: drawn for this project (each folder's PROVENANCE.md says where its files come from)

    def __init__(
        self,
        *,
        devices: Callable[[], dict[str, Any]],
        store: UnitSettingsStore | None = None,
        live: Live | None = None,
        host_address: str = "",
        update_source: str | Path | None = None,
        public_key: str | Path | None = None,
        push: updater.OtaPush | None = None,
        preset: str = "core",
        language: str = "en",
        faces: face_settings.FaceService | None = None,
        extras: extras_mod.UnitExtras | None = None,
        people: extras_mod.PeopleStore | None = None,
        pictures: picture_mod.PictureService | None = None,
        device: device_mod.UnitDevice | None = None,
        remote: remote_mod.UnitRemote | None = None,
        polish: Polish | None = None,
        activity: activity_mod.RemoteActivity | None = None,
        link: Any = None,
    ) -> None:
        super().__init__(_deps(self), host_address=host_address, language=language)
        self.installed: Any = None  # installed_set.InstalledSets: the 'On my robot' page (set by the host)
        self.installed_units: Callable[[], list[dict[str, Any]]] = lambda: []
        self.pair_code: Callable[[], str] | None = None  # mints a pairing code (set by the host)
        self.pair_exchange: Any = None  # the voice server (pairing, waiting_exchanges, approve_exchange); set by the host
        self._online_seen: dict[str, float] | None = None  # when this host last saw each unit online (a file beside the unit settings; the pairing record only keeps the pairing time)
        self.found_units: Callable[[], list[dict[str, Any]]] | None = None  # replaces the default list of found units (the stand-in sets it)
        self.host_lookup: Callable[[], dict[str, Any]] | None = None  # replaces the lookup of this computer's address for the robot (host_address.describe; the stand-in sets it)
        self._host_seen: tuple[float, dict[str, str]] | None = None
        self._unit_fact_cache: dict[str, tuple[float, Any]] = {}
        self._unit_fact_refreshing: set[str] = set()
        self._unit_fact_events: dict[str, threading.Event] = {}
        self._unit_fact_lock = threading.Lock()
        self.pantry: Any = None  # the content pantry package (set by the host only when switched on)
        self._link = link  # the encrypted robot link's policy (xiaozhi/link_security.py); no keys leave it
        self.devices, self.store = devices, store or UnitSettingsStore()
        self.live = live or (lambda _device_id: {})
        self.update_source, self.public_key = update_source, public_key
        self._expected_cache: tuple[tuple[str, int, str], str] | None = None
        self.push, self.preset = push, preset
        self._faces = faces
        self._characters: characters_mod.CharacterService | None = None
        self._extras = extras
        self._people = people
        self._pictures = pictures
        self._device = device
        self._remote = remote
        self._polish = polish
        self._activity = activity
        if polish is not None and faces is not None:
            polish.bind_faces(faces)  # the unit's screen language decides its language pack

    @property
    def pictures(self) -> picture_mod.PictureService:
        """The owner's picture faces. Without a live link a unit counts as offline: the pictures are saved and go to
        the unit when the host next sees it connect."""
        if self._pictures is None:
            self._pictures = picture_mod.PictureService(face_settings.offline_call)
        return self._pictures

    @property
    def device(self) -> device_mod.UnitDevice:
        """The everyday controls. Without a live link a unit counts as offline."""
        if self._device is None:
            self._device = device_mod.UnitDevice(extras_mod.offline_call)
        return self._device

    @property
    def remote(self) -> remote_mod.UnitRemote:
        """The Remote page's actions. Without a live link a unit counts as offline."""
        if self._remote is None:
            self._remote = remote_mod.UnitRemote(extras_mod.offline_call)
        return self._remote

    @property
    def polish(self) -> Polish:
        """Emotion faces, overlays, listening cues, packs and fillers. Without a live link a unit counts as offline."""
        if self._polish is None:
            self._polish = Polish(
                extras_mod.offline_call, self.store.get, self.store.update, data_dir=Path(self.store.path).parent, background=False
            )
            self._polish.bind_faces(self.faces)
        return self._polish

    @property
    def activity(self) -> activity_mod.RemoteActivity:
        """The remote cue, the remote settings and the remote activity log. Files sit next to the unit settings."""
        if self._activity is None:
            folder = Path(self.store.path).parent
            self._activity = activity_mod.RemoteActivity(
                self.remote.tool_call,
                self.polish.probe,
                activity_mod.RemoteStore(folder / "remote-access.json", forced_off=_remote_forced_off),
                activity_mod.RemoteLog(folder / "remote-activity.jsonl"),
            )
        if self._activity.bind_marker is None:
            self._activity.bind_marker = self.remote.set_marker  # patch TC01: a controller's tool calls carry its cue
        return self._activity

    @property
    def extras(self) -> extras_mod.UnitExtras:
        """Reactions, clock, network test and details. Without a live link a unit counts as offline."""
        if self._extras is None:
            self._extras = extras_mod.UnitExtras(extras_mod.offline_call)
        return self._extras

    @property
    def people(self) -> extras_mod.PeopleStore:
        if self._people is None:
            self._people = extras_mod.PeopleStore()
        return self._people

    @property
    def faces(self) -> face_settings.FaceService:
        """The face settings of every unit. Without a live link a unit counts as offline: a change
        is saved and goes to the unit when the host next sees it connect."""
        if self._faces is None:
            self._faces = face_settings.FaceService(face_settings.offline_call)
        return self._faces

    @property
    def characters(self) -> characters_mod.CharacterService:
        """Characters (persona, face and voice as one choice). Files sit beside the unit settings; the brain route comes from robot.toml."""
        if self._characters is None:
            folder = Path(self.store.path).parent
            self._characters = characters_mod.CharacterService(
                characters_mod.CharacterStore(folder / "characters"),
                characters_mod.ActiveStore(folder / "stackchan-character.json"),
                self.faces,
                self.store,
                route=lambda: characters_mod.route_from_config(getattr(self.brain_setup, "config_path", None)),
                voices=self._speech_voices,
            )
        return self._characters

    def _speech_voices(self) -> tuple[dict[str, str], ...]:
        """The voices the speech set-up offers (a server's list or tts_voices in robot.toml); none when the file is missing or unreadable."""
        from maipai_body.config import load_config
        from maipai_bot_host.speech.voice_list import voices_for

        path = getattr(self.brain_setup, "config_path", None)
        if not path or not Path(path).is_file():
            return ()  # load_config would write a starter file; reading the list must never create one
        try:
            return tuple(voices_for(load_config(path).llm))
        except Exception:
            return ()

    def _characters_get(self, rest: str) -> tuple[int, str, bytes]:
        unit = unquote(rest)
        try:
            self._face_unit(unit)
            return 200, JSON, json.dumps(self.characters.view(unit)).encode()
        except (characters_mod.CharacterError, face_settings.FaceError, SettingsError) as error:
            return 400, JSON, json.dumps({"error": str(error)}).encode()

    def _characters_post(self, rest: str, body: dict[str, Any]) -> tuple[int, dict[str, Any]]:
        """``<unit>/use|copy|edit|delete|reset``: every answer is the unit's character view plus what happened."""
        unit, _, action = unquote(rest).partition("/")
        service = self.characters
        cid = str(body.get("id", ""))
        try:
            self._face_unit(unit)
            result: dict[str, Any]
            if action == "use":
                result = service.use(unit, cid)
            elif action == "reset":
                result = service.reset(unit)
            elif action == "copy":
                made = service.copy(cid, str(body["new_id"]) if body.get("new_id") else None)
                result = {"ok": True, "id": made.id}
            elif action == "edit":
                changes = body.get("changes")
                if not isinstance(changes, dict):
                    raise characters_mod.CharacterError("Send the fields to change as an object. Fix the request and try again.")
                result = {"ok": True, "id": service.edit(cid, changes).id}
            elif action == "delete":
                service.delete(cid)
                result = {"ok": True}
            else:
                return 404, {"error": "not found"}
            return 200, {**result, "view": service.view(unit)}
        except (characters_mod.CharacterError, face_settings.FaceError, SettingsError) as error:
            return 400, {"error": str(error)}

    def _last_seen(self, device_id: str, record: Any, online: Any) -> float | None:
        """When this host last had the unit: the later of the pairing record's ``last_seen`` and the last time it was seen online (kept in ``last-online.json`` beside
        the unit settings, written at most once an hour per unit). Home hides an offline robot only when this is over 30 days ago."""
        path = Path(self.store.path).with_name("last-online.json") if isinstance(getattr(self.store, "path", None), (str, Path)) else None
        if self._online_seen is None:
            self._online_seen = {}
            try:
                data = json.loads(path.read_text()) if path else {}
                self._online_seen = {k: float(v) for k, v in data.items() if isinstance(v, (int, float))} if isinstance(data, dict) else {}
            except (OSError, ValueError):
                pass
        now = time.time()
        if online and now - self._online_seen.get(device_id, 0.0) > 3600:
            self._online_seen[device_id] = now
            try:
                if path:
                    path.write_text(json.dumps(self._online_seen))
            except OSError:
                logging.getLogger(__name__).warning("The last-seen times could not be saved next to the unit settings. Check that folder is writable.")
        stamps = [x for x in (_seen(record), self._online_seen.get(device_id)) if x]
        return max(stamps) if stamps else None

    def found(self) -> list[dict[str, str]]:
        """Units that knocked and are not robots yet: a pending request (``PairingStore.pending()``) or a six-digit exchange that waits, and no approved record.

        Home shows each as a Found a robot card with one Pair button. Nothing is discovered by itself: a unit is here only after it asked this host. ``name`` is the
        name from its hello when the host has it, else empty; ``short`` is the last five characters of its id."""
        approved = {d.lower() for d in self.devices()}
        raw: list[dict[str, Any]] = []
        if self.found_units is not None:
            raw = list(self.found_units())
        else:
            exchange = self.pair_exchange
            store = getattr(exchange, "pairing", None)
            if store is not None:
                raw += [{"device_id": r.device_id, "name": ""} for r in store.pending()]
            if exchange is not None and hasattr(exchange, "waiting_exchanges"):
                raw += [{"device_id": d, "name": ""} for d in exchange.waiting_exchanges()]
        out: dict[str, dict[str, str]] = {}
        for item in raw:
            device_id = str(item.get("device_id") or "")
            if device_id and device_id.lower() not in approved and device_id.lower() not in out:
                out[device_id.lower()] = {"device_id": device_id, "name": str(item.get("name") or ""), "short": device_id[-5:]}
        return sorted(out.values(), key=lambda f: f["device_id"])

    def host_lan(self) -> dict[str, str]:
        """``host_lan_address`` and ``host_name``: what a robot types in its Home address field (robot_address.py). Empty strings when this computer has no network
        address. Read again after 10 seconds, so a Wi-Fi change shows without a restart and the page does not run ``ifconfig`` on every call. Never raises."""
        now = time.monotonic()
        if self._host_seen is not None and now - self._host_seen[0] < 10:
            return self._host_seen[1]
        try:
            from maipai_body import robot_address as host_address

            found = (self.host_lookup or host_address.describe)()
            value = {"host_lan_address": str(found.get("host_lan_address") or ""), "host_name": str(found.get("host_name") or "")}
        except Exception:
            logging.getLogger(__name__).warning("This computer's network address could not be read. Reload the page after it joins your network.")
            value = {"host_lan_address": "", "host_name": ""}
        self._host_seen = (now, value)
        return value

    def state(self, lang: str | None = None) -> dict[str, Any]:
        units = []
        records = self.devices()
        for device_id in sorted(records):
            own = self.store.get(device_id)
            live, facts_age = self._unit_facts(
                f"live:{device_id}", lambda device_id=device_id: self.live(device_id), {}
            )
            wifi = live.get("wifi_configured")
            try:
                color = own.get("color", "none")
            except face_settings.FaceError:
                color = "none"
            units.append(
                {
                    "device_id": device_id,
                    "name": own.get("name", DEFAULT_NAME),
                    "wifi": "unknown" if wifi is None else ("set" if wifi else "unset"),
                    "persona": own.get("persona", ""),
                    "llm": own.get("llm", {"url": "", "model": "", "api_key_env": ""}),
                    "alarms": own.get("alarms", []),
                    "volume_cap": own.get("volume_cap", 100),
                    "speech_speed": own.get("speech_speed", 1.0),
                    "speech_pitch": own.get("speech_pitch", 0),
                    "speech_voice": own.get("speech_voice", ""),
                    "muted": own.get("muted", bool(live.get("muted", False))),
                    "idle_movement": own.get("idle_movement", "off"),
                    "ignore_noise": own.get("ignore_noise", "medium"),
                    "look_speaker": own.get("look_speaker", False),
                    "look_faces": own.get("look_faces", False),
                    "look_on_wake": own.get("look_on_wake", True),
                    "face_owner": own.get("face_owner", "robot"),
                    "wait_after_talking": own.get("wait_after_talking", "normal"),
                    "firmware_version": live.get("firmware_version"),
                    "online": live.get("online"),
                    "facts_as_of_age_s": facts_age,
                    "last_seen": self._last_seen(device_id, records.get(device_id) if isinstance(records, dict) else None, live.get("online")),
                    "color": color,
                }
            )
        online = [u["device_id"] for u in units if u["online"]]
        default = units[0]["device_id"] if len(units) == 1 else (online[0] if online else None)
        return {
            "default_unit": default or (units[0]["device_id"] if units else None),
            "host_address": self.host_address,
            **self.host_lan(),
            "language": normalize(lang or self.language),
            "update_source_set": bool(self.update_source),
            "host_version": self.host_version(),
            "units": units,
        }

    def _unit_facts(self, key: str, load: Callable[[], Any], empty: Any) -> tuple[Any, float | None]:
        """Return the last unit facts without waiting for a robot call; refresh one stale value in a worker."""
        now = time.monotonic()
        ready: threading.Event | None = None
        with self._unit_fact_lock:
            cached = self._unit_fact_cache.get(key)
            if cached is None or now - cached[0] >= 5:
                if key not in self._unit_fact_refreshing:
                    self._unit_fact_refreshing.add(key)
                    ready = threading.Event()
                    self._unit_fact_events[key] = ready

                    def refresh() -> None:
                        try:
                            value = load()
                            with self._unit_fact_lock:
                                self._unit_fact_cache[key] = (time.monotonic(), value)
                        except Exception:
                            logging.getLogger(__name__).warning("Unit facts could not be refreshed. Check the robot connection and try again.")
                        finally:
                            with self._unit_fact_lock:
                                self._unit_fact_refreshing.discard(key)
                                event = self._unit_fact_events.pop(key, None)
                                if event is not None:
                                    event.set()

                    threading.Thread(target=refresh, name="settings-unit-facts", daemon=True).start()
                else:
                    ready = self._unit_fact_events.get(key)
        if cached is None and ready is not None:
            ready.wait(0.05)
        with self._unit_fact_lock:
            cached = self._unit_fact_cache.get(key)
            if cached is None:
                return empty, None
            stamp, value = cached
            return value, max(0.0, round(time.monotonic() - stamp, 1))

    def expected_firmware(self) -> str:
        """The firmware version a robot should run: the unit version of the newest image in the release folder this host serves (``robot.toml`` [update] source).

        ``scripts/release.sh`` writes it to ``unit-version.json`` beside the images, signed with the release key. Empty when there is no folder, no file, no key or a
        signature that does not verify (a dev host): then no older-than-release line shows anywhere. It is never compared with this host's own package version."""
        folder = updater.read_source(self.update_source)
        if folder is None:
            return ""
        path = folder / UNIT_VERSION_FILE
        try:
            stamp = path.stat().st_mtime_ns
        except OSError:
            return ""
        key = Path(self.public_key) if self.public_key else updater.DEFAULT_KEY_PATH
        cached = self._expected_cache
        if cached is not None and cached[0] == (str(path), stamp, str(key)):
            return cached[1]
        value = _signed_unit_version(path, key)
        self._expected_cache = ((str(path), stamp, str(key)), value)
        return value

    def save(self, device_id: str, values: dict[str, Any]) -> dict[str, Any]:
        if device_id not in self.devices():
            raise SettingsError("That unit is not paired. Pair it first, then open its settings.")
        saved = self.store.update(device_id, values)
        self._notify_saved(device_id, values)
        return saved

    def _notify_saved(self, device_id: str, values: dict[str, Any]) -> None:
        """Tell the running host a setting changed (idle movement, noise level) so it acts at once."""
        hook = getattr(self, "on_saved", None)
        if hook is not None:
            try:
                hook(device_id, values)
            except Exception:  # a hook must never fail a save
                logging.getLogger(__name__).warning("settings hook failed", exc_info=True)

    def update(self, device_id: str, lang: str | None = None, *, dry_run: bool = True) -> str:
        """The Update button: check the signed release. It only checks (dry run) unless the caller
        passes dry_run=False after the person confirmed; then it pushes over the air, which needs
        the host's push (a unit that is online). Without one, the refusal says what to do."""
        lang = normalize(lang or self.language)
        folder = updater.read_source(self.update_source)
        if folder is None:
            raise updater.UpdateRefused(t(lang, "settings.update.none"))
        release = updater.load_release(
            folder, public_key=self.public_key, preset=self.preset, lang=lang
        )
        unit_version = self.live(device_id).get("firmware_version")
        try:
            return updater.update_over_air(
                release,
                device_id=device_id,
                unit_version=unit_version,
                push=self.push,
                dry_run=dry_run,
                lang=lang,
            )
        except updater.UpdateRefused as error:
            if unit_version and not updater.is_newer(release.version, unit_version):
                raise updater.UpdateRefused(t(lang, "settings.update.current")) from error
            raise

    # -- face settings (faces.py): one section per unit on the page ----------------------------

    def _face_unit(self, device_id: str) -> None:
        if device_id not in self.devices():
            raise face_settings.FaceError(
                "That unit is not paired. Pair it first, then open its face settings."
            )

    def _faces_get(self, device_id: str, lang: str) -> tuple[int, str, bytes]:
        if "/readback/" in device_id:  # one poll of the robot after a face pick: .../<unit>/readback/<recipe>
            unit, recipe = device_id.split("/readback/", 1)
            try:
                self._face_unit(unit)
                return 200, JSON, json.dumps(self.faces.readback(unit, recipe)).encode()
            except face_settings.FaceError as error:
                return 400, JSON, json.dumps({"error": str(error)}).encode()
        try:
            self._face_unit(device_id)
            view = face_settings.settings_view(self.faces, device_id, lang)
            return 200, JSON, json.dumps(view).encode()
        except face_settings.FaceError as error:
            return 400, JSON, json.dumps({"error": str(error)}).encode()

    def _faces_post(self, rest: str, body: dict[str, Any], lang: str) -> tuple[int, dict[str, Any]]:
        """Save and send one unit's face settings. ``.../reset`` goes back to the plain face."""
        values = {k: v for k, v in body.items() if k not in {"lang", "confirm", "screen_lang"}}
        if "screen_lang" in body:
            values["lang"] = body[
                "screen_lang"
            ]  # the words on the unit's screen, not the page language
        try:
            if rest.endswith("/recipe"):
                unit = rest[: -len("/recipe")]
                self._face_unit(unit)
                return 200, self.faces.set_recipe(unit, str(body.get("recipe") or ""))
            if any(key in body for key in ("style", "color", "background")):
                return 400, {"error": "Face looks are chosen from the kit faces now. Pick a face from the list."}
            if rest.endswith("/character"):
                unit = rest[: -len("/character")]
                self._face_unit(unit)
                return 200, self.faces.set_character(unit, body.get("ids"), body.get("palette"), body.get("label"))
            if rest.endswith("/reset"):
                device_id = rest[: -len("/reset")]
                self._face_unit(device_id)
                return 200, self.faces.reset(device_id, lang)
            self._face_unit(rest)
            return 200, face_settings.apply_settings(self.faces, rest, values, lang)
        except face_settings.FaceError as error:
            return 400, {"error": str(error)}

    def _kit_face_get(self, query: str) -> tuple[int, str, bytes]:
        """GET /api/stackchan/kitface.png: fetch the face server's preview PNG and answer it here, so the page
        opens no new origin. The fetch sends no headers and no cookies, follows no redirect, waits at most 5
        seconds, and only an answer that is a small PNG comes back; everything else is the 502 sentence."""
        params = parse_qs(query)
        recipe = params.get("recipe", [""])[0]
        pose = params.get("pose", ["neutral"])[0]
        emotion = params.get("emotion", [""])[0] or None
        try:
            url = kit_faces_mod.preview_url(recipe, pose, emotion)
        except kit_faces_mod.KitFaceError as error:
            return 400, JSON, json.dumps({"error": str(error)}).encode()
        if pose == "neutral" and emotion in (None, "neutral"):
            thumb = KITFACE_THUMBS / (recipe + ".png")  # the picker pictures ship with the host (scripts/gen-face-thumbs.py): no face server to start
            if thumb.is_file():
                return 200, "image/png", thumb.read_bytes()
        try:
            opener = urllib.request.build_opener(_NoRedirectHandler())
            with opener.open(url, timeout=5) as answer:
                body = answer.read(PREVIEW_MAX_BYTES + 1)
        except Exception:
            return 502, JSON, json.dumps({"error": KITFACE_DOWN}).encode()
        if len(body) >= PREVIEW_MAX_BYTES or not body.startswith(PNG_SIGNATURE):
            return 502, JSON, json.dumps({"error": KITFACE_DOWN}).encode()
        return 200, "image/png", body

    # -- unit extras (unit_extras.py): reactions, clock, network test, details, face extras, people ----

    def _unit_known(self, device_id: str) -> None:
        if device_id not in self.devices():
            raise extras_mod.ExtrasError(
                "That unit is not paired. Pair it first, then open its settings."
            )

    _DEVICE_KEYS = ("volume", "brightness", "idle_motion", "idle_movement", "look_speaker", "look_faces", "look_on_wake", "dance_to_music", "face_owner", "led", "mute", "vision_off", "quiet", "quiet_schedule", "quiet_now")

    def _saved_device(self, device_id: str) -> dict[str, Any]:
        own = self.store.get(device_id)
        return {
            "volume": own.get("volume", 70),
            "brightness": own.get("brightness", 100),
            "idle_motion": own.get("idle_motion", True),
            "idle_movement": own.get("idle_movement", "off"),
            "look_speaker": own.get("look_speaker", False),
            "look_faces": own.get("look_faces", False),
            "look_on_wake": own.get("look_on_wake", True),
            "dance_to_music": own.get("dance_to_music", False),
            "quiet_schedule": own.get("quiet_schedule", {"enabled": False, "from": "22:00", "to": "07:00", "days": [0, 1, 2, 3, 4, 5, 6]}),
            "quiet_now": own.get("quiet_now", False),
            "dance_status": self._dance_status(device_id),
            "face_owner": own.get("face_owner", "robot"),
            "led": own.get("led", "off"),
        }

    def _dance_status(self, device_id: str) -> str:
        """The plain state of "Dance to music" for the page: off, waiting, listening, dancing, paused or unsupported (see music_dance_wiring.status_code)."""
        hook = getattr(self, "music_status", None)
        saved = bool(self.store.get(device_id).get("dance_to_music", False))
        if hook is None:
            return "waiting" if saved else "off"
        try:
            return str(hook(saved))
        except Exception:
            return "waiting" if saved else "off"

    def _device_post(self, device_id: str, values: dict[str, Any], lang: str) -> dict[str, Any]:
        """One everyday control: send it to the unit, then keep the value here so the page can show it again."""
        keys = [k for k in values if k in self._DEVICE_KEYS]
        if len(keys) != 1 or len(values) != 1:
            raise extras_mod.ExtrasError(device_mod._words(lang, "bad_value", field=", ".join(values) or "(none)"))
        key, value = keys[0], values[keys[0]]
        try:
            if key == "volume":
                result = self.device.set_volume(device_id, value, lang)
            elif key == "brightness":
                result = self.device.set_brightness(device_id, value, lang)
            elif key == "dance_to_music":
                if not isinstance(value, bool):
                    raise SettingsError("Dance to music must be on or off. Choose on or off and save again.")
                self.store.update(device_id, {key: value})
                self._notify_saved(device_id, {key: value})  # app.py turns the music dance controller on or off
                return {"ok": True, key: value, "status": self._dance_status(device_id)}
            elif key in ("quiet_schedule", "quiet_now"):
                saved = self.store.update(device_id, {key: value})  # validated by the store; the host applies it and tells the unit
                self._notify_saved(device_id, {key: saved.get(key)})
                return {"ok": True, key: saved.get(key)}
            elif key in ("look_speaker", "look_faces", "look_on_wake"):
                self.store.update(device_id, {key: value})
                self._notify_saved(device_id, {key: value})
                return {"ok": True, key: value}
            elif key == "face_owner":
                if value not in ("robot", "hub", "off"):
                    raise SettingsError("Who turns toward faces must be this robot, my Home hub or off. Pick one and save again.")
                self.store.update(device_id, {"face_owner": value})
                self._notify_saved(device_id, {"face_owner": value})
                pushed = self.polish.prefs.resend_look(device_id, lang)  # the unit hears "off", or its own choice again
                return {"ok": True, "face_owner": value, "pushed": pushed.get("pushed"), "pending": bool(pushed.get("pending")), "message": pushed.get("message", "")}
            elif key == "idle_movement":
                # The host decides every idle head move from this level (power_idle and the looks
                # in app.py); the unit's own flag follows it, so nothing here talks to the unit.
                self.store.update(device_id, {"idle_movement": value})
                self._notify_saved(device_id, {"idle_movement": value})
                return {"ok": True, "idle_movement": value}
            elif key == "idle_motion":
                result = self.device.set_idle_motion(device_id, value, lang)
                self._notify_saved(device_id, {"idle_motion": value})
            elif key == "led":
                result = self.device.set_led(device_id, value, lang)
            else:
                result = self.device.set_privacy(device_id, key, value, lang)
        except SettingsError as error:
            raise extras_mod.ExtrasError(str(error)) from error
        keep = {"mute": "muted"}.get(key, key)
        if keep in {"volume", "brightness", "idle_motion", "led", "muted"}:
            self.store.update(device_id, {keep: value})
        return result

    def _remote_post(self, device_id: str, values: dict[str, Any], lang: str, controller: dict[str, Any] | None = None) -> dict[str, Any]:
        """One Remote button, after the robot has shown who is acting (see remote_activity.py)."""
        do = str(values.get("do"))
        return self.activity.act(device_id, do, values, lambda: self._remote_dispatch(device_id, values, lang), lang, controller=controller)

    def _remote_dispatch(self, device_id: str, values: dict[str, Any], lang: str) -> dict[str, Any]:
        """One Remote button: ``{"do": "beep" | "flash" | "find" | "say" | "head" | "center" | "look" | "nod" | "shake" | "dance" | "stop_dance" | "game" | "photo", ...}``."""
        remote = self.remote
        do = values.get("do")
        if do == "beep":
            return remote.beep(device_id, values.get("sound", "success"), lang)
        if do == "flash":
            return remote.flash(device_id, values.get("color", values.get("colour")), lang)  # "colour": older page
        if do == "find":
            return remote.find(device_id, values.get("on"), lang)
        if do == "say":
            return remote.say(device_id, values.get("text"), lang)
        if do == "head":
            return remote.head(device_id, values.get("yaw"), values.get("pitch"), lang)
        if do == "center":
            return remote.center(device_id, lang)
        if do == "look":
            return remote.look_around(device_id, lang)
        if do == "nod":
            return remote.nod(device_id, lang)
        if do == "shake":
            return remote.shake(device_id, lang)
        if do == "mute":
            return remote.mute(device_id, values.get("on"), lang)
        if do == "dance":
            return remote.dance(device_id, values.get("name"), lang)
        if do == "stop_dance":
            return remote.stop_dance(device_id, lang)
        if do == "game":
            return remote.game(device_id, values.get("name"), lang)
        if do == "photo":
            return remote.photo(device_id, lang)
        if do == "overlay":
            return self.polish.overlays.remote_set(device_id, values.get("name"), values.get("intensity"), values.get("seconds"), lang)
        if do == "overlay_clear":
            return self.polish.overlays.remote_clear(device_id, lang)
        if do == "scene":
            return self.polish.scene_test(device_id, values.get("name"), lang)
        raise extras_mod.ExtrasError(device_mod._words(lang, "bad_value", field=str(do)))

    def _cue_view(self, device_id: str, lang: str) -> dict[str, Any]:
        state = self.activity.state(lang, unit_id=device_id)
        return {"cue": state["cue"], "cue_note": state["cue_note"], "speaking": state["speaking"]}

    def _access_get(self, lang: str) -> tuple[int, str, bytes]:
        return 200, JSON, json.dumps(self.activity.state(lang)).encode()

    def _access_post(self, rest: str, body: dict[str, Any], local_admin: bool, lang: str) -> tuple[int, dict[str, Any]]:
        """POST /api/stackchan/remote-access[/pair|allow|revoke|act]. Pairing and acting are the only routes a
        paired controller (not this machine's page) may call; they refuse everything unless access is on."""
        values = {k: v for k, v in body.items() if k not in {"lang", "confirm"}}
        activity = self.activity
        try:
            if rest == "pair":
                if not activity.store.settings()["enabled"]:
                    raise extras_mod.ExtrasError(activity_mod._w(lang, "off"))
                return 200, {"ok": True, **activity.store.pair(values.get("label"), lang, values.get("_source"))}
            if rest == "act":
                controller = activity.store.find(values.get("token"))
                if controller is None:
                    raise extras_mod.ExtrasError(activity_mod._w(lang, "no_controller"))
                if controller.get("status") != "paired":
                    raise extras_mod.ExtrasError(activity_mod._w(lang, "pending"))
                unit = str(values.get("unit", ""))
                self._unit_known(unit)
                acting = {k: v for k, v in values.items() if k not in {"token", "unit"}}
                return 200, self._remote_post(unit, acting, lang, controller)
            if not local_admin:
                return 403, {"error": t(lang, "settings.local_only")}
            if rest == "":
                return 200, {"ok": True, **activity.store.update(values, lang)}
            if rest in {"allow", "revoke"}:
                getattr(activity.store, rest)(values.get("id"), lang)
                return 200, {"ok": True, "controllers": activity.store.controllers()}
        except (extras_mod.ExtrasError, SettingsError) as error:
            return 400, {"error": str(error)}
        except Exception:  # nothing from inside reaches the page or the log: a plain sentence, the detail goes to the host log
            logging.getLogger(__name__).warning("remote access request failed", exc_info=True)
            return 500, {"error": activity_mod._w(lang, "failed")}
        return 404, {"error": "not found"}

    def _people_view(self) -> dict[str, Any]:
        return {
            "people": [p.to_json() for p in self.people.all()],
            "choices": {
                "color": ["none", *face_settings.PALETTE],
                "caption_size": list(face_settings.CAPTION_SIZES),
            },
            "limits": {"people": extras_mod.PEOPLE_MAX},
            "problem": self.people.problem,
        }

    def _unit_get(self, rest: str, lang: str) -> tuple[int, str, bytes]:
        """GET /api/stackchan/unit/<id>/(reactions|clock|time|details|firmware|games)."""
        device_id, _, what = rest.rpartition("/")
        try:
            self._unit_known(device_id)
            if what == "reactions":
                body = self.extras.reactions_view(device_id)
            elif what == "clock":
                body = self.extras.clock_view(device_id)
            elif what == "time":
                body = self.extras.time_view(device_id, lang)
            elif what == "details":
                body = self.extras.details(device_id, lang)
            elif what == "firmware":
                body = self.extras.firmware_view(device_id, self.live(device_id).get("firmware_version"), self.expected_firmware(), lang)
            elif what == "games":
                body = self.extras.games(device_id, lang)
                book = getattr(self, "score_book", None)
                if book is not None:
                    body = {**body, "by_person": book.view(device_id)}
            elif what == "pictures":
                body = self.pictures.view(device_id, lang)
            elif what == "remote":
                body = {**self.remote.view(device_id, lang), **self._cue_view(device_id, lang)}
            elif what == "overview":
                facts, facts_age = self._unit_facts(
                    f"overview:{device_id}",
                    lambda device_id=device_id: self.device.overview(device_id, lang),
                    {"ok": True, "reachable": None, "battery": None, "privacy": None, "light": None},
                )
                body = {**facts, "as_of_age_s": facts_age, "saved": self._saved_device(device_id)}
            elif what == "travel":
                body = self.extras.travel_view(device_id, lang)
            elif what == "pairing":
                body = self.extras.pairing_state(device_id, lang)
            elif what == "prefs":
                body = self.polish.prefs.view(device_id, lang)
            elif what == "pages":
                body = self.polish.pages.view(device_id, lang)
            elif what == "shortcuts":
                body = self.polish.shortcuts.view(device_id, lang)
            elif what == "link":
                if self._link is None:
                    return 404, JSON, json.dumps({"error": "not found"}).encode()
                body = self._link.view(device_id)
            elif what == "lock":
                body = self.polish.lock.view(device_id, lang)
            elif what == "scenes":
                body = self.polish.scenes.view(device_id)
            elif what == "packs":
                body = self.polish.packs.view(device_id, lang)
            elif what == "fillers":
                body = self._fillers_view(device_id)
            elif what == "phrases":
                body = self._phrases_view(device_id)
            else:
                return 404, JSON, json.dumps({"error": "not found"}).encode()
            return 200, JSON, json.dumps(body).encode()
        except (
            extras_mod.ExtrasError,
            face_settings.FaceError,
            picture_mod.PictureError,
            packs_mod.PackError,
            overlays_mod.OverlayError,
            scenes_mod.SceneError,
            SettingsError,
        ) as error:
            return 400, JSON, json.dumps({"error": str(error)}).encode()

    def _fillers_view(self, device_id: str) -> dict[str, Any]:
        polish = self.polish
        return {
            "packs": polish.library.list("filler"),
            "active": polish.active.get(device_id).get("filler"),
            "status": dict(polish.generator.status),
            "can_make": polish.generator.synth is not None,
        }

    def _phrases_view(self, device_id: str) -> dict[str, Any]:
        """The offline phrases of this unit: the packs in the library, the one it should hold, what the unit says it holds."""
        polish = self.polish
        wanted = polish.packs.wanted(device_id).get("phrase")
        unit = polish.packs.unit_state(device_id).get("phrase", {}) if polish.probe.has(device_id, "pack") is True else {}
        return {
            "packs": polish.library.list("phrase"),
            "wanted": wanted,
            "unit": unit,
            "languages": phrase_packs_mod.languages(),
            "status": dict(polish.phrases.status),
            "can_make": polish.phrases.synth is not None,
        }

    def _polish_post(self, device_id: str, action: str, values: dict[str, Any], lang: str) -> tuple[int, dict[str, Any]]:
        """POST /api/stackchan/unit/<id>/<prefs|listen-test|packs/activate|packs/sync|fillers/generate|phrases/generate>."""
        polish = self.polish
        if action == "prefs":
            return 200, polish.prefs.save(device_id, values, lang)
        if action in {"pages", "pages/show", "pages/tiles"}:
            if action == "pages":
                reply = polish.pages.save(device_id, values, lang)
            elif action == "pages/show":
                reply = polish.pages.show(device_id, str(values.get("name") or ""), lang)
            else:
                reply = polish.pages.push_tiles(device_id, values.get("tiles"), lang)
            return (400 if reply.get("ok") is False and "error" in reply else 200), reply
        if action == "shortcuts":
            reply = polish.shortcuts.save(device_id, values, lang)
            return (400 if reply.get("ok") is False and "error" in reply else 200), reply
        if action in {"lock", "lock/clear", "lock/now", "lock/auto"}:
            # The code goes from this request to the unit tool and nowhere else: it is never logged, stored or echoed (unit_lock.py).
            if action == "lock":
                reply = polish.lock.set_code(device_id, values.get("code"), values.get("confirm_code"), values.get("current"), lang)
            elif action == "lock/clear":
                reply = polish.lock.clear_code(device_id, values.get("current"), lang)
            elif action == "lock/now":
                reply = polish.lock.lock_now(device_id, lang)
            else:
                reply = polish.lock.set_auto(device_id, values.get("auto_minutes"), lang)
            return (400 if reply.get("ok") is False else 200), reply
        if action == "scenes":
            if values.get("reset") is True:
                return 200, polish.scenes.reset(device_id, values.get("name"), lang)
            return 200, polish.scenes.save(device_id, values.get("name"), {k: v for k, v in values.items() if k != "name"}, lang)
        if action == "listen-test":
            return 200, polish.prefs.test_listen(device_id, lang)
        if action == "packs/activate":
            return 200, polish.packs.activate(device_id, values.get("type"), values.get("pack_id"), lang)
        if action == "fillers/generate":
            voice = str(values.get("voice") or "default")[:40]
            return 200, polish.make_fillers(device_id, voice, str(values.get("lang") or lang))
        if action == "phrases/generate":
            voice = str(values.get("voice") or "default")[:40]
            return 200, polish.make_phrases(device_id, voice, str(values.get("for_lang") or lang))  # "lang" is the page's language, not the pack's
        if action == "packs/sync":
            return 200, {"ok": True, "done": polish.packs.sync_types(device_id, packs_mod.MANAGED)}
        return 404, {"error": "not found"}

    def _packs_post(self, action: str, values: dict[str, Any], lang: str) -> tuple[int, dict[str, Any]]:
        """POST /api/stackchan/packs/<import|export|delete>."""
        service = self.polish.packs
        if action == "import":
            return 200, service.import_pack(values.get("b64"), lang)
        if action == "export":
            return 200, service.export_pack(values.get("pack_id"), lang)
        if action == "delete":
            return 200, service.delete_pack(values.get("pack_id"), lang)
        return 404, {"error": "not found"}

    def _pictures_post(
        self, device_id: str, action: str, values: dict[str, Any], lang: str
    ) -> tuple[int, dict[str, Any]]:
        """POST /api/stackchan/unit/<id>/pictures/<add|remove|options|send|clear>."""
        self._unit_known(device_id)
        service = self.pictures
        if action == "add":
            try:
                raw = base64.b64decode(str(values.get("rgba_b64", "")), validate=True)
                width, height = int(values.get("width", 0)), int(values.get("height", 0))
                index = int(values.get("index", 0))
            except (ValueError, TypeError):
                raise picture_mod.PictureError(
                    picture_mod.say(lang, "bad_picture"), "bad_picture"
                ) from None
            return 200, service.add_picture(
                device_id, str(values.get("slot", "")), index, width, height, raw, lang
            )
        if action == "remove":
            index = values.get("index")
            return 200, service.remove_picture(
                device_id,
                str(values.get("slot", "")),
                index if isinstance(index, int) else None,
                lang,
            )
        if action == "options":
            overlay = values.get("overlay")
            fps = values.get("fps")
            return 200, service.set_options(
                device_id,
                mode=values.get("mode"),
                fps=fps if isinstance(fps, int) and not isinstance(fps, bool) else None,
                overlay=overlay if isinstance(overlay, dict) else None,
                lang=lang,
            )
        if action == "import-character":
            return character_pack_mod.import_for_page(service, device_id, values.get("b64"), lang)
        if action == "send":
            return 200, service.send(device_id, lang)
        if action == "clear":
            return 200, service.clear_all(device_id, lang)
        return 404, {"error": "not found"}

    def _unit_post(self, rest: str, body: dict[str, Any], lang: str) -> tuple[int, dict[str, Any]]:
        """POST /api/stackchan/unit/<id>/<action>, and the people routes."""
        values = {k: v for k, v in body.items() if k not in {"lang", "confirm"}}
        try:
            if rest == "people" or rest.startswith("people/"):
                return self._people_post(rest, values, lang)
            for polish_action in ("prefs", "scenes", "pages", "shortcuts", "pages/show", "pages/tiles", "lock", "lock/clear", "lock/now", "lock/auto", "listen-test", "packs/activate", "packs/sync", "fillers/generate", "phrases/generate"):
                if rest.endswith("/" + polish_action):
                    device_id = rest[: -len(polish_action) - 1]
                    self._unit_known(device_id)
                    return self._polish_post(device_id, polish_action, values, lang)
            if rest.endswith("/link") and self._link is not None:
                device_id = rest[: -len("/link")]
                self._unit_known(device_id)
                if "encrypted" in values:
                    return self._link_switch(device_id, values.get("encrypted"), lang)
                if values.get("mode") == "required":
                    return 400, {"error": "Required follows the encrypted link switch, which asks the robot first. Turn the switch on instead."}
                try:
                    return 200, {**self._link.set_mode(device_id, values.get("mode")), "message": "Saved."}
                except ValueError as error:
                    return 400, {"error": str(error)}
            if "/pictures/" in rest:
                device_id, _, action = rest.partition("/pictures/")
                return self._pictures_post(device_id, action, values, lang)
            device_id, _, action = rest.rpartition("/")
            if action == "reset" and device_id.endswith("/reactions"):
                device_id = device_id[: -len("/reactions")]
                self._unit_known(device_id)
                return 200, self.extras.reset_reactions(device_id, lang)
            self._unit_known(device_id)
            if action == "forget-scores":
                book = getattr(self, "score_book", None)
                person = values.get("person")
                if book is None or not isinstance(person, str) or not person:
                    return 400, {"error": "Say whose scores to delete. Pick a person on the Games page and try again."}
                return 200, {"ok": True, "removed": book.forget(device_id, person), "message": "Scores deleted."}
            if action == "reactions":
                return 200, self.extras.save_reactions(device_id, values, lang)
            if action == "clock":
                if values.get("sync") is True:
                    return 200, self.extras.set_clock_now(device_id, lang)
                return 200, self.extras.save_zone(device_id, values.get("zone"), lang)
            if action == "time":
                return 200, self.extras.save_time_source(device_id, values.get("source"), lang)
            if action == "network-test":
                result = self.extras.network_test(device_id, lang)
                return 200, {**result, "message": result.get("summary", "")}
            if action == "remote":
                return 200, self._remote_post(device_id, values, lang)
            if action == "device":
                return 200, self._device_post(device_id, values, lang)
            if action == "reset":
                return 200, self.device.reset(device_id, values.get("confirm_word"), lang)
            if action == "travel":
                return 200, self.extras.travel_set(device_id, values, lang)
            if action == "pair-start":  # LEGACY: the six-digit exchange (the robot tool self.link.pair) exists only on firmware older than SF148; the install wizard adopts robots over USB
                return 200, self.extras.pair_start(device_id, lang, values.get("url"))
            if action == "pair-forget":
                return 200, self.extras.pair_forget(device_id, lang)
            if action == "travel-seal":
                return 200, self.extras.travel_seal(device_id, values.get("key"), lang, values.get("peer"))
            return 404, {"error": "not found"}
        except (
            extras_mod.ExtrasError,
            face_settings.FaceError,
            picture_mod.PictureError,
            packs_mod.PackError,
            overlays_mod.OverlayError,
            scenes_mod.SceneError,
            SettingsError,
        ) as error:
            return 400, {"error": str(error), **({"code": error.code} if getattr(error, "code", "") else {})}

    def _link_switch(self, device_id: str, enabled: object, lang: str) -> tuple[int, dict[str, Any]]:
        """The Safety page's encrypted-link switch. The unit's setting and the host's policy change together, in this order.

        On: ask the unit (self.link.set_encrypted), wait for its ok, then the host policy becomes required. Off: the host
        policy becomes allowed first, then the unit is asked. If the unit does not answer ok (not connected, old firmware,
        refused) the policy goes back to what it was and the error says what went wrong."""
        if not isinstance(enabled, bool):
            return 400, {"error": "The encrypted link switch is on or off. Choose one and try again."}
        link = self._link
        if not link.pairing.link_record(device_id):
            return 400, {"error": "This robot is not paired. Pair it first, then choose its link."}
        previous = link.mode(device_id)
        if enabled:
            self.extras.link_set_encrypted(device_id, True, lang)
            link.note_unit_encrypted(device_id, True)
            link.set_mode(device_id, "required")
        else:
            link.set_mode(device_id, "allowed")
            try:
                self.extras.link_set_encrypted(device_id, False, lang)
            except extras_mod.ExtrasError:
                link.set_mode(device_id, previous)
                raise
            link.note_unit_encrypted(device_id, False)
        return 200, {**link.view(device_id), "message": "Saved."}

    def _people_post(
        self, rest: str, values: dict[str, Any], lang: str
    ) -> tuple[int, dict[str, Any]]:
        if rest == "people":
            person = extras_mod.clean_person(values, lang)
            self.people.save(person, lang)
            return 200, self._people_view()
        parts = rest.split("/")  # people/<id>/remove  or  people/<id>/use/<unit>
        pid = parts[1] if len(parts) > 1 else ""
        if len(parts) == 3 and parts[2] == "remove":
            self.people.remove(pid)
            return 200, self._people_view()
        if len(parts) == 4 and parts[2] == "use":
            person = next((p for p in self.people.all() if p.id == pid), None)
            if person is None:
                raise extras_mod.ExtrasError(extras_mod.say(lang, "person_unknown"))
            self._unit_known(unquote(parts[3]))
            return 200, extras_mod.apply_person(self.faces, unquote(parts[3]), person, lang)
        return 404, {"error": "not found"}

    # -- this bot's own routes: the table extends the shared one (settings_backend.SettingsBackendBase) ------------------
    routes_get = {
        **SettingsBackendBase.routes_get,
        "/unit/": "_unit_route_get",
        "/faces/": "_faces_route_get",
        "/characters/": "_characters_route_get",
        "/packs": "_packs_route_get",
        "/remote-access": "_access_route_get",
        "/people": "_people_route_get",
        "/pantry": "_pantry_route_get",
        "/installed": "_installed_route_get",
        "/installed/": "_installed_route_get",
        "~/on-my-robot": "_installed_route_get",
        "~/about": "_about_get",
        "/pairings/found": "_pairings_found_get",
        "/pairings/waiting": "_pairings_waiting_get",
        "/kit-faces": "_kit_faces_get",
        "/kitface.png": "_kitface_get",
        "/install/": "_install_get",
        "~/install": "_install_page_get",
        "~/install/": "_install_page_get",
        "~/virtual": "_virtual_get",
        "~/assets/firstrun/": "_firstrun_get",
    }
    routes_post = {
        **SettingsBackendBase.routes_post,
        "/unit/": "_unit_route_post",
        "/faces/": "_faces_route_post",
        "/characters/": "_characters_route_post",
        "/packs/": "_packs_route_post",
        "/remote-access": "_access_route_post",
        "/remote-access/": "_access_route_post",
        "/people": "_people_route_post",
        "/people/": "_people_route_post",
        "/pantry/": "_pantry_route_post",
        "/installed/": "_installed_route_post",
        "/pairings/code-entry": "_pair_code_entry_post",
        "/pairings/code": "_pair_code_post",
        "/install/": "_install_post",
        "~/install/fetch": "_install_fetch_post",
        "/settings/": "_settings_post",
    }

    def render_page(self, lang: str | None) -> bytes:
        return render_page(lang)

    def route_get(self, path: str, lang: str, local_admin: bool, query: str = "") -> tuple[int, str, bytes] | StreamingRoute | None:
        """(status, content type, body) for a settings GET, or None when it is not a settings path. ``query`` is the raw query string (only the QR route reads it)."""
        lab = self._lab_get(path, lang, local_admin, query)
        if lab is not None:
            return lab
        answer = super().route_get(path, lang, local_admin, query)
        if answer is None and path.startswith(identity.current().api_prefix + "/settings"):  # an unknown address under the settings API
            return self._json(404, {"error": "not found"}) if local_admin else self._local_only(lang)
        return answer

    def _lab_get(self, path: str, lang: str, local_admin: bool, query: str) -> tuple[int, str, bytes] | StreamingRoute | None:
        """The lab routes (``MAIPAI_DEV_*`` switches, off by default) and the kit-support answer; they run before the table."""
        ota = re.match(r"^/api/stackchan/unit/([^/]+)/dev/ota/status$", path)
        if ota and os.environ.get("MAIPAI_DEV_UNIT_TOOLS") == "1":
            status, payload = self._dev_ota_status(unquote(ota.group(1)).lower(), local_admin, with_report="report=1" in query.split("&"))
            return status, JSON, json.dumps(payload).encode()
        logs = re.match(r"^/api/stackchan/unit/([^/]+)/dev/logs$", path)
        if logs and os.environ.get("MAIPAI_DEV_UNIT_TOOLS") == "1":  # the last log lines of a development image (firmware patch FM07)
            status, payload = self._dev_logs(unquote(logs.group(1)).lower(), query, local_admin)
            return status, JSON, json.dumps(payload).encode()
        support = re.match(r"^/api/stackchan/kit-support/([^/]+)$", path)
        if support:  # whether this robot's software can show the kit faces (plain message when it cannot)
            return 200, JSON, json.dumps(self._kit_support(unquote(support.group(1)).lower())).encode()
        look = re.match(r"^/api/stackchan/unit/([^/]+)/look$", path)
        if look and os.environ.get("MAIPAI_DEV_UNIT_TOOLS") == "1":  # the lab's read-only look check: what this host recorded against what the robot reports
            status, payload = self._dev_look(unquote(look.group(1)).lower(), local_admin)
            return status, JSON, json.dumps(payload).encode()
        if path in {"/api/stackchan/dev/virtual/unit/events", "/api/stackchan/dev/virtual/unit/status"} and os.environ.get("MAIPAI_DEV_VIRTUAL") == "1":
            if local_admin is not True:
                return 403, JSON, json.dumps({"error": "Open the dashboard on this computer to use this."}).encode()
            unit = getattr(self, "_virtual_unit", None)
            if path.endswith("/status"):
                return 200, JSON, json.dumps({"running": bool(unit and unit.running), "device_id": unit.device_id if unit else None, "connected": bool(unit and unit.connected.is_set())}).encode()

            def stream():
                import queue

                events = unit.events if unit else queue.Queue()
                while True:
                    try:
                        event = events.get(timeout=15)
                        yield b"data: " + json.dumps(event, separators=(",", ":")).encode() + b"\n\n"
                    except queue.Empty:
                        yield b": heartbeat\n\n"

            return StreamingRoute(200, "text/event-stream; charset=utf-8", stream())
        return None

    def _virtual_get(self, path: str, lang: str, admin: Any, query: str) -> tuple[int, str, bytes]:
        return 200, HTML, MOVED_PAGE.encode()  # the old lab page is gone; one link to the 3D playground

    def _firstrun_get(self, path: str, lang: str, admin: Any, query: str) -> tuple[int, str, bytes]:
        return self._asset("firstrun", unquote(path[len("/assets/firstrun/") :]))

    def _install_get(self, path: str, lang: str, admin: Any, query: str) -> tuple[int, str, bytes]:
        return self._install_route("GET", path, {}, admin, lang)  # the Add a robot wizard's USB install (install_flash.py)

    def _install_page_get(self, path: str, lang: str, admin: Any, query: str) -> Any:
        from maipai_body import install_page  # route 2 of the install wizard: the page for another computer (install_page.py)

        return install_page.route(self, path, admin)

    def _kit_faces_get(self, path: str, lang: str, admin: Any, query: str) -> tuple[int, str, bytes]:
        if not admin:
            return self._local_only(lang)
        face_items = kit_faces_mod.faces()
        face_tabs = kit_faces_mod.tabs_for_page(face_items)
        return 200, JSON, json.dumps({"faces": face_items, "tabs": face_tabs, "levels": {face["character"]: kit_faces_mod.levels(face["character"]) for face in face_items if face["kind"] == "character"}, "default": kit_faces_mod.default_face()["id"]}).encode()

    def _kitface_get(self, path: str, lang: str, admin: Any, query: str) -> tuple[int, str, bytes]:
        if not admin:  # the live kit face preview: a proxy of the face server, so the page opens no new origin (kit_faces.py)
            return self._local_only(lang)
        return self._kit_face_get(query)

    def _faces_route_get(self, path: str, lang: str, admin: Any, query: str) -> tuple[int, str, bytes]:
        if not admin:
            return self._local_only(lang)
        return self._faces_get(unquote(path[len(FACES) :]), lang)

    def _characters_route_get(self, path: str, lang: str, admin: Any, query: str) -> tuple[int, str, bytes]:
        if not admin:
            return self._local_only(lang)
        return self._characters_get(path[len(CHARACTERS) :])

    def _packs_route_get(self, path: str, lang: str, admin: Any, query: str) -> tuple[int, str, bytes]:
        if not admin:
            return self._local_only(lang)
        return 200, JSON, json.dumps(self.polish.packs.library_view()).encode()

    def _pantry_route_get(self, path: str, lang: str, admin: Any, query: str) -> tuple[int, str, bytes]:
        pantry = getattr(self, "pantry", None)
        if pantry is None:
            return self._json(200, {"enabled": False})
        if admin is not True:
            return self._local_only(lang)
        return self._json(200, pantry.view())

    def _installed_route_get(self, path: str, lang: str, admin: Any, query: str) -> tuple[int, str, bytes] | None:
        if self.installed is None:
            return None
        if admin is not True:
            return self._local_only(lang)
        if path == INSTALLED_PAGE:
            from maipai_body.installed_page import render_installed_page

            return 200, HTML, render_installed_page()
        if path == INSTALLED:
            return self._json(200, {"units": self.installed_units()})
        return self._json(200, self.installed.view(unquote(path[len(INSTALLED) + 1 :])))

    def _about_get(self, path: str, lang: str, admin: Any, query: str) -> tuple[int, str, bytes]:
        from maipai_body.legal import about_page

        return 200, HTML, about_page()

    def _pairings_found_get(self, path: str, lang: str, admin: Any, query: str) -> tuple[int, str, bytes]:
        if admin is not True:
            return self._local_only(lang)
        return self._json(200, {"found": self.found()})

    def _pairings_waiting_get(self, path: str, lang: str, admin: Any, query: str) -> tuple[int, str, bytes]:
        if admin is not True:
            return self._local_only(lang)
        waiting = self.pair_exchange.waiting_exchanges() if self.pair_exchange else []
        return self._json(200, {"waiting": waiting})

    def _access_route_get(self, path: str, lang: str, admin: Any, query: str) -> tuple[int, str, bytes]:
        if admin is not True:
            return self._local_only(lang)
        return self._access_get(lang)

    def _people_route_get(self, path: str, lang: str, admin: Any, query: str) -> tuple[int, str, bytes]:
        if not admin:
            return self._local_only(lang)
        return self._json(200, self._people_view())

    def _unit_route_get(self, path: str, lang: str, admin: Any, query: str) -> tuple[int, str, bytes]:
        if not admin:
            return self._local_only(lang)
        return self._unit_get(unquote(path[len(UNIT) :]), lang)

    def _installed_post(self, rest: str, body: dict[str, Any]) -> tuple[int, dict[str, Any]]:
        """`<unit>/choose` saves Automatic or a custom set that fits and starts sending it; `<unit>/retry` tries again now."""
        unit, _, action = unquote(rest).partition("/")
        if action == "choose":
            try:
                chosen = body.get("chosen") if isinstance(body.get("chosen"), dict) else None
                view = self.installed.choose(unit, str(body.get("mode", "")), chosen)
            except ValueError as error:
                return 400, {"error": str(error)}
            threading.Thread(target=self.installed.reconcile, args=(unit,), name="installed-set-apply", daemon=True).start()
            return 200, view
        if action == "retry":
            threading.Thread(target=self.installed.reconcile, args=(unit,), name="installed-set-apply", daemon=True).start()
            return 200, {"ok": True}
        return 404, {"error": "not found"}

    def _install_route(self, method: str, path: str, body: dict[str, Any], local_admin: bool, lang: str) -> tuple[int, str, bytes]:
        """GET/POST /api/stackchan/install/...: ports, release check, flash job (docs/design/install-wizard.md). Local administrator only."""
        if local_admin is not True:
            return 403, JSON, json.dumps({"error": t(lang, "settings.local_only")}).encode()
        status, payload = self._install_service().handle(method, path[len(INSTALL) :], body)
        return status, JSON, json.dumps(payload).encode()

    def _install_service(self) -> Any:
        """The one USB install service: the release folder and key of this backend, the per-robot records in the host's data dir, and the pairing store the
        host's voice server uses (the robot written over the cable is pre-paired with a key and a token), and the robot's connection, face and tool call
        for the steps after the flash."""
        service = getattr(self, "install_service", None)
        if service is None:
            from maipai_body import install_flash
            from maipai_body.bodies.stackchan.xiaozhi.pairing import default_pairing_path
            from maipai_body.install_records import InstallRecords

            def pairing() -> Any:
                link = self._link
                return getattr(link, "pairing", None) or getattr(self.pair_exchange, "pairing", None)

            def online(device_id: str) -> bool:
                return device_id in {str(d).lower() for d in self.devices()} and self.live(device_id).get("online") is True

            def apply_character(device_id: str, recipe: str) -> None:
                """Apply the selected kit face after the robot connects."""
                result = self.faces.set_recipe(device_id, recipe)
                if isinstance(result, dict) and result.get("ok") is False:
                    raise RuntimeError("the kit face was not installed")

            def call_tool(device_id: str, name: str, arguments: dict[str, Any]) -> Any:
                """The raw answer of a robot tool (``True`` for a tool that returns true). UnitExtras' ``_Tools`` keeps only dict answers, so its private call is used."""
                return self.extras._tool._call(name, arguments, device_id=device_id, timeout=6.0)

            service = self.install_service = install_flash.FlashService(
                source=lambda: updater.read_source(self.update_source),
                public_key=lambda: self.public_key,
                preset=self.preset,
                language=self.language,
                records=InstallRecords(default_pairing_path().parent),
                pairing=pairing,
                online=online,
                apply_character=apply_character,
                call_tool=call_tool,
            )
        return service

    DEV_TOOLS = frozenset({"self.card.clear", "self.robot.create_reminder", "self.battery.get_status", "self.mood.get", "self.mood.rule", "self.rest.get", "self.rest.set", "self.audio.last_sounds", "self.audio.listen", "self.audio.play_sound", "self.pages.status", "self.page.show", "self.page.bench_tap", "self.page.bench_swipe", "self.game.status", "self.game.start", "self.game.stop", "self.game.list", "self.shortcuts.set", "self.character.set", "self.character.status", "self.character.clear", "self.version.get", "self.motion.status", "self.motion.calibrate_level", "self.assets.list", "self.character.pose", "self.system.crash_info", "self.system.reset", "self.system.restart", "self.face.gaze", "self.face.mouth_test", "self.screen.record_begin", "self.screen.record_status", "self.screen.record_piece", "self.screen.record_end", "self.privacy.get", "self.privacy.set", "self.audio.sound_info", "self.audio.offline_phrase", "self.audio.set_sound_policy", "self.audio_speaker.set_volume", "self.screen.set_brightness", "self.logs.read", "self.robot.stop_dance", "self.diag.run", "self.speech.health", "self.avatar.status", "self.face.set"})
    DEV_TOOL_PREFIXES = ("self.bench.", "self.look.", "self.page.", "self.banner.", "self.dance.")  # the bench and look families (step 26: the gate over the link); only images that carry them answer

    def _dev_unit_tools(self, device_id: str, what: str, body: dict[str, Any], local_admin: bool) -> tuple[int, dict[str, Any]]:
        """Lab only (``MAIPAI_DEV_UNIT_TOOLS=1``, this computer's own admin, a robot that is connected): install an asset that was signed OUTSIDE the host (the host never holds a signing key) and
        call a short list of robot tools. Used to try the face kit on the bench robot; the answers are the robot's own, never a secret."""
        if local_admin is not True:
            return 403, {"error": "Open the dashboard on this computer to use this."}
        if device_id not in {str(d).lower() for d in self.devices()}:
            return 404, {"error": "That robot is not paired with this host."}
        call = self.extras._tool._call
        try:
            if what == "capture":
                from maipai_body.screen_capture import CaptureError, capture

                data_dir = Path(os.environ.get("MAIPAI_BOT_DATA_DIR") or Path(self.store.path).parent)
                result = capture(lambda unit, tool, args: call(tool, args, device_id=unit, timeout=20.0), device_id, str(body.get("name") or "capture"), data_dir, on_blink=body.get("on_blink") is True, timeout_ms=(int(body["timeout_ms"]) if isinstance(body.get("timeout_ms"), int) else None))
                return 200, {"ok": True, **result}
            if what == "tool" and str(body.get("name") or "") == "tools/list":
                # read-only: the unit's own list of MCP tools (names only), to tell which software runs; follows the paging cursor
                names: list[str] = []
                cursor = ""
                for _page in range(20):
                    answer = call("__tools_list__", {"cursor": cursor}, device_id=device_id, timeout=20.0)
                    if not isinstance(answer, dict):
                        break
                    names.extend(str(t.get("name")) for t in answer.get("tools", []) if isinstance(t, dict) and t.get("name"))
                    cursor = str(answer.get("nextCursor") or "")
                    if not cursor:
                        break
                return 200, {"ok": True, "count": len(names), "names": sorted(names)}
            if what == "tool":
                name = str(body.get("name") or "")
                if name not in self.DEV_TOOLS and not name.startswith(self.DEV_TOOL_PREFIXES):
                    return 400, {"error": f"{name or 'That tool'} is not one this lab switch can call. It can call: " + ", ".join(sorted(self.DEV_TOOLS)) + "."}
                args = body.get("args") if isinstance(body.get("args"), dict) else {}
                return 200, {"ok": True, "answer": call(name, args, device_id=device_id, timeout=20.0)}
            from maipai_body import kit_assets
            from maipai_body.asset_transport import AssetTransport

            header, sig, pack = (base64.b64decode(str(body.get(k) or ""), validate=True) for k in ("header_b64", "sig_b64", "pack_b64"))
            robot_call = lambda unit, tool, args: call(tool, args, device_id=unit, timeout=20.0)
            store = None
            if kit_assets.pack_version(pack):  # a face kit pack: refuse one this robot's software cannot show, and remember what was installed
                facts = kit_assets.unit_facts(robot_call, device_id)
                try:
                    kit_assets.check_pack_supported(pack, facts)
                except kit_assets.KitError as refusal:
                    return 400, {"ok": False, "message": str(refusal), "code": "pack_too_new"}
                store = kit_assets.KitInstallStore(Path(os.environ.get("MAIPAI_BOT_DATA_DIR") or Path(self.store.path).parent) / "kit-installs.json")
            result = AssetTransport(robot_call).install(device_id, header, pack, sig=sig, slot=int(body.get("slot", -1)))
            if result.ok and store is not None:
                store.record(device_id, pack, facts)
            return (200 if result.ok else 502), {"ok": result.ok, "message": result.message, "code": getattr(result, "code", "")}
        except ValueError as error:  # a plain capture sentence (CaptureError is a ValueError): show it as it is
            if what == "capture":
                return 502, {"error": str(error)}
            return 502, {"error": f"The robot did not complete that (ValueError). Check that it is connected, then try again."}
        except Exception as error:  # a robot that does not answer is a plain line, never a traceback to the page
            return 502, {"error": f"The robot did not complete that ({type(error).__name__}). Check that it is connected, then try again."}

    def _dev_look_pictures(self, device_id: str, local_admin: bool) -> tuple[int, dict[str, Any]]:
        """Lab only (MAIPAI_DEV_UNIT_TOOLS=1): read the robot's screen and camera picture over the link and return both as base64 PNG. Nothing is saved by the host;
        the camera read is refused by the robot while a privacy look is on. Never reachable with the remote developer switch: pictures stay on this computer."""
        refused = self._dev_ota_gate(device_id, local_admin, remote_ok=False)
        if refused:
            return refused
        from maipai_body import unit_look

        call = self.extras._tool._call
        got = unit_look.look(lambda tool, args: call(tool, args, device_id=device_id, timeout=20.0))
        body: dict[str, Any] = {"ok": any("png" in v for v in got.values())}
        for key, value in got.items():
            body[key] = {"error": value["error"]} if "error" in value else {"w": value["w"], "h": value["h"], "png_b64": base64.b64encode(value["png"]).decode()}
        return 200, body

    def _dev_logs(self, device_id: str, query: str, local_admin: bool) -> tuple[int, dict[str, Any]]:
        """Lab only (MAIPAI_DEV_UNIT_TOOLS=1), read-only: the last log lines the robot kept in memory (``?lines=200``)."""
        refused = self._dev_ota_gate(device_id, local_admin)
        if refused:
            return refused
        from maipai_body import unit_logs

        raw = (parse_qs(query).get("lines") or ["200"])[0]
        try:
            count = int(raw)
        except ValueError:
            return 400, {"error": "The lines value must be a number, for example ?lines=200."}
        call = self.extras._tool._call
        try:
            return 200, {"ok": True, **unit_logs.read_tail(lambda tool, args: call(tool, args, device_id=device_id, timeout=10.0), count)}
        except unit_logs.LogsError as error:
            return 502, {"error": str(error)}
        except Exception as error:  # a robot that does not answer is a plain line, never a traceback
            return 502, {"error": f"The robot did not answer ({type(error).__name__}). Check that it is connected, then try again."}

    def _dev_ota(self):
        from maipai_body import dev_ota

        service = getattr(self, "_dev_ota_service", None)
        if service is None:
            data_dir = Path(os.environ.get("MAIPAI_BOT_DATA_DIR") or Path(self.store.path).parent)
            self._dev_ota_service = service = dev_ota.DevOta(dev_ota.default_home(), data_dir / "dev-ota-state.json")
        return service

    def _dev_ota_gate(self, device_id: str, local_admin: bool, remote_ok: bool = True) -> tuple[int, dict[str, Any]] | None:
        if local_admin is not True:
            if local_admin != TOKEN_ACCESS or not remote_ok:
                return 403, {"error": "Open the dashboard on this computer to use this."}
            if os.environ.get("MAIPAI_DEV_REMOTE") != "1":
                return 403, {"error": "Remote developer access is off on this host. Turn it on with MAIPAI_DEV_REMOTE=1 (docs/design/dev-remote.md), or open the dashboard on this computer."}
        if device_id not in {str(d).lower() for d in self.devices()}:
            return 404, {"error": "That robot is not paired with this host."}
        return None

    DEV_UPLOAD_NAME = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,79}$")

    def _dev_ota_upload(self, device_id: str, body: dict[str, Any], local_admin: bool) -> tuple[int, dict[str, Any]]:
        """Lab only (MAIPAI_DEV_UNIT_TOOLS=1): take the files of one signed dev folder (``{"files": {name: base64}}``) from a machine that is not this
        computer, keep them in a fresh folder under the dev home's ota folder, check them the way the update route does, and answer with the folder to send to
        the update route. The unit checks the signature with the developer key it carries, so an upload cannot put an image on a robot that the key did not sign."""
        refused = self._dev_ota_gate(device_id, local_admin)
        if refused:
            return refused
        files = body.get("files")
        if not isinstance(files, dict) or not 1 <= len(files) <= 8:
            return 400, {"error": "Send the signed folder as {\"files\": {name: base64}} with one to eight files. Use scripts/dev-ota.sh."}
        from maipai_body import dev_ota

        decoded: dict[str, bytes] = {}
        total = 0
        for name, text in files.items():
            if not isinstance(name, str) or not self.DEV_UPLOAD_NAME.match(name) or not isinstance(text, str):
                return 400, {"error": "A file name in the upload is not allowed. Use plain names of letters, digits, dot, dash and underscore."}
            try:
                data = base64.b64decode(text, validate=True)
            except ValueError:
                return 400, {"error": f"The file {name} is not valid base64. Use scripts/dev-ota.sh."}
            total += len(data)
            if total > dev_ota.MAX_IMAGE_BYTES + 65536:
                return 413, {"error": "That upload is larger than a dev update can be. Build a smaller app image."}
            decoded[name] = data
        root = (dev_ota.default_home() / "ota").resolve()
        root.mkdir(parents=True, exist_ok=True)
        cutoff = time.time() - 86400
        for old in root.glob("upload-*"):  # uploads are only a hand-over; a day is plenty
            try:
                if old.is_dir() and old.stat().st_mtime < cutoff:
                    shutil.rmtree(old)
            except OSError:
                pass
        if sum(1 for _ in root.glob("upload-*")) >= 20:
            return 429, {"error": "Too many uploaded folders are waiting on this host. Send the update with the folder you already uploaded, or wait a day for them to clear."}
        target = root / f"upload-{secrets.token_hex(6)}"
        target.mkdir(mode=0o700)
        for name, data in decoded.items():
            fd = os.open(target / name, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
            with os.fdopen(fd, "wb") as handle:
                handle.write(data)
        try:
            self._dev_ota().check_folder(target)
        except Exception as error:
            shutil.rmtree(target, ignore_errors=True)
            return 400, {"error": str(error)}
        return 200, {"ok": True, "folder": str(target)}

    def _dev_ota_start(self, device_id: str, body: dict[str, Any], local_admin: bool) -> tuple[int, dict[str, Any]]:
        """Lab only (MAIPAI_DEV_UNIT_TOOLS=1): push a dev image signed by scripts/dev-ota-sign.py to this robot over the air."""
        refused = self._dev_ota_gate(device_id, local_admin)
        if refused:
            return refused
        if self.push is None:
            return 503, {"error": "This host has no connection to the robot yet. Check that the robot is online, then try again."}
        from maipai_body.bodies.stackchan import updater

        call = self.extras._tool._call
        try:
            self._dev_ota().preflight(lambda name: call(name, {}, device_id=device_id, timeout=10.0))
            return 200, self._dev_ota().start(device_id, str(body.get("folder") or ""), self.push)
        except updater.UpdateRefused as refusal:
            return 400, {"ok": False, "error": str(refusal)}
        except Exception as error:
            return 502, {"error": f"The update did not start ({type(error).__name__}). Check that the robot is connected, then try again."}

    def _kit_support(self, device_id: str) -> dict[str, Any]:
        if device_id not in {str(d).lower() for d in self.devices()}:
            return {"supported": None, "message": ""}
        call = self.extras._tool._call
        pack = Path(kit_assets_mod.__file__).with_name("face_kit.mpk2").read_bytes()
        facts = kit_assets_mod.unit_facts(lambda unit, tool, args: call(tool, args, device_id=unit, timeout=6.0), device_id)
        return kit_assets_mod.support(pack, facts)

    def _dev_look(self, device_id: str, local_admin: bool) -> tuple[int, dict[str, Any]]:
        """Lab only (MAIPAI_DEV_UNIT_TOOLS=1), read-only: the look this host recorded for the robot next to what the robot says it shows. ``agree`` is true when the
        part ids and the palette are the same; ``note`` says in plain words what to do when they are not. Nothing is sent to the robot except two reads."""
        refused = self._dev_ota_gate(device_id, local_admin)
        if refused:
            return refused
        call = self.extras._tool._call
        host_look = self.faces.look(device_id)
        recipe = str(host_look.get("recipe") or "")
        vendored = Path(kit_assets_mod.__file__).with_name("face_kit.mpk2").read_bytes()  # the pack this host installs
        vendored_version, vendored_bytes = kit_assets_mod.pack_version(vendored), len(vendored)
        try:
            record = kit_faces_mod.record(recipe)
        except kit_faces_mod.KitFaceError:
            record = None
        try:
            status = call("self.character.status", {}, device_id=device_id, timeout=6.0)
        except Exception:
            return 502, {"error": "The robot did not answer. Check that it is connected, then try again."}
        status = status if isinstance(status, dict) else {}
        unit = {key: status.get(key) for key in ("state", "source", "recipe", "ids", "palette", "palette_hash", "pack_version", "kit_version", "kit_max_version", "saved")}
        host = {"recipe": recipe, "label": host_look.get("label"), "ids": None if record is None else ",".join(str(v) for v in record["ids"]), "palette": None if record is None else record["palette"], "pack_version": vendored_version, "pack_bytes": vendored_bytes}
        ready = unit.get("state") == "ready"
        agree = record is not None and ready and unit.get("ids") == host["ids"] and str(unit.get("palette") or "").lower() == host["palette"]
        if record is None:
            note = "This host has no kit face recorded for the robot. Pick a face on the Face page, then check again."
        elif not ready:
            note = "The robot is still drawing its face (" + str(unit.get("state")) + "). Wait a minute, then check again."
        elif agree and unit.get("pack_version") != vendored_version:
            note = f"The robot shows the recorded face, but on pack version {unit.get('pack_version')} while this host has version {vendored_version}. Pick the face again to install this host's pack."
        elif agree:
            note = "The robot shows the face this host recorded."
        else:
            note = "The robot shows a different face than this host recorded. Pick the face again on the Face page."
        return 200, {"ok": True, "agree": agree, "pack_agree": unit.get("pack_version") == vendored_version, "host": host, "unit": unit, "note": note}

    def _dev_ota_status(self, device_id: str, local_admin: bool, with_report: bool = False) -> tuple[int, dict[str, Any]]:
        refused = self._dev_ota_gate(device_id, local_admin)
        if refused:
            return refused
        call = self.extras._tool._call

        def read(name: str) -> dict[str, Any] | None:
            try:
                answer = call(name, {}, device_id=device_id, timeout=6.0)
            except Exception:
                return None
            return answer if isinstance(answer, dict) else None

        crash = read("self.system.crash_info")
        version = read("self.version.get")
        crash_summary = (crash or {}).get("crash") if isinstance(crash, dict) else None
        answer = self._dev_ota().status(device_id, version, crash_summary)
        if with_report:  # step 24: the report a failed update needs, in the same answer (``?report=1``)
            from maipai_body import unit_logs

            logs: dict[str, Any] | None = None
            note = ""
            if version:
                try:
                    logs = unit_logs.read_tail(lambda tool, args: call(tool, args, device_id=device_id, timeout=10.0), 60)
                except unit_logs.LogsError as error:
                    note = str(error)
                except Exception as error:  # a robot that dropped off is a plain line
                    note = f"the log read failed ({type(error).__name__})"
            answer["report"] = self._dev_ota().report(version, crash_summary, logs, note)
        return 200, answer

    def route_post(
        self, path: str, body: dict[str, Any], local_admin: bool
    ) -> tuple[int, dict[str, Any]] | None:
        """(status, JSON payload) for a settings POST, or None when it is not a settings path.

        The update route checks the release and changes nothing unless the body says
        ``"confirm": true``."""
        lab = self._lab_post(path, body, local_admin)
        if lab is not None:
            return lab
        return super().route_post(path, body, local_admin)

    def _lab_post(self, path: str, body: dict[str, Any], local_admin: bool) -> tuple[int, dict[str, Any]] | None:
        """The lab routes (``MAIPAI_DEV_*`` switches, off by default); they run before the table."""
        if path.startswith("/api/stackchan/dev/virtual/unit/") and os.environ.get("MAIPAI_DEV_VIRTUAL") == "1":
            return self._virtual_post(path, body, local_admin)
        up = re.match(r"^/api/stackchan/unit/([^/]+)/dev/ota/upload$", path)
        if up and os.environ.get("MAIPAI_DEV_UNIT_TOOLS") == "1":  # the signed folder from a machine that is not this computer (docs/design/dev-remote.md)
            return self._dev_ota_upload(unquote(up.group(1)).lower(), body, local_admin)
        ota = re.match(r"^/api/stackchan/unit/([^/]+)/dev/ota$", path)
        if ota and os.environ.get("MAIPAI_DEV_UNIT_TOOLS") == "1":  # the lab's dev over-the-air update (docs/design/dev-ota.md)
            return self._dev_ota_start(unquote(ota.group(1)).lower(), body, local_admin)
        seen = re.match(r"^/api/stackchan/unit/([^/]+)/dev/look$", path)
        if seen and os.environ.get("MAIPAI_DEV_UNIT_TOOLS") == "1":  # step 25: the screen and the camera picture, not stored here
            return self._dev_look_pictures(unquote(seen.group(1)).lower(), local_admin)
        dev = re.match(r"^/api/stackchan/unit/([^/]+)/dev/(asset|tool|capture)$", path)
        if dev and os.environ.get("MAIPAI_DEV_UNIT_TOOLS") == "1":  # a lab switch, off by default
            return self._dev_unit_tools(unquote(dev.group(1)).lower(), dev.group(2), body, local_admin)
        return None

    def _virtual_post(self, path: str, body: dict[str, Any], local_admin: bool) -> tuple[int, dict[str, Any]]:
        if local_admin is not True:
            return 403, {"error": "Open the dashboard on this computer to use this."}
        action = path.rsplit("/", 1)[-1]
        try:
            if action == "start":
                unit = getattr(self, "_virtual_unit", None)
                if unit is not None and unit.running:
                    return 200, {"running": True, "device_id": unit.device_id, "connected": unit.connected.is_set()}
                voice = self.pair_exchange
                pairing = getattr(voice, "pairing", None)
                if pairing is None:
                    return 503, {"error": "The host voice link is unavailable. Restart the lab host and try again."}
                from maipai_body.virtual_unit import DEFAULT_DEVICE_ID, VirtualUnit

                device_id = str(body.get("device_id") or DEFAULT_DEVICE_ID)
                unit = VirtualUnit(device_id, "127.0.0.1", int(os.environ.get("MAIPAI_XIAOZHI_PORT", "8765")), pairing)
                unit.start()
                self._virtual_unit = unit
                return 200, {"running": True, "device_id": unit.device_id, "connected": False}
            if action == "stop":
                unit = getattr(self, "_virtual_unit", None)
                if unit is not None:
                    unit.stop()
                    self._virtual_unit = None
                return 200, {"running": False, "connected": False}
            audio = None
            if action == "uplink":
                try:
                    audio = base64.b64decode(str(body.get("pcm_b64") or ""), validate=True)
                except ValueError:
                    return 400, {"error": "The pcm_b64 value is not valid base64. Encode 16 kHz mono signed 16-bit PCM, then retry."}
                if len(audio) > 65536:
                    return 413, {"error": "That audio chunk is too large. Send at most 64 KB per request."}
            unit = getattr(self, "_virtual_unit", None)
            if unit is None or not unit.running:
                return 400, {"error": "The virtual unit is not running. Start it, then try again."}
            if action == "wake":
                unit.wake(str(body.get("text") or "Hi, Stack Chan"))
                return 200, {"ok": True}
            if action == "uplink":
                assert audio is not None
                unit.uplink(audio, final=body.get("final") is True)
                return 200, {"ok": True}
            return 404, {"error": "That virtual unit action does not exist. Use start, stop, wake or uplink."}
        except (ValueError, RuntimeError) as error:
            return 400, {"error": str(error)}
        except Exception as error:
            return 502, {"error": f"The virtual unit action failed ({type(error).__name__}). Check the host voice link, then try again."}

    def _install_fetch_post(self, path: str, body: dict[str, Any], admin: Any) -> Any:
        from maipai_body import install_page  # the /install page's download button (install_page.fetch_route)

        return install_page.fetch_route(self, body, admin)

    def _install_post(self, path: str, body: dict[str, Any], admin: Any) -> tuple[int, dict[str, Any]]:
        # never echoes the Wi-Fi password: see install_flash.py
        status, _, payload = self._install_route("POST", path, body, admin, self._post_lang(body))
        return status, json.loads(payload)

    def _pantry_route_post(self, path: str, body: dict[str, Any], admin: Any) -> tuple[int, dict[str, Any]] | None:
        if getattr(self, "pantry", None) is None:
            return None
        if admin is not True:
            return self._refused(self._post_lang(body))
        action, pantry = path[len(PANTRY) + 1 :], self.pantry
        if action in ("delete", "never-again"):
            rid = body.get("id")
            if not isinstance(rid, str) or not rid:
                return 400, {"error": "Say which one. Pick a row and try again."}
            try:
                removed = pantry.delete(rid) if action == "delete" else pantry.never_again(rid)
            except ValueError as error:
                return 400, {"error": str(error)}
            return 200, {"ok": True, "removed": removed, "message": "Done."}
        if action == "list":  # the filter row: kind, language, a search word, a unit (for heard or not)
            one = lambda key: str(body.get(key) or "") or None  # noqa: E731
            return 200, pantry.view(kind=one("kind"), language=one("language"), query=one("q") or "", unit=one("unit"))
        if action == "refill":
            kind, language = str(body.get("kind", "")), str(body.get("language", ""))
            if not kind or not language:
                return 400, {"error": "Pick a kind and a language, then press Refill."}
            return 200, {"ok": True, **pantry.start_refill(kind, language)}
        if action == "refill-state":
            return 200, {"ok": True, **pantry.refill_state(str(body.get("kind", "")), str(body.get("language", "")))}
        return 404, {"error": "not found"}

    def _installed_route_post(self, path: str, body: dict[str, Any], admin: Any) -> tuple[int, dict[str, Any]] | None:
        if self.installed is None:
            return None
        if admin is not True:
            return self._refused(self._post_lang(body))
        return self._installed_post(path[len(INSTALLED) + 1 :], body)

    def _pair_code_entry_post(self, path: str, body: dict[str, Any], admin: Any) -> tuple[int, dict[str, Any]] | None:
        if self.pair_exchange is None:
            return None
        if admin is not True:
            return self._refused(self._post_lang(body))
        from maipai_body.bodies.stackchan.xiaozhi.link_exchange import ExchangeError

        try:
            self.pair_exchange.approve_exchange(
                str(body.get("device_id", "")), str(body.get("code", "")).strip(), str(body.get("_source", "")), True
            )  # only an admin (this host, or a signed-in session) reaches this route; the server sets _source
        except ExchangeError as error:
            return 400, {"error": str(error)}
        return 200, {"ok": True, "message": "Paired. The robot keeps its plain link. Switch on the encrypted link in Safety if you want it."}

    def _pair_code_post(self, path: str, body: dict[str, Any], admin: Any) -> tuple[int, dict[str, Any]] | None:
        if self.pair_code is None:
            return None  # not a page route on this host: the dashboard's own route answers
        if admin is not True:
            return self._refused(self._post_lang(body))
        return 200, {"code": self.pair_code(), "minutes": 10}

    def _unit_gate(self, path: str, body: dict[str, Any], admin: Any) -> tuple[str, tuple[int, dict[str, Any]] | None]:
        """The body's language and, for a caller who may not use the unit routes, the refusal."""
        lang = self._post_lang(body)
        if not admin:
            return lang, self._refused(lang)
        host_only = path.endswith(("/update", "/pair-start", "/pair-forget")) or "/lock" in path  # starting a pairing is the owner's own act, like typing the digits
        if host_only and admin is not True:
            return lang, self._refused(lang)
        return lang, None

    def _faces_route_post(self, path: str, body: dict[str, Any], admin: Any) -> tuple[int, dict[str, Any]]:
        lang, refused = self._unit_gate(path, body, admin)
        return refused or self._faces_post(unquote(path[len(FACES) :]), body, lang)

    def _characters_route_post(self, path: str, body: dict[str, Any], admin: Any) -> tuple[int, dict[str, Any]]:
        _, refused = self._unit_gate(path, body, admin)
        return refused or self._characters_post(path[len(CHARACTERS) :], body)

    def _packs_route_post(self, path: str, body: dict[str, Any], admin: Any) -> tuple[int, dict[str, Any]]:
        lang, refused = self._unit_gate(path, body, admin)
        if refused:
            return refused
        values = {k: v for k, v in body.items() if k not in {"lang", "confirm"}}
        try:
            return self._packs_post(path[len(PACKS) + 1 :], values, lang)
        except packs_mod.PackError as error:
            return 400, {"error": str(error)}

    def _unit_route_post(self, path: str, body: dict[str, Any], admin: Any) -> tuple[int, dict[str, Any]]:
        lang, refused = self._unit_gate(path, body, admin)
        return refused or self._unit_post(unquote(path[len(UNIT) :]), body, lang)

    def _people_route_post(self, path: str, body: dict[str, Any], admin: Any) -> tuple[int, dict[str, Any]]:
        lang, refused = self._unit_gate(path, body, admin)
        return refused or self._unit_post(unquote(self._suffix(path)[1:]), body, lang)

    def _access_route_post(self, path: str, body: dict[str, Any], admin: Any) -> tuple[int, dict[str, Any]]:
        return self._access_post(path[len(ACCESS) + 1 :], body, admin is True, self._post_lang(body))

    def _settings_post(self, path: str, body: dict[str, Any], admin: Any) -> tuple[int, dict[str, Any]]:
        """The per-unit save (``<api>/settings/<device>``) and its update (``<device>/update``)."""
        lang, refused = self._unit_gate(path, body, admin)
        if refused:
            return refused
        rest = path[len(identity.current().api_prefix + "/settings/") :]
        try:
            if rest.endswith("/update"):
                device_id = unquote(rest[: -len("/update")])
                try:
                    message = self.update(device_id, lang, dry_run=body.get("confirm") is not True)
                except updater.UpdateRefused as error:
                    return 422, {"error": str(error)}
                return 200, {"message": message}
            body = {k: v for k, v in body.items() if k not in {"lang", "confirm"}}
            return 200, self.save(unquote(rest), body)
        except SettingsError as error:
            return 400, {"error": str(error)}


UNIT_VERSION_FILE = "unit-version.json"


def _signed_unit_version(path: Path, key: Path) -> str:
    """The ``unit_version`` in a release's signed ``unit-version.json``, or "" when the file is unreadable or its signature does not verify against ``key``."""
    from maipai_body.bodies.stackchan.firmware import flash_manifest

    try:
        info = json.loads(path.read_text(encoding="utf-8"))
        if not isinstance(info, dict) or not key.is_file() or not flash_manifest.verify_manifest(info, key):
            return ""
    except (OSError, ValueError):
        return ""
    value = info.get("unit_version")
    return value.strip() if isinstance(value, str) else ""


def _seen(record: Any) -> float | None:
    """The ``last_seen`` of one pairing record as epoch seconds (None when the record has none)."""
    value = record.get("last_seen") if isinstance(record, dict) else None
    return float(value) if isinstance(value, (int, float)) and not isinstance(value, bool) and value > 0 else None


FACES = "/api/stackchan/faces/"
KIT_FACES = "/api/stackchan/kit-faces"
INSTALL = "/api/stackchan/install/"
CHARACTERS = "/api/stackchan/characters/"
UNIT = "/api/stackchan/unit/"
PEOPLE = "/api/stackchan/people"
PACKS = "/api/stackchan/packs"
ACCESS = "/api/stackchan/remote-access"
KITFACE = "/api/stackchan/kitface.png"
KITFACE_THUMBS = Path(__file__).with_name("static") / "faces"
KITFACE_DOWN = "The face preview is not running. Start it with: python3 scripts/virtual-unit/face_kit_server.py"
PNG_SIGNATURE = b"\x89PNG\r\n\x1a\n"
PREVIEW_MAX_BYTES = 200 * 1024
INSTALL_PAGE = "/install"
INSTALLED = "/api/stackchan/installed"
INSTALLED_PAGE = "/on-my-robot"
PANTRY = "/api/stackchan/pantry"


def render_page(lang: str | None) -> bytes:
    """The whole page for one language: one HTML document with its own style and script, no outside file (the shared engine draws it from this bot's table)."""
    from maipai_bot_host import settings_ui
    from maipai_body.settings_ui_nav import card_map

    code = normalize(lang)
    page = settings_ui.render_page(code).decode("utf-8")
    # the one part of the script that depends on the language and that the table cannot hold: the card titles of the old panels in the page's own words
    page = page.replace("__CARDMAP__", json.dumps(card_map(catalog(code))).replace("</", "<\\/"))
    return page.encode("utf-8")
