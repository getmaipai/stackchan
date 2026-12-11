# Placement: host only (the per-robot record of the install wizard; no firmware patch)
"""What this computer remembers about each robot it installed, so Rebuild can write the same settings again.

Design: docs/design/install-wizard.md (Per-robot record). Developer notes: docs/dev/install-flash.md.

- ``install-records.json`` (mode 600) holds, per robot id: name, character id, language, brain route name, away on or off, the Wi-Fi network NAMES, the host
  address, the software version and the time. It never holds a Wi-Fi password or a Tailscale key.
- When the owner ticks "Remember my Wi-Fi password on this computer" the password goes to ``install-wifi.json`` (mode 600, the same private-file rule as the
  pairing file and the settings token), never into the records file. Unticking the box or forgetting the robot deletes it. The file does not exist while
  nobody has ticked the box.
"""

from __future__ import annotations

import json
import logging
import os
import re
import secrets
import threading
import time
from collections.abc import Callable
from pathlib import Path
from typing import Any

LOG = logging.getLogger(__name__)

_ID = re.compile(r"^[0-9a-f]{2}(?::[0-9a-f]{2}){5}$")


def valid_id(device_id: Any) -> bool:
    """A robot id in the form the pairing store uses (a MAC address), lower case."""
    return isinstance(device_id, str) and bool(_ID.fullmatch(device_id))


class InstallRecords:
    """The records file and the optional remembered-password file, in the host's data directory."""

    def __init__(self, directory: str | Path, *, clock: Callable[[], float] = time.time) -> None:
        self.directory = Path(directory)
        self.path = self.directory / "install-records.json"
        self.wifi_path = self.directory / "install-wifi.json"
        self._clock = clock
        self._lock = threading.RLock()

    # records

    def save(
        self,
        device_id: str,
        *,
        name: str,
        name_index: int | None,
        character: str,
        lang: str,
        brain: str,
        away: bool,
        ssids: list[str],
        host: str,
        version: str,
        remember_wifi: bool = False,
    ) -> dict[str, Any]:
        record = {
            "device_id": device_id,
            "name": name,
            "name_index": name_index,
            "character": character,
            "lang": lang,
            "brain": brain,
            "away": bool(away),
            "ssids": list(ssids),
            "host": host,
            "version": version,
            "time": int(self._clock()),
            "remember_wifi": bool(remember_wifi),
        }
        with self._lock:
            data = self._read()
            data[device_id] = record
            self._write(self.path, data)
        return dict(record)

    def get(self, device_id: str) -> dict[str, Any] | None:
        with self._lock:
            record = self._read().get(device_id)
        return dict(record) if record else None

    def all(self) -> list[dict[str, Any]]:
        with self._lock:
            records = [dict(r) for r in self._read().values()]
        return sorted(records, key=lambda r: (str(r.get("name", "")).lower(), r["device_id"]))

    def forget(self, device_id: str) -> bool:
        """Remove the record and any remembered Wi-Fi password. True when there was a record."""
        with self._lock:
            data = self._read()
            existed = data.pop(device_id, None) is not None
            if existed:
                self._write(self.path, data)
            self.forget_wifi(device_id)
        return existed

    def set_remember_flag(self, device_id: str, value: bool) -> None:
        with self._lock:
            data = self._read()
            if device_id in data:
                data[device_id]["remember_wifi"] = bool(value)
                self._write(self.path, data)

    # remembered Wi-Fi passwords (only when the owner ticked the box)

    def remember_wifi(self, device_id: str, passwords: tuple[str, ...]) -> None:
        with self._lock:
            data = self._read_wifi()
            data[device_id] = list(passwords)
            self._write(self.wifi_path, data)

    def remembered_wifi(self, device_id: str) -> tuple[str, ...] | None:
        with self._lock:
            value = self._read_wifi().get(device_id)
        return tuple(str(v) for v in value) if isinstance(value, list) and value else None

    def forget_wifi(self, device_id: str) -> None:
        with self._lock:
            data = self._read_wifi()
            if data.pop(device_id, None) is None:
                return
            if data:
                self._write(self.wifi_path, data)
            else:
                self.wifi_path.unlink(missing_ok=True)

    # files

    def _read(self) -> dict[str, dict[str, Any]]:
        data = self._load(self.path)
        return {k: v for k, v in data.items() if isinstance(v, dict)}

    def _read_wifi(self) -> dict[str, Any]:
        return self._load(self.wifi_path)

    @staticmethod
    def _load(path: Path) -> dict[str, Any]:
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except FileNotFoundError:
            return {}
        except (OSError, ValueError):
            LOG.error("The install record file %s could not be read. Move it aside; the robots must be set up again.", path.name)
            return {}
        return data if isinstance(data, dict) else {}

    @staticmethod
    def _write(path: Path, data: dict[str, Any]) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        temp = path.with_name(f"{path.name}.tmp.{os.getpid()}.{secrets.token_hex(6)}")
        fd = os.open(temp, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as handle:
                handle.write(json.dumps(data, sort_keys=True) + "\n")
            temp.chmod(0o600)
            temp.replace(path)
        except BaseException:
            temp.unlink(missing_ok=True)
            raise
