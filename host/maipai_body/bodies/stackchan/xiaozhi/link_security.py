"""Encrypted robot link: TLS 1.2 with a pre-shared key (PSK), no certificates.

Design note: docs/design/encrypted-link.md. The unit and the host both hold
the same secret from pairing, so a stranger on the network can neither read the traffic nor pose as
either side. The PSK is derived (HKDF-SHA256) from the pairing secret, never the secret itself.

Nothing here logs, returns or stores a PSK. Logs name a unit by the last five characters of its id.
"""

from __future__ import annotations

import base64
import binascii
import hashlib
import hmac
import json
import logging
import re
import ssl
import time
from collections import OrderedDict
from typing import Any

from .link_exchange import psk_from_key
from .pairing import PairingStore

LOG = logging.getLogger(__name__)

# One place for every port of the encrypted link. Each sits next to its plain port during the
# transition (voice 8765, avatar and camera 8766, photo and notification route 8767).
VOICE_TLS_PORT = 18775
AVATAR_TLS_PORT = 18776
HTTP_TLS_PORT = 8777

# Decision 39: True only when the unit sends a first-frame proof (HMAC of the session id keyed with K) and the host verifies it on the plain link.
# While False, a paired unit on the plain link is authorized by Device-Id and Client-Id alone and scripts/plain-link-proof-check.py fails a real release.
PLAIN_LINK_PROOF = True  # set 2026-12-10 after the bench run on a real unit (docs/plan/release-prep-2026-12-08.md)
MODE_REQUIRED = "required"
MODE_ALLOWED = "allowed"
MODE_OFF = "off"
MODES = (MODE_REQUIRED, MODE_ALLOWED, MODE_OFF)
DEFAULT_MODE = MODE_ALLOWED  # pairing leaves the link plain; `required` only follows the encrypted-link switch (unit confirmed)

# The hello feature a unit sends to say it can speak the encrypted link.
FEATURE_TLS_PSK = "tls_psk"
# The hello feature a unit sends to say it sends the first-frame proof (docs/design/link-proof.md in the firmware track). One constant:
# the hello `features` dict and the list that self.version.get answers with use this same word.
FEATURE_LINK_PROOF = "link_proof"

# Public, fixed, versioned. The firmware and Home use the same bytes.
PSK_SALT = b""  # empty: RFC 5869 then uses a string of 32 zero bytes
PSK_INFO_PREFIX = b"maipai-stackchan-link-psk-v1\x00"
PSK_LENGTH = 32

# The first-frame proof on the plain link (decision 39). Public, fixed, versioned: the unit's C test holds the same bytes.
PROOF_INFO_PREFIX = b"maipai-stackchan-link-proof-v1\x00"
PROOF_MAC_PREFIX = b"mp-link-proof-v1\x00"
PROOF_KEY_LENGTH = 32
PROOF_MAC_LENGTH = 16
PROOF_MAX_FRAME = 512  # a real proof frame is under 200 bytes; anything larger is refused unread
PROOF_TIMEOUT_S = 5.0  # how long after the hello answer the proof may take
PROOF_REFUSAL = "The robot could not prove it holds the pairing key. Pair it again."
NO_PROOF_LINE = "This robot connected without proof of its pairing key. Update its firmware."
DOWNGRADE_LINE = "This robot used to prove its pairing key and now does not (a firmware downgrade or a restore). Press Forget pairing, then pair it again."
_SESSION_ID = re.compile(r"[A-Za-z0-9._-]{16,64}")

# TLS 1.2 only (OpenSSL and the unit's mbedTLS speak PSK in 1.2). Forward secrecy first, then plain PSK.
PSK_CIPHERS = (
    "ECDHE-PSK-CHACHA20-POLY1305:ECDHE-PSK-AES128-CBC-SHA256:"
    "PSK-AES128-GCM-SHA256:PSK-AES256-GCM-SHA384"
)


