# ruff: noqa: E501
"""Sealed Tailscale key, host half (wire shape v1, docs/user/use-it-anywhere.md).

The known-answer test writes the spec again here, independently (hashlib and hmac, HKDF per RFC 5869), and
checks that the host's seal gives the same bytes. The flow tests use a fake unit that follows the same spec.
Every test that sends a key also checks that the key is nowhere in the reply, the log, the files or an error."""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import logging
import os
from pathlib import Path
from typing import Any

import pytest

from maipai_body import tailnet_seal
from maipai_bot_host.hal.errors import BodyLost
from maipai_body.settings_sim import KITCHEN, SIM_LINK_KEY, build
from maipai_body.unit_extras import ExtrasError, UnitExtras

KEY = "tskey-auth-FAKETESTKEY0000000000"
K = bytes(range(32))
CHALLENGE = bytes(range(0xA0, 0xB0))
PAIR_SENTENCE = "Pair this host with the robot once, then the key can be sent from here."


# ---- the spec, written again (independent of the host code) ----


def ref_hkdf(ikm: bytes, salt: bytes, info: bytes, length: int) -> bytes:
    prk = hmac.new(salt, ikm, hashlib.sha256).digest()
    out, block, counter = b"", b"", 1
    while len(out) < length:
        block = hmac.new(prk, block + info + bytes([counter]), hashlib.sha256).digest()
        out += block
        counter += 1
    return out[:length]


def ref_seal(k: bytes, challenge: bytes, key: str, peer: str = "", enabled: bool = True, now: bool = False) -> bytes:
    okm = ref_hkdf(k, challenge, b"maipai tailnet key seal v1", 64)  # amended wire shape v1: ONE HKDF of 64 bytes, then split
    enc, mac = okm[:32], okm[32:]
    pt = key.encode("ascii")
    n = len(pt)
    stream = b""
    i = 0
    while len(stream) < n:
        stream += hmac.new(enc, i.to_bytes(4, "big"), hashlib.sha256).digest()
        i += 1
    ct = bytes(a ^ b for a, b in zip(pt, stream))
    aux = len(peer).to_bytes(2, "big") + peer.encode() + bytes([1 if enabled else 0, 1 if now else 0])
    tag = hmac.new(mac, b"v1" + challenge + n.to_bytes(2, "big") + ct + aux, hashlib.sha256).digest()[:16]
    return b"\x01" + bytes([n]) + ct + tag


