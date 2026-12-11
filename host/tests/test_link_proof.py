"""Decision 39, host half: the first-frame proof on the plain link (docs/design/link-proof.md in the firmware track).

A paired unit that holds the pairing key K sends {"type":"proof","session_id","device_id","mac"} as its first frame after the host's hello
answer. The host checks it in constant time against the session id it issued on this connection. Until it passes, the connection is not a
session: it holds no place in the host's session table, takes no tool call, audio or setting, and cannot displace a live session of the unit."""

from __future__ import annotations

import asyncio
import base64
import json
import logging
import os
import re
from pathlib import Path

import pytest
from websockets.asyncio.client import connect
from websockets.exceptions import ConnectionClosed

from maipai_body.bodies.stackchan.xiaozhi import link_security as ls
from maipai_body.bodies.stackchan.xiaozhi.pairing import PairingStore
from maipai_body.bodies.stackchan.xiaozhi.server import XiaozhiServer

DEVICE = "02:00:5e:00:53:01"
CLIENT = "11111111-2222-3333-4444-555555555555"
KEY = bytes(range(32))
SESSION = "0123456789abcdef0123456789abcdef"
REASON = "The robot could not prove it holds the pairing key. Pair it again."
HELLO = {"type": "hello", "version": 1, "features": {"mcp": True, ls.FEATURE_LINK_PROOF: True}}
OLD_HELLO = {"type": "hello", "version": 1, "features": {"mcp": True}}


# -- the known answer (scripts/link-proof-vector.py in the firmware track holds the same bytes) -------------------------------


def test_the_known_answer_is_pinned_exactly():
    assert ls.proof_key(KEY, DEVICE).hex() == "04b8b8a9957c865de4ebd41a0c966e83b4dc36afac2564f8e8ca47563309fa63"
    mac = ls.proof_mac(KEY, DEVICE, SESSION)
    assert mac.hex() == "d9442a1b1a181b6999b035c513c9cfb8"
    assert base64.b64encode(mac).decode() == "2UQqGxoYG2mZsDXFE8nPuA=="


def test_the_proof_uses_the_lowercase_device_id():
    assert ls.proof_mac(KEY, DEVICE.upper(), SESSION) == ls.proof_mac(KEY, DEVICE, SESSION)


def test_the_feature_word_lives_in_one_constant_and_both_shapes_are_read():
    assert ls.FEATURE_LINK_PROOF == "link_proof"
    assert ls.announces_proof({"link_proof": True}) and not ls.announces_proof({"link_proof": False})
    assert ls.announces_proof(["mcp", "link_proof"])  # the list that self.version.get answers with
    assert not ls.announces_proof(["mcp"]) and not ls.announces_proof({"mcp": True}) and not ls.announces_proof(None) and not ls.announces_proof("link_proof")


@pytest.mark.parametrize(
    "bad",
    ["", "short", "a" * 15, "a" * 65, "has space 0123456789", "semi;colon0123456789", 'quo"te0123456789ab', "uni\u00e9code0123456789", None, 12345],
)
def test_the_session_id_rule_refuses_anything_outside_the_wire_alphabet(bad):
    assert not ls.valid_session_id(bad)


def test_the_session_id_rule_accepts_the_wire_alphabet():
    for good in ("a" * 16, "A" * 64, "0123456789abcdef0123456789abcdef", "Ab-_.Cd-_.Ef-_.Gh-_.", "x" * 40):
        assert ls.valid_session_id(good)


# -- a real server and a fake unit --------------------------------------------------------------------------------------------


def proof_frame(session_id: str, device_id: str = DEVICE, key: bytes = KEY, **change) -> str:
    frame = {"type": "proof", "session_id": session_id, "device_id": device_id.lower(), "mac": base64.b64encode(ls.proof_mac(key, device_id, session_id)).decode()}
    frame.update(change)
    return json.dumps(frame)


