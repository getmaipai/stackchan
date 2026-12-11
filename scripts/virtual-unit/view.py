#!/usr/bin/env python3
"""Browser view of the virtual unit: the unit's real LVGL screen on a 3D head, with touch, a tool panel and scripted scenarios.
Usage: view.py [port]  then open http://127.0.0.1:PORT/   (the screens renderer is used when built, else the bare face: no touch then)
Click the screen to tap, drag across it to swipe; the side panel calls any tool by name, shows the call log and plays scenarios in real time.
The server runs the fake clock at real speed (20 frames a second) and serves /frame.png, POST /call and /state.
The head follows self.robot.set_head_angles on the fake clock and the 12 ring lights show self.robot.set_led_colors.
Dev tool, loopback only. The page loads three.js (pinned) from cdnjs for the 3D drawing; nothing from the unit leaves this Mac.
Placement: host-side development tool; no firmware change. Upstream: none."""
import importlib.util
import json
import os
import re
import struct
import subprocess
import sys
import tempfile
import threading
import time
import zlib
import urllib.error
import urllib.parse
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

_gate_spec = importlib.util.spec_from_file_location("vu_remote_gate", Path(__file__).with_name("remote_gate.py"))
remote_gate_module = importlib.util.module_from_spec(_gate_spec)
_gate_spec.loader.exec_module(remote_gate_module)

HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("vunit", HERE / "vunit.py")
vunit = importlib.util.module_from_spec(spec)
spec.loader.exec_module(vunit)

SCEN = importlib.util.spec_from_file_location("scenarios", HERE / "scenarios.py")
scenarios = importlib.util.module_from_spec(SCEN)
SCEN.loader.exec_module(scenarios)
HWSPEC = importlib.util.spec_from_file_location("hw", HERE / "hw.py")
hw = importlib.util.module_from_spec(HWSPEC)
HWSPEC.loader.exec_module(hw)
HW = hw.Hardware()
PHYS = HERE / "physics"
_ms = importlib.util.spec_from_file_location("mjcf", PHYS / "mjcf.py")
mjcf = importlib.util.module_from_spec(_ms)
_ms.loader.exec_module(mjcf)
_is = importlib.util.spec_from_file_location("imu", PHYS / "imu.py")
imu = importlib.util.module_from_spec(_is)
_is.loader.exec_module(imu)
PICKUP = imu.PickupRule()
PHYSICS = {"driven": False, "imu": None}
PLAYING = {"name": None}
TIME = {"scale": 1}  # how many times faster than real time the fake clock runs (POST /hw key time_scale, 1 to 20)
STEP_MS = 50  # the fake clock and the screen advance 20 times a second, the rate of the dances' light shows
COVER_RENDER = HERE.parents[1] / ".runs" / "vu-screens" / "cover" / "cover_render"
APPLIED = {"status": None, "tired": 0, "cover_ring": []}


def _png(w, h, rgb=(0, 0, 0)):
    raw = b"".join(b"\x00" + bytes(rgb) * w for _ in range(h))
    def chunk(tag, data):
        body = tag + data
        return struct.pack(">I", len(data)) + body + struct.pack(">I", zlib.crc32(body))
    return b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0)) + chunk(b"IDAT", zlib.compress(raw)) + chunk(b"IEND", b"")


BLACK = _png(320, 240)


def cover_frame(text, ring, glyph, elapsed_ms):
    """One frame of a boot cover, drawn by the unit's own cover code (a fresh run replayed to elapsed_ms; the cover renderer is a separate program)."""
    if not COVER_RENDER.exists():
        return None, []
    with tempfile.TemporaryDirectory() as tmp:
        out = Path(tmp) / "c.png"
        script = f"show {ring} {glyph} {text}\nadvance {max(0, elapsed_ms)}\nring\nsnap {out}\n"
        done = subprocess.run([str(COVER_RENDER)], input=script, text=True, capture_output=True, timeout=20)
        leds = []
        for line in done.stdout.splitlines():
            if line.startswith("ring "):
                leds = [[int(v) for v in line.split()[1:4]]] * 12
        return (out.read_bytes() if out.exists() else None), leds

REC_DIR = HERE / "recordings"
REC = {"on": False, "t0": 0, "last": 0, "steps": []}  # a recording of what a person did: waits, touches and tool calls


def rec_step(kind, data):
    """While recording, keep one step with the wait since the previous one (fake clock milliseconds)."""
    if REC["on"]:
        REC["steps"].append({"wait_ms": UNIT.now_ms - REC["last"], kind: data})
        REC["last"] = UNIT.now_ms


def recordings():
    return sorted(p.stem for p in REC_DIR.glob("*.json")) if REC_DIR.exists() else []
LOCK = threading.Lock()
# Live mode (owner decision 21, docs/plan/playground-live.md): the page can leave the Simulation and take one registered robot through its
# host. The host's address and a playground token come from the environment and are never printed. With no backends.py (an older
# checkout) or no host set, only the Simulation is offered.
BACKENDS = None
LIVE = {"frame": b"", "beat": 0.0}
# Still screens: the lock screen, the link covers and the grid games (game over, a game in play) are drawn by the unit's own code in
# separate small programs, not by the running unit. The page can put one on the robot's screen for a few seconds to look at it.
STILL = {"name": "", "png": b"", "until": 0.0}
STILL_SECONDS = 10
REMOTE_GATE = None


def stills():
    """Names of the still screens whose renderer program is built here."""
    groups = (("cover/cover_render", getattr(scenarios, "COVER_SCENARIOS", {})), ("grid/grid_render", getattr(scenarios, "GRID_SCENARIOS", {})), ("lock/lock_render", getattr(scenarios, "LOCK_SCENARIOS", {})))
    built = HERE.parents[1] / ".runs" / "vu-screens"
    return [n for prog, group in groups if (built / prog).exists() for n in group]


def still_now():
    if STILL["name"] and time.time() >= STILL["until"]:
        STILL.update(name="", png=b"")
    return STILL["name"]
UNIT = None
FRAME = b""

# Face kit previews use the same C parts core as the firmware. The C driver is built lazily once per server.
FACE_KIT = HERE.parents[1] / "host" / "tests" / "golden" / "face-kit"
FACE_OUT = HERE.parents[1] / ".runs" / "vu-face-kit"
_FACE_RENDER = None
_FACE_LOCK = threading.Lock()
_FACE_IMAGE_LOCK = threading.Lock()
_FACE_ERROR = None

