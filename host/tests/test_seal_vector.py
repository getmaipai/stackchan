"""The sealed tailnet key (patch SF128): the python reference (scripts/seal-vector.py, what the host half builds against) makes the bytes the unit's C test holds, and the shape rules hold."""

from __future__ import annotations

import importlib.util
import re
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]


def _vector():
    spec = importlib.util.spec_from_file_location("seal_vector", ROOT / "scripts" / "seal-vector.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_the_reference_makes_the_bytes_of_the_c_test():
    mod = _vector()
    message = mod.seal(mod.K, mod.CHALLENGE, mod.KEY, mod.PEER)
    source = (ROOT / "host" / "tests" / "firmware" / "seal_core_test.c").read_text()
    held = bytes(int(h, 16) for h in re.findall(r"0x([0-9a-f]{2})", source.split("static const uint8_t MSG[]")[1].split("};")[0]))
    assert held == message


def test_hkdf_matches_rfc_5869_case_1():
    mod = _vector()
    okm = mod.hkdf(bytes([0x0B] * 22), bytes(range(13)), bytes(range(0xF0, 0xFA)), 42)
    assert okm.hex() == "3cb25f25faacd57a90434f64d0362f2a2d2d0a90cf1a5a4c5db02d56ecc4c5bf34007208d5b887185865"


@pytest.mark.parametrize("key", [b"hunter2hunter2hunter2hunter2", b"tskey-short", b"tskey-" + b"a" * 200])
def test_a_key_the_unit_would_refuse_is_not_sealed(key):
    mod = _vector()
    with pytest.raises(ValueError):
        mod.seal(mod.K, mod.CHALLENGE, key)


def test_the_message_has_the_wire_layout():
    mod = _vector()
    message = mod.seal(mod.K, mod.CHALLENGE, mod.KEY, mod.PEER)
    assert message[0] == 1 and message[1] == len(mod.KEY) and len(message) == 2 + len(mod.KEY) + 16
    assert mod.KEY not in message


def test_a_changed_peer_or_switch_gives_a_different_tag():
    mod = _vector()
    base = mod.seal(mod.K, mod.CHALLENGE, mod.KEY, mod.PEER)
    assert mod.seal(mod.K, mod.CHALLENGE, mod.KEY, b"100.64.0.8")[-16:] != base[-16:]
    assert mod.seal(mod.K, mod.CHALLENGE, mod.KEY, mod.PEER, enabled=False)[-16:] != base[-16:]
    assert mod.seal(mod.K, mod.CHALLENGE, mod.KEY, mod.PEER, now=True)[-16:] != base[-16:]
    assert mod.seal(mod.K, mod.CHALLENGE, mod.KEY, mod.PEER)[:-16] == base[:-16]   # only the tag depends on the settings: the ciphertext does not