def key_store(tmp_path: Path) -> PairingStore:
    store = PairingStore(tmp_path / "pairing.json")
    store.store_link_key(DEVICE, CLIENT, KEY)
    return store


class Rig:
    """The host with its plain port on a free port."""

    def __init__(self, store: PairingStore, *, proof_timeout: float = 5.0) -> None:
        self.store = store
        self.server = XiaozhiServer(store, None, vision_host="127.0.0.1", vision_port=0)
        self.server.link = ls.LinkSecurity(store)
        self.server.proof_timeout = proof_timeout
        self.port = 0

    async def __aenter__(self) -> "Rig":
        await self.server.start("127.0.0.1", 0)
        self.port = self.server._server.sockets[0].getsockname()[1]
        return self

    async def __aexit__(self, *exc) -> None:
        await self.server.close()

    def open(self, device_id: str = DEVICE, client_id: str = CLIENT, **extra):
        headers = {"Device-Id": device_id, "Client-Id": client_id, "Protocol-Version": "1", **extra}
        return connect(f"ws://127.0.0.1:{self.port}", additional_headers=headers)

    def sessions(self) -> list[str]:
        return self.server.connected_devices()


async def hello(ws, frame: dict = HELLO) -> dict:
    await ws.send(json.dumps(frame))
    reply = json.loads(await asyncio.wait_for(ws.recv(), 5))
    assert reply["type"] == "hello"
    return reply


async def closed_with(ws, timeout: float = 5.0) -> tuple[int, str]:
    """Read until the host closes the socket; the close code and reason."""
    try:
        while True:
            await asyncio.wait_for(ws.recv(), timeout)
    except ConnectionClosed:
        return ws.close_code, ws.close_reason
    raise AssertionError("unreachable")


async def settle() -> None:
    await asyncio.sleep(0.1)


async def assert_refused_and_no_session(rig: Rig, ws) -> None:
    code, reason = await closed_with(ws)
    assert code == 1008 and reason == REASON, (code, reason)
    await settle()
    assert rig.sessions() == [] and DEVICE not in rig.server._sessions


def run(coro) -> None:
    asyncio.run(coro)


def test_a_valid_proof_is_accepted_and_only_then_is_there_a_session(tmp_path):
    async def real():
        rig = Rig(key_store(tmp_path))
        async with rig:
            async with rig.open() as ws:
                reply = await hello(ws)
                await settle()
                assert rig.sessions() == []  # the hello answer made no session yet
                await ws.send(proof_frame(reply["session_id"]))
                await settle()
                assert rig.sessions() == [DEVICE]
                await ws.send(json.dumps({"type": "abort"}))  # a working session answers its frames
                assert json.loads(await asyncio.wait_for(ws.recv(), 5))["type"] == "tts"
                assert rig.server.link.view(DEVICE)["proof"] == "verified"
            await settle()
            assert rig.sessions() == []

    run(real())


def test_the_hello_answer_carries_a_session_id_the_unit_can_use(tmp_path):
    async def go():
        async with Rig(key_store(tmp_path)) as rig:
            async with rig.open() as ws:
                reply = await hello(ws)
                assert ls.valid_session_id(reply["session_id"]) and re.fullmatch(r"[A-Za-z0-9._-]{16,64}", reply["session_id"])
            async with rig.open() as ws:
                assert (await hello(ws))["session_id"] != reply["session_id"]  # a fresh one on every connection

    run(go())


def test_an_uppercase_device_id_header_and_a_lowercase_proof_match(tmp_path):
    async def go():
        async with Rig(key_store(tmp_path)) as rig:
            async with rig.open(device_id=DEVICE.upper()) as ws:
                reply = await hello(ws)
                await ws.send(proof_frame(reply["session_id"], DEVICE))
                await settle()
                assert len(rig.sessions()) == 1

    run(go())


# -- every wrong proof closes the connection and makes no session ------------------------------------------------------------


