"""PairingStore.expect_device: the interim pre-approval for a robot that was just written over the USB cable (docs/design/install-wizard.md).

A device id registered with ``expect_device`` is approved by its first pairing request inside the window, with no six digits. Any other device id
is never approved this way, the approval is used once, and it expires.
"""

import json
import time

import pytest

from maipai_body.bodies.stackchan.xiaozhi.pairing import PairingStore

ROBOT = "aa:bb:cc:dd:ee:01"
OTHER = "aa:bb:cc:dd:ee:02"
CLIENT = "11111111-2222-3333-4444-555555555555"


def test_the_expected_device_is_approved_with_no_digits_and_gets_its_token():
    store = PairingStore()
    store.expect_device(ROBOT, 900)
    request = store.request(ROBOT, CLIENT)
    assert request.pre_approved is True
    assert request.token and store.authorize(ROBOT, CLIENT, request.token)
    assert ROBOT in store.allowed_device_ids()
    assert store.pending() == ()
    assert request.token not in repr(request)  # the token never reaches a log line through the object's text


def test_another_device_id_is_not_approved():
    store = PairingStore()
    store.expect_device(ROBOT, 900)
    other = store.request(OTHER, CLIENT)
    assert other.pre_approved is False and other.token is None
    assert OTHER not in store.allowed_device_ids()
    assert [r.device_id for r in store.pending()] == [OTHER]
    assert store.expecting(ROBOT) is True  # the other robot's knock did not use it up


def test_the_approval_expires():
    store = PairingStore()
    store.expect_device(ROBOT, 900, now=time.time() - 1000)
    assert store.expecting(ROBOT) is False
    request = store.request(ROBOT, CLIENT)
    assert request.pre_approved is False
    assert ROBOT not in store.allowed_device_ids()


def test_it_works_inside_the_window_and_only_once():
    store = PairingStore()
    store.expect_device(ROBOT, 900, now=time.time() - 800)
    assert store.request(ROBOT, CLIENT).pre_approved is True
    store.revoke(ROBOT)
    again = store.request(ROBOT, CLIENT)
    assert again.pre_approved is False
    assert ROBOT not in store.allowed_device_ids()


def test_an_expectation_can_be_canceled():
    store = PairingStore()
    store.expect_device(ROBOT, 900)
    store.cancel_expected(ROBOT)
    assert store.request(ROBOT, CLIENT).pre_approved is False


def test_a_manual_approval_uses_the_expectation_up():
    store = PairingStore()
    store.request(ROBOT, CLIENT)  # a knock before the install was announced
    store.expect_device(ROBOT, 900)
    store.approve(ROBOT, CLIENT)
    assert store.expecting(ROBOT) is False


def test_the_id_form_is_the_one_the_store_uses_and_a_bad_id_is_refused_in_plain_words():
    store = PairingStore()
    store.expect_device(ROBOT.upper(), 900)  # the unit reports lower case; either spelling matches
    assert store.request(ROBOT, CLIENT).pre_approved is True
    with pytest.raises(ValueError, match="MAC address"):
        store.expect_device("not-a-mac", 900)
    with pytest.raises(ValueError, match="positive"):
        store.expect_device(ROBOT, 0)


def test_the_expectation_is_shared_by_the_dashboard_and_the_service_through_the_file(tmp_path):
    path = tmp_path / "pairing.json"
    dashboard, service = PairingStore(path), PairingStore(path)
    dashboard.expect_device(ROBOT, 900)
    assert json.loads(path.read_text())["expected"]
    assert service.request(ROBOT, CLIENT).pre_approved is True
    assert dashboard.expecting(ROBOT) is False  # one use, across both processes


def test_the_old_file_without_the_new_key_still_loads(tmp_path):
    path = tmp_path / "pairing.json"
    path.write_text(json.dumps({"devices": {}, "enrollments": {}, "pending": {}}))
    assert PairingStore(path).request(ROBOT, CLIENT).pre_approved is False


# adopt_prepaired: the robot was written over the USB cable with K and a token in its record (docs/design/install-wizard.md, Pre-pairing)

