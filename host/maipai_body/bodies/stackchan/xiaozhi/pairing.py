"""Local administrator approval and per-device bearer tokens."""

from __future__ import annotations

import fcntl
import hashlib
import json
import logging
import os
import re
import secrets
import time
from contextlib import contextmanager
from dataclasses import dataclass, field
from pathlib import Path
from threading import RLock
from typing import Any

LOG = logging.getLogger(__name__)
_MAC = re.compile(r"^[0-9a-fA-F]{2}(?::[0-9a-fA-F]{2}){5}$")
_UUID = re.compile(r"^[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}$")
PENDING_LIMIT = 8
PENDING_TTL = 600
ENROLLMENT_LIMIT = 32
PAIR_CODE_TTL = 600
PAIR_CODE_LIMIT = 8
PAIR_CODE_GLOBAL_LIMIT = 40  # failed tries from all non-local addresses together, per window
LOCAL_SOURCES = frozenset({"local", "127.0.0.1", "::1"})
PAIR_CODE_ATTEMPT_LIMIT = 5
PAIR_CODE_WINDOW = 600
EXPECT_TTL = 900  # a robot written over the USB cable is approved without digits for 15 minutes (docs/design/install-wizard.md)


@dataclass(frozen=True)
class PairingRequest:
    device_id: str
    client_id: str
    requested_at: float
    pre_approved: bool = False  # True when ``expect_device`` approved this request: the device is already in the allowlist
    token: str | None = field(default=None, repr=False, compare=False)  # the one-time token, only on a pre-approved request; never stored in plain text


class PairingRequired(PermissionError):
    """Raised when an unapproved device asks to connect."""


