# ruff: noqa: E501
"""Seal a Tailscale key with the pairing key K and send it to the unit (wire shape v1, firmware track).

The unit holds K only when it was paired with this host. A key sealed with K can be opened only by that unit and only once:
every send asks the unit for a fresh 16 byte challenge, and the challenge is mixed into both derived keys.

    okm = HKDF-SHA256(ikm=K, salt=challenge, info="maipai tailnet key seal v1", 64);  enc = okm[0:32];  mac = okm[32:64]
    keystream block i = HMAC-SHA256(enc, be32(i));  ct = key XOR keystream
    tag = HMAC-SHA256(mac, "v1" || challenge || be16(n) || ct || aux)[:16]
    aux = be16(len(peer)) || peer || enabled(1 byte) || now(1 byte)     (peer at most 15 characters, empty when none)
    message = 0x01 || n || ct || tag, sent as standard base64

Rules for this module: the key and K are never logged, stored, returned or put in an exception (an exception carries a short code
and nothing else). The key travels as a ``bytearray`` that is zeroed after the send. Python cannot guarantee that no other copy
of a secret is left in memory (the text the page sent, the immutable ``bytes`` the hash functions return), so zeroing is a best
effort that removes the copies this code controls. The point of the seal is the wire, not the host's memory.
"""

from __future__ import annotations

import base64
import binascii
import hashlib
import hmac
import re
from collections.abc import Callable
from typing import Any

SEAL_INFO = b"maipai tailnet key seal v1"  # amended wire shape v1 (firmware scripts/seal-vector.py): ONE HKDF of 64 bytes, enc = first 32, mac = last 32
PEER_MAX = 15
CHALLENGE_BYTES = 16
KEY_BYTES = 32
_KEY_SHAPE = re.compile(rb"tskey-[A-Za-z0-9_-]{14,154}")  # starts with tskey-, 20 to 160 bytes, letters, numbers, dashes and underscores (as the unit checks)

# The unit's error words (wire shape v1) and the word this module uses for each condition.
_UNIT_CODES = {"not_paired", "locked", "no_challenge", "expired", "bad_seal", "bad_key", "bad_address", "not_compiled"}  # plus "locked_out" below (5 bad seals, then 5 minutes)
# After 5 bad seals the unit refuses until it restarts. The firmware track has not fixed the word yet, so any of these (or
# an error text that says restart and seal) counts.
_LOCKOUT_CODES = {"too_many", "too_many_bad_seals", "too_many_bad_seal", "locked_out", "lockout", "refused_until_restart", "seal_locked"}


class SealRefused(Exception):  # noqa: N818 - reads better at the call site
    """Something stopped the send. ``code`` is one of the unit's words, ``old_firmware``, ``lockout``, ``bad_challenge`` or ``other``.

    ``str()`` is the code. ``detail`` is the unit's own text for ``other`` with the key removed, for a plain message."""

    def __init__(self, code: str, detail: str = "") -> None:
        super().__init__(code)
        self.code = code
        self.detail = detail


def hkdf_sha256(ikm: bytes, salt: bytes, info: bytes, length: int) -> bytes:
    """RFC 5869 extract and expand with SHA-256."""
    if length < 1 or length > 255 * 32:
        raise ValueError("HKDF output length must be 1 to 8160 bytes.")
    prk = hmac.new(salt if salt else bytes(32), ikm, hashlib.sha256).digest()
    out, block, counter = b"", b"", 1
    while len(out) < length:
        block = hmac.new(prk, block + info + bytes([counter]), hashlib.sha256).digest()
        out += block
        counter += 1
    return out[:length]


def _keystream(enc: bytes, n: int) -> bytearray:
    stream = bytearray()
    block = 0
    while len(stream) < n:
        stream += hmac.new(enc, block.to_bytes(4, "big"), hashlib.sha256).digest()
        block += 1
    return stream


def _wipe(buf: bytearray) -> None:
    for i in range(len(buf)):
        buf[i] = 0


def key_ok(key: bytes | bytearray) -> bool:
    return _KEY_SHAPE.fullmatch(bytes(key)) is not None


def _aux(peer: str, enabled: bool, now: bool) -> bytes:
    raw = peer.encode("ascii", "replace")
    return len(raw).to_bytes(2, "big") + raw + bytes([1 if enabled else 0, 1 if now else 0])


