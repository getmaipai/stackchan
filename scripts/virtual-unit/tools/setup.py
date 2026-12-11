"""The robot's setup states on the virtual unit: the provisioning record, adoption, which of the three setup screens shows, the hotspot services,
host discovery and the tool self.adoption.finish.

Written by hand from docs/design/provisioning.md, docs/design/hotspot-setup.md and the patches SF139, SF144, SF147, SF149 and SF150 on the firmware
branch (not on main yet). The screen choice mirrors msq_screen and msq_boot_screen of maipai_setupqr_core.h; the record rules mirror the table of
provisioning.md. Nothing here has run on a unit. Not modeled: the screen pixels (see docs/design/first-boot-screens.md), the NVS flash layout, the
sealed key, the real mDNS packets.

Controls of the rig (not firmware tools, answered by name, no schema row):
  sim.setup.record {record}   the installer wrote an mp_prov record before the app (validated; returns problems as plain lines)
  sim.setup.boot {valid_app, wifi_ok}   power on: apply a good record, set adopting, return the state
  sim.setup.state {}          what the unit shows now: screen, hotspot services, adopted, adopting, record marks
  sim.setup.wifi {ssid, password, result}   a join attempt on the setup page (result "ok", "wrong_password", "network_not_found", "other")
  sim.setup.discovery {hubs}  the hubs an mDNS search finds ([{host, port, name}]); sim.setup.find_host {} runs the search
  sim.setup.usb {connected, kind}   a cable on the USB port: kind "computer" (the host's SOF packets) or "charger" (never counts); debounced as firmware SF155: on after 1,000 ms steady, off after 500 ms without
  self.bench.setup_state {state, step}   the bench tool of SF155: force one setup screen (normal, unadopted, unadopted_finish, waiting_adoption, adopting step 0 to 4, wifi_setup, wifi_failed)
"""
import re

from tools import tool
from tools.link import link

SCREEN_NONE, SCREEN_WIFI, SCREEN_ADOPTING, SCREEN_COMPUTER_START, SCREEN_COMPUTER_FINISH = "regular", "wifi_setup", "adopting", "connect_computer_start", "connect_computer_finish"
SCREEN_WAIT_ADOPT = "wait_adopt"          # a fourth setup-flow screen (SF155): shown INSTEAD of connect_computer while a computer is on the USB port
USB_ON_MS, USB_OFF_MS = 1000, 500
BENCH_STATES = ("normal", "unadopted", "unadopted_finish", "waiting_adoption", "adopting", "wifi_setup", "wifi_failed")
SVC_HOTSPOT = ("ap", "dns", "portal", "improv")
ADOPTING_MAX_MS = 10 * 60 * 1000
RECORD_KEYS = {"ver", "ssid0", "ssid1", "ssid2", "pass0", "pass1", "pass2", "host", "name", "lang", "hub", "tskey", "pairkey", "token", "mode",
               "finish", "done", "adopting"}
SECRET_KEYS = ("pairkey", "tskey", "token", "pass0", "pass1", "pass2")   # erased from the record once applied


def setup(u):
    return u.state.setdefault("setup", {"record": None, "done": 0, "adopting": 0, "adopting_since": 0, "networks": [], "wifi_ok": True, "usb": False,
                                        "hubs": [], "host": "", "found": None, "reason": "", "valid_app": True, "joining": "", "usb_kind": "", "usb_since": 0, "usb_gone": 0,
                                        "forced": "", "forced_step": 0})