def hkdf_sha256(ikm: bytes, salt: bytes, info: bytes, length: int) -> bytes:
    """RFC 5869 extract and expand with HMAC-SHA256."""
    prk = hmac.new(salt or b"\x00" * 32, ikm, hashlib.sha256).digest()
    out, block, counter = b"", b"", 1
    while len(out) < length:
        block = hmac.new(prk, block + info + bytes([counter]), hashlib.sha256).digest()
        out += block
        counter += 1
    return out[:length]


def valid_session_id(session_id: object) -> bool:
    """The wire rule for a session id the host issues: 16 to 64 characters of A-Za-z0-9-_. only (the unit sends no proof for any other)."""
    return isinstance(session_id, str) and _SESSION_ID.fullmatch(session_id) is not None


def announces_proof(features: object) -> bool:
    """True when a unit says it sends the proof: `link_proof: true` in the hello features dict, or the word in a features list (self.version.get)."""
    if isinstance(features, dict):
        return features.get(FEATURE_LINK_PROOF) is True
    if isinstance(features, (list, tuple)):
        return FEATURE_LINK_PROOF in features
    return False


def proof_key(key: bytes, device_id: str) -> bytes:
    """kp = HKDF-SHA256(ikm = K, salt = empty, info = "maipai-stackchan-link-proof-v1" 0x00 device_id, L = 32). The id is lower case."""
    return hkdf_sha256(key, b"", PROOF_INFO_PREFIX + normalize_identity(device_id).encode(), PROOF_KEY_LENGTH)


def proof_mac(key: bytes, device_id: str, session_id: str) -> bytes:
    """mac = HMAC-SHA256(kp, "mp-link-proof-v1" 0x00 device_id 0x00 session_id)[:16]."""
    device = normalize_identity(device_id).encode()
    message = PROOF_MAC_PREFIX + device + b"\x00" + session_id.encode()
    return hmac.new(proof_key(key, device_id), message, hashlib.sha256).digest()[:PROOF_MAC_LENGTH]


def normalize_identity(device_id: str) -> str:
    """The PSK identity: the unit's Device-Id (its MAC address), lower case."""
    return device_id.strip().lower()


def token_digest(token: str) -> str:
    """What the host keeps of a device token: SHA-256 of its text, as 64 hex characters.

    The unit computes the same digest from the token it holds, so both sides share the input
    material and the host never needs the token itself."""
    return hashlib.sha256(token.encode()).hexdigest()


def derive_psk(token_sha256_hex: str, device_id: str) -> bytes:
    """PSK = HKDF-SHA256(ikm = SHA-256(token) as 32 raw bytes, salt = empty,
    info = "maipai-stackchan-link-psk-v1" 0x00 identity, L = 32)."""
    ikm = bytes.fromhex(token_sha256_hex)
    info = PSK_INFO_PREFIX + normalize_identity(device_id).encode()
    return hkdf_sha256(ikm, PSK_SALT, info, PSK_LENGTH)


class ReplayGuard:
    """Refuses a session id that is stale or was never issued.

    The host issues one id per connection (in its hello reply). A frame that names any other id,
    including an id from an earlier connection, is refused. A frame with no id is tolerated (older
    units), so only a replayed or wrong id is refused."""

    def __init__(self, remember: int = 256) -> None:
        self._active: dict[str, str] = {}
        self._retired: OrderedDict[str, float] = OrderedDict()
        self._remember = remember

    def issue(self, device_id: str, session_id: str) -> None:
        old = self._active.get(device_id)
        if old is not None:
            self._retired[old] = time.monotonic()
            while len(self._retired) > self._remember:
                self._retired.popitem(last=False)
        self._active[device_id] = session_id

    def release(self, device_id: str, session_id: str) -> None:
        if self._active.get(device_id) == session_id:
            self._active.pop(device_id, None)
            self._retired[session_id] = time.monotonic()
            while len(self._retired) > self._remember:
                self._retired.popitem(last=False)

    def accepts(self, device_id: str, session_id: object) -> bool:
        if session_id is None or session_id == "":
            return True
        if not isinstance(session_id, str):
            return False
        if session_id in self._retired:
            return False
        return self._active.get(device_id) == session_id


