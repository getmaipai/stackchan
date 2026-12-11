"""Pairing leaves the link plain; the encrypted link is a separate unit setting with a switch (firmware SF128, host side).

After pairing the policy is `allowed`. It becomes `required` only when the person switches the encrypted link on and the
unit confirms with self.link.set_encrypted. The Security page shows the unit's real state."""

from __future__ import annotations

import asyncio
import json
from pathlib import Path

import pytest
from websockets.asyncio.client import connect

from maipai_bot_host import i18n
from maipai_body.bodies.stackchan.xiaozhi import link_security as ls
from maipai_body.bodies.stackchan.xiaozhi.pairing import PairingStore
from maipai_body.bodies.stackchan.xiaozhi.server import XiaozhiServer
from maipai_body.settings_sim import KITCHEN, build
from maipai_body.settings_ui_link import JS_LINK

CLIENT = "11111111-2222-3333-4444-555555555555"
KEY = bytes(range(32))
PATH = "/api/stackchan/unit/{}/link"


def paired(tmp_path: Path):
    store = PairingStore(tmp_path / "pairing.json")
    store.store_link_key(KITCHEN, CLIENT, KEY)
    return store, ls.LinkSecurity(store)


def edit_record(path: Path, **fields) -> None:
    data = json.loads(path.read_text())
    data["devices"][KITCHEN.lower()].update(fields)
    path.write_text(json.dumps(data))


def page(backend):
    status, _, body = backend.route_get(PATH.format(KITCHEN), "en", True)
    assert status == 200
    return json.loads(body)


def post(backend, body):
    return backend.route_post(PATH.format(KITCHEN), {"lang": "en", **body}, True)


# -- pairing leaves the link plain -------------------------------------------------------------


def test_pairing_leaves_the_policy_allowed_and_plain_is_accepted(tmp_path):
    store, link = paired(tmp_path)
    assert store.link_mode(KITCHEN) == "allowed" and link.mode(KITCHEN) == "allowed"
    assert link.refusal(KITCHEN, encrypted=False) is None
    assert link.refusal(KITCHEN, encrypted=True) is None
    record = json.loads((tmp_path / "pairing.json").read_text())["devices"][KITCHEN.lower()]
    assert record["link_encryption"] == "allowed" and record["link_key_hex"] == KEY.hex()


def test_pairing_again_clears_the_old_pairing_history(tmp_path):
    store, link = paired(tmp_path)
    store.mark_seen_encrypted(KITCHEN)
    store.set_link_mode(KITCHEN, "required")
    store.store_link_key(KITCHEN, CLIENT, bytes(range(1, 33)))
    assert link.mode(KITCHEN) == "allowed" and not store.link_record(KITCHEN)["seen_encrypted"]


def test_a_hello_that_says_tls_psk_no_longer_moves_a_new_pairing_to_required(tmp_path):
    store = PairingStore(tmp_path / "pairing.json")
    store.request(KITCHEN, CLIENT)
    store.approve(KITCHEN, CLIENT)  # a token pairing, marked new
    link = ls.LinkSecurity(store)
    link.note_features(KITCHEN, {ls.FEATURE_TLS_PSK: True})
    assert link.mode(KITCHEN) == "allowed"
    assert link.view(KITCHEN)["can_encrypt"] is True
    link.note_features(KITCHEN, {})
    assert link.view(KITCHEN)["can_encrypt"] is True  # a hello without the flag changes nothing


def test_an_old_required_record_whose_unit_never_connected_encrypted_reads_as_allowed(tmp_path):
    # Older versions stored `required` at pairing without anyone choosing it. It is not migrated on disk,
    # and it must not lock out a unit that never used the encrypted link.
    store, _ = paired(tmp_path)
    edit_record(tmp_path / "pairing.json", link_encryption="required")
    again = PairingStore(tmp_path / "pairing.json")
    link = ls.LinkSecurity(again)
    assert link.mode(KITCHEN) == "allowed" and link.refusal(KITCHEN, encrypted=False) is None
    assert json.loads((tmp_path / "pairing.json").read_text())["devices"][KITCHEN.lower()]["link_encryption"] == "required"  # no silent rewrite


