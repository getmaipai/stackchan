"""Pairing, the encrypted link, the sealed tailnet key and the time source on the virtual unit (firmware patches SF35, SF105, SF128, SF131, SF132, SF135).

Written by hand from the firmware track's notes (firmware-state.md: "SEALED KEY WIRE SHAPE v1 AMENDED", "PAIRING FROM THE HOST SIDE", "b130", SF135) and the known-answer
vector of scripts/seal-vector.py. The unit side of the seal is written out here with hashlib and hmac only, not with the host's own code (maipai_body/tailnet_seal.py), so a
host test against this unit checks the wire shape instead of repeating it. Not modeled: the real key exchange (the host and unit crypto is key_exchange in e2e_extra.py),
the encrypted listener itself, the screen pixels of the pairing banner (the text is kept in sim.link.screen).

Controls of the rig (not firmware tools, answered by name, no schema row): sim.link.approve {digits} (the owner types the digits on the host page), sim.link.tap {button} (keep or
cancel on the robot), sim.link.events (drain the pushed events), sim.link.screen, sim.link.setup {key_hex, network, fail}, sim.tailnet.setup {compiled}, sim.time.setup {...}.
"""
import base64
import hashlib
import hmac
import ipaddress
import re

from tools import tool
from tools.apps import app

DIGITS = "123456"                      # the six digits the stand-in shows (the real unit makes its own)
PAIR_TOTAL_S, KEEP_S, DIGITS_REPEAT_S = 330, 60, 4
CHALLENGE_S, LOCKOUT_AFTER, LOCKOUT_S = 120, 5, 300
SEAL_INFO = b"maipai tailnet key seal v1"
DEFAULT_K = bytes(range(32))           # the pairing key K a stand-in pairing stores: the vector's K (a fixed fake, never a real key)
JOIN_MS = 3000
FAKE_KEY_MARK = "FAKETESTKEY0000"          # a key with this mark joins; any other key fails to join (the fake coordination server)
PAIR_TEXT = {
    "locked": "the unit is locked: unlock it first",
    "already_paired": "the unit already holds a link key: erase it first with self.link.forget",
    "bad_address": "the pairing address must be a plain ws:// address",
    "already_running": "a pairing is already running",
    "no_key": "no key could be made: try again",
    "no_connection": "no connection: check the Wi-Fi",
}
SCREEN = {
    "waiting": "Type {d} on the host to pair",
    "keep": "Keep this pairing? Tap Keep within 60 seconds.",
    "paired": "Paired. The link stays plain until the encrypted link is switched on.",
    "mismatch": "Not paired: the code did not match. Nothing changed.",
    "cancel": "Not paired: you cancelled. Nothing changed.",
    "slow": "Pairing took too long. Try again.",
    "rejected": "The host did not accept this robot's pairing. Pair it again from the web app.",
}


def link(u):
    s = u.state.setdefault("link", {"key": None, "encrypted": False, "pair": None, "events": [], "screen": "", "server": "ws://192.0.2.10:8003", "network": True, "fail": "",
                                    "challenge": None, "challenge_at": 0, "bad_seals": 0, "locked_out_until": 0, "serial": 0, "rejected_until": 0})
    _tick(u, s)
    return s


def _event(s, **fields):
    s["events"].append(fields)


def _tick(u, s):
    """Time driven changes, applied on every call: the keep window, the whole exchange, the repeated digits."""
    p = s["pair"]
    if not p:
        return
    now = u.now_ms
    if p["phase"] == "keep" and now >= p["keep_deadline"]:
        s["pair"], s["screen"] = None, SCREEN["slow"]
    elif now >= p["started"] + PAIR_TOTAL_S * 1000:
        s["pair"], s["screen"] = None, SCREEN["slow"]


def features(u):
    s = link(u)
    return {"time_source": True, "tailnet_seal": True, **({"link_proof": True} if s["key"] else {})}


def _refuse(code):
    return {"ok": False, "code": code, "error": PAIR_TEXT[code]}


@tool("self.link.forget")
def link_forget(u, a):
    s = link(u)
    if app(u)["locked"]:
        return _refuse("locked")
    had = s["key"] is not None
    s["key"], s["encrypted"], s["challenge"] = None, False, None
    _event(s, kind="link_paired", paired=False)
    return {"ok": True, "was_paired": had}