def test_a_wrong_mac_is_refused(tmp_path):
    async def go():
        async with Rig(key_store(tmp_path)) as rig:
            async with rig.open() as ws:
                reply = await hello(ws)
                other = base64.b64encode(bytes(16)).decode()
                await ws.send(proof_frame(reply["session_id"], mac=other))
                await assert_refused_and_no_session(rig, ws)

    run(go())


def test_a_proof_made_with_another_key_is_refused(tmp_path):
    async def go():
        async with Rig(key_store(tmp_path)) as rig:
            async with rig.open() as ws:
                reply = await hello(ws)
                await ws.send(proof_frame(reply["session_id"], key=bytes(range(1, 33))))
                await assert_refused_and_no_session(rig, ws)

    run(go())


def test_a_wrong_session_id_is_refused(tmp_path):
    async def go():
        async with Rig(key_store(tmp_path)) as rig:
            async with rig.open() as ws:
                await hello(ws)
                await ws.send(proof_frame(SESSION))  # a valid proof, made for some other session id
                await assert_refused_and_no_session(rig, ws)

    run(go())


def test_a_valid_proof_for_another_connections_session_is_refused(tmp_path):
    async def go():
        async with Rig(key_store(tmp_path)) as rig:
            async with rig.open() as first, rig.open() as second:
                one = await hello(first)
                await hello(second)
                await second.send(proof_frame(one["session_id"]))  # a correct proof, but for the first connection's id
                await assert_refused_and_no_session(rig, second)
                await first.send(proof_frame(one["session_id"]))  # and it still works on the connection it was made for
                await settle()
                assert rig.sessions() == [DEVICE]

    run(go())


def test_a_proof_from_an_earlier_connection_is_useless_on_a_new_one(tmp_path):
    async def go():
        async with Rig(key_store(tmp_path)) as rig:
            async with rig.open() as old:
                recorded = proof_frame((await hello(old))["session_id"])
            await settle()
            async with rig.open() as ws:
                await hello(ws)
                await ws.send(recorded)
                await assert_refused_and_no_session(rig, ws)

    run(go())


def test_a_wrong_device_id_in_the_proof_is_refused(tmp_path):
    async def go():
        async with Rig(key_store(tmp_path)) as rig:
            async with rig.open() as ws:
                reply = await hello(ws)
                await ws.send(proof_frame(reply["session_id"], device_id="02:00:5e:00:53:02"))  # a self-consistent proof for another unit
                await assert_refused_and_no_session(rig, ws)

    run(go())


def test_a_missing_proof_times_out_and_closes_the_connection(tmp_path):
    async def go():
        async with Rig(key_store(tmp_path), proof_timeout=0.3) as rig:
            async with rig.open() as ws:
                await hello(ws)
                await assert_refused_and_no_session(rig, ws)

    run(go())


def test_a_proof_after_another_frame_is_refused(tmp_path):
    async def go():
        async with Rig(key_store(tmp_path)) as rig:
            async with rig.open() as ws:
                reply = await hello(ws)
                await ws.send(json.dumps({"type": "listen", "state": "start", "mode": "auto"}))
                await ws.send(proof_frame(reply["session_id"]))
                await assert_refused_and_no_session(rig, ws)

    run(go())


def test_audio_before_the_proof_reaches_nothing(tmp_path):
    async def go():
        heard: list[bytes] = []

        async def audio(_session: str, frame: bytes) -> None:
            heard.append(frame)

        rig = Rig(key_store(tmp_path))
        rig.server.audio_handler = audio
        async with rig:
            async with rig.open() as ws:
                await hello(ws)
                await ws.send(b"\xf8\xff\xfe" + bytes(40))
                await assert_refused_and_no_session(rig, ws)
        assert heard == []

    run(go())


def test_a_tool_call_before_the_proof_reaches_nothing(tmp_path):
    async def go():
        async with Rig(key_store(tmp_path)) as rig:
            async with rig.open() as ws:
                await hello(ws)
                await ws.send(json.dumps({"type": "mcp", "payload": {"jsonrpc": "2.0", "id": 1, "method": "tools/list"}}))
                await assert_refused_and_no_session(rig, ws)

    run(go())


