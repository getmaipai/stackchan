# ruff: noqa: E501
"""The lab's dev over-the-air update: serve a signed dev image to one robot and watch the result (docs/design/dev-ota.md).

Lab and dev only. The image is signed out of process by scripts/dev-ota-sign.py with the dev key and sits in a signed folder under
the dev release home's ota/ folder. The host never holds a signing key, never touches the real release key or the live update channel,
and refuses any folder it cannot check the way the unit will.
"""

from __future__ import annotations

import hashlib
import json
import os
import tempfile
import threading
import time
from pathlib import Path
from typing import Any, Callable

from maipai_body.bodies.stackchan import updater
from maipai_body.bodies.stackchan.firmware import update_header
from maipai_body.bodies.stackchan.firmware.flash_manifest import verify_detached

# The dev release home (scripts/dev-ota-sign.py) and the board the image is built for (the unit's CONFIG_MAIPAI_BOARD_ID).
BOARD_ID = b"m5cores3"
MIN_BATTERY_PERCENT = 40  # the unit refuses an update under this unless it is charging
SLOT_BYTES = 5_177_344  # the app slot (0x4f0000 in the robot's partition table, firmware/partitions.csv); an image must fit slot minus a fifth
MAX_IMAGE_BYTES = SLOT_BYTES - SLOT_BYTES // 5  # 4,141,875: the unit's own rule (update_verify.h UpdateFitsSlot: image <= slot - slot/5)
RELEASE_KEY_PATH = Path.home() / ".config" / "maipai" / "stackchan-release.pub.pem"


def default_home() -> Path:
    """The dev release home: env MAIPAI_DEV_RELEASE_DIR, else ~/.config/maipai/dev-release (the same place scripts/dev-ota-sign.py reads)."""
    env = os.environ.get("MAIPAI_DEV_RELEASE_DIR")
    return Path(env).expanduser() if env else Path.home() / ".config" / "maipai" / "dev-release"


class _Recorder:
    """The last firmware_update_* event the host saw, for the dev OTA status view. The host's event handler notes it; a start clears it."""

    def __init__(self, clock: Callable[[], float]) -> None:
        self._clock = clock
        self._lock = threading.Lock()
        self._last: dict[str, Any] | None = None

    def note(self, kind: str, extra: Any) -> None:
        if not kind.startswith("firmware_update_"):
            return
        payload = dict(extra) if isinstance(extra, dict) else {}
        with self._lock:
            self._last = {"kind": kind, "extra": payload, "at": self._clock()}

    def read(self) -> dict[str, Any] | None:
        with self._lock:
            return None if self._last is None else dict(self._last)

    def clear(self) -> None:
        with self._lock:
            self._last = None


_RECORDER = _Recorder(clock=time.time)


def note_event(kind: str, extra: Any) -> None:
    """The host's event handler calls this for every unit event; only the firmware_update_* ones are kept for the status view."""
    _RECORDER.note(kind, extra)


def _atomic_write(path: Path, text: str) -> None:
    """Write the state file whole through a temporary sibling and swap it in, so a crash never leaves it half written."""
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, name = tempfile.mkstemp(prefix="." + path.name + ".", dir=str(path.parent))
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            handle.write(text)
        os.replace(name, str(path))
    except BaseException:
        try:
            os.unlink(name)
        except OSError:
            pass
        raise


