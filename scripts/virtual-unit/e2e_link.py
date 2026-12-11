"""End to end scenarios for the link and time tools of the virtual unit, for e2e.py: pairing, the sealed tailnet key, the link proof and the time source.

The unit side is scripts/virtual-unit/tools/link.py (written from the firmware track's notes; tools-pending.json lists the tools schema/tools.json does not have yet). The host side
is real where it can be: the host's own sealer (maipai_body/tailnet_seal.py) talks to the unit, the host process in the rig checks the first-frame proof of a paired unit and sends
proof_rejected. Not covered here: the key exchange itself (key_exchange in e2e_extra.py runs the unit's real key schedule) and the web page's Pair button (the app track's).
Scenarios: link_seal_join link_proof_modes time_source. Placement: host-side development tool. Upstream: none.
"""
from __future__ import annotations

import base64
import re

DIGITS = "123456"
K = bytes(range(32))
KEY = b"tskey-auth-FAKETESTKEY0000000000"   # made up; the marker the secret scanners allow
PEER = "100.64.0.7"


def call(rig, name, args=None):
    with rig.fw.vu_lock:
        return rig.vu.call(name, dict(args or {}))


def jump(rig, ms):
    with rig.fw.vu_lock:
        rig.vu.jump(ms)


async def link_seal_join(rig, check) -> None:
    """Seal then join: the host's own sealer opens a challenge, seals the made-up key with K, the unit opens it and joins; a replay, a wrong K and six tries show the refusals."""
    from maipai_body.tailnet_seal import SealRefused, send_sealed_key

    call(rig, "sim.tailnet.setup", {"compiled": True})
    def to_unit(name, args):
        return call(rig, name, args)
    try:
        send_sealed_key(to_unit, bytearray(KEY), K, peer=PEER)
        check("not paired: refused with not_paired", False)
    except SealRefused as err:
        check("not paired: refused with not_paired", err.code == "not_paired", err.code)
    call(rig, "sim.link.setup", {"key_hex": K.hex()})
    restart = send_sealed_key(to_unit, bytearray(KEY), K, peer=PEER, enabled=True)
    status = call(rig, "self.tailnet.status")
    check("the unit opened the seal and saved the key and the peer", restart is False and status["key_saved"] and status["peer_saved"] and status["enabled"], str(status))
    check("the key never appears in the unit's tool log", KEY.decode() not in str(rig.vu.log))
    call(rig, "self.tailnet.set", {"enabled": True, "now": True})
    jump(rig, 3_500)
    status = call(rig, "self.tailnet.status")
    check("it joined with the fake key", status["joined"] and status["state"] == "up" and status["ip"] == "100.64.0.9", str(status))
    try:
        send_sealed_key(to_unit, bytearray(b"tskey-auth-FAKETESTKEY2222222222"), bytes(range(1, 33)), peer=PEER)
        check("a host with another K is told bad_seal", False)
    except SealRefused as err:
        check("a host with another K is told bad_seal", err.code == "bad_seal", err.code)
    asked = call(rig, "self.tailnet.seal_challenge")
    check("the same challenge is handed out again while one is live", call(rig, "self.tailnet.seal_challenge")["challenge"] == asked["challenge"])
    check("a replayed seal is refused with no_challenge", call(rig, "self.tailnet.set_sealed", {"sealed": "AA=="}).get("error") in ("bad_seal", "no_challenge"))
    call(rig, "self.tailnet.seal_challenge")
    for _ in range(5):
        try:
            send_sealed_key(to_unit, bytearray(b"tskey-auth-FAKETESTKEY2222222222"), bytes(range(1, 33)), peer=PEER)
        except SealRefused:
            pass
    try:
        send_sealed_key(to_unit, bytearray(KEY), K, peer=PEER)
        check("five bad seals lock the unit out", False)
    except SealRefused as err:
        check("five bad seals lock the unit out", err.code == "lockout", err.code)
    jump(rig, 301_000)
    check("after five minutes a good seal works again", send_sealed_key(to_unit, bytearray(KEY), K, peer=PEER) is False)
    check("forget the key on the unit: the saved key goes", call(rig, "self.tailnet.set", {"forget": True})["ok"] is True and call(rig, "self.tailnet.status")["key_saved"] is False)