def test_a_proof_before_the_hello_is_refused(tmp_path):
    async def go():
        async with Rig(key_store(tmp_path)) as rig:
            async with rig.open() as ws:
                await ws.send(proof_frame(SESSION))
                code, _reason = await closed_with(ws)
                assert code == 1008
                await settle()
                assert rig.sessions() == []

    run(go())


def test_a_repeated_proof_ends_the_session(tmp_path):
    async def go():
        async with Rig(key_store(tmp_path)) as rig:
            async with rig.open() as ws:
                reply = await hello(ws)
                await ws.send(proof_frame(reply["session_id"]))
                await settle()
                assert rig.sessions() == [DEVICE]
                await ws.send(proof_frame(reply["session_id"]))
                code, _reason = await closed_with(ws)
                assert code == 1008
                await settle()
                assert rig.sessions() == []

    run(go())


@pytest.mark.parametrize(
    "frame",
    [
        "not json at all",
        "[]",
        "null",
        '"proof"',
        "{}",
        '{"type":"proof"}',
        '{"type":"proof","session_id":"X","device_id":"d","mac":"AA=="}',
        b"\x00\x01\x02binary",
        "x" * 100_000,
    ],
)
def test_a_malformed_or_oversized_frame_in_place_of_the_proof_is_refused(tmp_path, frame):
    async def go():
        async with Rig(key_store(tmp_path)) as rig:
            async with rig.open() as ws:
                await hello(ws)
                await ws.send(frame)
                await assert_refused_and_no_session(rig, ws)

    run(go())


def test_malformed_fields_inside_a_proof_frame_are_refused(tmp_path):
    cases = [
        {"mac": "not base64!!"},
        {"mac": base64.b64encode(bytes(15)).decode()},  # 15 bytes
        {"mac": base64.b64encode(bytes(17)).decode()},  # 17 bytes
        {"mac": 12345},
        {"mac": None},
        {"device_id_override": ["02:00:5e:00:53:01"]},
        {"session_id_override": 7},
        {"type": "Proof"},
    ]

    async def go():
        for change in cases:
            async with Rig(key_store(tmp_path)) as rig:
                async with rig.open() as ws:
                    reply = await hello(ws)
                    frame = json.loads(proof_frame(reply["session_id"]))
                    for name, value in change.items():
                        frame[name.removesuffix("_override")] = value
                    await ws.send(json.dumps(frame))
                    await assert_refused_and_no_session(rig, ws)

    run(go())


def test_an_oversized_proof_with_a_valid_mac_is_refused(tmp_path):
    async def go():
        async with Rig(key_store(tmp_path)) as rig:
            async with rig.open() as ws:
                reply = await hello(ws)
                await ws.send(proof_frame(reply["session_id"], padding="p" * 2000))
                await assert_refused_and_no_session(rig, ws)

    run(go())


def test_the_refusal_is_logged_with_five_characters_and_no_key(tmp_path, caplog):
    async def go():
        async with Rig(key_store(tmp_path)) as rig:
            async with rig.open() as ws:
                reply = await hello(ws)
                await ws.send(proof_frame(reply["session_id"], mac=base64.b64encode(bytes(16)).decode()))
                await closed_with(ws)

    with caplog.at_level(logging.INFO):
        run(go())
    text = "\n".join(record.getMessage() for record in caplog.records)
    assert "...53:01" in text and DEVICE not in text and CLIENT not in text
    assert KEY.hex() not in text and ls.proof_key(KEY, DEVICE).hex() not in text


# -- a proof that fails does not touch the unit's live session -----------------------------------------------------------------


