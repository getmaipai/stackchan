"""The virtual unit's pairing, sealed key, encrypted link and time source tools (firmware SF128, SF131, SF132, SF135), against the firmware track's written shapes.
The seal checks use the known-answer vector of scripts/seal-vector.py and, for the host half, the real maipai_body/tailnet_seal.py."""
import base64
import importlib.util
import json
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]


def _load(name, rel):
    spec = importlib.util.spec_from_file_location(name, ROOT / rel)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


vunit = _load("vunit_link_test", "scripts/virtual-unit/vunit.py")
vector = _load("seal_vector_link_test", "scripts/seal-vector.py")
K, CHALLENGE, KEY, PEER = vector.K, vector.CHALLENGE, vector.KEY, vector.PEER.decode()
VECTOR_B64 = "ASDEytIn0bLg7ms+xvgnU8+MsPmgd8gi3/pqvZ0+nlmPnmtqszRKd8K/gYZwARsGdfo="


@pytest.fixture()
def u():
    with vunit.VirtualUnit() as unit:
        yield unit


def paired(u, compiled=True):
    u.call("sim.tailnet.setup", {"compiled": compiled})
    u.call("sim.link.setup", {"key_hex": K.hex()})


def sealed(challenge=CHALLENGE, key=KEY, peer=PEER, enabled=True, now=False, k=K):
    return base64.b64encode(vector.seal(k, challenge, key, peer.encode(), enabled, now)).decode()


# ---- the digit pairing is gone (patch SF148): the unit answers no self.link.pair, a robot is adopted by cable

def test_the_digit_pairing_tool_is_gone(u):
    assert "self.link.pair" not in u.tool_names


def test_forget_is_refused_while_the_unit_is_locked(u):
    a = u.state.setdefault("apps", {}); a.setdefault("locked", False)
    a["locked"] = True
    assert u.call("self.link.forget", {})["code"] == "locked"


def test_forget_erases_the_key_and_says_so(u):
    paired(u)
    u.call("self.link.set_encrypted", {"enabled": True})
    assert u.call("self.tailnet.status")["link_encrypted"] is True
    assert u.call("self.link.forget", {})["ok"] is True
    assert u.call("sim.link.events")["events"][-1] == {"kind": "link_paired", "paired": False}
    status = u.call("self.tailnet.status")
    assert status["paired"] is False and status["link_encrypted"] is False
    assert u.call("self.link.set_encrypted", {"enabled": True})["error"] == "not_paired"


def test_features_announce_the_new_tools(u):
    f = u.call("self.version.get")["features"]
    assert f["time_source"] is True and "link_proof" not in f                   # unpaired: no proof word
    paired(u)
    assert u.call("self.version.get")["features"]["link_proof"] is True
    assert u.call("self.tailnet.status")["sealed_key"] is True


# ---- the sealed tailnet key

def test_known_answer_vector_opens_and_saves_the_key(u):
    paired(u)
    assert base64.b64encode(vector.seal(K, CHALLENGE, KEY, PEER.encode(), True, False)).decode() == VECTOR_B64     # the vector itself
    u.state["link"]["challenge"], u.state["link"]["challenge_at"] = CHALLENGE, u.now_ms
    out = u.call("self.tailnet.set_sealed", {"sealed": VECTOR_B64, "peer": PEER, "enabled": True})
    assert out == {"ok": True, "restart": False}
    status = u.call("self.tailnet.status")
    assert status["key_saved"] is True and status["peer_saved"] is True and status["enabled"] is True
    assert KEY.decode() not in json.dumps(u.log)                                        # the key is never echoed or logged
    assert u.call("self.tailnet.set_sealed", {"sealed": VECTOR_B64})["error"] == "no_challenge"      # single use: a replay is refused