def face_renderer():
    global _FACE_RENDER, _FACE_ERROR
    with _FACE_LOCK:
        if _FACE_RENDER is not None:
            return _FACE_RENDER, None
        if _FACE_ERROR:
            return None, _FACE_ERROR
        try:
            fspec = importlib.util.spec_from_file_location("face_kit_render", HERE / "face_kit_render.py")
            module = importlib.util.module_from_spec(fspec)
            fspec.loader.exec_module(module)
            exe = module.build(FACE_OUT)
            _FACE_RENDER = (module, exe, json.loads((FACE_KIT / "recipes.json").read_text()))
            return _FACE_RENDER, None
        except (OSError, SystemExit, subprocess.SubprocessError) as err:
            _FACE_ERROR = str(err)
            return None, _FACE_ERROR



def apply_body():
    """Send what the body implies to the renderer and the tools: status bar fields, the tired look on a low battery, the motion limiter inputs."""
    if UNIT.profile == "screens" and HW.on and HW.boot_started is None:
        args = HW.status_args()
        if APPLIED["status"] != args:
            UNIT.raw("bstatus " + " ".join(str(a) for a in args))
            APPLIED["status"] = args
    if HW.on and HW.boot_started is None and APPLIED["tired"] != HW.tired_level():
        APPLIED["tired"] = HW.tired_level()
        if HW.tired_level():
            UNIT.call("self.face.bench_emotion", {"emotion": "tired", "tired_level": HW.tired_level()})
        else:
            UNIT.call("self.face.bench_emotion", {"emotion": "neutral"})
    sync_motion()


def sync_motion():
    """The unit's own limiter (patch ML01) answers for this body: carried, USB, battery and orientation are its inputs."""
    UNIT.battery.update(percent=HW.battery, charging=HW.charging)
    carried, usb, level, orient = HW.motion_force()
    hw_force = UNIT.state["motion"].get("force")
    if hw_force != [carried, usb, level, orient]:
        UNIT.call("self.motion.force", {"carried": carried, "usb": usb, "level": level, "orient": orient})


def head_now():
    """The head including a running dance, kept inside the servo ranges."""
    base = UNIT.head()
    yaw, pitch = float(base["yaw"]), float(base["pitch"])
    if HW.on and HW.dance:
        lim = motion_state()
        dy, dp = hw.dance_offset(HW.dance, UNIT.now_ms - HW.dance_started, lim.get("scale", 100), lim.get("speed_cap", 1000))
        yaw, pitch = yaw + dy, pitch + dp
    yaw = max(vunit.YAW_RANGE[0], min(vunit.YAW_RANGE[1], yaw))
    pitch = max(vunit.PITCH_RANGE[0], min(vunit.PITCH_RANGE[1], pitch))
    return {"yaw": round(yaw, 1), "pitch": round(pitch, 1)}


def is_live():
    return BACKENDS is not None and BACKENDS.active is not BACKENDS.sim


def backend_status():
    if BACKENDS is None:
        return {"id": "sim", "kind": "simulation", "live": False, "message": "Simulation: nothing here touches a real robot."}
    return BACKENDS.status()


LIVE_ONLY_SIM = "You are connected to a real robot, and this control belongs to the Simulation. Disconnect to use it."


def live_loop():
    """Keeps a live connection alive (the lease is renewed every few seconds) and fetches the robot's screen twice a second."""
    while True:
        time.sleep(0.5)
        if BACKENDS is None:
            continue
        now = time.time()
        if now - LIVE["beat"] >= 1.0:
            LIVE["beat"] = now
            BACKENDS.tick(now)
        if is_live():
            try:
                LIVE["frame"] = BACKENDS.active.snapshot()
            except Exception:   # the screen picture is a nicety: a miss keeps the last one, the lease check above says when the link is gone
                pass
        else:
            LIVE["frame"] = b""


def installed():
    """The installed set (decision 17), once the unit has one: slots used per kind, the pool, what is loaded."""
    store = getattr(UNIT, "_assets", None)
    return store.slots() if store is not None else None


def away():
    """What the unit shows while its host is away, once that part of the rig exists."""
    h = getattr(UNIT, "_host_away", None)
    return {"label": bool(h.label), "notices": [n[1] for n in h.notices][-3:], "attempts": len(h.attempts)} if h is not None else None


def utilization():
    """What the Utilization panel shows, from what the rig knows now. Field names are agreed in docs/plan/view-requests.md; a field the
    rig cannot give yet is left out, and the page hides its row."""
    out = {"battery_percent": HW.battery, "charging": HW.charging, "powered_by": HW.powered_by, "supply": HW.supply(), "clock_ms": UNIT.now_ms, "step_ms": STEP_MS, "time_scale": TIME["scale"]}
    if hasattr(HW, "draw_ma"):   # the power model (schema/power-model.json): every number a placeholder until the bench measures it
        out.update(draw_ma=HW.draw_ma(), power_basis=HW.power.basis, drain=HW.drain)
        if HW.hours_left() is not None:
            out["hours_left"] = HW.hours_left()
    if getattr(UNIT, "_memory", None) is not None:   # the memory model exists only once something has asked for it
        try:
            out["memory"] = UNIT.memory.numbers()
        except Exception as err:   # a broken budget is reported, not hidden
            out["memory_error"] = str(err)
    return out


DANCE = {"name": ""}  # the dance last asked for by name: the unit's dance session keeps the beat, not the name


def note_dance(name, args, out):
    if name == "self.robot.dance" and out.get("ok"):
        DANCE["name"] = str(args.get("name", "happy"))
    elif name == "self.robot.stop_dance":
        DANCE["name"] = ""


def dance_now():
    """(name of the dance running now or "", the dance simulation's own status or None). A dance runs either as the old keyframe
    shape (HW.dance) or as a session of the unit's dance simulation (dance_sim.py), which moves the head, the eyes and the lights itself."""
    sim = UNIT.dance.status() if getattr(UNIT, "_dance", None) is not None else None
    if HW.dance:
        return HW.dance, sim
    live = bool(sim and HW.on and (sim["running"] or UNIT.dance.session))
    if not live:
        DANCE["name"] = ""
    return (DANCE["name"] or (sim["step_name"] if live else "")) if live else "", sim


def motion_state():
    return vunit._tools.REGISTRY["self.motion.status"](UNIT, {})


def kit_view_state(unit):
    """The kit animation fields exposed by GET /state."""
    status = unit.kit_status()
    status["recipe"] = (getattr(unit, "_kit_recipe", None) or {}).get("name")
    return {"frame": status["frame"], "frame_name": status["frame_name"], "blinks": status["blinks"], "animating": status["animating"], "recipe": status["recipe"]}