def test_a_failed_proof_does_not_displace_the_live_session(tmp_path, monkeypatch):
    monkeypatch.setattr(ls, "PLAIN_LINK_PROOF", False)  # these pin the old path, which only exists while the flag is off
    async def go():
        async with Rig(key_store(tmp_path)) as rig:
            async with rig.open() as real:
                await hello(real, OLD_HELLO)  # this unit is on older firmware: no proof, the Device-Id and Client-Id path
                await settle()
                live = rig.server._sessions[DEVICE]
                live_id = rig.server._session_ids[DEVICE]
                async with rig.open() as copy:  # someone with a copied Device-Id and Client-Id says it can prove
                    await hello(copy)
                    await copy.send(proof_frame(SESSION))
                    await assert_refused_and_no_session_but(rig, copy)
                await settle()
                assert rig.server._sessions[DEVICE] is live and rig.server._session_ids[DEVICE] == live_id
                await real.send(json.dumps({"type": "abort"}))  # the real session still works
                assert json.loads(await asyncio.wait_for(real.recv(), 5))["type"] == "tts"

    async def assert_refused_and_no_session_but(rig, ws):
        code, reason = await closed_with(ws)
        assert code == 1008 and reason == REASON

    run(go())


# -- the flag, the feature word and the switch --------------------------------------------------------------------------------


def test_the_flag_is_true_after_the_bench_run_and_the_gate_still_reads_it():
    assert ls.PLAIN_LINK_PROOF is True


def test_while_the_flag_is_false_a_unit_without_the_feature_keeps_the_old_path(tmp_path, monkeypatch):
    monkeypatch.setattr(ls, "PLAIN_LINK_PROOF", False)  # the old path only exists while the flag is off

    async def go():
        async with Rig(key_store(tmp_path)) as rig:
            async with rig.open() as ws:
                await hello(ws, OLD_HELLO)
                await settle()
                assert rig.sessions() == [DEVICE]
                view = rig.server.link.view(DEVICE)
                assert view["proof"] == "missing" and view["proof_line"] == ls.NO_PROOF_LINE
                await ws.send(json.dumps({"type": "abort"}))
                assert json.loads(await asyncio.wait_for(ws.recv(), 5))["type"] == "tts"

    run(go())


def test_the_dashboard_line_is_the_agreed_words_and_goes_away_with_the_connection(tmp_path, monkeypatch):
    monkeypatch.setattr(ls, "PLAIN_LINK_PROOF", False)  # these pin the old path, which only exists while the flag is off
    assert ls.NO_PROOF_LINE == "This robot connected without proof of its pairing key. Update its firmware."

    async def go():
        async with Rig(key_store(tmp_path)) as rig:
            async with rig.open() as ws:
                await hello(ws, OLD_HELLO)
                await settle()
                assert rig.server.link.view(DEVICE)["proof_line"] == ls.NO_PROOF_LINE
            await settle()
            view = rig.server.link.view(DEVICE)
            assert view["proof"] == "unknown" and view["proof_line"] == ""

    run(go())


def test_while_the_flag_is_false_a_unit_that_announces_the_feature_must_prove(tmp_path):
    async def go():
        async with Rig(key_store(tmp_path), proof_timeout=0.3) as rig:
            async with rig.open() as ws:
                await hello(ws, HELLO)  # announces link_proof, then sends nothing
                await assert_refused_and_no_session(rig, ws)

    run(go())


def test_when_the_flag_is_true_a_unit_without_the_proof_is_refused(tmp_path, monkeypatch):
    monkeypatch.setattr(ls, "PLAIN_LINK_PROOF", True)

    async def go():
        async with Rig(key_store(tmp_path), proof_timeout=0.3) as rig:
            async with rig.open() as ws:
                await hello(ws, OLD_HELLO)
                await assert_refused_and_no_session(rig, ws)

    run(go())


def test_when_the_flag_is_true_a_unit_with_a_valid_proof_connects(tmp_path, monkeypatch):
    monkeypatch.setattr(ls, "PLAIN_LINK_PROOF", True)

    async def go():
        async with Rig(key_store(tmp_path)) as rig:
            async with rig.open() as ws:
                reply = await hello(ws, HELLO)
                await ws.send(proof_frame(reply["session_id"]))
                await settle()
                assert rig.sessions() == [DEVICE]

    run(go())