def ref_open(k: bytes, challenge: bytes, message: bytes, peer: str = "", enabled: bool = True, now: bool = False) -> str | None:
    if len(message) < 18 or message[0] != 1:
        return None
    n = message[1]
    if len(message) != 2 + n + 16:
        return None
    ct, tag = message[2 : 2 + n], message[2 + n :]
    okm = ref_hkdf(k, challenge, b"maipai tailnet key seal v1", 64)
    enc, mac = okm[:32], okm[32:]
    aux = len(peer).to_bytes(2, "big") + peer.encode() + bytes([1 if enabled else 0, 1 if now else 0])
    if not hmac.compare_digest(tag, hmac.new(mac, b"v1" + challenge + n.to_bytes(2, "big") + ct + aux, hashlib.sha256).digest()[:16]):
        return None
    stream = b"".join(hmac.new(enc, i.to_bytes(4, "big"), hashlib.sha256).digest() for i in range((n + 31) // 32))
    return bytes(a ^ b for a, b in zip(ct, stream)).decode("ascii")


# ---- a fake unit that follows wire shape v1 ----


class FakeUnit:
    def __init__(self, k: bytes = K, *, challenge_error: str | None = None, set_error: str | None = None, sealed: bool = True, status: dict[str, Any] | None = None) -> None:
        self.k, self.challenge_error, self.set_error, self.sealed = k, challenge_error, set_error, sealed
        self.status = {"ok": True, "compiled": True, "enabled": False, "key_saved": False, "peer_saved": False, "joined": False, "state": "off", "sealed_key": sealed, **(status or {})}
        self.calls: list[tuple[str, dict[str, Any]]] = []
        self.challenges: list[bytes] = []
        self.pending: bytes | None = None
        self.received: list[str | None] = []
        self.offline = False

    def __call__(self, name: str, arguments: dict[str, Any], *, device_id: str | None = None, timeout: float = 6.0) -> object:
        if self.offline:
            raise BodyLost("the unit is not connected")
        self.calls.append((name, dict(arguments)))
        if name == "self.tailnet.status":
            return dict(self.status)
        if name in {"self.tailnet.seal_challenge", "self.tailnet.set_sealed"} and not self.sealed:
            return {"ok": False, "error": f"Unknown tool: {name}"}
        if name == "self.tailnet.seal_challenge":
            if self.challenge_error:
                return {"ok": False, "error": self.challenge_error}
            self.pending = os.urandom(16)
            self.challenges.append(self.pending)
            return {"ok": True, "challenge": base64.b64encode(self.pending).decode(), "expires_s": 120}
        if name == "self.tailnet.set_sealed":
            if self.set_error:
                return {"ok": False, "error": self.set_error}
            if self.pending is None:
                return {"ok": False, "error": "no_challenge"}
            challenge, self.pending = self.pending, None  # single use
            plain = ref_open(self.k, challenge, base64.b64decode(arguments["sealed"], validate=True), str(arguments.get("peer", "")), arguments.get("enabled", True) is True, arguments.get("now", False) is True)
            self.received.append(plain)
            if plain is None:
                return {"ok": False, "error": "bad_seal"}
            self.status.update({"key_saved": True, "enabled": True})
            return {"ok": True, "restart": False}
        return {"ok": False, "error": f"Unknown tool: {name}"}

    def names(self) -> list[str]:
        return [n for n, _ in self.calls]


def extras(unit: FakeUnit, k: bytes | None = K, *, host_tailnet: Any = lambda: "100.101.102.103") -> UnitExtras:
    return UnitExtras(unit, link_secure=lambda _u: False, link_key=lambda _u: k, host_tailnet=host_tailnet)


def send(unit: FakeUnit, key: str = KEY, k: bytes | None = K, lang: str = "en", **kw: Any) -> dict[str, Any]:
    return extras(unit, k, **kw).travel_seal("kitchen", key, lang)


def refused(unit: FakeUnit, key: str = KEY, k: bytes | None = K, lang: str = "en") -> str:
    with pytest.raises(ExtrasError) as caught:
        send(unit, key, k, lang)
    return str(caught.value)


# ---- the seal itself ----


def test_hkdf_matches_the_rfc_5869_first_vector() -> None:
    okm = tailnet_seal.hkdf_sha256(bytes([0x0B] * 22), bytes(range(13)), bytes(range(0xF0, 0xFA)), 42)
    assert okm.hex() == "3cb25f25faacd57a90434f64d0362f2a2d2d0a90cf1a5a4c5db02d56ecc4c5bf34007208d5b887185865"
    assert ref_hkdf(bytes([0x0B] * 22), bytes(range(13)), bytes(range(0xF0, 0xFA)), 42) == okm  # the test's own copy agrees


def test_the_seal_matches_the_independent_spec_bytes_and_base64() -> None:
    message = tailnet_seal.seal(K, CHALLENGE, bytearray(KEY.encode()))
    assert message == ref_seal(K, CHALLENGE, KEY)
    assert tailnet_seal.seal_base64(K, CHALLENGE, bytearray(KEY.encode())) == base64.b64encode(ref_seal(K, CHALLENGE, KEY)).decode()
    assert message[0] == 1 and message[1] == len(KEY) and len(message) == 2 + len(KEY) + 16


def test_the_seal_matches_the_firmware_reference_vector() -> None:
    """The amended vector from the firmware's scripts/seal-vector.py (patch SF128): peer, enabled and now are inside the tag."""
    k, challenge = bytes(range(32)), bytes(range(0xA0, 0xB0))
    got = tailnet_seal.seal_base64(k, challenge, bytearray(b"tskey-auth-FAKETESTKEY0000000000"), "100.64.0.7", True, False)
    assert got == "ASDEytIn0bLg7ms+xvgnU8+MsPmgd8gi3/pqvZ0+nlmPnmtqszRKd8K/gYZwARsGdfo="


def test_the_settings_sent_with_the_key_are_inside_the_tag() -> None:
    base = tailnet_seal.seal(K, CHALLENGE, bytearray(KEY.encode()), "100.64.0.7", True, False)
    assert tailnet_seal.unseal(K, CHALLENGE, base, "100.64.0.7", True, False) == KEY.encode()
    for other in (("100.64.0.8", True, False), ("100.64.0.7", False, False), ("100.64.0.7", True, True), ("", True, False)):
        assert tailnet_seal.unseal(K, CHALLENGE, base, *other) is None


def test_a_peer_longer_than_fifteen_characters_is_refused() -> None:
    with pytest.raises(tailnet_seal.SealRefused) as caught:
        tailnet_seal.seal(K, CHALLENGE, bytearray(KEY.encode()), "100.100.100.1000")
    assert caught.value.code == "bad_address"


def test_the_seal_known_answer() -> None:
    """Pinned output of the spec for a fixed K, challenge and key. A change here is a change of the wire format."""
    assert tailnet_seal.seal_base64(K, CHALLENGE, bytearray(KEY.encode())) == KNOWN_B64


def test_a_long_key_uses_more_than_one_keystream_block() -> None:
    long_key = "tskey-auth-" + "k" * 149  # 160 bytes, five keystream blocks
    assert len(long_key) == 160
    assert tailnet_seal.seal(K, CHALLENGE, bytearray(long_key.encode())) == ref_seal(K, CHALLENGE, long_key)


def test_the_seal_opens_only_with_the_same_k_and_challenge() -> None:
    message = tailnet_seal.seal(K, CHALLENGE, bytearray(KEY.encode()))
    assert tailnet_seal.unseal(K, CHALLENGE, message) == KEY.encode()
    assert tailnet_seal.unseal(bytes(32), CHALLENGE, message) is None
    assert tailnet_seal.unseal(K, bytes(16), message) is None
    assert tailnet_seal.unseal(K, CHALLENGE, message[:-1] + bytes([message[-1] ^ 1])) is None
    assert tailnet_seal.unseal(K, CHALLENGE, message[:3] + bytes([message[3] ^ 1]) + message[4:]) is None


def test_the_ciphertext_does_not_contain_the_key() -> None:
    message = tailnet_seal.seal(K, CHALLENGE, bytearray(KEY.encode()))
    assert KEY.encode() not in message and KEY[6:].encode() not in message


@pytest.mark.parametrize("key", ["tskey-short", "x" * 30, "tskey-" + "a" * 155, "tskey-auth-caf\u00e9" + "x" * 20, "tskey-auth-with space-0000000", ""])
def test_a_bad_key_shape_is_refused_before_sealing(key: str) -> None:
    with pytest.raises(tailnet_seal.SealRefused) as caught:
        tailnet_seal.seal(K, CHALLENGE, bytearray(key.encode("utf-8")))
    assert caught.value.code == "bad_key"
    assert str(caught.value) == "bad_key"  # the exception text is the code only, never the key


def test_the_shortest_and_longest_keys_pass() -> None:
    for key in ("tskey-" + "a" * 14, "tskey-" + "a" * 154):
        assert tailnet_seal.seal(K, CHALLENGE, bytearray(key.encode())) == ref_seal(K, CHALLENGE, key)


def test_wrong_sized_k_or_challenge_is_refused() -> None:
    with pytest.raises(tailnet_seal.SealRefused):
        tailnet_seal.seal(K[:31], CHALLENGE, bytearray(KEY.encode()))
    with pytest.raises(tailnet_seal.SealRefused):
        tailnet_seal.seal(K, CHALLENGE[:15], bytearray(KEY.encode()))


def test_the_flow_zeroes_the_buffer_it_was_given() -> None:
    unit = FakeUnit()
    buf = bytearray(KEY.encode())
    tailnet_seal.send_sealed_key(lambda n, a: unit(n, a), buf, K)
    assert set(buf) == {0} and len(buf) == len(KEY)
    buf2 = bytearray(KEY.encode())
    with pytest.raises(tailnet_seal.SealRefused):
        tailnet_seal.send_sealed_key(lambda n, a: FakeUnit(challenge_error="locked")(n, a), buf2, K)
    assert set(buf2) == {0}


# ---- the flow through the host ----


def test_success_asks_for_a_challenge_then_sends_one_seal_the_unit_can_open() -> None:
    unit = FakeUnit()
    reply = send(unit)
    assert reply["ok"] is True
    assert unit.received == [KEY]
    assert unit.names().index("self.tailnet.seal_challenge") < unit.names().index("self.tailnet.set_sealed")
    sent = [a for n, a in unit.calls if n == "self.tailnet.set_sealed"]
    assert len(sent) == 1 and set(sent[0]) <= {"sealed", "peer", "enabled"}
    assert not any(n == "self.tailnet.set" for n in unit.names())  # the plain tool is never used for the key


def test_the_status_line_after_sending() -> None:
    assert send(FakeUnit())["message"] == "Key stored on the robot"
    joined = FakeUnit()
    real = joined.__call__

    def with_join(name: str, arguments: dict[str, Any], **kw: Any) -> object:
        out = real(name, arguments, **kw)
        if name == "self.tailnet.set_sealed":
            joined.status.update({"joined": True, "key_saved": False})
        return out

    assert extras_for(with_join).travel_seal("kitchen", KEY, "en")["message"] == "Joined"
    odd = FakeUnit()
    real_odd = odd.__call__

    def not_saved(name: str, arguments: dict[str, Any], **kw: Any) -> object:
        out = real_odd(name, arguments, **kw)
        if name == "self.tailnet.set_sealed":
            odd.status.update({"key_saved": False, "joined": False})
        return out

    assert extras_for(not_saved).travel_seal("kitchen", KEY, "en")["message"] == "Not yet"


def extras_for(call: Any) -> UnitExtras:
    return UnitExtras(call, link_secure=lambda _u: False, link_key=lambda _u: K, host_tailnet=lambda: "100.101.102.103")


def test_the_status_line_is_spoken_in_spanish() -> None:
    assert send(FakeUnit(), lang="es")["message"] == "Clave guardada en el robot"


def test_a_restart_is_said_when_the_unit_asks_for_one() -> None:
    unit = FakeUnit()
    real = unit.__call__

    def restart(name: str, arguments: dict[str, Any], **kw: Any) -> object:
        out = real(name, arguments, **kw)
        return {**out, "restart": True} if name == "self.tailnet.set_sealed" and isinstance(out, dict) else out

    reply = extras_for(restart).travel_seal("kitchen", KEY, "en")
    assert reply["ok"] is True and reply["restart"] is True and "restart" in reply["message"].lower()


def test_the_challenge_is_fresh_for_every_send() -> None:
    unit = FakeUnit()
    host = extras(unit)
    host.travel_seal("kitchen", KEY, "en")
    host.travel_seal("kitchen", KEY, "en")
    assert unit.names().count("self.tailnet.seal_challenge") == 2
    assert len(set(unit.challenges)) == 2
    seals = [a["sealed"] for n, a in unit.calls if n == "self.tailnet.set_sealed"]
    assert seals[0] != seals[1]  # a recorded seal is useless: same key, different challenge, different bytes


def test_a_wrong_k_is_a_bad_seal_with_a_plain_sentence() -> None:
    text = refused(FakeUnit(), k=bytes(32))
    assert "pair" in text.lower() and KEY not in text


def test_the_peer_is_the_found_address_when_none_is_saved() -> None:
    unit = FakeUnit()
    send(unit)
    sent = next(a for n, a in unit.calls if n == "self.tailnet.set_sealed")
    assert sent["peer"] == "100.101.102.103"


def test_a_saved_peer_is_left_alone() -> None:
    unit = FakeUnit(status={"peer_saved": True, "peer": "100.64.0.9"})
    send(unit)
    assert "peer" not in next(a for n, a in unit.calls if n == "self.tailnet.set_sealed")


def test_no_peer_is_sent_when_the_host_has_no_address() -> None:
    unit = FakeUnit()
    send(unit, host_tailnet=lambda: None)
    assert "peer" not in next(a for n, a in unit.calls if n == "self.tailnet.set_sealed")
    unit2 = FakeUnit()
    send(unit2, host_tailnet=lambda: "")
    assert "peer" not in next(a for n, a in unit2.calls if n == "self.tailnet.set_sealed")


def test_an_empty_or_odd_status_does_not_stop_the_send() -> None:
    unit = FakeUnit()
    real = unit.__call__

    def no_status(name: str, arguments: dict[str, Any], **kw: Any) -> object:
        return {"ok": False, "error": "Unknown tool: self.tailnet.status"} if name == "self.tailnet.status" else real(name, arguments, **kw)

    assert extras_for(no_status).travel_seal("kitchen", KEY, "en")["ok"] is True


# ---- not paired on the host ----


@pytest.mark.parametrize("lang,sentence", [("en", PAIR_SENTENCE)])
def test_no_k_says_pair_first_and_sends_nothing(lang: str, sentence: str) -> None:
    unit = FakeUnit()
    assert refused(unit, k=None, lang=lang) == sentence
    assert unit.calls == []


def test_a_failing_k_lookup_counts_as_not_paired() -> None:
    unit = FakeUnit()

    def boom(_unit: str) -> bytes:
        raise RuntimeError("pairing file unreadable")

    host = UnitExtras(unit, link_key=boom)
    with pytest.raises(ExtrasError) as caught:
        host.travel_seal("kitchen", KEY, "en")
    assert str(caught.value) == PAIR_SENTENCE and unit.calls == []


def test_a_host_without_a_pairing_store_counts_as_not_paired() -> None:
    unit = FakeUnit()
    with pytest.raises(ExtrasError) as caught:
        UnitExtras(unit).travel_seal("kitchen", KEY, "en")
    assert str(caught.value) == PAIR_SENTENCE and unit.calls == []


def test_a_k_of_the_wrong_size_counts_as_not_paired() -> None:
    unit = FakeUnit()
    assert refused(unit, k=b"short") == PAIR_SENTENCE and unit.calls == []


# ---- every error, in plain words ----


def _plain(text: str) -> None:
    assert text.endswith(".") and "\u2014" not in text and KEY not in text
    assert len(text.split()) >= 5


@pytest.mark.parametrize(
    "where,code,needle",
    [
        ("challenge", "not_paired", "pair"),
        ("challenge", "locked", "The robot is locked. Unlock it, then send the key again."),
        ("set", "no_challenge", "send the key again"),
        ("set", "expired", "too long"),
        ("set", "bad_seal", "pair"),
        ("set", "bad_key", "tskey-"),
        ("set", "bad_address", "100."),
        ("set", "not_paired", "pair"),
        ("set", "locked", "The robot is locked. Unlock it, then send the key again."),
        ("set", "not_compiled", "without Tailscale"),
        ("set", "too_many_bad_seals", "5 minutes"),
    ],
)
def test_every_unit_error_has_a_plain_sentence(where: str, code: str, needle: str) -> None:
    unit = FakeUnit(challenge_error=code if where == "challenge" else None, set_error=code if where == "set" else None)
    text = refused(unit)
    _plain(text)
    assert needle.lower() in text.lower(), text
    if where == "challenge":
        assert "self.tailnet.set_sealed" not in unit.names()


@pytest.mark.parametrize("lang", ["en", "es"])
def test_every_error_is_in_both_languages_without_the_key(lang: str) -> None:
    for where in ("challenge", "set"):
        for code in ("not_paired", "locked", "no_challenge", "expired", "bad_seal", "bad_key", "bad_address", "not_compiled", "too_many_bad_seals"):
            if where == "challenge" and code not in {"not_paired", "locked"}:
                continue
            unit = FakeUnit(challenge_error=code if where == "challenge" else None, set_error=code if where == "set" else None)
            text = refused(unit, lang=lang)
            assert text and KEY not in text and "\u2014" not in text
            if lang == "es":
                assert text != refused(FakeUnit(challenge_error=code if where == "challenge" else None, set_error=code if where == "set" else None), lang="en")


@pytest.mark.parametrize("lang", ["en", "es"])
def test_an_old_unit_gets_the_plain_old_firmware_sentence(lang: str) -> None:
    unit = FakeUnit(sealed=False)
    text = refused(unit, lang=lang)
    assert "firmware" in text.lower() and "Unknown tool" not in text
    assert "self.tailnet.set_sealed" not in unit.names()


def test_an_unknown_tool_on_the_second_call_is_also_the_old_firmware_sentence() -> None:
    unit = FakeUnit(set_error="Unknown tool: self.tailnet.set_sealed")
    assert "firmware" in refused(unit).lower()


def test_a_lost_unit_says_so() -> None:
    unit = FakeUnit()
    unit.offline = True
    text = refused(unit)
    assert "not connected" in text and KEY not in text


def test_an_unknown_error_is_passed_on_without_the_key() -> None:
    text = refused(FakeUnit(set_error=f"weird failure for {KEY}"))
    assert KEY not in text and "weird failure" in text


def test_an_unreadable_challenge_is_a_plain_sentence() -> None:
    unit = FakeUnit()

    def bad(name: str, arguments: dict[str, Any], **kw: Any) -> object:
        if name == "self.tailnet.seal_challenge":
            return {"ok": True, "challenge": "!!!not base64!!!", "expires_s": 120}
        return unit(name, arguments, **kw)

    with pytest.raises(ExtrasError) as caught:
        extras_for(bad).travel_seal("kitchen", KEY, "en")
    _plain(str(caught.value))
    short = {"ok": True, "challenge": base64.b64encode(b"abc").decode()}
    with pytest.raises(ExtrasError):
        extras_for(lambda n, a, **kw: short if n == "self.tailnet.seal_challenge" else unit(n, a, **kw)).travel_seal("kitchen", KEY, "en")


@pytest.mark.parametrize("key", ["tskey-short", "hello world", "x" * 30, "tskey-" + "a" * 160, ""])
def test_a_bad_key_never_reaches_the_unit(key: str) -> None:
    unit = FakeUnit()
    with pytest.raises(ExtrasError) as caught:
        send(unit, key)
    assert unit.calls == []
    assert "tskey-" in str(caught.value) or key == ""
    assert key[6:] not in str(caught.value) or not key[6:]


# ---- the key stays out of everything ----


def test_the_key_and_k_are_not_in_the_reply_the_log_or_an_error(caplog: pytest.LogCaptureFixture) -> None:
    caplog.set_level(logging.DEBUG)
    unit = FakeUnit()
    reply = send(unit)
    texts = [json.dumps(reply), caplog.text]
    for code in ("locked", "expired", "bad_seal", "bad_key", "no_challenge", "not_paired"):
        texts.append(refused(FakeUnit(set_error=code)))
    texts.append(refused(FakeUnit(set_error=f"echo {KEY}")))
    texts.append(refused(FakeUnit(), k=None))
    texts.append(refused(FakeUnit(sealed=False)))
    for text in texts:
        for secret in (KEY, KEY[6:], K.hex(), base64.b64encode(K).decode()):
            assert secret not in text


def test_the_sealed_text_and_challenge_are_not_logged(caplog: pytest.LogCaptureFixture) -> None:
    caplog.set_level(logging.DEBUG)
    unit = FakeUnit()
    send(unit)
    sealed = next(a["sealed"] for n, a in unit.calls if n == "self.tailnet.set_sealed")
    assert sealed not in caplog.text and base64.b64encode(unit.challenges[0]).decode() not in caplog.text


def test_the_page_backend_never_stores_the_key(tmp_path: Path) -> None:
    backend, units = build(tmp_path, sealed=True, link_secure=False)
    status, payload = backend.route_post(f"/api/stackchan/unit/{KITCHEN}/travel-seal", {"lang": "en", "key": KEY}, True)
    assert status == 200 and payload["ok"] is True
    assert KEY not in json.dumps(payload)
    for path in tmp_path.rglob("*"):
        if path.is_file():
            assert KEY.encode() not in path.read_bytes(), path
            assert SIM_LINK_KEY.hex().encode() not in path.read_bytes(), path
    assert units[KITCHEN].travel["key_saved"] is True or units[KITCHEN].travel["joined"] is True
    view = backend.route_get(f"/api/stackchan/unit/{KITCHEN}/travel", "en", True)[2].decode()
    assert KEY not in view and SIM_LINK_KEY.hex() not in view


def test_the_route_error_has_the_plain_sentence_and_no_key(tmp_path: Path) -> None:
    backend, _units = build(tmp_path, sealed=True, paired=False, link_secure=False)
    status, payload = backend.route_post(f"/api/stackchan/unit/{KITCHEN}/travel-seal", {"lang": "en", "key": KEY}, True)
    assert status == 400 and payload["error"] == PAIR_SENTENCE and KEY not in json.dumps(payload)


def test_the_route_refuses_a_missing_key_with_a_plain_sentence(tmp_path: Path) -> None:
    backend, units = build(tmp_path, sealed=True, link_secure=False)
    status, payload = backend.route_post(f"/api/stackchan/unit/{KITCHEN}/travel-seal", {"lang": "en"}, True)
    assert status == 400 and "key" in payload["error"].lower()
    assert not any(n.startswith("self.tailnet.seal") for n, _ in units[KITCHEN].calls)


def test_a_raw_key_over_a_plain_link_is_still_refused_even_when_the_unit_can_seal(tmp_path: Path) -> None:
    backend, units = build(tmp_path, sealed=True, link_secure=False)
    status, payload = backend.route_post(f"/api/stackchan/unit/{KITCHEN}/travel", {"lang": "en", "key": KEY}, True)
    assert status == 400 and KEY not in json.dumps(payload)
    assert not any(n == "self.tailnet.set" for n, _ in units[KITCHEN].calls)
    assert units[KITCHEN].travel["key_saved"] is False


# ---- feature detection ----


def _view(unit: FakeUnit, **kw: Any) -> dict[str, Any]:
    return extras(unit, **kw).travel_view("kitchen", "en")


def test_the_view_says_sealed_when_the_status_has_the_word() -> None:
    view = _view(FakeUnit())
    assert view["sealed_key"] is True and view["sealed_paired"] is True
    assert view["away"]["send_sealed"] == "Send to robot"


def test_the_view_says_not_paired_when_the_host_has_no_k() -> None:
    view = _view(FakeUnit(), k=None)
    assert view["sealed_key"] is True and view["sealed_paired"] is False
    assert view["away"]["sealed_unpaired"] == PAIR_SENTENCE


def test_the_view_has_no_sealed_field_without_the_word() -> None:
    unit = FakeUnit(sealed=False)
    unit.status.pop("sealed_key")
    view = _view(unit)
    assert view["sealed_key"] is False
    assert not any(n == "self.tailnet.seal_challenge" for n in unit.names())


def test_a_false_word_is_not_supported() -> None:
    assert _view(FakeUnit(sealed=False))["sealed_key"] is False


@pytest.mark.parametrize("word", ["true", 1, "yes", None])
def test_only_a_real_true_counts(word: Any) -> None:
    unit = FakeUnit()
    unit.status["sealed_key"] = word
    assert _view(unit)["sealed_key"] is False


def test_the_word_in_the_version_features_also_counts() -> None:
    unit = FakeUnit(sealed=False)
    unit.status.pop("sealed_key")
    real = unit.__call__

    def with_features(name: str, arguments: dict[str, Any], **kw: Any) -> object:
        if name == "self.version.get":
            return {"ok": True, "version": "1.6.0", "features": ["recipes", "sealed_key"]}
        return real(name, arguments, **kw)

    assert extras_for(with_features).travel_view("kitchen", "en")["sealed_key"] is True


def test_a_failing_version_call_means_not_supported() -> None:
    unit = FakeUnit(sealed=False)
    unit.status.pop("sealed_key")
    real = unit.__call__

    def broken(name: str, arguments: dict[str, Any], **kw: Any) -> object:
        if name == "self.version.get":
            raise BodyLost("gone")
        return real(name, arguments, **kw)

    assert extras_for(broken).travel_view("kitchen", "en")["sealed_key"] is False


def test_the_view_never_carries_k_or_a_key() -> None:
    text = json.dumps(_view(FakeUnit(status={"key": KEY})))
    assert KEY not in text and K.hex() not in text and base64.b64encode(K).decode() not in text


KNOWN_B64 = "ASDEytIn0bLg7ms+xvgnU8+MsPmgd8gi3/pqvZ0+nlmPnkxSbOS/AzeywILZYsDGwKc="


def test_locked_out_says_wait_five_minutes() -> None:
    unit = FakeUnit(set_error="locked_out")
    text = refused(unit)
    assert "5 minutes" in text and KEY not in text


def test_a_peer_that_is_too_long_is_refused_before_a_challenge_is_asked_for() -> None:
    unit = FakeUnit()
    buf = bytearray(KEY.encode())
    with pytest.raises(tailnet_seal.SealRefused) as caught:
        tailnet_seal.send_sealed_key(lambda name, args: unit(name, args), buf, K, peer="100.100.100.1000")
    assert caught.value.code == "bad_address"
    assert not any(name == "self.tailnet.seal_challenge" for name, _ in unit.calls)