def pump():
    global FRAME
    while True:
        began = time.monotonic()
        with LOCK:
            UNIT.advance(STEP_MS * TIME["scale"])   # time-lapse: the fake clock can run faster than the wall clock
            was_dancing = HW.dance
            HW.tick(UNIT.now_ms)
            if was_dancing and not HW.dance:
                UNIT.state["motion"]["dance"] = ""  # the dance ended or the unit went off
            if HW.dance and motion_state()["state"] == "carried":
                UNIT.state["motion"]["dance"] = ""  # held or on its side: the limiter allows no movement, so a dance ends (patch ML01)
                HW.dance = ""
            if HW.dance and not UNIT.state.get("motion", {}).get("dance"):
                HW.dance = ""  # self.robot.stop_dance
            elif not HW.dance and UNIT.state.get("motion", {}).get("dance") and HW.on:
                HW.dance, HW.dance_started = UNIT.state["motion"]["dance"], UNIT.now_ms
            if not HW.on:
                UNIT.state["motion"]["dance"] = ""
                FRAME = BLACK
                APPLIED["status"] = None
                APPLIED["tired"] = 0
            else:
                cover = HW.boot_cover(UNIT.now_ms)
                if cover is not None:
                    png, leds = cover_frame(*cover)
                    FRAME = png or BLACK
                    APPLIED["cover_ring"] = leds
                else:
                    APPLIED["cover_ring"] = []
                    apply_body()
                    FRAME = UNIT.snapshot()
        time.sleep(max(0.0, STEP_MS / 1000 - (time.monotonic() - began)))


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def _send(self, body: bytes, ctype: str, code: int = 200, no_store: bool = False):
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        if no_store or ctype:
            self.send_header("Cache-Control", "no-store")
        if getattr(self, "_remote_tailnet", False) and REMOTE_GATE and REMOTE_GATE.enabled:
            self.send_header("X-Content-Type-Options", "nosniff")
        for key, value in (getattr(self, "_extra_headers", None) or {}).items():
            self.send_header(key, value)
        self._extra_headers = None
        self.end_headers()
        self.wfile.write(body)

    def _faces(self):
        try:
            data = json.loads((FACE_KIT / "recipes.json").read_text())
        except OSError:
            return self._send(b"The face list is missing. Restore host/tests/golden/face-kit/recipes.json and restart the playground.", "text/plain; charset=utf-8", 503)
        recipes = data.get("recipes", [])
        groups = []
        def items(rows):
            return [{"name": r["name"], "title": r.get("title") or r["name"], "kind": r["kind"], "level": r.get("level"), "ids": r["ids"], "palette": r["palette"]} for r in rows]
        groups.append({"name": "Characters", "items": items([r for r in recipes if r.get("kind") == "character"] + data.get("friends", []))})
        groups.append({"name": "Levels", "items": items(data.get("ladder", []))})
        groups.append({"name": "Calm faces", "items": items(data.get("calm", []))})
        groups.append({"name": "Objects", "items": items([r for r in recipes if r.get("kind") == "object"])})
        groups.append({"name": "Samples", "items": items([r for r in recipes if r.get("kind") == "sample"])})
        body = {"groups": groups, "poses": [{"name": n, **v} for n, v in data["frames"].items()], "anim": data["anim"], "frames": data["frames"],
                "emotions": data.get("emotions", {}), "emotion_aliases": data.get("emotion_aliases", {}), "host_names": data.get("host_names", {}),
                "variants": data.get("variants", {}), "runtime_motion": data.get("runtime_motion", {}), "animated": data.get("animated", [])}
        return self._send(json.dumps(body).encode(), "application/json")

    def _kitface(self, query):
        missing = "The kit face renderer is not built here. Run bash scripts/virtual-unit/build-face.sh, or set MAIPAI_PARTS_CORE to maipai_parts_core.h."
        try:
            import urllib.parse as up
            q = up.parse_qs(query)
            recipe_data = json.loads((FACE_KIT / "recipes.json").read_text())
            names = {r["name"]: r for r in recipe_data.get("recipes", []) + recipe_data.get("ladder", []) + recipe_data.get("calm", []) + recipe_data.get("friends", [])}
            if "ids" not in q:
                requested = q.get("recipe", [recipe_data.get("demo", {}).get("name", "stock")])[0]
                if requested not in names:
                    return self._send(("Unknown recipe '%s'. Open /faces for the names." % requested).encode(), "text/plain; charset=utf-8", 400)
            loaded, err = face_renderer()
            if loaded is None:
                return self._send(missing.encode(), "text/plain; charset=utf-8", 503)
            module, exe, data = loaded
            if "ids" in q:
                try: ids = [int(v) for v in q["ids"][0].split(",")]
                except ValueError: ids = []
                if len(ids) != 13 or any(v < 0 or v > 255 for v in ids):
                    return self._send(b"The face ids must be 13 numbers from 0 to 255.", "text/plain; charset=utf-8", 400)
                ids.append(1); palette = q.get("palette", [""])[0]
                if palette not in data["palettes"]:
                    return self._send(("Unknown palette '%s'. Open /faces for the names." % palette).encode(), "text/plain; charset=utf-8", 400)
                rec = {"name":"custom", "ids":ids, "palette":palette, "group_pct":100}
            else:
                name = q.get("recipe", [data.get("demo", {}).get("name", "stock")])[0]
                if name not in names:
                    return self._send(("Unknown recipe '%s'. Open /faces for the names." % name).encode(), "text/plain; charset=utf-8", 400)
                rec = names[name]
            frames = data["frames"]
            if "poses" in q:
                try: pose = [int(v) for v in q["poses"][0].split(",")]
                except ValueError: pose = []
                if len(pose) != 14 or any(v < 0 or v > 15 for v in pose):
                    return self._send(b"Animation poses must contain 14 numbers from 0 to 15.", "text/plain; charset=utf-8", 400)
            else:
                pose_arg = q.get("pose", ["neutral"])[0]
                try:
                    pose = int(pose_arg)
                    if pose not in [v["id"] for v in frames.values()]: raise ValueError
                except ValueError:
                    if pose_arg not in frames:
                        return self._send(("Unknown pose '%s'. Open /faces for the names." % pose_arg).encode(), "text/plain; charset=utf-8", 400)
                    pose = pose_arg
            ppm_path = FACE_OUT / "tmp.ppm"
            try:
                extra = module.apply_query(data, rec, q)
            except ValueError as err:
                return self._send(str(err).encode(), "text/plain; charset=utf-8", 400)
            with _FACE_IMAGE_LOCK:
                ppm = module.render_with(exe, FACE_KIT / "kit.mpk2", rec, data, pose, ppm_path, frames, extra)
                png = module.ppm_to_png(ppm)
            return self._send(png, "image/png")
        except (OSError, SystemExit, ValueError, KeyError) as err:
            if not FACE_OUT.exists() or not (FACE_OUT / "face_kit_render").exists():
                return self._send(missing.encode(), "text/plain; charset=utf-8", 503)
            return self._send(("The kit face could not be drawn: %s. Rebuild it with bash scripts/virtual-unit/build-face.sh." % err).encode(), "text/plain; charset=utf-8", 500)

    def _kit_recipe(self, q):
        """The recipe of a /kitface-style query: (module, exe, data, rec, error text). Shared by the layer routes."""
        recipe_data = json.loads((FACE_KIT / "recipes.json").read_text())
        names = {r["name"]: r for r in recipe_data.get("recipes", []) + recipe_data.get("ladder", []) + recipe_data.get("calm", []) + recipe_data.get("friends", [])}
        loaded, err = face_renderer()
        if loaded is None:
            return None, None, None, None, "The kit face renderer is not built here. Run bash scripts/virtual-unit/build-face.sh, or set MAIPAI_PARTS_CORE to maipai_parts_core.h."
        module, exe, data = loaded
        name = q.get("recipe", [data.get("demo", {}).get("name", "stock")])[0]
        if name not in names:
            return None, None, None, None, "Unknown recipe '%s'. Open /faces for the names." % name
        return module, exe, data, names[name], ""

    def _kitresolve(self, query):
        """The 14 shelf poses behind a picture query (pose, poses or emotion), so the layer animation can draw each part with its own pose."""
        import urllib.parse as up
        q = up.parse_qs(query)
        module, exe, data, rec, err = self._kit_recipe(q)
        if err:
            return self._send(err.encode(), "text/plain; charset=utf-8", 400 if err.startswith("Unknown") else 503)
        try:
            if "poses" in q:
                poses = [int(v) for v in q["poses"][0].split(",")]
                if len(poses) != 14 or any(v < 0 or v > 15 for v in poses):
                    raise ValueError("Animation poses must contain 14 numbers from 0 to 15.")
            elif "emotion" in q:
                poses, _ = module.emotion_poses(data, q["emotion"][0])
            else:
                arg = q.get("pose", ["neutral"])[0]
                if arg not in data["frames"]:
                    raise ValueError("Unknown pose '%s'. Open /faces for the names." % arg)
                poses = list(data["frames"][arg]["poses"])
        except ValueError as e:
            return self._send(str(e).encode(), "text/plain; charset=utf-8", 400)
        return self._send(json.dumps({"recipe": rec["name"], "poses": list(poses), "variant": q.get("variant", [""])[0]}).encode(), "application/json")

    def _robot_look(self):
        """The real robot's look, fetched from the host route in MAIPAI_ROBOT_LOOK_URL. The page's own request headers are never sent to the host, and the route stays loopback only (it is not in the remote gate's list)."""
        url = os.environ.get("MAIPAI_ROBOT_LOOK_URL", "")
        if not url:
            return self._send(json.dumps({"available": False, "reason": "Set MAIPAI_ROBOT_LOOK_URL to the host's look route to mirror the robot."}).encode(), "application/json")
        if urllib.parse.urlsplit(url).scheme not in ("http", "https"):
            return self._send(json.dumps({"available": False, "reason": "MAIPAI_ROBOT_LOOK_URL must be an http or https address."}).encode(), "application/json")
        try:
            req = urllib.request.Request(url, headers={"Accept": "application/json"}, method="GET")
            with urllib.request.urlopen(req, timeout=3) as resp:
                data = json.loads(resp.read())
        except urllib.error.HTTPError as err:
            return self._send(json.dumps({"available": False, "reason": "The host answered with status %d on the look route. Check that the host is up and the URL is right." % err.code}).encode(), "application/json")
        except (urllib.error.URLError, TimeoutError, OSError):
            return self._send(json.dumps({"available": False, "reason": "The host did not answer on the look route. Check that the host is running and the URL is right."}).encode(), "application/json")
        except (UnicodeDecodeError, ValueError):
            return self._send(json.dumps({"available": False, "reason": "The look route did not answer with JSON. Check that the URL points at the host's look route."}).encode(), "application/json")
        if not isinstance(data, dict):
            return self._send(json.dumps({"available": False, "reason": "The look route answered with a value that is not a JSON object. Check that the URL points at the host's look route."}).encode(), "application/json")
        unit, host = data.get("unit"), data.get("host")
        truth = unit if isinstance(unit, dict) and unit.get("ids") else host   # what the robot reports it shows beats what the host recorded
        look = self._normalize_look(truth)
        return self._send(json.dumps({"available": True, "host": look, "recorded": self._normalize_look(host), "unit": unit, "agree": data.get("agree"), "note": data.get("note")}).encode(), "application/json")

    def _normalize_look(self, d):
        """A look from the host (ids and palette as comma strings, or lists) as {recipe, label, ids, palette565, pack_version}, with the recipe name
        found in the shared face data by its ids and colors (the robot sends no name for a look it was handed as plain ids)."""
        if not isinstance(d, dict):
            return None
        try:
            ids = d.get("ids")
            ids = [int(v) for v in ids.split(",")] if isinstance(ids, str) else [int(v) for v in (ids or [])]
            pal = d.get("palette565")
            if not pal and isinstance(d.get("palette"), str):
                pal = []
                for h in d["palette"].split(","):
                    r, g, b = int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)
                    pal.append(((r >> 3) << 11) | ((g >> 2) << 5) | (b >> 3))
            pal = [int(v) for v in (pal or [])]
            data = json.loads((FACE_KIT / "recipes.json").read_text())
        except (ValueError, OSError, TypeError):
            return {"recipe": str(d.get("recipe") or ""), "label": str(d.get("label") or d.get("recipe") or ""), "ids": [], "palette565": [], "pack_version": d.get("pack_version")}
        name = ""
        for rec in data.get("recipes", []) + data.get("friends", []) + data.get("calm", []) + data.get("ladder", []):
            rp = rec.get("palette565") or data.get("palettes", {}).get(rec.get("palette"), [])
            if [int(v) for v in rec["ids"][:13]] == ids[:13] and [int(v) for v in rp] == pal:
                name = rec["name"]
                break
        return {"recipe": name or str(d.get("recipe") or ""), "label": name or str(d.get("label") or "unknown look"), "ids": ids, "palette565": pal, "pack_version": d.get("pack_version")}

    def _look_state(self, query):
        """The playground's own look as the host answers it: the recipe on the screen, its parts, palette and the pack version in kit.mpk2."""
        import urllib.parse as up
        q = up.parse_qs(query)
        try:
            recipe_data = json.loads((FACE_KIT / "recipes.json").read_text())
        except OSError:
            return self._send(b"The face list is missing. Restore host/tests/golden/face-kit/recipes.json and restart the playground.", "text/plain; charset=utf-8", 503)
        names = {r["name"]: r for r in recipe_data.get("recipes", []) + recipe_data.get("ladder", []) + recipe_data.get("calm", []) + recipe_data.get("friends", [])}
        name = q.get("recipe", [recipe_data.get("demo", {}).get("name", "stock")])[0]
        rec = names.get(name)
        if rec is None:
            return self._send(("Unknown recipe '%s'. Open /faces for the names." % name).encode(), "text/plain; charset=utf-8", 400)
        palette565 = rec.get("palette565")
        if palette565 is None:
            palette565 = recipe_data.get("palettes", {}).get(rec.get("palette"), [])
        version = None
        try:
            head = (FACE_KIT / "kit.mpk2").read_bytes()[:7]
            if head[:4] == b"MPK2":
                version = head[6]
        except OSError:
            pass
        if version is None:
            match = re.search(r"KIT_VERSION\s*=\s*(\d+)", (HERE.parent / "face-kit-pack.py").read_text())
            version = int(match.group(1)) if match else 0
        body = {"recipe": rec["name"], "label": rec.get("title", rec["name"]), "ids": rec["ids"], "palette565": palette565, "pack_version": version, "source": "playground"}
        return self._send(json.dumps(body).encode(), "application/json")

    def _kitlayer(self, query):
        """One moving part of a face as an RGBA picture (see face_kit_render.layer_image); the box of the part is in the X-Layer-Box header."""
        import urllib.parse as up
        q = up.parse_qs(query)
        module, exe, data, rec, err = self._kit_recipe(q)
        if err:
            return self._send(err.encode(), "text/plain; charset=utf-8", 400 if err.startswith("Unknown") else 503)
        try:
            layer = q.get("layer", ["bg"])[0]
            pose, other = int(q.get("pose", ["0"])[0]), int(q.get("other", ["0"])[0])
            variant = q.get("variant", [""])[0]
            pals = module.variant_palettes(data, rec["palette"], variant) if variant else data["palettes"]
            with _FACE_IMAGE_LOCK:
                png, box = module.layer_image(exe, FACE_KIT / "kit.mpk2", rec, pals, data["frames"], layer, pose, other, FACE_OUT / "tmp-layer.ppm", variant)
        except (ValueError, KeyError) as e:
            return self._send(str(e).encode(), "text/plain; charset=utf-8", 400)
        except (OSError, SystemExit) as e:
            return self._send(("The kit layer could not be drawn: %s. Rebuild it with bash scripts/virtual-unit/build-face.sh." % e).encode(), "text/plain; charset=utf-8", 500)
        self._extra_headers = {"X-Layer-Box": ",".join(str(v) for v in box), "Access-Control-Expose-Headers": "X-Layer-Box"}
        return self._send(png, "image/png")

    def do_GET(self):
        parsed = urllib.parse.urlsplit(self.path)
        self._is_live_callback = is_live
        self._backend_status_callback = backend_status
        if REMOTE_GATE:
            handled, _ = REMOTE_GATE.authorize(self, "GET", parsed.path, parsed.query)
            if handled:
                return
        self.path = parsed.path
        if self.path.startswith("/bridge/"):
            return self._bridge("GET", parsed)
        if self.path == "/view.css":
            self._send((HERE / "view.css").read_bytes(), "text/css; charset=utf-8")
        elif self.path == "/kitface.png":
            return self._kitface(parsed.query)
        elif self.path == "/kitlayer.png":
            return self._kitlayer(parsed.query)
        elif self.path == "/kitresolve.json":
            return self._kitresolve(parsed.query)
        elif self.path == "/robot-look":
            return self._robot_look()
        elif self.path == "/look-state":
            return self._look_state(parsed.query)
        if self.path == "/faces":
            return self._faces()
        if self.path == "/systems_tab.js":
            self._send((HERE / "systems_tab.js").read_bytes(), "application/javascript; charset=utf-8")
        elif self.path == "/systems.json":
            import systems_view
            with LOCK:
                body = systems_view.systems_state(UNIT)
            self._send(json.dumps(body).encode(), "application/json")
        elif self.path == "/tabs.js":
            self._send((HERE / "tabs.js").read_bytes(), "application/javascript; charset=utf-8")
        elif self.path == "/face_anim.js":
            self._send((HERE / "face_anim.js").read_bytes(), "application/javascript; charset=utf-8")
        elif self.path == "/face_review.js":
            self._send((HERE / "face_review.js").read_bytes(), "application/javascript; charset=utf-8")
        elif self.path == "/face_picker.js":
            self._send((HERE / "face_picker.js").read_bytes(), "application/javascript; charset=utf-8")
        elif self.path == "/kit-animation-spec.json":
            self._send((HERE.parent.parent / "docs/design/kit-animation-spec.json").read_bytes(), "application/json")
        elif self.path == "/mirror.js":
            self._send((HERE / "mirror.js").read_bytes(), "application/javascript; charset=utf-8")
        elif self.path == "/face_v2.js":
            self._send((HERE / "face_v2.js").read_bytes(), "application/javascript; charset=utf-8")
        elif self.path == "/face_motion.js":
            self._send((HERE / "face_motion.js").read_bytes(), "application/javascript; charset=utf-8")
        elif self.path == "/frame.png":
            self._send(STILL["png"] if still_now() else LIVE["frame"] if is_live() and LIVE["frame"] else FRAME, "image/png")
        elif self.path == "/unit-kit":
            with LOCK:
                status = UNIT.kit_status()
            self._send(json.dumps({"supported": not is_live(), "status": status}).encode(), "application/json")
        elif self.path == "/backends":
            listing = BACKENDS.list() if BACKENDS is not None else [{"id": "sim", "name": "Simulation", "kind": "simulation", "busy_by": None}]
            self._send(json.dumps({"backends": listing, "host_set": bool(BACKENDS is not None and BACKENDS.host_url and BACKENDS.token), "active": backend_status()}).encode(), "application/json")
        elif self.path == "/lab-health":
            host = os.environ.get("MAIPAI_LAB_HOST", "http://127.0.0.1:9782").rstrip("/")
            url = host + "/api/stackchan/dev/virtual/unit/status"
            try:
                headers = {"Accept": "application/json"}
                token = os.environ.get("MAIPAI_LAB_TOKEN")
                if token:
                    headers["Authorization"] = "Bearer " + token
                req = urllib.request.Request(url, headers=headers, method="GET")
                with urllib.request.urlopen(req, timeout=1.5) as response:
                    code = response.status
                    raw = response.read(65536)
            except urllib.error.HTTPError as err:
                code, raw = err.code, err.read(65536)
            except (urllib.error.URLError, TimeoutError, OSError):
                result = {"lab": "not running", "detail": f"The lab host did not answer on {url}. Start it and the pill turns green.", "bridge": None}
                code = 0
                raw = b""
            if code:
                if code >= 500:
                    result = {"lab": "not running", "detail": f"The lab host did not answer on {url}. Start it and the pill turns green.", "bridge": None}
                elif code >= 400:
                    result = {"lab": "running", "detail": "The lab host answers but the dev voice bridge is off. Start it with MAIPAI_DEV_VIRTUAL=1.", "bridge": None}
                else:
                    try:
                        status = json.loads(raw.decode("utf-8"))
                    except (UnicodeDecodeError, json.JSONDecodeError):
                        status = None
                    bridge = None
                    if isinstance(status, dict):
                        candidate = status.get("bridge", status)
                        if isinstance(candidate, dict) and any(k in candidate for k in ("running", "connected", "device_id")):
                            bridge = {"running": bool(candidate.get("running")), "connected": bool(candidate.get("connected")), "device_id": str(candidate.get("device_id") or "")}
                    detail = "The lab host answers but the dev voice bridge is off. Start it with MAIPAI_DEV_VIRTUAL=1." if bridge is None else "The lab host and dev voice bridge answer."
                    result = {"lab": "running", "detail": detail, "bridge": bridge}
            self._send(json.dumps(result).encode(), "application/json")
        elif self.path == "/state":
            with LOCK:
                mot = motion_state()
                recent = [t for t in UNIT.move_times if UNIT.now_ms - t < 60000]
                kit = kit_view_state(UNIT)
                state = {"now_ms": UNIT.now_ms, "emotion": UNIT.emotion, "tools": len(UNIT.tool_names), "head": head_now(), "leds": APPLIED["cover_ring"] or UNIT.leds,
                         "battery": UNIT.battery, "hw": HW.view(), "motion": mot, "moves_last_minute": len(recent), "moves_cap": vunit.MOVES_PER_MINUTE,
                         "dance": dance_now()[0], "dance_sim": dance_now()[1], "util": utilization(), "backend": backend_status(), "still": still_now(), "assets": installed(), "host_away": away(), "physics": PHYSICS, "yaw_range": vunit.YAW_RANGE, "pitch_range": vunit.PITCH_RANGE, "pitch_safe": [5, 85], "kit": kit}
            self._send(json.dumps(state).encode(), "application/json")
        elif self.path == "/affiliation.json":   # the one place the affiliation wording lives (docs/plan/trademark-and-affiliation.md)
            self._send((HERE.parents[1] / "docs" / "legal" / "affiliation.json").read_bytes(), "application/json")
        elif self.path == "/about":
            words = json.loads((HERE.parents[1] / "docs" / "legal" / "affiliation.json").read_text())
            page = ("<!doctype html><html lang=en><meta charset=utf-8><title>About: " + words["project"] + "</title>"
                    "<body style='font:16px system-ui;max-width:640px;margin:48px auto;padding:0 16px;line-height:1.5'>"
                    "<h1 style='font-size:20px'>" + words["project"] + "</h1><p>" + words["full"] + "</p>"
                    "<p>The 3D model shows the real robot, with its own name and label. Those marks belong to their owners and are not this project's branding. "
                    "A compliance mark drawn on a label is a detail of the original hardware; this software is not certified by anyone.</p>"
                    "<p><a href='/'>Back to the viewer</a></p></body></html>")
            self._send(page.encode(), "text/html; charset=utf-8")
        elif self.path == "/tools":
            tools = [{"name": n, "args": UNIT.tool_args.get(n, {}), "user_only": n in UNIT.user_only} for n in UNIT.tool_names]
            self._send(json.dumps({"tools": tools, "touch": UNIT.profile == "screens"}).encode(), "application/json")
        elif self.path == "/faces":
            self._send(b'{"faces":[]}', "application/json")
        elif self.path == "/log":
            self._send(json.dumps({"log": UNIT.log[-60:], "playing": PLAYING["name"]}).encode(), "application/json")
        elif self.path == "/scenarios":
            names = [n for n in list(scenarios.SCENARIOS) + list(scenarios.SCREENS) if UNIT.profile == "screens" or n in scenarios.SCENARIOS]
            names += list(scenarios.PORTS) + [f"still:{n}" for n in stills()] + [f"rec:{n}" for n in recordings()]
            self._send(json.dumps({"scenarios": names}).encode(), "application/json")
        elif self.path == "/physics/model.xml":
            self._send(mjcf.mjcf(mjcf.load()).encode(), "application/xml")
        elif self.path == "/physics/robot.json":
            self._send((PHYS / "robots" / "stackchan.robot.json").read_bytes(), "application/json")
        elif self.path == "/physics/engine.json":
            self._send((PHYS / "THIRD-PARTY-physics-engine.json").read_bytes(), "application/json")
        elif self.path == "/physics.js":
            self._send((PHYS / "physics.js").read_bytes(), "text/javascript; charset=utf-8")
        elif self.path == "/talk.js":
            self._send((HERE / "talk.js").read_bytes(), "application/javascript")
        elif self.path == "/talk/state":
            host = os.environ.get("MAIPAI_LAB_HOST", "http://127.0.0.1:9782").rstrip("/")
            try:
                req = urllib.request.Request(host + "/api/stackchan/dev/virtual/unit/state", method="GET")
                with urllib.request.urlopen(req, timeout=1):
                    pass
            except urllib.error.HTTPError:
                pass  # A reachable lab host can omit this optional health route.
            except (urllib.error.URLError, TimeoutError, OSError):
                self._send(json.dumps({"isError": True, "text": "The voice bridge is not running here. Nothing is listening and nothing will speak."}).encode(), "application/json", 404)
                return
            self._send(json.dumps({"ok": True, "message": "The lab bridge is reachable. Start a session to talk."}).encode(), "application/json")
        elif self.path == "/view3d.js":
            self._send((HERE / "view3d.js").read_bytes(), "text/javascript; charset=utf-8")
        elif self.path == "/model/stackchan.glb":  # the rigged body model the 3D drawing loads (built by model/make_body.py)
            self._send((HERE / "model" / "stackchan.glb").read_bytes(), "model/gltf-binary")
        elif self.path == "/model/stackchan.web.glb":  # the same model stored small (16-bit positions, 8-bit normals); the page loads it with ?model=web
            self._send((HERE / "model" / "stackchan.web.glb").read_bytes(), "model/gltf-binary")
        elif self.path == "/":
            self._send((HERE / "view.html").read_bytes(), "text/html; charset=utf-8")
        else:
            self._send(b"not found: this view serves / and /frame.png", "text/plain", 404)

    def do_POST(self):
        parsed = urllib.parse.urlsplit(self.path)
        self._request_body = self.rfile.read(int(self.headers.get("Content-Length", 0)))
        self._is_live_callback = is_live
        self._backend_status_callback = backend_status
        if REMOTE_GATE:
            handled, _ = REMOTE_GATE.authorize(self, "POST", parsed.path, parsed.query)
            if handled:
                return
        if parsed.path.startswith("/bridge/"):
            return self._bridge("POST", parsed)
        req = json.loads(self._request_body or b"{}")
        if self.path == "/record":
            return self._send(json.dumps(record_action(req)).encode(), "application/json")
        if self.path == "/kit-face":
            if is_live():
                return self._send(json.dumps({"ok": False, "error": "Kit recipes are available in Simulation only. Disconnect the live unit and try again."}).encode(), "application/json")
            with LOCK:
                recipe = req.get("recipe")
                data = recipe if recipe else {"ids": req.get("ids", []), "palette": req.get("palette", [])}
                out = UNIT.set_kit_face(data)
            return self._send(json.dumps(out).encode(), "application/json")
        if self.path == "/backend":   # choose the Simulation or one robot; one connection at a time, refusals in plain words
            if BACKENDS is None:
                return self._send(json.dumps({"isError": True, "text": "Live mode is not part of this checkout: only the Simulation is here."}).encode(), "application/json")
            if req.get("disconnect"):
                BACKENDS.disconnect()
                BACKENDS.message = ""
            else:
                BACKENDS.connect(str(req.get("id", "sim")), time.time())
            return self._send(json.dumps({"ok": True, "active": BACKENDS.status()}).encode(), "application/json")
        if is_live():
            if self.path == "/call":   # the same tool call, sent to the real robot through its host
                try:
                    out = BACKENDS.active.call_tool(req.get("name", ""), req.get("arguments", {}))
                except Exception as err:
                    out = {"isError": True, "text": str(err)}
                return self._send(json.dumps(out).encode(), "application/json")
            if self.path in ("/hw", "/touch", "/scenario", "/imu", "/record"):
                return self._send(json.dumps({"isError": True, "text": LIVE_ONLY_SIM}).encode(), "application/json")
        if self.path == "/hw" and req.get("key") == "time_scale":   # a control of the rig, not of the body
            try:
                TIME["scale"] = max(1, min(20, int(req.get("value", 1))))
            except (TypeError, ValueError):
                return self._send(json.dumps({"isError": True, "text": "time_scale is a whole number from 1 to 20"}).encode(), "application/json")
            return self._send(json.dumps({"ok": True, "time_scale": TIME["scale"]}).encode(), "application/json")
        if self.path == "/hw":
            with LOCK:
                refused = HW.set(req.get("key", ""), req.get("value"), UNIT.now_ms)
                if req.get("key") in ("power", "reset") and refused is None and HW.on:
                    APPLIED["status"] = None
                sync_motion()
            return self._send(json.dumps({"isError": True, "text": refused} if refused else {"ok": True, "hw": HW.view()}).encode(), "application/json")
        if self.path == "/imu":
            with LOCK:  # the physics model's accelerometer and tilt feed the same carried and orientation rule as the unit's pickup detector
                carried, orient = PICKUP.feed(UNIT.now_ms, tuple(req["accel"]), float(req["tilt_deg"]))
                PHYSICS.update(driven=True, imu={"accel": req["accel"], "tilt_deg": req["tilt_deg"], "carried": carried, "orient": orient})
                HW.carried, HW.orient = carried, orient
                sync_motion()
            return self._send(json.dumps({"ok": True, "carried": carried, "orient": orient}).encode(), "application/json")
        if self.path == "/imu/off":
            with LOCK:
                PHYSICS.update(driven=False, imu=None)
            return self._send(b'{"ok": true}', "application/json")
        if self.path in ("/call", "/touch", "/scenario") and not HW.on:
            return self._send(json.dumps({"isError": True, "text": "The unit is off. Press its power button (or the Power button in the panel)."}).encode(), "application/json")
        if self.path == "/call":
            with LOCK:
                out = UNIT.call(req.get("name", ""), req.get("arguments", {}))
                note_dance(req.get("name", ""), req.get("arguments", {}), out)
                rec_step("call", {"name": req.get("name", ""), "arguments": req.get("arguments", {})})
            out.pop("png_base64", None)
            return self._send(json.dumps(out).encode(), "application/json")
        if self.path == "/touch":
            if UNIT.profile != "screens":
                return self._send(json.dumps({"isError": True, "text": "touch needs the screens renderer: run bash scripts/virtual-unit/build-screens.sh"}).encode(), "application/json")
            with LOCK:
                if req.get("kind") == "head":
                    said = UNIT.head_touch(int(req.get("zone", 1)))
                    rec_step("touch", {"kind": "head", "zone": int(req.get("zone", 1))})
                elif req.get("kind") == "swipe":
                    said = UNIT.swipe(int(req["x"]), int(req["y"]), int(req["x2"]), int(req["y2"]), int(req.get("ms", 250)))
                    rec_step("touch", {"kind": "swipe", "x": int(req["x"]), "y": int(req["y"]), "x2": int(req["x2"]), "y2": int(req["y2"]), "ms": int(req.get("ms", 250))})
                else:
                    said = UNIT.tap(int(req["x"]), int(req["y"]))
                    rec_step("touch", {"kind": "tap", "x": int(req["x"]), "y": int(req["y"])})
            return self._send(json.dumps({"ok": True, "renderer": said}).encode(), "application/json")
        if self.path == "/scenario" and str(req.get("name", "")).startswith("still:"):
            name = req["name"][6:]
            if name not in stills():
                return self._send(json.dumps({"isError": True, "text": "That screen's renderer is not built here. Run bash scripts/virtual-unit/build-screens.sh and try again."}).encode(), "application/json")
            try:
                png = scenarios.run_lock(name)
            except Exception as err:
                return self._send(json.dumps({"isError": True, "text": f"The screen could not be drawn ({err}). Rebuild the renderers with bash scripts/virtual-unit/build-screens.sh."}).encode(), "application/json")
            STILL.update(name=name, png=png, until=time.time() + STILL_SECONDS)
            return self._send(json.dumps({"ok": True, "still": name, "seconds": STILL_SECONDS}).encode(), "application/json")
        if self.path == "/scenario":
            name = req.get("name", "")
            steps = scenarios.SCENARIOS.get(name) or scenarios.SCREENS.get(name) or scenarios.PORTS.get(name, {}).get("steps")
            if steps is None and name.startswith("rec:") and (REC_DIR / f"{name[4:]}.json").exists():
                steps = scenarios.load_recording(REC_DIR / f"{name[4:]}.json")
            if steps is None or PLAYING["name"]:
                return self._send(json.dumps({"isError": True, "text": "unknown scenario, or one is already playing: wait for it to end"}).encode(), "application/json")
            threading.Thread(target=play, args=(name, steps), daemon=True).start()
            return self._send(json.dumps({"ok": True, "playing": name}).encode(), "application/json")
        self._send(b"not found: POST /call, /touch or /scenario", "text/plain", 404)

    def _bridge(self, method, parsed):
        """Forward only the virtual-unit lab API. Browser credentials are never forwarded."""
        route = parsed.path[len("/bridge/"):]
        allowed = {"unit/start", "unit/stop", "unit/uplink", "unit/wake", "unit/events"}
        if route not in allowed:
            sentence = "The bridge only forwards unit/start, unit/stop, unit/uplink, unit/wake and unit/events."
            return self._send(sentence.encode(), "text/plain; charset=utf-8", 404)
        host = os.environ.get("MAIPAI_LAB_HOST", "http://127.0.0.1:9782").rstrip("/")
        url = host + "/api/stackchan/dev/virtual/" + route
        if parsed.query:
            url += "?" + parsed.query
        body = self._request_body if method == "POST" else None
        headers = {"Accept": "text/event-stream" if route == "unit/events" else "application/json"}
        if body is not None:
            headers["Content-Type"] = "application/json"
        token = os.environ.get("MAIPAI_LAB_TOKEN")
        if token:
            headers["Authorization"] = "Bearer " + token
        request = urllib.request.Request(url, data=body, headers=headers, method=method)
        try:
            upstream = urllib.request.urlopen(request, timeout=None if route == "unit/events" else 3)
        except urllib.error.HTTPError as err:
            # A bridge refusal is a response from the host, not a proxy failure.
            data = err.read()
            return self._send(data, err.headers.get("Content-Type", "application/json"), err.code)
        except (urllib.error.URLError, TimeoutError, OSError):
            sentence = f"The lab host did not answer on {host}. Start it with MAIPAI_DEV_VIRTUAL=1 and try again."
            return self._send(sentence.encode(), "text/plain; charset=utf-8", 502)
        with upstream:
            self.send_response(upstream.status)
            self.send_header("Content-Type", upstream.headers.get("Content-Type", "application/octet-stream"))
            self.send_header("Cache-Control", "no-store")
            if getattr(self, "_remote_tailnet", False) and REMOTE_GATE and REMOTE_GATE.enabled:
                self.send_header("X-Content-Type-Options", "nosniff")
            if route != "unit/events" and upstream.headers.get("Content-Length"):
                self.send_header("Content-Length", upstream.headers["Content-Length"])
            self.end_headers()
            try:
                while True:
                    chunk = upstream.read1(4096) if route == "unit/events" else upstream.read(65536)
                    if not chunk:
                        break
                    self.wfile.write(chunk)
                    self.wfile.flush()
                    if route == "unit/events":
                        time.sleep(0)  # yield so a disconnected browser is noticed promptly
            except (BrokenPipeError, ConnectionResetError, OSError):
                pass