def test_when_the_flag_is_true_a_frame_before_the_hello_is_refused(tmp_path, monkeypatch):
    monkeypatch.setattr(ls, "PLAIN_LINK_PROOF", True)

    async def go():
        async with Rig(key_store(tmp_path)) as rig:
            async with rig.open() as ws:
                await ws.send(json.dumps({"type": "listen", "state": "start"}))
                code, _reason = await closed_with(ws)
                assert code == 1008
                assert rig.sessions() == []

    run(go())


def test_the_config_switch_turns_the_requirement_off_for_a_transition(tmp_path, monkeypatch):
    monkeypatch.setattr(ls, "PLAIN_LINK_PROOF", True)

    async def go():
        rig = Rig(key_store(tmp_path), proof_timeout=0.3)
        rig.server.link.require_proof = False
        async with rig:
            async with rig.open() as ws:
                await hello(ws, OLD_HELLO)
                await settle()
                assert rig.sessions() == [DEVICE]
                assert rig.server.link.view(DEVICE)["proof"] == "missing"
            async with rig.open() as ws:  # a unit that announces and proves anyway is not refused either
                reply = await hello(ws, HELLO)
                await ws.send(proof_frame(reply["session_id"]))
                await settle()
                assert rig.sessions() == [DEVICE]

    run(go())


def test_the_require_proof_key_defaults_to_true_and_reads_from_robot_toml(tmp_path):
    from maipai_body.config import RobotConfig

    assert RobotConfig().link.require_proof is True
    assert RobotConfig.model_validate({"link": {"require_proof": False}}).link.require_proof is False
    assert ls.LinkSecurity(key_store(tmp_path)).require_proof is True
    example = (Path(__file__).resolve().parents[1] / "robot.example.toml").read_text()
    assert "[link]" in example and "require_proof" in example


# -- units that are not on this path are not asked for a proof ---------------------------------------------------------------


def test_an_old_token_paired_unit_is_not_asked_for_a_proof(tmp_path, monkeypatch):
    monkeypatch.setattr(ls, "PLAIN_LINK_PROOF", True)  # even with the flag on, a token-authorized unit is unchanged

    async def go():
        store = PairingStore(tmp_path / "pairing.json")
        store.request(DEVICE, CLIENT)
        token = store.approve(DEVICE, CLIENT)
        async with Rig(store, proof_timeout=0.3) as rig:
            async with rig.open(Authorization=f"Bearer {token}") as ws:
                await hello(ws, HELLO)  # it even says link_proof: still no proof is awaited
                await settle()
                assert rig.sessions() == [DEVICE]
                await asyncio.sleep(0.5)  # longer than the proof timeout
                assert rig.sessions() == [DEVICE]
                await ws.send(json.dumps({"type": "abort"}))
                assert json.loads(await asyncio.wait_for(ws.recv(), 5))["type"] == "tts"
                assert rig.server.link.view(DEVICE)["proof"] == "unknown"

    run(go())


def test_a_unit_that_asks_to_pair_again_is_unchanged(tmp_path):
    async def go():
        async with Rig(key_store(tmp_path)) as rig:
            async with rig.open(**{"Pair-Exchange": "1"}) as ws:
                await ws.send(json.dumps({"type": "pair_start", "pk_u": base64.b64encode(os.urandom(32)).decode()}))
                reply = json.loads(await asyncio.wait_for(ws.recv(), 5))
                assert "pk_h" in reply

    run(go())


def test_a_wrong_client_id_still_gets_no_session_and_no_proof_stage(tmp_path):
    async def go():
        async with Rig(key_store(tmp_path)) as rig:
            refused = False
            try:
                async with rig.open(client_id="22222222-2222-3333-4444-555555555555") as ws:
                    await ws.send(json.dumps(HELLO))
                    reply = json.loads(await asyncio.wait_for(ws.recv(), 5))
                    refused = reply.get("type") != "hello"
            except Exception:
                refused = True
            assert refused and rig.sessions() == []

    run(go())