def seal(link_key: bytes, challenge: bytes, key: bytes | bytearray, peer: str = "", enabled: bool = True, now: bool = False) -> bytes:
    """The sealed message (version, length, ciphertext, tag). ``peer``, ``enabled`` and ``now`` are inside the tag: send them to the unit exactly as sealed.

    Raises SealRefused("not_paired"), ("bad_challenge"), ("bad_key") or ("bad_address")."""
    if len(link_key) != KEY_BYTES:
        raise SealRefused("not_paired")
    if len(challenge) != CHALLENGE_BYTES:
        raise SealRefused("bad_challenge")
    if not key_ok(key):
        raise SealRefused("bad_key")
    if len(peer) > PEER_MAX or not peer.isascii():
        raise SealRefused("bad_address")
    n = len(key)
    okm = hkdf_sha256(link_key, challenge, SEAL_INFO, 64)
    enc, mac = okm[:32], okm[32:]
    stream = _keystream(enc, n)
    try:
        ct = bytes(a ^ b for a, b in zip(key, stream, strict=False))  # the keystream is a whole number of blocks, at least n bytes
    finally:
        _wipe(stream)
    tag = hmac.new(mac, b"v1" + challenge + n.to_bytes(2, "big") + ct + _aux(peer, enabled, now), hashlib.sha256).digest()[:16]
    return b"\x01" + bytes([n]) + ct + tag


def seal_base64(link_key: bytes, challenge: bytes, key: bytes | bytearray, peer: str = "", enabled: bool = True, now: bool = False) -> str:
    return base64.b64encode(seal(link_key, challenge, key, peer, enabled, now)).decode("ascii")


def unseal(link_key: bytes, challenge: bytes, message: bytes, peer: str = "", enabled: bool = True, now: bool = False) -> bytes | None:
    """What the unit does: the key bytes, or None when the version, length or tag is wrong. Used by the stand-in unit and the tests."""
    if len(link_key) != KEY_BYTES or len(challenge) != CHALLENGE_BYTES or len(message) < 2 + 16 or message[0] != 1:
        return None
    n = message[1]
    if len(message) != 2 + n + 16:
        return None
    ct, tag = message[2 : 2 + n], message[2 + n :]
    okm = hkdf_sha256(link_key, challenge, SEAL_INFO, 64)
    enc, mac = okm[:32], okm[32:]
    want = hmac.new(mac, b"v1" + challenge + n.to_bytes(2, "big") + ct + _aux(peer, enabled, now), hashlib.sha256).digest()[:16]
    if not hmac.compare_digest(tag, want):
        return None
    stream = _keystream(enc, n)
    plain = bytes(a ^ b for a, b in zip(ct, stream, strict=False))
    return plain if key_ok(plain) else None


def _unit_error(reply: dict[str, Any], key: bytearray) -> SealRefused:
    """Map a ``{"ok": false, "error": ...}`` reply to a code. The unit's text is only used for an unknown error, with the key cut out."""
    why = str(reply.get("error", "")).strip()
    word = why.lower()
    if "unknown tool" in word:
        return SealRefused("old_firmware")
    if word in _LOCKOUT_CODES or ("restart" in word and "seal" in word):
        return SealRefused("lockout")
    if word in _UNIT_CODES:
        return SealRefused(word)
    plain = bytes(key)
    if plain and plain in why.encode("utf-8", "replace"):
        why = why.encode("utf-8", "replace").replace(plain, b"the key").decode("utf-8", "replace")
    return SealRefused("other", why[:120])


def send_sealed_key(
    call: Callable[[str, dict[str, object]], dict[str, Any]],
    key: bytearray,
    link_key: bytes,
    *,
    peer: str = "",
    enabled: bool = True,
) -> bool:
    """Ask for a challenge, seal ``key`` with ``link_key``, send it. Returns whether the unit wants a restart.

    ``call(tool, arguments)`` is one tool call to the unit (it may raise BodyLost, which passes through). ``key`` is zeroed before this
    returns, on every path. Raises SealRefused with a code."""
    try:
        if not key_ok(key):  # before the unit is asked for anything, so a typo does not use up a challenge
            raise SealRefused("bad_key")
        if len(peer) > PEER_MAX or not peer.isascii():
            raise SealRefused("bad_address")
        asked = call("self.tailnet.seal_challenge", {})
        if asked.get("ok") is False:
            raise _unit_error(asked, key)
        try:
            challenge = base64.b64decode(str(asked.get("challenge", "")), validate=True)
        except (binascii.Error, ValueError):
            challenge = b""
        if len(challenge) != CHALLENGE_BYTES:
            raise SealRefused("bad_challenge")
        arguments: dict[str, object] = {"sealed": seal_base64(link_key, challenge, key, peer, bool(enabled), False), "enabled": bool(enabled)}
        if peer:
            arguments["peer"] = peer
        sent = call("self.tailnet.set_sealed", arguments)
        arguments.clear()
        if sent.get("ok") is False:
            raise _unit_error(sent, key)
        return sent.get("restart") is True
    finally:
        _wipe(key)
