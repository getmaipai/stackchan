# ruff: noqa: E501
"""Pairing requests: they expire everywhere, one address cannot use up the room, and a cue that cannot be renewed stops the action."""

from __future__ import annotations

from pathlib import Path

import pytest
from maipai_body import remote_activity as ra
from maipai_body import settings_hooks
from maipai_body.unit_extras import ExtrasError
from maipai_body.unit_remote import FIND_END


class Clocks:
    def __init__(self) -> None:
        self.mono, self.wall = 1000.0, 1_800_000_000.0

    def advance(self, seconds: float) -> None:
        self.mono += seconds
        self.wall += seconds


def _store(tmp_path: Path) -> tuple[ra.RemoteStore, Clocks]:
    clocks = Clocks()
    return ra.RemoteStore(tmp_path / "r.json", clock=lambda: clocks.mono, wall=lambda: clocks.wall), clocks


def _with_entries(store: ra.RemoteStore, entries: list[dict]) -> None:
    data = store._read()
    data["controllers"] = entries
    store._file.write(data)


def test_an_expired_request_is_not_listed_and_cannot_be_allowed(tmp_path: Path) -> None:
    store, clocks = _store(tmp_path)
    request = store.pair("Phone", "en", source="192.0.2.5")
    clocks.advance(ra.WAITING_EXPIRES_S + 1)
    assert store.controllers() == []
    with pytest.raises(ExtrasError):
        store.allow(request["id"], "en")
    assert store.find(request["token"]) is None


def test_a_request_inside_the_window_can_still_be_allowed(tmp_path: Path) -> None:
    store, clocks = _store(tmp_path)
    request = store.pair("Phone", "en", source="192.0.2.5")
    clocks.advance(ra.WAITING_EXPIRES_S - 5)
    store.allow(request["id"], "en")
    assert store.controllers()[0]["status"] == "paired"
    clocks.advance(10 * ra.WAITING_EXPIRES_S)
    assert store.controllers()[0]["status"] == "paired"  # a paired controller never expires


@pytest.mark.parametrize("stamp", [None, "yesterday", "", True, float("nan"), 1_900_000_000.0])
def test_a_missing_invalid_or_future_stamp_counts_as_expired(tmp_path: Path, stamp) -> None:
    store, _ = _store(tmp_path)
    entry = {"id": "aa11", "label": "Old", "token_hash": "x", "status": "waiting", "asked": "then"}
    if stamp is not None:
        entry["asked_ts"] = stamp
    _with_entries(store, [entry])
    assert store.controllers() == []
    request = store.pair("New", "en", source="192.0.2.5")  # and the bad entry cannot crash a new request
    assert request["status"] == "waiting"


def test_one_address_is_limited_but_another_still_pairs(tmp_path: Path) -> None:
    store, _ = _store(tmp_path)
    for n in range(ra.PAIR_PER_MINUTE):
        made = store.pair(f"a{n}", "en", source="192.0.2.5")
        store.revoke(made["id"], "en")  # the owner clears each one, so only the rate rule is under test
    with pytest.raises(ExtrasError):
        store.pair("again", "en", source="192.0.2.5")
    assert store.pair("Mine", "en", source="192.0.2.77")["status"] == "waiting"


def test_one_address_cannot_take_every_waiting_slot(tmp_path: Path) -> None:
    store, clocks = _store(tmp_path)
    taken = 0
    for n in range(ra.MAX_WAITING):
        clocks.advance(61)  # past the minute limit each time, so only the slot rule is under test
        try:
            store.pair(f"flood{n}", "en", source="192.0.2.5")
            taken += 1
        except ExtrasError:
            break
    assert taken == ra.MAX_WAITING_PER_SOURCE < ra.MAX_WAITING
    assert store.pair("Mine", "en", source="192.0.2.77")["status"] == "waiting"


def test_the_stored_entry_keeps_no_address_and_the_list_shows_none(tmp_path: Path) -> None:
    store, _ = _store(tmp_path)
    store.pair("Phone", "en", source="192.0.2.5")
    assert "192.0.2.5" not in (tmp_path / "r.json").read_text()
    assert all("src" not in c and "source" not in c for c in store.controllers())


def test_the_server_sets_the_source_for_the_pairing_route_only() -> None:
    body: dict = {"label": "x"}
    settings_hooks.prepare_body("/api/stackchan/remote-access/pair", body, "192.0.2.9")
    assert body["_source"] == "192.0.2.9"
    other: dict = {}
    settings_hooks.prepare_body("/api/stackchan/remote-access/act", other, "192.0.2.9")
    assert "_source" not in other


def test_a_find_cue_that_cannot_be_renewed_stops_the_action_and_never_sends_token_zero() -> None:
    now = [0.0]
    cue = ra.RemoteCue("find", 7, lambda: 0, lambda: now[0])
    assert cue.marker("self.audio.play_sound", {"find": 1}) == {"source": "remote", "token": 7}
    now[0] = ra.FIND_RENEW_S + 1
    with pytest.raises(ExtrasError):
        cue.marker("self.audio.play_sound", {"find": 1})
    with pytest.raises(ExtrasError):  # it stays stopped
        cue.marker("self.robot.set_head_angles", {})
    assert cue.marker("self.audio.play_sound", {"find": FIND_END}) == {}  # ending the find needs no cue