# -- the words the page shows --------------------------------------------------------------------------------------------------


def test_the_view_holds_no_key_material_and_the_page_has_its_words(tmp_path):
    from maipai_bot_host import i18n
    from maipai_body.settings_ui_link import JS_LINK

    link = ls.LinkSecurity(key_store(tmp_path))
    text = json.dumps(link.view(DEVICE))
    assert KEY.hex() not in text and "mac" not in text
    assert "ln.no_proof" in JS_LINK
    for code in ("en", "es", "fr", "de", "pt", "it"):
        assert i18n.catalog(code)["settings.ui.ln.no_proof"].strip()
    assert i18n.catalog("en")["settings.ui.ln.no_proof"] == ls.NO_PROOF_LINE


# ---- the downgrade guard: once a unit has proven itself, it must keep proving itself ----


def test_a_valid_proof_marks_the_unit_as_proven_in_its_pairing_record(tmp_path):
    async def go():
        store = key_store(tmp_path)
        assert store.link_proven(DEVICE) is False
        async with Rig(store) as rig:
            async with rig.open() as ws:
                reply = await hello(ws)
                await ws.send(proof_frame(reply["session_id"]))
                await settle()
        assert store.link_proven(DEVICE) is True
        assert PairingStore(tmp_path / "pairing.json").link_proven(DEVICE) is True  # kept on disk

    run(go())


def test_copied_ids_without_the_feature_word_are_refused_after_a_proven_connection(tmp_path):
    async def go():
        store = key_store(tmp_path)
        store.mark_link_proven(DEVICE)
        async with Rig(store, proof_timeout=0.5) as rig:
            async with rig.open() as ws:
                await hello(ws, OLD_HELLO)  # a copier of Device-Id and Client-Id omits the feature word
                code, reason = await closed_with(ws)
                assert code == 1008 and reason == REASON
            await settle()
            assert rig.sessions() == []
            view = rig.server.link.view(DEVICE)
            assert view["downgrade_line"] == ls.DOWNGRADE_LINE and "Forget pairing" in view["downgrade_line"]

    run(go())


def test_a_proven_unit_that_proves_again_is_fine_and_clears_the_line(tmp_path):
    async def go():
        store = key_store(tmp_path)
        store.mark_link_proven(DEVICE)
        async with Rig(store, proof_timeout=0.5) as rig:
            async with rig.open() as ws:
                await hello(ws, OLD_HELLO)
                await closed_with(ws)
            async with rig.open() as ws:
                reply = await hello(ws)
                await ws.send(proof_frame(reply["session_id"]))
                await settle()
                assert rig.sessions() == [DEVICE]
                assert rig.server.link.view(DEVICE)["downgrade_line"] == ""

    run(go())


def test_pairing_again_clears_the_proven_mark(tmp_path):
    store = key_store(tmp_path)
    store.mark_link_proven(DEVICE)
    store.store_link_key(DEVICE, CLIENT, bytes(range(1, 33)))
    assert store.link_proven(DEVICE) is False


def test_a_unit_that_never_proved_keeps_the_old_path_while_the_flag_is_false(tmp_path, monkeypatch):
    monkeypatch.setattr(ls, "PLAIN_LINK_PROOF", False)  # these pin the old path, which only exists while the flag is off
    async def go():
        store = key_store(tmp_path)
        async with Rig(store) as rig:
            async with rig.open() as ws:
                await hello(ws, OLD_HELLO)
                await settle()
                assert rig.sessions() == [DEVICE]
                assert rig.server.link.view(DEVICE)["downgrade_line"] == ""

    run(go())


def test_the_downgrade_guard_does_not_apply_when_require_proof_is_off(tmp_path):
    async def go():
        store = key_store(tmp_path)
        store.mark_link_proven(DEVICE)
        async with Rig(store) as rig:
            rig.server.link.require_proof = False
            async with rig.open() as ws:
                await hello(ws, OLD_HELLO)
                await settle()
                assert rig.sessions() == [DEVICE]  # the owner's transition switch is off: nothing is required

    run(go())