def record_action(req):
    """POST /record: start, stop (keeps the steps) or save (writes scripts/virtual-unit/recordings/NAME.json, replayable by Play and by scenarios.py)."""
    action = req.get("action")
    with LOCK:
        if action == "start":
            REC.update(on=True, t0=UNIT.now_ms, last=UNIT.now_ms, steps=[])
            return {"ok": True, "recording": True}
        if action == "stop":
            REC["on"] = False
            return {"ok": True, "recording": False, "steps": len(REC["steps"])}
        if action == "save":
            name = re.sub(r"[^A-Za-z0-9_-]", "-", str(req.get("name") or "recording")).strip("-")[:40] or "recording"
            if not REC["steps"]:
                return {"isError": True, "text": "Nothing is recorded yet: press Record, use the robot, then Save."}
            REC_DIR.mkdir(exist_ok=True)
            (REC_DIR / f"{name}.json").write_text(json.dumps({"version": 1, "name": name, "steps": REC["steps"]}, indent=1) + "\n")
            return {"ok": True, "saved": name, "steps": len(REC["steps"])}
    return {"isError": True, "text": "action must be start, stop or save"}


def play(name, steps):
    """A scenario in real time: calls and renderer commands at once, waits as long as the scenario says (the clock runs on the pump)."""
    PLAYING["name"] = name
    try:
        for step in steps:
            if step[0] == "advance":
                time.sleep(step[1] / 1000)
                continue
            with LOCK:
                if step[0] == "call":
                    note_dance(step[1], step[2], UNIT.call(step[1], step[2]))
                elif step[0] == "raw":
                    UNIT.raw(step[1])
                elif step[0] == "touch":
                    UNIT.touch(*step[1:])
                elif step[0] == "hw":   # the body: a cable, the battery, a hand
                    HW.set(step[1], step[2], UNIT.now_ms)
                    sync_motion()
    finally:
        PLAYING["name"] = None