def test_seal_then_join_with_the_fake_key_and_a_wrong_key_fails_to_join(u):
    paired(u)
    ch = base64.b64decode(u.call("self.tailnet.seal_challenge")["challenge"])
    assert u.call("self.tailnet.set_sealed", {"sealed": sealed(ch, now=True), "peer": PEER, "enabled": True, "now": True})["ok"] is True
    assert u.call("self.tailnet.status")["state"] == "connecting"
    u.jump(3_500)
    status = u.call("self.tailnet.status")
    assert status["joined"] is True and status["ready"] is True and status["ip"] == "100.64.0.9"
    # a second unit state: a key without the mark does not join
    with vunit.VirtualUnit() as v:
        paired(v)
        ch = base64.b64decode(v.call("self.tailnet.seal_challenge")["challenge"])
        v.call("self.tailnet.set_sealed", {"sealed": sealed(ch, key=b"tskey-auth-FAKETESTKEY1111111111", peer=PEER, now=True), "peer": PEER, "enabled": True, "now": True})
        v.jump(3_500)
        assert v.call("self.tailnet.status")["state"] == "failed"


def test_seal_challenge_errors_and_reuse(u):
    assert u.call("self.tailnet.seal_challenge")["error"] == "not_paired"
    paired(u)
    first = u.call("self.tailnet.seal_challenge")
    assert first["ok"] and first["expires_s"] == 120 and len(base64.b64decode(first["challenge"])) == 16
    u.jump(30_000)
    again = u.call("self.tailnet.seal_challenge")
    assert again["challenge"] == first["challenge"] and again["expires_s"] == 90         # the same challenge while one is live
    u.state["apps"]["locked"] = True
    assert u.call("self.tailnet.seal_challenge")["error"] == "locked"
    assert u.call("self.tailnet.set_sealed", {"sealed": "AA=="})["error"] == "locked"


def test_set_sealed_error_words(u):
    assert u.call("self.tailnet.set_sealed", {"sealed": "AA=="})["error"] == "not_compiled"
    u.call("sim.tailnet.setup", {"compiled": True})
    assert u.call("self.tailnet.set_sealed", {"sealed": "AA=="})["error"] == "not_paired"
    paired(u)
    assert u.call("self.tailnet.set_sealed", {"sealed": "AA=="})["error"] == "no_challenge"
    ch = base64.b64decode(u.call("self.tailnet.seal_challenge")["challenge"])
    u.jump(121_000)
    assert u.call("self.tailnet.set_sealed", {"sealed": sealed(ch)})["error"] == "expired"
    ch = base64.b64decode(u.call("self.tailnet.seal_challenge")["challenge"])
    flipped = bytearray(base64.b64decode(sealed(ch, peer=""))); flipped[5] ^= 1
    assert u.call("self.tailnet.set_sealed", {"sealed": base64.b64encode(bytes(flipped)).decode()})["error"] == "bad_seal"
    ch = base64.b64decode(u.call("self.tailnet.seal_challenge")["challenge"])
    assert u.call("self.tailnet.set_sealed", {"sealed": sealed(ch, key=b"tskey-auth-FAKETESTKEY00000000!", peer="")})["error"] == "bad_key"
    ch = base64.b64decode(u.call("self.tailnet.seal_challenge")["challenge"])
    assert u.call("self.tailnet.set_sealed", {"sealed": sealed(ch, peer="10.0.0.1"), "peer": "10.0.0.1"})["error"] == "bad_address"


def test_changed_peer_is_a_bad_seal_and_five_bad_seals_lock_out_for_five_minutes(u):
    paired(u)
    ch = base64.b64decode(u.call("self.tailnet.seal_challenge")["challenge"])
    assert u.call("self.tailnet.set_sealed", {"sealed": sealed(ch, peer="100.64.0.7"), "peer": "100.64.0.8"})["error"] == "bad_seal"   # the peer is inside the tag
    for _ in range(4):
        ch = base64.b64decode(u.call("self.tailnet.seal_challenge")["challenge"])
        assert u.call("self.tailnet.set_sealed", {"sealed": sealed(ch, k=bytes(range(1, 33)))})["error"] == "bad_seal"
    assert u.call("self.tailnet.seal_challenge")["error"] == "locked_out"
    assert u.call("self.tailnet.set_sealed", {"sealed": "AA=="})["error"] == "locked_out"
    u.jump(301_000)
    ch = base64.b64decode(u.call("self.tailnet.seal_challenge")["challenge"])                 # works again after five minutes
    assert u.call("self.tailnet.set_sealed", {"sealed": sealed(ch, peer="")})["ok"] is True