def test_an_old_required_record_whose_unit_connected_encrypted_stays_required(tmp_path):
    paired(tmp_path)
    edit_record(tmp_path / "pairing.json", link_encryption="required", seen_encrypted=True)
    link = ls.LinkSecurity(PairingStore(tmp_path / "pairing.json"))
    assert link.mode(KITCHEN) == "required" and link.refusal(KITCHEN, encrypted=False) is not None


def test_a_required_choice_made_now_is_kept_even_before_the_unit_connects_encrypted(tmp_path):
    store, link = paired(tmp_path)
    store.set_link_mode(KITCHEN, "required")
    assert link.mode(KITCHEN) == "required"


# -- the switch --------------------------------------------------------------------------------


def with_link(tmp_path):
    store, link = paired(tmp_path)
    backend, units = build(tmp_path, link=link)
    return backend, units, link


def test_switching_on_asks_the_unit_first_then_the_policy_becomes_required(tmp_path):
    backend, units, link = with_link(tmp_path)
    seen = []
    real = units[KITCHEN].handle

    def spy(name, args):
        if name == "self.link.set_encrypted":
            seen.append(link.mode(KITCHEN))  # the host policy at the moment the unit is asked
        return real(name, args)

    units[KITCHEN].handle = spy
    status, body = post(backend, {"encrypted": True})
    assert status == 200 and body["mode"] == "required" and body["unit_encrypted"] == "on"
    assert seen == ["allowed"]
    assert (("self.link.set_encrypted", {"enabled": True})) in units[KITCHEN].calls
    assert units[KITCHEN].link_encrypted is True and link.mode(KITCHEN) == "required"


def test_switching_off_sets_the_policy_allowed_first_then_asks_the_unit(tmp_path):
    backend, units, link = with_link(tmp_path)
    assert post(backend, {"encrypted": True})[0] == 200
    seen = []
    real = units[KITCHEN].handle

    def spy(name, args):
        if name == "self.link.set_encrypted":
            seen.append(link.mode(KITCHEN))
        return real(name, args)

    units[KITCHEN].handle = spy
    status, body = post(backend, {"encrypted": False})
    assert status == 200 and body["mode"] == "allowed" and body["unit_encrypted"] == "off"
    assert seen == ["allowed"]
    assert units[KITCHEN].link_encrypted is False


def test_a_unit_that_refuses_leaves_the_policy_as_it_was(tmp_path):
    backend, units, link = with_link(tmp_path)
    units[KITCHEN].link_error = "locked"
    status, body = post(backend, {"encrypted": True})
    assert status == 400 and "locked" in body["error"] and "try again" in body["error"]
    assert link.mode(KITCHEN) == "allowed" and units[KITCHEN].link_encrypted is False
    assert page(backend)["unit_encrypted"] == "unknown"


def test_a_unit_that_does_not_know_the_tool_gets_a_plain_sentence_and_nothing_changes(tmp_path):
    backend, units, link = with_link(tmp_path)
    units[KITCHEN].link_tool = False
    status, body = post(backend, {"encrypted": True})
    assert status == 400
    assert "firmware" in body["error"] and "Update" in body["error"] and "Unknown tool" not in body["error"]
    assert link.mode(KITCHEN) == "allowed"


def test_a_unit_that_is_not_connected_leaves_the_policy_as_it_was(tmp_path):
    backend, units, link = with_link(tmp_path)
    units[KITCHEN].online = False
    status, body = post(backend, {"encrypted": True})
    assert status == 400 and "not connected" in body["error"]
    assert link.mode(KITCHEN) == "allowed"


def test_switching_off_when_the_unit_refuses_puts_the_policy_back(tmp_path):
    backend, units, link = with_link(tmp_path)
    assert post(backend, {"encrypted": True})[0] == 200
    units[KITCHEN].link_error = "busy"
    status, body = post(backend, {"encrypted": False})
    assert status == 400 and "busy" in body["error"]
    assert link.mode(KITCHEN) == "required" and units[KITCHEN].link_encrypted is True