class DevOta:
    """One robot's dev update: check a signed folder, gate its build number, push it over the air, and read back the result."""

    def __init__(self, home_dir: str | Path, state_path: str | Path, clock: Callable[[], float] = time.time) -> None:
        self._home = Path(home_dir).expanduser().resolve()
        self._state_path = Path(state_path)
        self._clock = clock
        self._lock = threading.Lock()

    # -- the signed folder ---------------------------------------------------------------

    def check_folder(self, folder: str | Path) -> dict[str, Any]:
        """The signed dev folder, checked the way the unit will. It must be a folder under <home>/ota/ whose dev-ota.json matches the image,
        whose detached image signature and signed update header both verify with the folder's dev key, and whose dev key is not the real
        release key. Refuses with a plain sentence otherwise."""
        target = Path(folder).expanduser().resolve()
        ota_root = (self._home / "ota").resolve()
        if not target.is_dir() or not target.is_relative_to(ota_root):
            raise updater.UpdateRefused(f"Dev OTA only serves images signed by scripts/dev-ota-sign.py from {self._home}/ota/.")
        info = self._read_info(target)
        name = str(info.get("name") or "")
        build = info.get("build")
        image = target / name
        if not name or not image.is_file():
            raise updater.UpdateRefused(f"The signed folder {target} is missing its image file {name or '(named in dev-ota.json)'}. Re-sign it with scripts/dev-ota-sign.py.")
        if not isinstance(build, int) or isinstance(build, bool) or not 1 <= build < update_header.MAX_BUILD:
            raise updater.UpdateRefused("The signed folder's build number is not a whole number from 1 up. Re-sign it with scripts/dev-ota-sign.py.")
        data = image.read_bytes()
        if len(data) > MAX_IMAGE_BYTES:
            raise updater.UpdateRefused(f"The image is {len(data)} bytes; the update slot takes at most {MAX_IMAGE_BYTES} (80 percent of {SLOT_BYTES}). Build a smaller app image.")
        expected_sha = str(info.get("sha256") or "").lower()
        if expected_sha != hashlib.sha256(data).hexdigest() or info.get("size") != len(data):
            raise updater.UpdateRefused("The image does not match its dev-ota.json (its hash or size is off). Re-sign it with scripts/dev-ota-sign.py.")
        pub = target / "dev-key.pub.pem"
        if not pub.is_file():
            raise updater.UpdateRefused(f"The signed folder {target} has no dev-key.pub.pem. Re-sign it with scripts/dev-ota-sign.py.")
        if RELEASE_KEY_PATH.is_file() and pub.read_bytes() == RELEASE_KEY_PATH.read_bytes():
            raise updater.UpdateRefused("That folder is signed with the real release key, not the dev key. Sign it with the dev key in scripts/dev-ota-sign.py.")
        sig_file = target / (name + ".sig")
        if not verify_detached(data, sig_file.read_bytes() if sig_file.is_file() else b"", pub):
            raise updater.UpdateRefused("The image signature does not verify with the folder's dev key. Re-sign it with scripts/dev-ota-sign.py.")
        hdr, hdr_sig = target / (name + ".hdr"), target / (name + ".hdr.sig")
        package = hdr.read_bytes() + hdr_sig.read_bytes() if hdr.is_file() and hdr_sig.is_file() else b""
        verdict = update_header.verify_package(package, data, pub, installed_build=None, board_id=BOARD_ID)
        if not verdict.ok:
            raise updater.UpdateRefused("The signed update header does not verify: " + verdict.reason + " Re-sign it with scripts/dev-ota-sign.py.")
        return {"name": name, "build": build, "sha256": hashlib.sha256(data).hexdigest(), "size": len(data), "path": image, "signature": package}

    def preflight(self, call: Callable[[str], Any]) -> None:
        """What the unit needs before it takes an update (firmware SF25): enough battery or the charger. Unknown answers do not block."""
        try:
            answer = call("self.battery.get_status")
        except Exception:
            return
        if not isinstance(answer, dict):
            return
        percent = answer.get("percent", answer.get("level", answer.get("battery")))
        charging = bool(answer.get("charging", answer.get("is_charging", False)))
        if isinstance(percent, (int, float)) and not isinstance(percent, bool) and percent < MIN_BATTERY_PERCENT and not charging:
            raise updater.UpdateRefused("The robot's battery is under 40 percent and it is not charging, so the update was not started. Plug in its USB power cable, wait until it is charging, then try again.")

    def _read_info(self, target: Path) -> dict[str, Any]:
        info_path = target / "dev-ota.json"
        if not info_path.is_file():
            raise updater.UpdateRefused(f"The signed folder {target} has no dev-ota.json. Re-sign it with scripts/dev-ota-sign.py.")
        try:
            info = json.loads(info_path.read_text(encoding="utf-8"))
        except ValueError:
            raise updater.UpdateRefused("The signed folder's dev-ota.json is not valid JSON. Re-sign it with scripts/dev-ota-sign.py.")
        if not isinstance(info, dict):
            raise updater.UpdateRefused("The signed folder's dev-ota.json is not an object. Re-sign it with scripts/dev-ota-sign.py.")
        return info

    # -- the build gate and the push -----------------------------------------------------

    def _read_state(self) -> dict[str, Any]:
        if not self._state_path.is_file():
            return {}
        try:
            data = json.loads(self._state_path.read_text(encoding="utf-8"))
        except ValueError:
            return {}
        return data if isinstance(data, dict) else {}

    def _record(self, unit: str, entry: dict[str, Any]) -> None:
        state = self._read_state()
        state[unit] = entry
        _atomic_write(self._state_path, json.dumps(state, sort_keys=True) + "\n")

    def start(self, unit: str, folder: str | Path, push: Callable[..., object]) -> dict[str, Any]:
        """Check the signed folder, refuse a build that is not above the one this host last sent to this robot, then push it over the air
        with the 120 byte header package. On success it stores the build and start time and clears the event list."""
        checked = self.check_folder(folder)
        build = checked["build"]
        with self._lock:
            previous = self._read_state().get(unit, {})
            last_build = previous.get("last_build")
            if isinstance(last_build, int) and build <= last_build:
                raise updater.UpdateRefused(f"That image has build {build}; this host already sent build {last_build} to this robot. Sign a higher build number with scripts/dev-ota-sign.py.")
            started_at = self._clock()
            try:
                push(unit, checked["path"], checked["sha256"], checked["size"], f"dev-{build}", signature=checked["signature"])
            except updater.UpdateRefused:
                raise
            except Exception as error:
                raise updater.UpdateRefused("The robot did not start the update ({type(error).__name__}). Check that it is connected, then try again.") from error
            _RECORDER.clear()
            self._record(unit, {"last_build": build, "build": build, "started_at": started_at})
        return {"ok": True, "build": build, "started_at": started_at}

    # -- the result ----------------------------------------------------------------------

    def status(self, unit: str, version: dict[str, Any] | None, crash: dict[str, Any] | None) -> dict[str, Any]:
        """The last firmware_update_* event and, from the robot's own tools, the plain verdict of what booted (docs/design/dev-ota.md)."""
        event = _RECORDER.read()
        state = self._read_state().get(unit, {})
        started_at = state.get("started_at")
        build = state.get("build")
        verdict = self._verdict(event, version, crash, started_at, build)
        return {"event": event, "started_at": started_at, "build": build, "verdict": verdict}

    @staticmethod
    def report(version: dict[str, Any] | None, crash: dict[str, Any] | None, logs: dict[str, Any] | None, logs_note: str = "") -> dict[str, Any]:
        """What a person needs to see after an update without a second command (step 24): what the robot says it runs, why it last restarted, the crash
        summary if any, and the last log lines. ``logs`` is unit_logs.read_tail's answer; ``logs_note`` says why there is none. Boot count: the robot keeps one only
        during the first-boot trial and clears it when the image is kept, so there is none to report here."""
        v = version if isinstance(version, dict) else {}
        reason, task = DevOta._crash_line(crash)
        answering = bool(v)
        return {
            "answering": answering,
            "version": v.get("version"), "fw_build": v.get("fw_build"), "slot": v.get("slot"), "image": v.get("image"),
            "reset_reason": v.get("reset_reason"), "uptime_s": v.get("uptime_s"),
            "crash": None if reason is None else {"reason": reason, "task": task, "pc": (crash or {}).get("pc")},
            "log_tail": list((logs or {}).get("lines") or []), "log_lost": bool((logs or {}).get("lost")),
            "note": "" if answering and logs else (logs_note or ("The robot is not answering. Check that it is on and connected." if not answering else "No log lines: " + (logs_note or "unknown"))),
        }

    def _verdict(self, event: dict[str, Any] | None, version: dict[str, Any] | None, crash: dict[str, Any] | None, started_at: float | None, build: Any = None) -> str:
        kind = event["kind"] if event else None
        extra = event["extra"] if event else {}
        at = event["at"] if event else None
        verdict: str
        if kind == "firmware_update_rolled_back":
            verdict = "Rolled back: the robot booted into the update and went back to its previous image. Check the image with scripts/dev-ota-sign.py, then push a higher build."
        elif kind == "firmware_update_failed":
            reason = str(extra.get("reason") or "no reason was given")[:300]
            verdict = f"Failed: {reason}."
        elif kind == "firmware_update_validated":
            reported = version.get("fw_build") if isinstance(version, dict) else None
            if isinstance(build, int) and reported == build:
                verdict = "Confirmed: the robot booted the update, reported it validated, and its build matches what was sent." + self._facts(version)
            elif isinstance(build, int) and isinstance(reported, int):
                verdict = f"Validated, but not confirmed: the robot reports build {reported}, not the build {build} that was sent." + self._facts(version)
            else:
                verdict = "Validated, but not confirmed: the robot does not report its build yet, so this does not prove which image runs." + self._facts(version)
        elif kind == "firmware_update_done":
            verdict = "The update finished and the robot restarted, but it has not confirmed it yet (no validated event)." + self._facts(version) + " The robot does not report its build date, so this does not prove which image runs: wait for the validated event or compare the slot and build with what you sent."
        elif kind == "firmware_update_progress":
            percent = extra.get("percent")
            shown = percent if isinstance(percent, int) and not isinstance(percent, bool) and 0 <= percent <= 100 else 0
            verdict = f"Still downloading {shown} percent: wait, then check again."
        elif kind == "firmware_update_started":
            verdict = "Download started: the robot is fetching the image. Wait, then check again."
        else:
            fresh = isinstance(started_at, (int, float)) and isinstance(at, (int, float)) and self._clock() - started_at < 45
            if kind is None and fresh:
                verdict = "Still downloading: the update was started and the robot has not reported back yet. Wait, then check again."
            elif kind is None:
                verdict = "Not answering: this robot has not reported the update. Check that it is on and connected, then push again."
            else:
                verdict = "Waiting for the robot: it has not reported the update yet. Wait, then check again."
        reason, task = self._crash_line(crash)
        if reason is not None:
            verdict += f" It crashed after the update: {reason} in {task}."
        return verdict

    @staticmethod
    def _facts(version: dict[str, Any] | None) -> str:
        """What the robot itself says about what runs (self.version.get), in one sentence; empty when it did not answer."""
        if not isinstance(version, dict) or not version:
            return " The robot is not answering yet."
        parts = []
        for label, key in (("slot", "slot"), ("image", "image"), ("build", "fw_build"), ("version", "version"), ("restart reason", "reset_reason"), ("uptime", "uptime_s")):
            value = version.get(key)
            if value not in (None, ""):
                parts.append(f"{label} {value}" + (" s" if key == "uptime_s" else ""))
        return " It reports: " + ", ".join(parts) + "." if parts else ""

    @staticmethod
    def _crash_line(crash: dict[str, Any] | None) -> tuple[str | None, str]:
        if not isinstance(crash, dict):
            return None, ""
        reason = crash.get("reason")
        if not isinstance(reason, str) or not reason.strip():
            return None, ""
        task = crash.get("task")
        task = task.strip() if isinstance(task, str) and task.strip() else "an unknown task"
        return reason.strip(), task
