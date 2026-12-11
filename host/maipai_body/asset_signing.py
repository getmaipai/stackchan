# ruff: noqa: E501
# Placement: host (verifies and explains signed assets; the robot checks the signature itself)
"""Signing helpers for signed assets: ``verify_pair`` (Ed25519 over the 128 byte header, which holds the SHA-256 of the body) and ``plain_refusal``.

The robot refuses an asset without a signature it can check with the key built into its software (``CONFIG_STACKCHAN_UPDATE_PUBKEY``), the same key that vouches for
updates. A DEV TEST release signs with the dev key (``scripts/sign-kit-assets.py``), and the robot trusts that only when its build carries the dev public key.
``plain_refusal`` says in plain words when the robot refuses. Face kit packs are the only assets the host signs (kit_assets.py).
"""

from __future__ import annotations

import hashlib
import re

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey, Ed25519PublicKey
from cryptography.hazmat.primitives.serialization import load_pem_private_key, load_pem_public_key  # noqa: F401  (kit_assets reuses them)

from maipai_body.asset_transport import HEADER_LEN

SIG_LEN = 64


def verify_pair(header: bytes, body: bytes, sig: bytes, public_pem: bytes) -> bool:
    """What the robot does with an asset: the header is 128 bytes, its hash is the body's, and the signature is the key's over the header."""
    if len(header) != HEADER_LEN or len(sig) != SIG_LEN or header[16:48] != hashlib.sha256(body).digest():
        return False
    key = load_pem_public_key(public_pem)
    if not isinstance(key, Ed25519PublicKey):
        return False
    try:
        key.verify(sig, header)
    except InvalidSignature:
        return False
    return True


_SIGNATURE_WORDS = re.compile(r"signature|\.sig\b|\.mah|not signed|untrusted|trusted key", re.I)


def plain_refusal(name: str, message: str) -> str | None:
    """The sentence for a refusal that is about the signature, without the file names. None when the refusal is about something else."""
    if _SIGNATURE_WORDS.search(message or ""):
        return (f"The robot will not accept the {name} look yet, because its software cannot check that the look is genuine. "
                "Pick Big eyes for now, or update the robot's software, then try again.")
    return None