def check_record(rec):
    """The rules of provisioning.md. Returns plain problem lines (empty when the record is good); never echoes a value."""
    bad = []
    if rec.get("ver") != 1:
        bad.append("Setup record version must be 1.")
    for k in rec:
        if k not in RECORD_KEYS:
            bad.append(f"Setup record has an unknown key '{k}'.")
    ssids = [rec.get(f"ssid{i}") for i in range(3)]
    if not ssids[0]:
        bad.append("Setup record needs network 1 (ssid0).")
    seen_gap = False
    for i, s in enumerate(ssids):
        if not s:
            seen_gap = True
            continue
        if seen_gap:
            bad.append(f"Setup record network {i + 1} comes after an empty one; fill networks in order.")
        if not 1 <= len(s.encode()) <= 32:
            bad.append(f"Setup record network {i + 1} name must be 1 to 32 bytes.")
        p = rec.get(f"pass{i}", "")
        if p and not 8 <= len(p) <= 63:
            bad.append(f"Setup record network {i + 1} has a password of {len(p)} characters; a Wi-Fi password is 8 to 63 characters, or empty for an open network.")
    for k, v in rec.items():
        if isinstance(v, str) and re.search(r"[\x00-\x1f]", v):
            bad.append(f"Setup record '{k}' holds a control character.")
    host = rec.get("host")
    if host and not re.fullmatch(r"(ws://)?[A-Za-z0-9._-]+(:\d{1,5})?", host):
        bad.append("Setup record host must be host, host:port or ws://host:port.")
    if "name" in rec and not 0 <= rec["name"] <= 6:
        bad.append("Setup record name must be 0 to 6.")
    if rec.get("lang") not in (None, "en", "es"):
        bad.append("Setup record language must be en or es.")
    if bool(rec.get("hub")) != bool(rec.get("tskey")):
        bad.append("Setup record hub and travel key need each other.")
    if rec.get("tskey") and not rec["tskey"].startswith("tskey-"):
        bad.append("Setup record travel key must start with tskey-.")
    if "pairkey" in rec and len(bytes.fromhex(rec["pairkey"])) != 32 if isinstance(rec.get("pairkey"), str) else False:
        bad.append("Setup record pairing key must be exactly 32 bytes.")
    if rec.get("finish") and not all(k in rec for k in ("name", "lang", "mode")):
        bad.append("Setup record finish needs name, lang and mode.")
    if rec.get("mode") not in (None, 0, 1, 2, 3):
        bad.append("Setup record mode must be 0 to 3.")
    return bad


def computer_present(u):
    """usb_serial_jtag_is_connected() with the debounce of SF155: a charger never counts; on after 1,000 ms steady, off after 500 ms without."""
    s = setup(u)
    if s["usb_kind"] == "computer" and u.now_ms - s["usb_since"] >= USB_ON_MS:
        return True
    if s["usb_kind"] == "" and s["usb_gone"] and u.now_ms - s["usb_gone"] < USB_OFF_MS and s.get("usb_was_on"):
        return True
    return False


def adopted(u):
    s = setup(u)
    return bool(link(u)["key"]) or s["done"] == 1


def _adopting(u):
    s = setup(u)
    if s["adopting"] and u.now_ms - s["adopting_since"] > ADOPTING_MAX_MS:
        s["adopting"] = 0                              # the screen gives way after 10 minutes
    return s["adopting"]


def screen(u):
    """msq_boot_screen: the one setup screen to show, or the regular screen."""
    s = setup(u)
    rec = s["record"]
    ver = 1 if rec is not None else 0
    adopting = _adopting(u)
    if s["forced"]:
        return {"normal": SCREEN_NONE, "unadopted": SCREEN_COMPUTER_START, "unadopted_finish": SCREEN_COMPUTER_FINISH, "waiting_adoption": SCREEN_WAIT_ADOPT,
                "adopting": SCREEN_ADOPTING, "wifi_setup": SCREEN_WIFI, "wifi_failed": SCREEN_WIFI}[s["forced"]]
    if not s["valid_app"]:
        return SCREEN_COMPUTER_FINISH if (ver or adopting) else SCREEN_COMPUTER_START
    if adopting:
        return SCREEN_ADOPTING
    if s["wifi_ok"]:
        return SCREEN_NONE
    if adopted(u):
        return SCREEN_WIFI
    if computer_present(u):
        return SCREEN_WAIT_ADOPT                       # a computer is on the port and the install has not started
    return SCREEN_COMPUTER_FINISH if (ver and not s["done"]) else SCREEN_COMPUTER_START


def services(u):
    return list(SVC_HOTSPOT) if adopted(u) and not setup(u)["wifi_ok"] else []


def first_run_gate(u):
    """The first-run gate: an applied record means the first-run screens never show the legacy language screen (the record holds language and name)."""
    s = setup(u)
    if s["done"] == 1 or s["record"] is not None and s["record"].get("finish"):
        return "skipped"
    return "language"


def banner(u):
    """No legacy hub banner while a setup screen owns the glass (adopting, or any setup screen); one screen owns the glass."""
    return "hidden" if screen(u) != SCREEN_NONE else "normal"


def view(u):
    s = setup(u)
    scr = screen(u)
    return {"screen": scr, "adopted": adopted(u), "adopting": bool(_adopting(u)), "services": services(u), "record_ver": 1 if s["record"] is not None else 0,
            "record_done": s["done"], "hotspot_name": "stackchan-A1B2" if services(u) else "", "usb": computer_present(u), "usb_kind": s["usb_kind"],
            "first_run_screen": first_run_gate(u), "hub_banner": banner(u), "networks": len(s["networks"]),
            "state": state_name(u)}


