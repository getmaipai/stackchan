#!/usr/bin/env python3
"""Reference and known-answer vector for the first-frame link proof (pairing trust B, firmware patch SF130; wire shape in firmware-state.md and docs/design/link-proof.md).
The host verifies with proof_mac(); the unit's C core (maipai_linkproof_core.h) must make exactly these bytes. hashlib and hmac only.
Placement: host-side development tool. Upstream: none."""
from __future__ import annotations

import base64
import hashlib
import hmac
import sys

INFO = b"maipai-stackchan-link-proof-v1"
LABEL = b"mp-link-proof-v1"


def hkdf32(ikm: bytes, salt: bytes, info: bytes) -> bytes:
    prk = hmac.new(salt if salt else b"\0" * 32, ikm, hashlib.sha256).digest()
    return hmac.new(prk, info + b"\x01", hashlib.sha256).digest()


def proof_key(k: bytes, device_id: str) -> bytes:
    return hkdf32(k, b"", INFO + b"\x00" + device_id.encode())


SESSION_CHARS = set("ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789-_.")


def session_ok(session_id: str) -> bool:
    """What the unit takes as a session id: 16 to 64 characters of A-Z a-z 0-9 - _ . (it goes into a JSON string as it is)."""
    return 16 <= len(session_id) <= 64 and set(session_id) <= SESSION_CHARS


def proof_mac(k: bytes, device_id: str, session_id: str) -> bytes:
    """The 16 byte proof for one connection: HMAC(kp, label || 0 || device_id || 0 || session_id)[:16]."""
    if not session_ok(session_id):
        raise ValueError("The session id must be 16 to 64 characters of letters, digits, - _ and .")
    kp = proof_key(k, device_id)
    return hmac.new(kp, LABEL + b"\x00" + device_id.encode() + b"\x00" + session_id.encode(), hashlib.sha256).digest()[:16]


def verify(k: bytes, device_id: str, session_id: str, mac_b64: str) -> bool:
    try:
        got = base64.b64decode(mac_b64, validate=True)
    except Exception:
        return False
    return hmac.compare_digest(got, proof_mac(k, device_id, session_id))


K = bytes(range(32))
DEVICE_ID = "02:00:5e:00:53:01"
SESSION_ID = "0123456789abcdef0123456789abcdef"

if __name__ == "__main__":
    if "--check" in sys.argv:
        # RFC 5869 case 1 with one block of output (the first 32 bytes)
        prk = hmac.new(bytes(range(13)), bytes([0x0B] * 22), hashlib.sha256).digest()
        okm = hmac.new(prk, bytes(range(0xF0, 0xFA)) + b"\x01", hashlib.sha256).digest()
        assert okm.hex().startswith("3cb25f25faacd57a90434f64d0362f2a2d2d0a90cf1a5a4c5db02d56ecc4c5b"), okm.hex()
        print("hkdf one block ok")
    print("K          ", K.hex())
    print("device_id  ", DEVICE_ID)
    print("session_id ", SESSION_ID)
    print("kp         ", proof_key(K, DEVICE_ID).hex())
    print("mac hex    ", proof_mac(K, DEVICE_ID, SESSION_ID).hex(), "(for reading only: NOT on the wire)")
    print("mac wire   ", base64.b64encode(proof_mac(K, DEVICE_ID, SESSION_ID)).decode(), "(standard base64 with padding of the 16 bytes: this is the \"mac\" field)")