KEY = bytes(range(32))
TOKEN = "tok_Prepaired-0123456789-abcdefghij_klmn"
OTHER_CLIENT = "99999999-8888-7777-6666-555555555555"


def _digest(token=TOKEN):
    import hashlib

    return hashlib.sha256(token.encode()).hexdigest()


def test_a_prepaired_robot_has_its_key_and_token_under_one_record_and_the_link_stays_plain():
    store = PairingStore()
    store.adopt_prepaired(ROBOT.upper(), KEY, _digest())
    assert store.link_key(ROBOT) == KEY
    assert ROBOT in store.allowed_device_ids()
    assert store.link_mode(ROBOT) == "allowed"
    assert store.link_material(ROBOT) == _digest()  # the token digest is kept next to K: both credentials are in one record


def test_the_first_connection_with_the_right_token_binds_the_robots_client_id():
    store = PairingStore()
    store.adopt_prepaired(ROBOT, KEY, _digest())
    assert store.authorize(ROBOT, CLIENT, TOKEN) is True
    assert store.authorize(ROBOT, CLIENT, TOKEN) is True and store.authorize_link(ROBOT, CLIENT) is True
    assert store.authorize(ROBOT, OTHER_CLIENT, TOKEN) is False  # bound once: another client id is not accepted
    assert store.link_key(ROBOT) == KEY  # binding did not touch K


def test_nothing_authorizes_the_robot_before_its_client_id_is_bound_except_the_token():
    store = PairingStore()
    store.adopt_prepaired(ROBOT, KEY, _digest())
    assert store.authorize_link(ROBOT, CLIENT) is False and store.authorize_link(ROBOT, "") is False
    assert store.authorize(ROBOT, CLIENT, "wrong-token") is False
    assert store.authorize(ROBOT, "not-a-uuid", TOKEN) is False
    assert store.authorize(ROBOT, CLIENT, None) is False
    assert store.authorize_link(ROBOT, CLIENT) is False  # none of the refusals bound anything


def test_a_prepaired_record_is_shared_through_the_file_and_the_binding_is_saved(tmp_path):
    path = tmp_path / "pairing.json"
    PairingStore(path).adopt_prepaired(ROBOT, KEY, _digest())
    service = PairingStore(path)
    assert service.authorize(ROBOT, CLIENT, TOKEN) is True
    assert PairingStore(path).authorize_link(ROBOT, CLIENT) is True
    assert (path.stat().st_mode & 0o777) == 0o600
    assert TOKEN not in path.read_text()  # only the digest is stored


def test_two_prepaired_robots_keep_their_keys_apart():
    store = PairingStore()
    other_key = bytes(reversed(range(32)))
    store.adopt_prepaired(ROBOT, KEY, _digest())
    store.adopt_prepaired(OTHER, other_key, _digest("another-token-value-0123456789"))
    assert store.link_key(ROBOT) == KEY and store.link_key(OTHER) == other_key
    assert store.authorize(OTHER, CLIENT, TOKEN) is False


def test_a_prepaired_record_replaces_an_older_pairing_and_can_be_revoked():
    store = PairingStore()
    store.store_link_key(ROBOT, CLIENT, bytes(32))
    store.adopt_prepaired(ROBOT, KEY, _digest())
    assert store.link_key(ROBOT) == KEY and store.link_proven(ROBOT) is False
    assert store.revoke(ROBOT) is True and store.link_key(ROBOT) is None


def test_adopt_prepaired_refuses_bad_input_in_plain_words():
    store = PairingStore()
    with pytest.raises(ValueError, match="32 bytes"):
        store.adopt_prepaired(ROBOT, b"short", _digest())
    with pytest.raises(ValueError, match="MAC address"):
        store.adopt_prepaired("nope", KEY, _digest())
    with pytest.raises(ValueError, match="64 lower-case hex"):
        store.adopt_prepaired(ROBOT, KEY, "abc")
    assert store.allowed_device_ids() == frozenset()