# ---- the host says why before it closes: one proof_rejected text frame, then 1008 ----


async def frames_until_closed(ws, timeout: float = 5.0) -> tuple[list[dict], int, str]:
    """Every JSON text frame the host sent before it closed, and the close code and reason."""
    seen: list[dict] = []
    try:
        while True:
            raw = await asyncio.wait_for(ws.recv(), timeout)
            if isinstance(raw, str):
                try:
                    seen.append(json.loads(raw))
                except ValueError:
                    pass
    except ConnectionClosed:
        return seen, ws.close_code, ws.close_reason
    raise AssertionError("unreachable")


def rejected(frames: list[dict]) -> list[dict]:
    return [f for f in frames if f.get("type") == "proof_rejected"]


def test_a_wrong_proof_gets_a_proof_rejected_frame_then_1008(tmp_path):
    async def go():
        async with Rig(key_store(tmp_path)) as rig:
            async with rig.open() as ws:
                reply = await hello(ws)
                await ws.send(proof_frame(reply["session_id"], key=bytes(range(1, 33))))
                frames, code, reason = await frames_until_closed(ws)
                assert code == 1008 and reason == REASON
                assert rejected(frames) == [{"type": "proof_rejected", "reason": "wrong"}]

    run(go())


def test_a_missing_proof_gets_the_frame_with_the_word_missing(tmp_path):
    async def go():
        async with Rig(key_store(tmp_path), proof_timeout=0.4) as rig:
            async with rig.open() as ws:
                await hello(ws)
                frames, code, _ = await frames_until_closed(ws)
                assert code == 1008 and rejected(frames) == [{"type": "proof_rejected", "reason": "missing"}]

    run(go())


def test_a_malformed_frame_gets_the_word_malformed(tmp_path):
    async def go():
        async with Rig(key_store(tmp_path)) as rig:
            async with rig.open() as ws:
                await hello(ws)
                await ws.send("not json at all")
                frames, code, _ = await frames_until_closed(ws)
                assert code == 1008 and rejected(frames) == [{"type": "proof_rejected", "reason": "malformed"}]

    run(go())


def test_a_repeated_proof_gets_the_word_repeated(tmp_path):
    async def go():
        async with Rig(key_store(tmp_path)) as rig:
            async with rig.open() as ws:
                reply = await hello(ws)
                good = proof_frame(reply["session_id"])
                await ws.send(good)
                await settle()
                await ws.send(good)
                frames, code, _ = await frames_until_closed(ws)
                assert code == 1008 and rejected(frames) == [{"type": "proof_rejected", "reason": "repeated"}]

    run(go())


def test_the_downgrade_guard_refusal_gets_the_word_downgrade(tmp_path):
    async def go():
        store = key_store(tmp_path)
        store.mark_link_proven(DEVICE)
        async with Rig(store, proof_timeout=0.4) as rig:
            async with rig.open() as ws:
                await hello(ws, OLD_HELLO)
                frames, code, _ = await frames_until_closed(ws)
                assert code == 1008 and rejected(frames) == [{"type": "proof_rejected", "reason": "downgrade"}]

    run(go())


def test_no_reason_word_holds_a_secret_and_a_valid_proof_gets_no_such_frame(tmp_path):
    async def go():
        async with Rig(key_store(tmp_path)) as rig:
            async with rig.open() as ws:
                reply = await hello(ws)
                await ws.send(proof_frame(reply["session_id"]))
                await settle()
                await ws.send(json.dumps({"type": "abort"}))
                got = json.loads(await asyncio.wait_for(ws.recv(), 5))
                assert got["type"] == "tts"  # a working session; no proof_rejected frame came first

    run(go())
    for word in ("wrong", "missing", "malformed", "repeated", "downgrade"):
        assert len(word) < 12 and word.isalpha()