def test_the_old_choice_route_cannot_set_required_without_the_unit(tmp_path):
    backend, units, link = with_link(tmp_path)
    status, body = post(backend, {"mode": "required"})
    assert status == 400 and "switch" in body["error"]
    assert link.mode(KITCHEN) == "allowed" and not units[KITCHEN].calls
    assert post(backend, {"mode": "allowed"})[0] == 200


def test_the_switch_needs_a_yes_or_no_and_a_paired_unit(tmp_path):
    backend, units, link = with_link(tmp_path)
    assert post(backend, {"encrypted": "maybe"})[0] == 400
    status, body = backend.route_post(PATH.format("aa:bb:cc:00:10:02"), {"lang": "en", "encrypted": True}, True)
    assert status == 400 and "not paired" in body["error"]


# -- the page shows the unit's real state -------------------------------------------------------


def test_the_view_shows_the_units_real_state(tmp_path):
    backend, units, link = with_link(tmp_path)
    view = page(backend)
    assert (view["unit_encrypted"], view["connected"], view["connected_encrypted"]) == ("unknown", False, None)
    link.note_connected(KITCHEN, encrypted=False)
    view = page(backend)
    assert (view["unit_encrypted"], view["connected"], view["connected_encrypted"]) == ("unknown", True, False)
    link.note_connected(KITCHEN, encrypted=True)
    view = page(backend)
    assert (view["unit_encrypted"], view["connected_encrypted"]) == ("on", True)
    link.note_disconnected(KITCHEN)
    assert page(backend)["connected"] is False


def test_after_switching_on_a_plain_connection_still_reads_on_for_the_unit_and_plain_for_the_connection(tmp_path):
    backend, units, link = with_link(tmp_path)
    link.note_connected(KITCHEN, encrypted=False)
    post(backend, {"encrypted": True})
    view = page(backend)
    assert (view["unit_encrypted"], view["connected_encrypted"], view["mode"]) == ("on", False, "required")


def test_the_view_holds_no_key_material(tmp_path):
    backend, units, link = with_link(tmp_path)
    post(backend, {"encrypted": True})
    text = json.dumps(page(backend)) + json.dumps(link.view(KITCHEN))
    assert KEY.hex() not in text and "link_key" not in text


def test_the_page_draws_the_switch_the_unit_state_and_the_tailscale_note():
    for word in ("ln.unit", "ln.switch", "ln.switch_help", "ln.tailscale_note", "ln.not_connected", "ln.unit_unknown", "unit_encrypted", "encrypted:on"):
        assert word in JS_LINK, word
    assert "mode:m" not in JS_LINK  # no more three-way choice that could set required without the unit
    english = i18n.catalog("en")
    note = english["settings.ui.ln.tailscale_note"]
    assert "Tailscale" in note and "does not need the encrypted link" in note and "pairing key" in note
    for code in ("en", "es", "fr", "de", "pt", "it"):
        for key in ("ln.unit", "ln.on", "ln.unit_unknown", "ln.not_connected", "ln.switch", "ln.switch_help", "ln.tailscale_note"):
            assert i18n.catalog(code)["settings.ui." + key].strip()


# -- a paired unit that stays plain still connects ----------------------------------------------


def test_a_paired_unit_with_only_the_key_record_connects_on_the_plain_port(tmp_path):
    async def run():
        store = PairingStore(tmp_path / "pairing.json")
        store.store_link_key(KITCHEN, CLIENT, KEY)
        server = XiaozhiServer(store, None, vision_host="127.0.0.1", vision_port=0)
        server.link = ls.LinkSecurity(store)
        await server.start("127.0.0.1", 0)
        try:
            port = server._server.sockets[0].getsockname()[1]
            headers = {"Device-Id": KITCHEN, "Client-Id": CLIENT, "Protocol-Version": "1"}
            async with connect(f"ws://127.0.0.1:{port}", additional_headers=headers) as ws:
                await ws.send(json.dumps({"type": "hello", "version": 1, "features": {}}))
                reply = json.loads(await asyncio.wait_for(ws.recv(), 5))
                assert reply["type"] == "hello"
        finally:
            await server.close()

    asyncio.run(run())