@tool("self.link.set_encrypted")
def link_set_encrypted(u, a):
    s = link(u)
    if app(u)["locked"]:
        return {"ok": False, "error": "locked"}
    if s["key"] is None:
        return {"ok": False, "error": "not_paired"}
    s["encrypted"] = bool(a.get("enabled", False))
    return {"ok": True, "enabled": s["encrypted"]}


@tool("sim.link.events")
def sim_events(u, a):
    s = link(u)
    out, s["events"] = list(s["events"]), []
    return {"ok": True, "events": out}


@tool("sim.link.screen")
def sim_screen(u, a):
    """What the pairing banner says now. The digits are shown again every 4 s while the pairing waits, so they stay up for the whole exchange."""
    s = link(u)
    return {"ok": True, "text": s["screen"], "digits_up": bool(s["pair"] and s["pair"]["phase"] == "waiting"), "repeat_s": DIGITS_REPEAT_S}


@tool("sim.link.setup")
def sim_link_setup(u, a):
    """Test setup: network (bool), fail ("no_key" or ""), key_hex (give the unit a pairing key), server (the saved host address), rejected (the unit saw proof_rejected)."""
    s = link(u)
    if "network" in a: s["network"] = bool(a["network"])
    if "fail" in a: s["fail"] = str(a["fail"])
    if "server" in a: s["server"] = str(a["server"])
    if "key_hex" in a: s["key"] = bytes.fromhex(a["key_hex"]) if a["key_hex"] else None
    if a.get("rejected"):
        s["screen"], s["rejected_until"] = SCREEN["rejected"], u.now_ms + 300_000
    return {"ok": True, "paired": s["key"] is not None}


# ------------------------------------------------------------------ the sealed key

def _hkdf64(ikm, salt):
    prk = hmac.new(salt, ikm, hashlib.sha256).digest()
    t1 = hmac.new(prk, SEAL_INFO + b"\x01", hashlib.sha256).digest()
    t2 = hmac.new(prk, t1 + SEAL_INFO + b"\x02", hashlib.sha256).digest()
    return t1 + t2