def start_remote_gate(port):
    """Create the remote gate and print its one-time link when remote mode is enabled."""
    global REMOTE_GATE
    REMOTE_GATE = remote_gate_module.RemoteGate(port)
    if REMOTE_GATE.enabled:
        print(REMOTE_GATE.link_file.read_text(encoding="utf-8").rstrip("\n"), flush=True)
    return REMOTE_GATE


def kit_default_name():
    # the one default look comes from the shared data (recipes.json demo), never a playground-only choice
    try:
        return json.loads((HERE.parent.parent / "host/tests/golden/face-kit/recipes.json").read_text())["demo"]["name"]
    except Exception:
        return "atlas"


def main():
    global UNIT, FRAME
    port = int(sys.argv[1]) if len(sys.argv) > 1 else 8780
    screens = (HERE.parents[1] / ".runs" / "vu-screens" / "render").exists()
    UNIT = vunit.VirtualUnit(profile="screens" if screens else "face").__enter__()
    motion_state()  # creates the motion tools' defaults before the pump touches them
    try:   # the unit starts on a kit face (the demo recipe), not a drawn face: its own blink and speaking then animate on the unit clock
        if hasattr(UNIT, "set_kit_face"):
            UNIT.set_kit_face(kit_default_name())
    except Exception as err:   # no kit renderer in this build: keep the unit's own face and say so on the Faces tab
        print("kit face not started: %s" % err)
    FRAME = UNIT.snapshot()
    threading.Thread(target=pump, daemon=True).start()
    global BACKENDS
    if (HERE / "backends.py").exists():
        bspec = importlib.util.spec_from_file_location("backends", HERE / "backends.py")
        backends = importlib.util.module_from_spec(bspec)
        bspec.loader.exec_module(backends)
        BACKENDS = backends.BackendManager(backends.Simulation(UNIT), os.environ.get("MAIPAI_PLAYGROUND_HOST", ""), os.environ.get("MAIPAI_PLAYGROUND_TOKEN", ""), "the virtual unit view")
        threading.Thread(target=live_loop, daemon=True).start()
    class PlaygroundServer(ThreadingHTTPServer):
        request_queue_size = 128   # the default of 5 resets some of the dozens of parallel requests the page makes at load (scripts and face pictures)
        daemon_threads = True
    server = PlaygroundServer(("127.0.0.1", port), Handler)
    start_remote_gate(server.server_port)
    print(f"virtual unit view on http://127.0.0.1:{server.server_port}/", flush=True)  # port 0 picks a free one
    server.serve_forever()


if __name__ == "__main__":
    main()
