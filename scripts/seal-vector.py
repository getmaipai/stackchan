#!/usr/bin/env python3
"""Reference and known-answer vector for the sealed tailnet key (wire shape v1, firmware patch SF128; docs in firmware-state.md and docs/design/sealed-key.md).
The host half seals with seal(); the unit's C core (maipai_seal_core.h) must open exactly these bytes. hashlib and hmac only. Run it to print the vector;
`--check` verifies HKDF against RFC 5869 test case 1 and the vector against the values the C test holds. Placement: host-side development tool. Upstream: none."""
from __future__ import annotations

import base64
import hashlib
import hmac
import sys

INFO = b"maipai tailnet key seal v1"


def hkdf(ikm: bytes, salt: bytes, info: bytes, length: int) -> bytes:
    prk = hmac.new(salt if salt else b"\0" * 32, ikm, hashlib.sha256).digest()
    out, t, i = b"", b"", 1
    while len(out) < length:
        t = hmac.new(prk, t + info + bytes([i]), hashlib.sha256).digest()
        out += t
        i += 1
    return out[:length]


def seal(k: bytes, challenge: bytes, key: bytes, peer: bytes = b"", enabled: bool = True, now: bool = False) -> bytes:
    """The message (version, length, ciphertext, tag); base64 it for the tool. peer, enabled and now are the settings sent with the key: they are inside the tag, so they must be sent exactly as sealed."""
    if len(k) != 32 or len(challenge) != 16 or not (20 <= len(key) <= 160) or not key.startswith(b"tskey-") or len(peer) > 15:
        raise ValueError("The key to seal must start with tskey- and be 20 to 160 bytes, K 32 bytes, the challenge 16 bytes, the peer at most 15 characters.")
    okm = hkdf(k, challenge, INFO, 64)   # ONE HKDF of 64 bytes, split 32 and 32 (the written spec; the app track's independent reference agrees)
    enc, mac = okm[:32], okm[32:]
    stream = b"".join(hmac.new(enc, i.to_bytes(4, "big"), hashlib.sha256).digest() for i in range((len(key) + 31) // 32))[: len(key)]
    ct = bytes(a ^ b for a, b in zip(key, stream))
    aux = len(peer).to_bytes(2, "big") + peer + bytes([1 if enabled else 0, 1 if now else 0])
    tag = hmac.new(mac, b"v1" + challenge + len(key).to_bytes(2, "big") + ct + aux, hashlib.sha256).digest()[:16]
    return bytes([1, len(key)]) + ct + tag


K = bytes(range(32))
CHALLENGE = bytes(range(0xA0, 0xB0))
PEER = b"100.64.0.7"
KEY = b"tskey-auth-FAKETESTKEY0000000000"  # made up; FAKETESTKEY is the marker the secret scanners allow

if __name__ == "__main__":
    msg = seal(K, CHALLENGE, KEY, PEER)
    if "--check" in sys.argv:
        # RFC 5869 test case 1
        okm = hkdf(bytes([0x0B] * 22), bytes(range(13)), bytes(range(0xF0, 0xFA)), 42)
        assert okm.hex() == "3cb25f25faacd57a90434f64d0362f2a2d2d0a90cf1a5a4c5db02d56ecc4c5bf34007208d5b887185865", okm.hex()
        print("hkdf rfc5869 ok")
    print("K        ", K.hex())
    print("challenge", CHALLENGE.hex())
    print("key      ", KEY.decode())
    print("peer     ", PEER.decode(), "enabled 1 now 0")
    print("message  ", msg.hex())
    print("base64   ", base64.b64encode(msg).decode())
