"""The provisional pairing record: stored BEFORE the flash so the robot's first connection already finds it, final when the robot is seen, gone on any failure.
The fake unit sends the real header shapes (docs/design/provisioning.md, "What the robot sends to the host"): Device-Id the lowercase Wi-Fi MAC with colons,
Client-Id a UUID v4 made at first boot, Authorization Bearer <token>. Placement: host-side test."""
from __future__ import annotations

import hashlib
import secrets
import uuid

from maipai_body.bodies.stackchan.xiaozhi.pairing import PairingStore

MAC = "02:00:5e:00:53:01"
OTHER = "02:00:5e:00:53:02"


def make(tmp_path):
    return PairingStore(tmp_path / "pairing.json")


def digest(token):
    return hashlib.sha256(token.encode()).hexdigest()


def test_a_robot_that_connects_early_is_accepted_by_device_id_and_token_and_binds_its_client_id(tmp_path):
    store, token = make(tmp_path), secrets.token_urlsafe(32)
    store.begin_provisional(MAC, secrets.token_bytes(32), digest(token))  # before the flash
    client = str(uuid.uuid4())  # made by the robot at first boot: the host cannot know it
    assert store.authorize(MAC, client, token) is True
    assert store.authorize(MAC, client, token) is True  # reconnects keep working
    assert store.authorize(MAC, str(uuid.uuid4()), token) is False  # another client id is not this robot once bound
    store.end_provisional(MAC, keep=True)
    assert store.authorize(MAC, client, token) is True
    assert "provisional" not in store.paired_devices()[MAC]


def test_a_robot_that_connects_late_still_finds_the_record_and_one_that_never_comes_leaves_nothing(tmp_path):
    store, token = make(tmp_path), secrets.token_urlsafe(32)
    store.begin_provisional(MAC, secrets.token_bytes(32), digest(token))
    assert store.paired_devices()[MAC]["provisional"] is True  # waiting, as long as the job waits
    store.end_provisional(MAC, keep=False)  # timeout, cancel or failure
    assert MAC not in store.paired_devices()
    assert store.authorize(MAC, str(uuid.uuid4()), token) is False


def test_a_failed_rebuild_puts_the_old_pairing_back(tmp_path):
    store, old_token, new_token = make(tmp_path), secrets.token_urlsafe(32), secrets.token_urlsafe(32)
    old_client = str(uuid.uuid4())
    store.adopt_prepaired(MAC, secrets.token_bytes(32), digest(old_token))
    assert store.authorize(MAC, old_client, old_token)
    previous = store.begin_provisional(MAC, secrets.token_bytes(32), digest(new_token))
    assert previous is not None and store.authorize(MAC, str(uuid.uuid4()), old_token) is False  # the new record replaced the old one for now
    store.end_provisional(MAC, keep=False, previous=previous)
    assert store.authorize(MAC, old_client, old_token) is True  # and the old one is back


def test_a_final_record_is_never_removed_by_a_late_end_call(tmp_path):
    store, token = make(tmp_path), secrets.token_urlsafe(32)
    store.begin_provisional(MAC, secrets.token_bytes(32), digest(token))
    store.end_provisional(MAC, keep=True)
    store.end_provisional(MAC, keep=False)  # a stray cleanup after success changes nothing
    assert MAC in store.paired_devices()


def test_a_second_robot_is_not_accepted_by_the_first_robots_token(tmp_path):
    store, token = make(tmp_path), secrets.token_urlsafe(32)
    store.begin_provisional(MAC, secrets.token_bytes(32), digest(token))
    assert store.authorize(OTHER, str(uuid.uuid4()), token) is False


def test_each_refusal_has_a_readable_reason_and_no_secret(tmp_path):
    store, token = make(tmp_path), secrets.token_urlsafe(32)
    client = str(uuid.uuid4())
    assert "unknown device id" in store.reject_reason(MAC, client, token)
    store.begin_provisional(MAC, secrets.token_bytes(32), digest(token))
    assert store.reject_reason(MAC, client, None) == "no Bearer token was sent"
    reason = store.reject_reason(MAC, client, "not-the-token")
    assert reason == "token mismatch (provisional record)" and token not in reason and "not-the-token" not in reason
    assert store.authorize(MAC, client, token)
    assert store.reject_reason(MAC, str(uuid.uuid4()), token) == "client id mismatch"