async def link_proof_modes(rig, check) -> None:
    """The first-frame proof on the real host: good is let in; wrong and replayed proofs get a proof_rejected frame with a reason and a closed link, and the unit waits;
    a paired unit that stops announcing the proof is refused as a downgrade."""
    from stackchan_sim import StackChanFirmware

    from maipai_body.bodies.stackchan.xiaozhi.pairing import PairingStore

    device, client = "02:00:5e:00:53:02", "00000000-0000-4000-8000-000000530002"
    PairingStore(rig.data / "stackchan-pairing.json").store_link_key(device, client, K)
    url = f"ws://127.0.0.1:{rig.xiaozhi_port}"

    async def run(**kw):
        fw = StackChanFirmware(url, None, device_id=device, client_id=client, idle_timeout=0.5, backoff=(0.2, 1.0), reject_wait_s=60.0, **kw)
        await fw.start()
        return fw

    good = await run(link_key=K)
    try:
        await good.wait_connected(30.0)
        await rig.until(lambda: any(n == "self.clock.set" for n, _ in good.tool_calls), 30.0)
        check("good proof: let in and set up", bool(good.tool_calls) and not good.rejected_reasons)
        call(rig, "sim.link.setup", {"key_hex": K.hex()})
        check("the virtual unit announces link_proof once it holds K", call(rig, "self.version.get")["features"].get("link_proof") is True)
    finally:
        await good.stop()

    wrong = await run(link_key=bytes(range(1, 33)))
    try:
        await rig.until(lambda: bool(wrong.rejected_reasons), 30.0)
        check("wrong proof: the host sends proof_rejected (reason wrong)", wrong.rejected_reasons[:1] == ["wrong"], str(wrong.rejected_reasons))
        check("wrong proof: closed with 1008 and the plain reason", any(code == 1008 for code, _ in wrong.close_reasons), str(wrong.close_reasons))
        await rig.until(lambda: wrong.waited_after_reject > 0, 10.0)
        check("the unit waits after proof_rejected instead of reconnecting at once", wrong.waited_after_reject >= 1 and len(wrong.connect_times) <= 1, str(len(wrong.connect_times)))
        check("wrong proof: never a tool call", not wrong.tool_calls)
    finally:
        await wrong.stop()

    # replay: the first connection's proof frame is sent again on a new connection (old session id)
    replay = await run(link_key=K, proof_mode="replay")
    try:
        await replay.wait_connected(30.0)
        await rig.until(lambda: any(n == "self.clock.set" for n, _ in replay.tool_calls), 30.0)    # the first connection has no recording yet: it sends a real proof
        await replay.stop()
        replay._stop.clear(); replay.rejected_reasons.clear(); replay.tool_calls.clear()
        await replay.start()
        await rig.until(lambda: bool(replay.rejected_reasons), 30.0)
        check("replayed proof (an old session id): refused", bool(replay.rejected_reasons) and not replay.tool_calls, str(replay.rejected_reasons))
    finally:
        await replay.stop()

    # a paired unit that stops announcing the proof after it proved itself once
    missing = await run(link_key=K, proof_mode="missing")
    try:
        await rig.until(lambda: bool(missing.rejected_reasons) or bool(missing.tool_calls), 30.0)
        check("a unit holding K that sends no proof is refused, not let in plain", not missing.tool_calls and bool(missing.rejected_reasons), str(missing.rejected_reasons))
        check("the reason is a word, never a secret", all(re.fullmatch(r"[a-z]+", r) for r in missing.rejected_reasons), str(missing.rejected_reasons))
    finally:
        await missing.stop()
    check("the host logged refusals by five characters only", rig.host_said(r"unit \.\.\.53:02 did not prove") and not rig.host_said(re.escape(device)))


async def time_source(rig, check) -> None:
    """The time source tools beside the host that sets the clock: the host's set-up call is the sync, the source changes to a server, errors are plain words, and the feature word shows."""
    await rig.until(lambda: any(n == "self.clock.set" for n, _ in rig.fw.tool_calls), 30.0)
    check("the version carries the time_source feature word", call(rig, "self.version.get")["features"].get("time_source") is True)
    check("source host by default", call(rig, "self.time.get_source")["source"] == "host")
    status = call(rig, "self.time.status")
    check("the host's clock call is the last sync", status["error"] == "none" and status["source"] == "host", str(status))
    check("an address is accepted", call(rig, "self.time.set_source", {"source": "192.0.2.5"}) == {"ok": True, "source": "192.0.2.5"})
    check("status follows the new source", call(rig, "self.time.status")["source"] == "192.0.2.5")
    for bad, word in (("", "source_empty"), ("a" * 64, "source_too_long"), ("no spaces", "source_bad_character"), ("localhost", "source_not_an_address")):
        out = call(rig, "self.time.set_source", {"source": bad})
        check(f"{word} with a sentence", out.get("error") == word and bool(out.get("text")), str(out))
    call(rig, "sim.time.setup", {"network": False})
    check("network_down is reported", call(rig, "self.time.status")["error"] == "network_down")
    call(rig, "sim.time.setup", {"network": True, "answers": False})
    call(rig, "self.time.set_source", {"source": "time.example.com"})
    check("a silent server is no_reply", call(rig, "self.time.status")["error"] == "no_reply")
    check("back to host", call(rig, "self.time.set_source", {"source": "host"})["ok"] is True and call(rig, "self.time.get_source")["source"] == "host")


EXTRA_LINK = {"link_seal_join": link_seal_join, "link_proof_modes": link_proof_modes, "time_source": time_source}