def open_seal(k, challenge, message, peer, enabled, now):
    """The unit's side: returns the key bytes, or None when the tag does not match. Constant time compare."""
    if len(message) < 2 + 16 or message[0] != 1 or message[1] != len(message) - 18:
        return None
    n, ct, tag = message[1], message[2:-16], message[-16:]
    okm = _hkdf64(k, challenge)
    enc, mac = okm[:32], okm[32:]
    pe = peer.encode()
    aux = len(pe).to_bytes(2, "big") + pe + bytes([1 if enabled else 0, 1 if now else 0])
    want = hmac.new(mac, b"v1" + challenge + n.to_bytes(2, "big") + ct + aux, hashlib.sha256).digest()[:16]
    if not hmac.compare_digest(want, tag):
        return None
    stream = b"".join(hmac.new(enc, i.to_bytes(4, "big"), hashlib.sha256).digest() for i in range((n + 31) // 32))[:n]
    return bytes(x ^ y for x, y in zip(ct, stream))


@tool("self.tailnet.seal_challenge")
def seal_challenge(u, a):
    s = link(u)
    if app(u)["locked"]:
        return {"ok": False, "error": "locked"}
    if s["key"] is None:
        return {"ok": False, "error": "not_paired"}
    if u.now_ms < s["locked_out_until"]:
        return {"ok": False, "error": "locked_out"}
    live = s["challenge"] and u.now_ms - s["challenge_at"] < CHALLENGE_S * 1000
    if not live:
        s["serial"] += 1
        s["challenge"] = hashlib.sha256(b"vu-challenge" + s["serial"].to_bytes(4, "big")).digest()[:16]   # fixed per count: a test can predict it
        s["challenge_at"] = u.now_ms
    left = CHALLENGE_S - (u.now_ms - s["challenge_at"]) // 1000
    return {"ok": True, "challenge": base64.b64encode(s["challenge"]).decode(), "expires_s": int(left)}   # the same challenge again while one is live


@tool("self.tailnet.set_sealed")
def set_sealed(u, a):
    s, t = link(u), _tail(u)
    if app(u)["locked"]:
        return {"ok": False, "error": "locked"}
    if not t["compiled"]:
        return {"ok": False, "error": "not_compiled"}
    if s["key"] is None:
        return {"ok": False, "error": "not_paired"}
    if u.now_ms < s["locked_out_until"]:
        return {"ok": False, "error": "locked_out"}
    challenge, at = s["challenge"], s["challenge_at"]
    s["challenge"] = None                                   # any attempt uses the challenge up, good or bad
    if challenge is None:
        return {"ok": False, "error": "no_challenge"}
    if u.now_ms - at >= CHALLENGE_S * 1000:
        return {"ok": False, "error": "expired"}
    peer, enabled, now = a.get("peer", ""), a.get("enabled", True), a.get("now", False)
    try:
        message = base64.b64decode(a.get("sealed", ""), validate=True)
    except ValueError:
        message = b""
    key = open_seal(s["key"], challenge, message, peer, enabled, now) if len(peer) <= 15 else None
    if key is None:
        s["bad_seals"] += 1
        if s["bad_seals"] >= LOCKOUT_AFTER:
            s["locked_out_until"], s["bad_seals"] = u.now_ms + LOCKOUT_S * 1000, 0
        return {"ok": False, "error": "bad_seal"}
    s["bad_seals"] = 0
    text = key.decode("ascii", "replace")
    if not (text.startswith("tskey-") and 20 <= len(key) <= 160 and re.fullmatch(r"[A-Za-z0-9_-]+", text)):
        return {"ok": False, "error": "bad_key"}
    if peer and not _peer_ok(peer):
        return {"ok": False, "error": "bad_address"}
    t["key"] = text                                         # never echoed, never logged
    if peer: t["peer"] = peer
    t["enabled"] = bool(enabled)
    if t["enabled"] and now: _start_join(u, t)
    return {"ok": True, "restart": False}


# ------------------------------------------------------------------ the private network

def _tail(u):
    return u.state.setdefault("tailnet2", {"compiled": False, "enabled": False, "key": "", "peer": "", "state": "off", "ip": "", "joined": False, "connect_at": 0})


def _peer_ok(peer):
    try:
        ip = ipaddress.ip_address(peer)
    except ValueError:
        return False
    return ip.version == 4 and ip in ipaddress.ip_network("100.64.0.0/10")


def _start_join(u, t):
    if t["key"] or t["joined"]:
        t["state"], t["connect_at"] = "connecting", u.now_ms


def _joined_tick(u, t):
    if t["state"] == "connecting" and u.now_ms - t["connect_at"] >= JOIN_MS:
        if FAKE_KEY_MARK in t["key"] or t["joined"]:
            t.update(state="up", joined=True, ip="100.64.0.9")
        else:
            t.update(state="failed")


@tool("sim.tailnet.setup")
def sim_tailnet_setup(u, a):
    t = _tail(u)
    if "compiled" in a: t["compiled"] = bool(a["compiled"])
    return {"ok": True, "compiled": t["compiled"]}


@tool("self.tailnet.set")
def tailnet_set(u, a):
    t = _tail(u)
    if app(u)["locked"]:
        return {"ok": False, "error": "locked"}
    if not t["compiled"]:
        if a.get("forget", False): return {"ok": False, "error": "not_compiled"}
    if a.get("forget", False):
        t.update(key="", peer="", enabled=False, state="off", ip="", joined=False)
        return {"ok": True, "restart": False, "forgotten": True}
    key, peer = a.get("key", ""), a.get("peer", "")
    if key and not re.fullmatch(r"[A-Za-z0-9_-]{20,256}", key): return {"ok": False, "error": "bad_key"}
    if peer and not _peer_ok(peer): return {"ok": False, "error": "bad_address"}
    if key: t["key"] = key
    if peer: t["peer"] = peer
    t["enabled"] = a.get("enabled", False)
    if t["enabled"] and a.get("now", False): _start_join(u, t)
    return {"ok": True, "restart": False}


@tool("self.tailnet.status")
def tailnet_status(u, a):
    t, s = _tail(u), link(u)
    _joined_tick(u, t)
    p = s["pair"]
    left = max(0, PAIR_TOTAL_S - (u.now_ms - p["started"]) // 1000) if p and p["phase"] == "waiting" else 0
    return {"compiled": t["compiled"], "enabled": t["enabled"], "guard_off": False, "key_saved": bool(t["key"]), "peer_saved": bool(t["peer"]), "joined": t["joined"],
            "state": t["state"], "ip": t["ip"], "ready": t["state"] == "up", "route": "home", "fails": 0, "refusal": 0, "relay": 0, "hub_relay": 0, "prefer": False,
            "internal_free": 0, "largest_block": 0, "sealed_key": True, "paired": s["key"] is not None, "link_encrypted": s["key"] is not None and s["encrypted"],
            "pairing": {"waiting": bool(p and p["phase"] == "waiting"), "expires_s": int(left)}}


# ------------------------------------------------------------------ the time source (SF135)

TIME_ERR = {"source_empty": "The time source is empty. Use host or the address of a time server.", "source_too_long": "The time source is too long. Use at most 63 characters.",
            "source_bad_character": "The time source has a character that is not allowed. Use letters, numbers, dots and dashes.",
            "source_not_an_address": "The time source is not an address. Use host or a server name such as time.example.com or 192.0.2.5.",
            "source_not_saved": "The time source could not be saved. Try again."}


def _time(u):
    return u.state.setdefault("time2", {"source": "host", "synced_ms": None, "offset_ms": 0, "network": True, "answers": True, "fail_save": False})


@tool("sim.time.setup")
def sim_time_setup(u, a):
    t = _time(u)
    for k in ("network", "answers", "fail_save"):
        if k in a: t[k] = bool(a[k])
    if "offset_ms" in a: t["offset_ms"] = int(a["offset_ms"])
    if a.get("synced_now"): t["synced_ms"] = u.now_ms
    return {"ok": True}


@tool("self.time.set_source")
def time_set_source(u, a):
    t = _time(u)
    src = a.get("source", "")
    if src == "":
        return {"ok": False, "error": "source_empty", "text": TIME_ERR["source_empty"]}
    if len(src) > 63:
        return {"ok": False, "error": "source_too_long", "text": TIME_ERR["source_too_long"]}
    if not re.fullmatch(r"[A-Za-z0-9.:-]+", src):
        return {"ok": False, "error": "source_bad_character", "text": TIME_ERR["source_bad_character"]}
    if src != "host" and not (re.fullmatch(r"\d{1,3}(\.\d{1,3}){3}", src) or re.fullmatch(r"[A-Za-z0-9-]+(\.[A-Za-z0-9-]+)+", src)):
        return {"ok": False, "error": "source_not_an_address", "text": TIME_ERR["source_not_an_address"]}
    if t["fail_save"]:
        return {"ok": False, "error": "source_not_saved", "text": TIME_ERR["source_not_saved"]}
    t["source"], t["synced_ms"] = src, None                 # a new source has not answered yet
    return {"ok": True, "source": src}


@tool("self.time.get_source")
def time_get_source(u, a):
    return {"ok": True, "source": _time(u)["source"]}


@tool("self.time.status")
def time_status(u, a):
    t = _time(u)
    if t["source"] == "host":                                # the host sets the clock (self.clock.set): that is the sync
        if app(u)["epoch"] is not None: t["synced_ms"] = app(u).get("clock_at", u.now_ms)
    elif t["synced_ms"] is None and t["network"] and t["answers"]:
        t["synced_ms"] = u.now_ms                           # a server source answers on the first try when it can
    if t["synced_ms"] is None:
        err = "network_down" if not t["network"] else "no_reply"
        return {"ok": True, "source": t["source"], "last_sync_age_s": -1, "offset_ms": 0, "error": err}
    age = (u.now_ms - t["synced_ms"]) // 1000
    err = "stale" if age > 86400 else "none"
    if not t["network"] and err == "none": err = "network_down"
    return {"ok": True, "source": t["source"], "last_sync_age_s": age, "offset_ms": t["offset_ms"], "error": err}