def state_name(u):
    s = setup(u)
    if s["joining"]:
        return "adopted_joining"
    if s["reason"]:
        return "adopted_wifi_failed:" + s["reason"]
    scr = screen(u)
    if scr == SCREEN_WIFI:
        return "adopted_needs_wifi"
    if scr == SCREEN_WAIT_ADOPT:
        return "unadopted_usb_connected"
    if scr in (SCREEN_COMPUTER_START, SCREEN_COMPUTER_FINISH):
        return "unadopted_no_usb"
    if s["found"]:
        return "host_found"
    return "adopted_online" if adopted(u) else "regular"


@tool("self.adoption.finish")
def adoption_finish(u, a):
    s = setup(u)
    s["adopting"] = 0                                  # not there is fine: the adoption is over either way
    return True


@tool("sim.setup.record")
def sim_record(u, a):
    s = setup(u)
    rec = dict(a.get("record") or {})
    bad = check_record(rec)
    s["pending_bad"] = bad
    if not bad:
        s["record"] = rec
        s["done"] = 0
    return {"ok": not bad, "problems": bad}


@tool("sim.setup.boot")
def sim_boot(u, a):
    s = setup(u)
    s["valid_app"] = bool(a.get("valid_app", True))
    if "wifi_ok" in a:
        s["wifi_ok"] = bool(a["wifi_ok"])
    rec = s["record"]
    if s["valid_app"] and rec is not None and not s["done"]:
        # a good record is applied: networks, host, key; secrets are erased from the record; done and adopting are set
        s["networks"] = [(rec.get(f"ssid{i}"), rec.get(f"pass{i}", "")) for i in range(3) if rec.get(f"ssid{i}")]
        s["host"] = rec.get("host", "")
        if rec.get("pairkey"):
            link(u)["key"] = bytes.fromhex(rec["pairkey"])
        for k in SECRET_KEYS:
            rec.pop(k, None)
        s["done"], s["adopting"], s["adopting_since"] = 1, 1, u.now_ms
    return view(u)


@tool("sim.setup.state")
def sim_state(u, a):
    return view(u)


@tool("sim.setup.usb")
def sim_usb(u, a):
    """A cable on the USB port. kind "computer" (default when connected is true) or "charger" (never counts as a computer); connected false unplugs."""
    s = setup(u)
    kind = a.get("kind", "computer") if a.get("connected", True) else ""
    if kind != s["usb_kind"]:
        if kind == "computer":
            s["usb_since"] = u.now_ms
        if s["usb_kind"] == "computer" and u.now_ms - s["usb_since"] >= USB_ON_MS:
            s["usb_gone"], s["usb_was_on"] = u.now_ms, True
        else:
            s["usb_was_on"] = False
        s["usb_kind"] = kind
    s["usb"] = kind == "computer"
    return view(u)


@tool("self.bench.setup_state")
def bench_setup_state(u, a):
    """Bench only (SF155): force one setup screen without an adoption; stays until state normal. Changes no saved setting."""
    s = setup(u)
    st = a.get("state", "normal")
    if st not in BENCH_STATES:
        return {"ok": False, "error": "Unknown state '" + str(st) + "'. Use one of: " + ", ".join(BENCH_STATES) + "."}
    s["forced"] = "" if st == "normal" else st
    s["forced_step"] = int(a.get("step", 0))
    return {"ok": True, "screen": screen(u)}


@tool("sim.setup.wifi")
def sim_wifi(u, a):
    """A join attempt from the setup page (hotspot only while adopted without Wi-Fi). ok: the network is saved and Wi-Fi works; a failure goes back to screen 1."""
    s = setup(u)
    if not services(u):
        return {"ok": False, "error": "no_hotspot", "screen": screen(u)}
    result = a.get("result", "ok")
    if result == "ok":
        s["networks"].append((a.get("ssid", ""), a.get("password", "")))
        s["wifi_ok"], s["reason"], s["joining"] = True, "", ""
    else:
        s["reason"], s["joining"] = result, ""
    return {"ok": result == "ok", "result": result, **view(u)}


@tool("sim.setup.discovery")
def sim_discovery(u, a):
    setup(u)["hubs"] = list(a.get("hubs", []))
    return {"ok": True, "hubs": len(setup(u)["hubs"])}


@tool("sim.setup.find_host")
def sim_find_host(u, a):
    """host-find: the saved host wins; else the first hub the mDNS search lists; else host_missing."""
    s = setup(u)
    if s["host"]:
        s["found"] = {"host": s["host"], "how": "saved"}
    elif s["hubs"]:
        h = s["hubs"][0]
        s["found"] = {"host": f"{h['host']}:{h.get('port', 8765)}", "name": h.get("name", ""), "how": "mdns"}
    else:
        s["found"] = None
    return {"ok": True, "state": "host_found" if s["found"] else "host_missing", "found": s["found"]}