def test_a_paired_unit_on_the_plain_port_is_refused_when_the_owner_picked_required(tmp_path):
    """Decision 39: a key-only record is accepted on the plain port by Device-Id and Client-Id only while the policy is allowed."""

    async def run():
        store = PairingStore(tmp_path / "pairing.json")
        store.store_link_key(KITCHEN, CLIENT, KEY)
        store.set_link_mode(KITCHEN, "required")
        server = XiaozhiServer(store, None, vision_host="127.0.0.1", vision_port=0)
        server.link = ls.LinkSecurity(store)
        await server.start("127.0.0.1", 0)
        try:
            port = server._server.sockets[0].getsockname()[1]
            headers = {"Device-Id": KITCHEN, "Client-Id": CLIENT, "Protocol-Version": "1"}
            refused = False
            try:
                async with connect(f"ws://127.0.0.1:{port}", additional_headers=headers) as ws:
                    await ws.send(json.dumps({"type": "hello", "version": 1, "features": {}}))
                    reply = json.loads(await asyncio.wait_for(ws.recv(), 5))
                    refused = reply.get("type") != "hello"
            except Exception:
                refused = True
            assert refused
        finally:
            await server.close()

    asyncio.run(run())


def test_a_wrong_client_id_on_the_plain_port_is_not_accepted_even_when_allowed(tmp_path):
    async def run():
        store = PairingStore(tmp_path / "pairing.json")
        store.store_link_key(KITCHEN, CLIENT, KEY)
        server = XiaozhiServer(store, None, vision_host="127.0.0.1", vision_port=0)
        server.link = ls.LinkSecurity(store)
        await server.start("127.0.0.1", 0)
        try:
            port = server._server.sockets[0].getsockname()[1]
            headers = {"Device-Id": KITCHEN, "Client-Id": "not-the-client", "Protocol-Version": "1"}
            refused = False
            try:
                async with connect(f"ws://127.0.0.1:{port}", additional_headers=headers) as ws:
                    await ws.send(json.dumps({"type": "hello", "version": 1, "features": {}}))
                    reply = json.loads(await asyncio.wait_for(ws.recv(), 5))
                    refused = reply.get("type") != "hello"
            except Exception:
                refused = True
            assert refused
        finally:
            await server.close()

    asyncio.run(run())


def test_a_record_with_an_empty_client_id_authorizes_nothing(tmp_path):
    import pytest

    store = PairingStore(tmp_path / "pairing.json")
    with pytest.raises(ValueError):  # the store never keeps such a record
        store.store_link_key(KITCHEN, "", KEY)
    store.store_link_key(KITCHEN, CLIENT, KEY)
    assert store.authorize_link(KITCHEN, "") is False  # and an empty header is never a credential
    assert store.authorize_link(KITCHEN, CLIENT) is True


def test_a_paired_unit_can_start_a_new_exchange_on_the_plain_port(tmp_path):
    """Decision 39 must not turn a plain pairing request into a session: a paired unit that sends Pair-Exchange: 1 gets the exchange (pk_h)."""

    async def run():
        store = PairingStore(tmp_path / "pairing.json")
        store.store_link_key(KITCHEN, CLIENT, KEY)
        server = XiaozhiServer(store, None, vision_host="127.0.0.1", vision_port=0)
        server.link = ls.LinkSecurity(store)
        await server.start("127.0.0.1", 0)
        try:
            import base64
            import os

            port = server._server.sockets[0].getsockname()[1]
            headers = {"Device-Id": KITCHEN, "Client-Id": CLIENT, "Protocol-Version": "1", "Pair-Exchange": "1"}
            async with connect(f"ws://127.0.0.1:{port}", additional_headers=headers) as ws:
                await ws.send(json.dumps({"type": "pair_start", "pk_u": base64.b64encode(os.urandom(32)).decode()}))
                reply = json.loads(await asyncio.wait_for(ws.recv(), 5))
                assert "pk_h" in reply
        finally:
            await server.close()

    asyncio.run(run())