class PairingStore:
    """Stores an allowlist and one-way token digests in a local JSON file."""

    def __init__(self, path: str | Path | None = None) -> None:
        self.path = Path(path) if path else None
        self._lock = RLock()
        self._devices: dict[str, dict[str, str | float]] = {}
        self._enrollments: dict[str, dict[str, object]] = {}
        self._pending: dict[tuple[str, str], PairingRequest] = {}
        self._pair_codes: dict[str, dict[str, object]] = {}
        self._expected: dict[str, float] = {}  # device id (lower case) -> expiry: robots just written over the cable
        self._code_attempts: dict[str, list[float]] = {}
        self._file_signature: tuple[int, int] | None = None
        with self._lock:
            with self._file_lock():
                self._refresh()

    @contextmanager
    def _file_lock(self):
        """Serialize read-modify-write across the service and dashboard processes."""
        if self.path is None:
            yield
            return
        self.path.parent.mkdir(parents=True, exist_ok=True)
        lock_path = self.path.with_name(self.path.name + ".lock")
        with lock_path.open("a+") as lock_file:
            fcntl.flock(lock_file.fileno(), fcntl.LOCK_EX)
            try:
                yield
            finally:
                fcntl.flock(lock_file.fileno(), fcntl.LOCK_UN)

    @staticmethod
    def _valid_id(device_id: str) -> bool:
        return bool(_MAC.fullmatch(device_id))

    @staticmethod
    def _valid_client_id(client_id: str) -> bool:
        return bool(_UUID.fullmatch(client_id))

    def authorize(self, device_id: str, client_id: str, token: str | None) -> bool:
        if not self._valid_id(device_id) or not token:
            return False
        with self._lock:
            self._refresh()
            record = self._devices.get(device_id)
            digest = hashlib.sha256(token.encode()).hexdigest()
            if record and record.get("client_pending") is True:
                return self._bind_client(device_id, client_id, digest)
            if not record or record.get("client_id") != client_id:
                return False
            return secrets.compare_digest(str(record.get("token_sha256", "")), digest)

    def _bind_client(self, device_id: str, client_id: str, digest: str) -> bool:
        """A robot written over the USB cable (``adopt_prepaired``) holds its token, but the host never saw its Client-Id (the robot makes that id
        itself). The first connection that presents the right token fixes the Client-Id for good. Call with ``self._lock`` held."""
        if not self._valid_client_id(client_id):
            return False
        with self._file_lock():
            self._refresh()
            record = self._devices.get(device_id)
            if not record or record.get("client_pending") is not True:
                return bool(record and record.get("client_id") == client_id and secrets.compare_digest(str(record.get("token_sha256", "")), digest))
            if not secrets.compare_digest(str(record.get("token_sha256", "")), digest):
                return False
            record["client_id"] = client_id
            record.pop("client_pending", None)
            record["last_seen"] = time.time()
            self._save()
            return True

    def create_pair_code(self, *, now: float | None = None) -> str:
        """Create a displayed six digit code, valid for ten minutes and one device.

        Codes are stored as digests in the pairing file so a code made by the command
        line is redeemable by the running host."""
        now = time.time() if now is None else now
        with self._lock:
            with self._file_lock():
                self._refresh()
                self._prune_codes(now)
                code = f"{secrets.randbelow(1_000_000):06d}"
                self._pair_codes[hashlib.sha256(code.encode()).hexdigest()] = {
                    "expires_at": now + PAIR_CODE_TTL,
                    "used": False,
                }
                while len(self._pair_codes) > PAIR_CODE_LIMIT:
                    oldest = min(
                        self._pair_codes, key=lambda key: float(self._pair_codes[key]["expires_at"])
                    )
                    del self._pair_codes[oldest]
                self._save()
                return code

    def _prune_codes(self, now: float) -> None:
        self._pair_codes = {
            key: record
            for key, record in self._pair_codes.items()
            if isinstance(record, dict)
            and not record.get("used")
            and float(record.get("expires_at", 0)) > now
        }

    def redeem_pair_code(
        self,
        device_id: str,
        client_id: str,
        code: str,
        *,
        source: str = "local",
        now: float | None = None,
    ) -> str | None:
        """Consume a displayed code and return the device's one-time token.

        Tries are limited per source address. A second, slower limit counts failed tries from all
        non-local sources together; this computer's own tries are never held back by it."""
        now = time.time() if now is None else now
        token = self._redeem(device_id, client_id, code, source, now)
        if token is None and source not in LOCAL_SOURCES:
            with self._lock:
                self._code_attempts.setdefault("*", []).append(now)
        return token

    def _redeem(self, device_id: str, client_id: str, code: str, source: str, now: float) -> str | None:
        with self._lock:
            self._refresh()
            attempts = [
                stamp for stamp in self._code_attempts.get(source, [])
                if now - stamp < PAIR_CODE_WINDOW
            ]
            self._code_attempts[source] = attempts
            all_attempts = [
                stamp for stamp in self._code_attempts.get("*", []) if now - stamp < PAIR_CODE_WINDOW
            ]
            self._code_attempts["*"] = all_attempts
            if len(attempts) >= PAIR_CODE_ATTEMPT_LIMIT or (
                source not in LOCAL_SOURCES and len(all_attempts) >= PAIR_CODE_GLOBAL_LIMIT
            ):
                return None
            attempts.append(now)
            digest = hashlib.sha256(code.encode()).hexdigest()
            record = self._pair_codes.get(digest)
            if (
                not self._valid_id(device_id)
                or not self._valid_client_id(client_id)
                or record is None
            ):
                return None
            if record["used"] or float(record["expires_at"]) <= now:
                return None
        with self._lock:
            with self._file_lock():
                self._refresh()
                record = self._pair_codes.get(digest)
                if record is None or record["used"] or float(record["expires_at"]) <= now:
                    return None
                if self._find(device_id) is not None:
                    LOG.warning(
                        "A pairing code was refused for %s: that unit is already paired. "
                        "Run `stackchan forget` first to pair it again.",
                        device_id[-5:],
                    )
                    return None
                record["used"] = True
                self._prune_codes(now)
                token = secrets.token_urlsafe(32)
                self._devices[device_id] = {
                    "client_id": client_id,
                    "token_sha256": hashlib.sha256(token.encode()).hexdigest(),
                    "approved_at": now,
                    "last_seen": now,
                    "link_new": True,
                }
                self._save()
                return token

    # -- encrypted link (link_security.py) ---------------------------------------------------
    def _find(self, device_id: str) -> tuple[str, dict[str, Any]] | None:
        wanted = device_id.strip().lower()
        for key, record in self._devices.items():
            if key.lower() == wanted and isinstance(record, dict):
                return key, record
        return None

    def link_material(self, device_id: str) -> str | None:
        """The pairing material the encrypted-link key is derived from (a digest, never the token)."""
        with self._lock:
            self._refresh()
            found = self._find(device_id)
            digest = found[1].get("token_sha256") if found else None
            return str(digest) if digest else None

    def store_link_key(self, device_id: str, client_id: str, key: bytes) -> None:
        """A unit paired with the key exchange: keep its link key (and no token digest). Pairing leaves the link plain:
        the policy is `allowed` (plain and encrypted both accepted). It becomes `required` only when the person
        switches the encrypted link on and the unit confirms (link_security.py, the settings page)."""
        if len(key) != 32 or not self._valid_id(device_id) or not self._valid_client_id(client_id):
            raise ValueError("A link key is 32 bytes and a unit has a Device-Id and a Client-Id.")
        now = time.time()
        with self._lock:
            with self._file_lock():
                self._refresh()
                found = self._find(device_id)
                name = found[0] if found else device_id.lower()
                record = dict(found[1]) if found else {}
                record.pop("token_sha256", None)
                record.pop("link_chosen", None)
                record.pop("seen_encrypted", None)  # a new key is a new pairing: no history of the old one carries over
                record.pop("link_proven", None)
                record.update({"client_id": client_id, "link_key_hex": key.hex(), "link_encryption": "allowed", "approved_at": now, "last_seen": now})
                self._devices[name] = record
                self._save()

    def link_key(self, device_id: str) -> bytes | None:
        with self._lock:
            self._refresh()
            found = self._find(device_id)
            raw = found[1].get("link_key_hex") if found else None
        try:
            return bytes.fromhex(str(raw)) if raw else None
        except ValueError:
            return None

    def clear_link_key(self, device_id: str) -> bool:
        """Drop only the link key of a unit and keep the rest of its record. True when a key was removed.

        The unit lost its key (a full flash restore or a factory reset erases it, a normal flash does not), so this host's copy proves nothing. The key is never logged."""
        with self._lock:
            with self._file_lock():
                self._refresh()
                found = self._find(device_id)
                if not found or "link_key_hex" not in found[1]:
                    return False
                found[1].pop("link_key_hex", None)
                self._save()
                LOG.info("The link key of unit %s was removed from this computer.", found[0][-5:])
                return True

    def authorize_link(self, device_id: str, client_id: str) -> bool:
        """A unit that paired with the key exchange is authorized by its encrypted link plus its Client-Id (no token)."""
        with self._lock:
            self._refresh()
            found = self._find(device_id)
            if not found or not found[1].get("link_key_hex"):
                return False
            stored = str(found[1].get("client_id", ""))
            if not stored or not client_id:  # two empty ids are equal: an empty Client-Id must never be a credential
                return False
            return secrets.compare_digest(stored, client_id)

    def mark_link_proven(self, device_id: str) -> None:
        """The unit has sent a valid first-frame proof (decision 39). From now on it must always prove itself (the downgrade guard)."""
        with self._lock:
            with self._file_lock():
                self._refresh()
                found = self._find(device_id)
                if not found or found[1].get("link_proven") is True:
                    return
                found[1]["link_proven"] = True
                self._save()

    def link_proven(self, device_id: str) -> bool:
        with self._lock:
            self._refresh()
            found = self._find(device_id)
            return bool(found and found[1].get("link_proven") is True)

    def link_record(self, device_id: str) -> dict[str, Any]:
        """Link fields only: mode, seen_encrypted, new pairing flag. No key material."""
        with self._lock:
            self._refresh()
            found = self._find(device_id)
            if not found:
                return {}
            record = found[1]
            return {
                "link_encryption": self._effective_mode(record),
                "seen_encrypted": bool(record.get("seen_encrypted")),
                "link_new": bool(record.get("link_new")),
            }

    @staticmethod
    def _effective_mode(record: dict[str, Any]) -> Any:
        """The stored policy, except for a record from before pairing left the link plain.

        Older versions stored `required` at pairing without anyone choosing it. Such a record (`required`, no
        `link_chosen` mark, and a unit that has never connected encrypted) is not migrated on disk and is not left
        locking the unit out: it reads as `allowed`. A unit that did connect encrypted keeps `required`, and so does
        any choice made through `set_link_mode`."""
        mode = record.get("link_encryption")
        if mode == "required" and not record.get("link_chosen") and not record.get("seen_encrypted"):
            return "allowed"
        return mode

    def link_mode(self, device_id: str) -> str | None:
        return self.link_record(device_id).get("link_encryption")

    def _update_link(self, device_id: str, change: dict[str, Any]) -> bool:
        with self._lock:
            with self._file_lock():
                self._refresh()
                found = self._find(device_id)
                if not found:
                    return False
                if all(found[1].get(k) == v for k, v in change.items()):
                    return True
                found[1].update(change)
                self._save()
                return True

    def set_link_mode(self, device_id: str, mode: str) -> bool:
        return self._update_link(device_id, {"link_encryption": mode, "link_chosen": True})

    def mark_seen_encrypted(self, device_id: str) -> None:
        self._update_link(device_id, {"seen_encrypted": True})

    def adopt_device(self, device_id: str, client_id: str, token_sha256: str) -> None:
        """Register a unit that Home paired: Home hands over the digest of the device token it issued.

        This is the same secret as the token, not a second one: the host derives the link key from the
        digest exactly as it does for a unit it paired itself."""
        if not self._valid_id(device_id) or not self._valid_client_id(client_id):
            raise ValueError("Device-Id must be a MAC address and Client-Id a UUID. Correct both.")
        if not re.fullmatch(r"[0-9a-f]{64}", token_sha256):
            raise ValueError("The pairing digest must be 64 lower-case hex characters.")
        with self._lock:
            with self._file_lock():
                self._refresh()
                self._devices[device_id] = {
                    "client_id": client_id,
                    "token_sha256": token_sha256,
                    "approved_at": time.time(),
                    "link_new": True,
                }
                self._save()

    def adopt_prepaired(self, device_id: str, key: bytes, token_sha256: str, *, now: float | None = None) -> None:
        """Pre-pair a robot that the installer wrote over the USB cable (docs/design/install-wizard.md, Pre-pairing).

        The installer put the same link key K and a token into the robot's provisioning record. This stores both in ONE record (``store_link_key`` drops the token
        digest and ``adopt_device`` replaces the whole record, so neither can be used for both): K for the first-frame proof and the encrypted link, the token's
        digest for the Bearer check. The link stays plain (policy ``allowed``), as after any pairing. The robot makes its own Client-Id, which the host has not
        seen, so the record starts with ``client_pending``: the first connection that presents the right token fixes the Client-Id (``authorize``)."""
        if len(key) != 32:
            raise ValueError("A link key is 32 bytes. Make it with the host's random number generator, then retry.")
        if not self._valid_id(device_id):
            raise ValueError("The Device-Id must be a MAC address like aa:bb:cc:dd:ee:ff. Read the robot's id again, then retry.")
        if not re.fullmatch(r"[0-9a-f]{64}", token_sha256):
            raise ValueError("The pairing digest must be 64 lower-case hex characters.")
        moment = time.time() if now is None else now
        name = device_id.lower()
        with self._lock:
            with self._file_lock():
                self._refresh()
                for stale in [k for k in self._devices if k.lower() == name]:
                    self._devices.pop(stale, None)
                for stale in [k for k in self._pending if k[0].lower() == name]:
                    self._pending.pop(stale, None)
                self._expected.pop(name, None)
                self._devices[name] = {
                    "client_id": "",
                    "client_pending": True,
                    "token_sha256": token_sha256,
                    "link_key_hex": key.hex(),
                    "link_encryption": "allowed",
                    "link_new": True,
                    "pre_paired": True,
                    "approved_at": moment,
                    "last_seen": moment,
                }
                self._save()

    def begin_provisional(self, device_id: str, key: bytes, token_sha256: str, *, now: float | None = None) -> dict[str, Any] | None:
        """Store the pre-pairing record BEFORE the robot is flashed, so the robot's very first connection (a few seconds after it boots) already finds it.

        The record is marked ``provisional``. Returns the record it replaced (or None) so a failed or canceled install can put it back with
        ``end_provisional``. Nothing here is a credential until the flash has been written: the key and the token only exist in this one job."""
        with self._lock:
            with self._file_lock():
                self._refresh()
                previous = self._devices.get(device_id.lower())
                previous = dict(previous) if previous else None
        self.adopt_prepaired(device_id, key, token_sha256, now=now)
        with self._lock:
            with self._file_lock():
                self._refresh()
                record = self._devices.get(device_id.lower())
                if record is not None:
                    record["provisional"] = True
                    self._save()
        return previous

    def end_provisional(self, device_id: str, *, keep: bool, previous: dict[str, Any] | None = None) -> None:
        """The install is over. ``keep``: the record becomes final. Otherwise it is removed and the record it replaced comes back."""
        name = device_id.lower()
        with self._lock:
            with self._file_lock():
                self._refresh()
                record = self._devices.get(name)
                if record is None or record.get("provisional") is not True:
                    return
                if keep:
                    record.pop("provisional", None)
                else:
                    self._devices.pop(name, None)
                    if previous is not None:
                        self._devices[name] = previous
                self._save()

    def reject_reason(self, device_id: str, client_id: str, token: str | None) -> str:
        """Why a connection was not accepted, in one plain phrase for the log (never a secret): unknown device id, token missing, token mismatch, client id mismatch, not approved."""
        with self._lock:
            self._refresh()
            record = self._devices.get(device_id)
            if record is None:
                return "unknown device id (this computer has no pairing record for it)"
            if not token:
                return "no Bearer token was sent"
            if not secrets.compare_digest(str(record.get("token_sha256", "")), hashlib.sha256(token.encode()).hexdigest()):
                return "token mismatch" + (" (provisional record)" if record.get("provisional") else "")
            if record.get("client_pending") is not True and record.get("client_id") != client_id:
                return "client id mismatch"
            return "not approved"

    def paired_devices(self) -> dict[str, dict[str, str | float]]:
        with self._lock:
            self._refresh()
            return {device_id: dict(record) for device_id, record in self._devices.items()}

    def issue_enrollment(self, ttl: int = 86400) -> tuple[str, str]:
        if ttl <= 0:
            raise ValueError("Enrollment lifetime must be positive.")
        code_id, code = secrets.token_hex(8), secrets.token_urlsafe(24)
        with self._lock:
            with self._file_lock():
                self._refresh()
                live = sum(
                    not enrollment.get("spent")
                    and float(enrollment.get("expires_at", 0)) > time.time()
                    for enrollment in self._enrollments.values()
                )
                if live >= ENROLLMENT_LIMIT:
                    raise RuntimeError(
                        "Too many unfinished installs. Cancel an unfinished install and retry."
                    )
                self._enrollments[code_id] = {
                    "code_sha256": hashlib.sha256(code.encode()).hexdigest(),
                    "expires_at": time.time() + ttl,
                    "bound_device": None,
                    "bound_client": None,
                    "spent": False,
                }
                self._save()
        return code_id, code

    def redeem_enrollment(self, device_id: str, client_id: str, code: str | None) -> str | None:
        if not self._valid_id(device_id) or not self._valid_client_id(client_id) or not code:
            return None
        digest = hashlib.sha256(code.encode()).hexdigest()
        with self._lock:
            with self._file_lock():
                self._refresh()
                now = time.time()
                for code_id, enrollment in self._enrollments.items():
                    if enrollment.get("spent") or float(enrollment.get("expires_at", 0)) <= now:
                        continue
                    if not secrets.compare_digest(str(enrollment.get("code_sha256", "")), digest):
                        continue
                    bound = enrollment.get("bound_device")
                    if bound is not None and (
                        bound != device_id or enrollment.get("bound_client") != client_id
                    ):
                        return None
                    existing = self._devices.get(device_id)
                    if existing is not None and existing.get("enrollment_id") != code_id:
                        return None
                    enrollment["bound_device"] = device_id
                    enrollment["bound_client"] = client_id
                    token = secrets.token_urlsafe(32)
                    self._devices[device_id] = {
                        "client_id": client_id,
                        "token_sha256": hashlib.sha256(token.encode()).hexdigest(),
                        "approved_at": now,
                        "enrollment_id": code_id,
                        "link_new": True,
                    }
                    self._save()
                    return token
        return None

    def revoke_enrollment(self, code_id: str) -> bool:
        with self._lock:
            with self._file_lock():
                self._refresh()
                enrollment = self._enrollments.pop(code_id, None)
                if enrollment and enrollment.get("bound_device"):
                    device_id = str(enrollment["bound_device"])
                    device = self._devices.get(device_id)
                    if device and device.get("enrollment_id") == code_id:
                        self._devices.pop(device_id, None)
                self._save()
                return enrollment is not None

    def enrollment(self, code_id: str) -> dict[str, object] | None:
        with self._lock:
            self._refresh()
            record = self._enrollments.get(code_id)
            return dict(record) if record else None

    def spend_enrollment(self, device_id: str) -> None:
        with self._lock:
            with self._file_lock():
                self._refresh()
                device = self._devices.get(device_id)
                enrollment_id = device.get("enrollment_id") if device else None
                record = self._enrollments.get(str(enrollment_id))
                if record is not None and not record.get("spent"):
                    record["spent"] = True
                    self._save()

    @staticmethod
    def _pending_key(device_id: str, client_id: str) -> tuple[str, str]:
        return device_id, client_id

    def recognizes_device(self, device_id: str, client_id: str) -> bool:
        """Whether this identity has an approved or pending pairing record."""
        with self._lock:
            self._refresh()
            self._expire_pending()
            record = self._devices.get(device_id)
            return (record is not None and record.get("client_id") == client_id) or (
                self._pending_key(device_id, client_id) in self._pending
            )

    def request(self, device_id: str, client_id: str) -> PairingRequest:
        if not self._valid_id(device_id) or not self._valid_client_id(client_id):
            raise ValueError(
                "Device-Id must be a MAC address and Client-Id must be a UUID. Correct both "
                "headers and reconnect."
            )
        with self._lock:
            with self._file_lock():
                self._refresh()
                self._expire_pending()
                if self._take_expected(device_id, time.time()):
                    token = secrets.token_urlsafe(32)
                    for stale in [k for k in self._pending if k[0] == device_id]:
                        self._pending.pop(stale, None)
                    now = time.time()
                    self._devices[device_id] = {
                        "client_id": client_id,
                        "token_sha256": hashlib.sha256(token.encode()).hexdigest(),
                        "approved_at": now,
                        "link_new": True,
                        "pre_approved": True,
                    }
                    self._save()
                    return PairingRequest(
                        device_id=device_id, client_id=client_id, requested_at=now, pre_approved=True, token=token
                    )
                req = PairingRequest(
                    device_id=device_id, client_id=client_id, requested_at=time.time()
                )
                key = self._pending_key(device_id, client_id)
                if key not in self._pending and len(self._pending) >= PENDING_LIMIT:
                    raise ValueError(
                        "The pending pairing list is full. Approve or remove a pending device, "
                        "then reconnect."
                    )
                self._pending[key] = req
                self._save()
                return req

    def approve(self, device_id: str, client_id: str) -> str:
        """Approve a pending device and return its one-time token."""
        with self._lock:
            with self._file_lock():
                self._refresh()
                self._expire_pending()
                req = self._pending.pop(self._pending_key(device_id, client_id), None)
                if req is None:
                    raise KeyError(
                        "No pending request matches this Device-Id and Client-Id. Copy both values "
                        "from the pending list, then approve again."
                    )
                self._expected.pop(device_id.lower(), None)
                token = secrets.token_urlsafe(32)
                self._devices[device_id] = {
                    "client_id": req.client_id,
                    "token_sha256": hashlib.sha256(token.encode()).hexdigest(),
                    "approved_at": time.time(),
                    "link_new": True,
                }
                self._save()
                return token

    def expect_device(self, device_id: str, ttl: float = EXPECT_TTL, *, now: float | None = None) -> None:
        """Approve the first pairing request from ``device_id`` within ``ttl`` seconds, with no six digits.

        The installer calls this after it wrote the robot over the USB cable: the cable is the proof the person holds the robot. The approval is for this
        one device id, is used once and then gone, and expires. Another device id is never approved by it."""
        if not self._valid_id(device_id):
            raise ValueError("The Device-Id must be a MAC address like aa:bb:cc:dd:ee:ff. Read the robot's id again, then retry.")
        if not ttl or ttl <= 0:
            raise ValueError("The approval window must be a positive number of seconds. Use 900 for 15 minutes.")
        now = time.time() if now is None else now
        with self._lock:
            with self._file_lock():
                self._refresh()
                self._prune_expected(now)
                self._expected[device_id.lower()] = now + ttl
                self._save()

    def cancel_expected(self, device_id: str) -> None:
        with self._lock:
            with self._file_lock():
                self._refresh()
                if self._expected.pop(device_id.lower(), None) is not None:
                    self._save()

    def expecting(self, device_id: str) -> bool:
        """Whether ``device_id`` has a live pre-approval (it does not use it up)."""
        with self._lock:
            self._refresh()
            return self._expected.get(device_id.lower(), 0.0) > time.time()

    def _take_expected(self, device_id: str, now: float) -> bool:
        """Use up the pre-approval for ``device_id`` when it is live. Call inside the file lock, after ``_refresh``; the caller saves."""
        self._prune_expected(now)
        return self._expected.pop(device_id.lower(), None) is not None

    def _prune_expected(self, now: float) -> None:
        self._expected = {key: until for key, until in self._expected.items() if until > now}

    def approve_to_file(self, device_id: str, client_id: str) -> Path:
        """Approve a device and place its one-time token in a private local file."""
        token = self.approve(device_id, client_id)
        base = self.path.parent if self.path else Path.home() / ".local/share/maipai-bot"
        directory = base / "stackchan-tokens"
        path = directory / f"{secrets.token_hex(12)}.token"
        try:
            directory.mkdir(parents=True, exist_ok=True, mode=0o700)
            directory.chmod(0o700)
            fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
            with os.fdopen(fd, "w", encoding="utf-8") as token_file:
                token_file.write(token)
                token_file.write("\n")
        except OSError:
            self.revoke(device_id)
            raise
        return path

    def revoke(self, device_id: str) -> bool:
        with self._lock:
            with self._file_lock():
                self._refresh()
                removed = self._devices.pop(device_id, None) is not None
                for key in [key for key in self._pending if key[0] == device_id]:
                    self._pending.pop(key, None)
                self._save()
                return removed

    def pending(self) -> tuple[PairingRequest, ...]:
        with self._lock:
            self._refresh()
            self._expire_pending()
            return tuple(self._pending.values())

    def allowed_device_ids(self) -> frozenset[str]:
        with self._lock:
            self._refresh()
            return frozenset(self._devices)

    def _expire_pending(self) -> None:
        now = time.time()
        expired = [
            key
            for key, request in self._pending.items()
            if now - request.requested_at > PENDING_TTL
        ]
        for key in expired:
            self._pending.pop(key, None)

    def _refresh(self) -> None:
        if self.path is None:
            return
        try:
            stat = self.path.stat()
        except FileNotFoundError:
            signature = None
        else:
            signature = (stat.st_mtime_ns, stat.st_size)
        if signature == self._file_signature:
            return
        if signature is None:
            self._devices = {}
            self._enrollments = {}
            self._pending = {}
            self._pair_codes = {}
            self._expected = {}
            self._file_signature = None
            return
        try:
            raw = json.loads(self.path.read_text(encoding="utf-8"))
            devices = raw.get("devices", {})
            enrollments = raw.get("enrollments", {})
            pending = {
                self._pending_key(request["device_id"], request["client_id"]): PairingRequest(
                    device_id=request["device_id"],
                    client_id=request["client_id"],
                    requested_at=float(request["requested_at"]),
                )
                for request in raw.get("pending", {}).values()
            }
            if (
                not isinstance(devices, dict)
                or not isinstance(pending, dict)
                or not isinstance(enrollments, dict)
            ):
                raise TypeError("pairing data must contain device, enrollment and pending objects")
        except (json.JSONDecodeError, KeyError, TypeError, ValueError, OSError) as exc:
            LOG.error(
                "Pairing file %s is corrupt (%s). Move it aside and reapprove devices.",
                self.path,
                type(exc).__name__,
            )
            self._devices = {}
            self._enrollments = {}
            self._pending = {}
            self._file_signature = signature
            return
        self._devices = devices
        self._enrollments = enrollments
        codes = raw.get("pair_codes", {})
        self._pair_codes = codes if isinstance(codes, dict) else {}
        expected = raw.get("expected", {})
        self._expected = {
            str(key): float(until) for key, until in expected.items() if isinstance(until, (int, float))
        } if isinstance(expected, dict) else {}
        self._prune_enrollments()
        self._pending = pending
        self._expire_pending()
        self._file_signature = signature

    def _save(self) -> None:
        if self.path is None:
            return
        self._prune_enrollments()
        self.path.parent.mkdir(parents=True, exist_ok=True)
        temp = self.path.with_name(f"{self.path.name}.tmp.{os.getpid()}.{secrets.token_hex(6)}")
        data = {
            "devices": self._devices,
            "enrollments": self._enrollments,
            "pair_codes": self._pair_codes,
            "expected": self._expected,
            "pending": {
                f"{request.device_id}|{request.client_id}": {
                    "device_id": request.device_id,
                    "client_id": request.client_id,
                    "requested_at": request.requested_at,
                }
                for device_id, request in self._pending.items()
            },
        }
        fd = os.open(temp, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        with os.fdopen(fd, "w", encoding="utf-8") as pairing_file:
            pairing_file.write(json.dumps(data, sort_keys=True) + "\n")
        temp.chmod(0o600)
        temp.replace(self.path)
        stat = self.path.stat()
        self._file_signature = (stat.st_mtime_ns, stat.st_size)

    def _prune_enrollments(self) -> None:
        now = time.time()
        referenced = {
            str(device.get("enrollment_id"))
            for device in self._devices.values()
            if isinstance(device, dict) and device.get("enrollment_id") is not None
        }
        kept = {}
        for code_id, enrollment in self._enrollments.items():
            if not isinstance(enrollment, dict):
                continue
            try:
                expires_at = float(enrollment.get("expires_at", 0))
            except (TypeError, ValueError):
                continue
            if expires_at <= now and enrollment.get("bound_device") is None:
                continue
            if enrollment.get("spent") and code_id not in referenced:
                continue
            kept[code_id] = enrollment
        self._enrollments = kept


def default_pairing_path() -> Path:
    """Return the local file shared by the service and dashboard process."""
    data_dir = Path(
        os.environ.get("MAIPAI_BOT_DATA_DIR") or Path.home() / ".local/share/maipai-bot"
    )
    return data_dir / "stackchan-pairing.json"