class LinkSecurity:
    """Policy, key lookup and state for the encrypted link of every paired unit."""

    def __init__(self, pairing: PairingStore) -> None:
        self.pairing = pairing
        self.replay = ReplayGuard()
        self.require_proof = True  # robot.toml [link] require_proof: false turns the first-frame proof off for a transition
        self._downgrade: set[str] = set()  # units that were refused for dropping the proof after having proven themselves
        self._proof: dict[str, str] = {}  # device id -> "verified" or "missing" for the live plain connection
        self._current: dict[str, bool] = {}  # device id -> the live connection is encrypted
        self._unit_setting: dict[str, bool] = {}  # device id -> the unit's own encrypted-link setting, as its tool last confirmed it
        self._can_encrypt: dict[str, bool] = {}  # device id -> the last hello said it can speak the encrypted link

    # -- keys ----------------------------------------------------------------------------------
    def psk_for_identity(self, identity: str | None) -> bytes:
        """The PSK for a handshake identity, or empty bytes (the handshake then fails)."""
        if not identity:
            return b""
        key = self.pairing.link_key(identity)
        if key:  # paired with the key exchange: no value that crossed the network is an input
            return psk_from_key(key, identity)
        digest = self.pairing.link_material(identity)
        if not digest:
            return b""
        try:
            return derive_psk(digest, identity)
        except ValueError:
            return b""

    def ssl_context(self) -> ssl.SSLContext:
        """A server context for one encrypted listener (TLS 1.2, PSK suites, no certificate)."""
        context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        context.minimum_version = ssl.TLSVersion.TLSv1_2
        context.maximum_version = ssl.TLSVersion.TLSv1_2
        context.set_ciphers(PSK_CIPHERS)
        context.set_psk_server_callback(self.psk_for_identity)
        return context

    # -- policy --------------------------------------------------------------------------------
    def mode(self, device_id: str) -> str:
        return self.pairing.link_mode(device_id) or DEFAULT_MODE

    def refusal(self, device_id: str, encrypted: bool) -> str | None:
        """Plain words for why this connection is refused, or None when it is allowed."""
        mode = self.mode(device_id)
        if not encrypted and mode == MODE_REQUIRED:
            return (
                "This robot must use the encrypted link. Connect to the encrypted port, or set "
                "the link to allowed in Settings, Security."
            )
        if encrypted and mode == MODE_OFF:
            return (
                "The encrypted link is switched off for this robot. Turn it back on in "
                "Settings, Security, or connect to the plain port."
            )
        return None

    def note_connected(self, device_id: str, encrypted: bool) -> None:
        self._current[device_id] = encrypted
        if encrypted:
            self._unit_setting[device_id] = True  # it reached the encrypted port, so the setting is on
            self.pairing.mark_seen_encrypted(device_id)

    def note_disconnected(self, device_id: str) -> None:
        self._current.pop(device_id, None)
        self._proof.pop(device_id, None)

    # -- the first-frame proof (decision 39) ---------------------------------------------------
    def proof_required(self, announced: bool, device_id: str | None = None) -> bool:
        """Must a key-only unit on the plain port send the proof? Yes once the flag is on, and now for a unit that announces it.

        A unit that does not announce it keeps the Device-Id and Client-Id path while PLAIN_LINK_PROOF is False. The config switch
        `require_proof = false` turns every requirement off for a transition."""
        if not self.require_proof:
            return False
        # The downgrade guard: a unit that has proven itself once must always prove itself, even if it stops announcing the feature.
        proven = device_id is not None and self.pairing.link_proven(device_id)
        return PLAIN_LINK_PROOF or announced or proven

    def verify_proof(self, device_id: str, session_id: str, message: object) -> bool:
        """True only for a proof frame whose mac matches K for this device and the session id issued on this connection.

        Anything else is False: too large, binary, not JSON, wrong shape, wrong device, wrong session, wrong or short mac, no key."""
        if not isinstance(message, str) or len(message) > PROOF_MAX_FRAME:
            return False
        try:
            data = json.loads(message)
        except (ValueError, RecursionError):
            return False
        if not isinstance(data, dict) or data.get("type") != "proof":
            return False
        sent_session, sent_device, sent_mac = data.get("session_id"), data.get("device_id"), data.get("mac")
        if not (isinstance(sent_session, str) and isinstance(sent_device, str) and isinstance(sent_mac, str)):
            return False
        if not hmac.compare_digest(sent_session.encode(), session_id.encode()):
            return False
        if normalize_identity(sent_device) != normalize_identity(device_id):
            return False
        try:
            sent = base64.b64decode(sent_mac, validate=True)
        except (binascii.Error, ValueError):
            return False
        if len(sent) != PROOF_MAC_LENGTH:
            return False
        key = self.pairing.link_key(device_id)
        if not key:
            return False
        return hmac.compare_digest(sent, proof_mac(key, device_id, session_id))

    def note_downgrade(self, device_id: str, refused: bool) -> None:
        if refused:
            self._downgrade.add(device_id)
        else:
            self._downgrade.discard(device_id)

    def note_proof(self, device_id: str, state: str | None) -> None:
        """Remember how the live plain connection started: "verified", "missing" (it connected without a proof), or None (not on this path)."""
        if state is None:
            self._proof.pop(device_id, None)
        else:
            self._proof[device_id] = state

    def note_features(self, device_id: str, features: Any) -> None:
        """Remember whether the unit says it can encrypt. This changes no policy: pairing leaves the link plain."""
        if isinstance(features, dict) and FEATURE_TLS_PSK in features:
            self._can_encrypt[device_id] = features.get(FEATURE_TLS_PSK) is True

    def note_unit_encrypted(self, device_id: str, enabled: bool) -> None:
        """The unit answered ok to self.link.set_encrypted: this is now its own setting."""
        self._unit_setting[device_id] = bool(enabled)

    def unit_setting(self, device_id: str) -> str:
        """on, off or unknown: the unit's own encrypted-link setting.

        A live encrypted connection proves on. Otherwise the last answer of the unit's tool counts. The unit has no read
        tool yet, so a unit that was switched on before this host started, and is connected plain, reads unknown."""
        if self._current.get(device_id) is True:
            return "on"
        confirmed = self._unit_setting.get(device_id)
        if confirmed is None:
            return "unknown"
        return "on" if confirmed else "off"

    # -- what the settings page shows ----------------------------------------------------------
    def state(self, device_id: str) -> str:
        """encrypted, plain_allowed, plain or never_seen."""
        mode = self.mode(device_id)
        if mode == MODE_OFF:
            return "plain"
        record = self.pairing.link_record(device_id)
        current = self._current.get(device_id)
        if current is True:
            return "encrypted"
        if record.get("seen_encrypted"):
            return "encrypted" if mode == MODE_REQUIRED else "plain_allowed"
        return "never_seen"

    def view(self, device_id: str) -> dict[str, Any]:
        """JSON for the page. Holds no key material."""
        return {
            "device_id": device_id,
            "mode": self.mode(device_id),
            "modes": list(MODES),
            "state": self.state(device_id),
            "connected": device_id in self._current,
            "connected_encrypted": self._current.get(device_id),
            "unit_encrypted": self.unit_setting(device_id),
            "can_encrypt": self._can_encrypt.get(device_id),
            "proof": self._proof.get(device_id, "unknown") if device_id in self._current else "unknown",
            "proof_line": NO_PROOF_LINE if device_id in self._current and self._proof.get(device_id) == "missing" else "",
            "downgrade_line": DOWNGRADE_LINE if device_id in self._downgrade else "",
            "ports": {"voice": VOICE_TLS_PORT, "avatar": AVATAR_TLS_PORT, "http": HTTP_TLS_PORT},
        }

    def set_mode(self, device_id: str, mode: object) -> dict[str, Any]:
        """Set the host policy. The settings page sets `required` only after the unit confirmed (see settings_page.py)."""
        if mode not in MODES:
            raise ValueError(
                "The link choice must be required, allowed or off. Pick one of the three."
            )
        if not self.pairing.set_link_mode(device_id, str(mode)):
            raise ValueError("This robot is not paired. Pair it first, then choose its link.")
        return self.view(device_id)