def test_the_hosts_own_sealer_works_against_the_unit(u):
    from maipai_body.tailnet_seal import SealRefused, send_sealed_key
    paired(u)
    restart = send_sealed_key(lambda name, args: u.call(name, args), bytearray(KEY), K, peer=PEER, enabled=True)
    assert restart is False and u.call("self.tailnet.status")["key_saved"] is True
    with pytest.raises(SealRefused) as err:                                                      # a host with another K is told bad_seal, nothing saved
        send_sealed_key(lambda name, args: u.call(name, args), bytearray(b"tskey-auth-FAKETESTKEY2222222222"), bytes(range(1, 33)), peer=PEER)
    assert err.value.code == "bad_seal"


# ---- the time source

def test_time_source_set_get_status(u):
    assert u.call("self.time.get_source") == {"ok": True, "source": "host"}
    assert u.call("self.time.status")["error"] == "no_reply"                                     # nothing has set the clock yet
    u.call("self.clock.set", {"epoch": 1_800_000_000})
    status = u.call("self.time.status")
    assert status["error"] == "none" and status["source"] == "host" and status["last_sync_age_s"] == 0
    u.jump(90_000)
    assert u.call("self.time.status")["last_sync_age_s"] == 90
    assert u.call("self.time.set_source", {"source": "192.0.2.5"}) == {"ok": True, "source": "192.0.2.5"}
    assert u.call("self.time.get_source")["source"] == "192.0.2.5"
    assert u.call("self.time.status")["error"] == "none"
    u.call("sim.time.setup", {"network": False})
    assert u.call("self.time.status")["error"] == "network_down"
    u.call("sim.time.setup", {"network": True}); u.jump(90_000_000)
    assert u.call("self.time.status")["error"] == "stale"
    assert u.call("self.version.get")["features"]["time_source"] is True


@pytest.mark.parametrize("source,word", [("", "source_empty"), ("a" * 64, "source_too_long"), ("time server", "source_bad_character"), ("localhost", "source_not_an_address")])
def test_time_source_errors(u, source, word):
    out = u.call("self.time.set_source", {"source": source})
    assert out["ok"] is False and out["error"] == word and out["text"]
    assert u.call("self.time.get_source")["source"] == "host"
    u.call("sim.time.setup", {"fail_save": True})
    assert u.call("self.time.set_source", {"source": "192.0.2.5"})["error"] == "source_not_saved"


def test_a_server_that_does_not_answer_reports_no_reply(u):
    u.call("sim.time.setup", {"answers": False})
    u.call("self.time.set_source", {"source": "time.example.com"})
    assert u.call("self.time.status")["error"] == "no_reply"


# ---- renamed games, hidden aliases

def test_games_use_the_new_ids_and_answer_to_the_old_ones(u):
    names = json.loads((ROOT / "schema/game-names.json").read_text())["games"]
    listed = [g["id"] for g in u.call("self.game.list")["games"]]
    packs = [g for g in names if g["id"] in listed and g["old_ids"]]       # the data packs; the grid games are not on the virtual unit
    assert len(packs) == 3
    for g in packs:
        for old in g["old_ids"]:
            assert old not in listed                                                    # an old id is never listed
            assert u.call("self.game.scores", {"name": old})["game"] == g["id"]          # but it still answers, as the new id
    first = next(g for g in packs if g["old_ids"])
    assert u.call("self.game.start", {"name": first["old_ids"][0]}) == {"ok": True}
    u.call("self.game.stop")
    assert first["old_ids"][0] not in u.call("self.game.start", {"name": "nonsense"})["error"]   # the refusal text lists new ids only


# ---- the pending list

def test_pending_tools_leave_the_list_when_the_schema_has_them():
    pending = json.loads((ROOT / "scripts/virtual-unit/tools-pending.json").read_text())
    schema = json.loads((ROOT / "schema/tools.json").read_text())["tools"]
    held = sorted(n for n in pending["tools"] if n in schema)
    assert not held, f"schema/tools.json lists {held} now: delete them from scripts/virtual-unit/tools-pending.json"
    assert set(pending["arguments"]) == set(pending["tools"]) and set(pending["user_only"]) <= set(pending["tools"])
