#!/usr/bin/env python3
"""The review sheet of the robot's setup and system screens (patch UX36): ONE self-contained HTML file (inline base64 PNG, inline CSS and a few lines of inline JS, no network; it follows the reader's light or
dark setting and honors prefers-reduced-motion by showing the still) with the three setup screens (Wi-Fi setup, adopting, connect to computer) and their variants, today's frame (BEFORE) beside the round 2
frame (before the title and caption split) and the new one (AFTER), a phone-width mock of the robot's Wi-Fi page next to the Wi-Fi setup screen, every system screen that stays, EVERY ANIMATION PLAYING in a loop
at its real frame rate (frames from the renderer, play and pause) beside its still, the cost of every animation against the rule (frames a second, changed px a frame mean and worst against 6,500 and 16,000,
CPU time a frame, state bytes, the still fallback), the per-frame table of the adopting ring, the token table with its contrast numbers, the 13 icons drawn large, the three setup screens in all six languages,
the strings that need a proof, the resource statement and what was left out.
Usage: python3 scripts/virtual-unit/system_screens_sheet.py OUT.html
Needs the renderer (bash scripts/virtual-unit/build-screens.sh with UX36 in the overlay tree) and the frames in host/tests/golden/screens (scripts/virtual-unit/scenarios.py --update boot-ui-...).
Costs are measured here, by running boot_render on every screen and every animation (PERF=1: the display is asked to flush only the dirty rectangles): the entry frame (host microseconds, relative; the flush pixels
of the whole screen), the objects, and every animation frame over a full loop at its own rate, with a check that the frame drawn from the dirty rectangles equals a full redraw.
Flash: the unit's compiler (xtensa gcc 15, -Os, the unit's flags) on a probe object that calls every screen and the motion core; the per-function sizes are the table FLASH_FN below (measured 2026-11-20 with nm -S).
Placement: host-side development tool. Upstream: none."""
import base64
import hashlib
import html
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
GOLD = ROOT / "host" / "tests" / "golden" / "screens"
RENDER = ROOT / ".runs" / "vu-screens" / "boot" / "boot_render"
PATCH = ROOT / "firmware" / "patches" / "UX36-first-boot-ui.patch"
ANIM_WHAT = {
    "wifi_pulse": "Three soft arcs pulse outward from a small Wi-Fi mark, one at a time (1.8 s loop, 10 frames a second, ease-in-out); the network name fades in once at entry (4 steps of its color over 400 ms); the QR is static. Region: the mark's 56 by 40 px box, and the name chip during the entry.",
    "adopt_run": "The demo plays the four steps of the adopting screen, 2 s each: the ring eases (ease-out, 600 ms) to 33, 66 and 100 percent, the caption fades out and in over 400 ms, three dots turn inside the ring; at the end a check draws itself in the ring (a stroke growing along two segments, 400 ms), holds 300 ms and the face screen appears with its hello. The face's own blink is the face code's, not drawn here. Region: the ring box and the caption row.",
    "usb_plug": "The plug and its cable start small (55 percent) and a bit far, grow toward the viewer (ease-out, 900 ms) and click into the port: a 2 px bounce, the one allowed, and a soft highlight on the port that settles lit. They hold 600 ms, fade over 300 ms and the loop starts again (2.4 s). Region: one 172 by 96 px box around plug and port.",
    "boot_logo": "The logo mark draws itself in (the stem, then the arc; 600 ms, smooth step) and holds while the three dots turn below it. Region: the mark's box and the dots.",
    "update_shine": "The demo fills the bar 5 percent every 300 ms; a short pale slice crosses the filled part every 1.5 s (900 ms crossing, ease-in-out). Region: the bar's rectangle and, when the percent changes, the digits.",
    "done_check": "A check that draws itself in the disc (a stroke growing along two segments, 400 ms) and then holds. Region: the check's box.",
    "reset_ring": "The calm ring with a quarter arc that turns once around it in 1.8 s with ease-in-out (slow at the top, quick at the bottom); only the tail and the head of the arc are redrawn. Region: the ring box.",
    "dots": "Three waiting dots of the connecting screens, 400 ms a step. Region: the dots' 56 by 12 px box.",
    "wait_dots": "Three dots take turns under the USB mark of Waiting for adoption (plugged into a computer, the dashboard has not started the install), 400 ms a step, 8 frames a second, one dot lit and the other two deep. Quiet and night mode hold the middle dot. Region: the dots' 56 by 12 px box at y 154 to 166.",
}

# The three setup screens (the owner's final list). (screen id in boot_render, extra renderer keys, title shown, AFTER frame, BEFORE frame or None, what today shows in a few words)
SETUP = [
    ("wifi_setup", "", "1. Wi-Fi setup", "boot-ui-wifi-setup", "cover-wifi-setup", "the owner's photo: the signal icon, tiny text, an address that wraps, a code line, no QR (no b136 cover golden exists in the repo: this is today's cover golden)"),
    ("wifi_setup", "retry=1", "1. Wi-Fi setup after a failed join (one added line)", "boot-ui-wifi-setup-retry", "cover-wifi-setup", "a failed join shows the same cover again, no word about it"),
    ("adopting", "step=0", "2. Adopting, step 1 of 4: 0 percent", "boot-ui-adopting-0", "cover-connecting-wifi", "the Wi-Fi cover: the signal icon and Connecting to Wi-Fi..."),
    ("adopting", "step=1", "2. Adopting, step 2 of 4: 33 percent", "boot-ui-adopting-33", "cover-connecting-wifi", "the same cover"),
    ("adopting", "step=2", "2. Adopting, step 3 of 4: 66 percent", "boot-ui-adopting-66", "cover-connecting-home", "the Home cover: the signal icon and Connecting to Home..."),
    ("adopting", "step=3", "2. Adopting, step 4 of 4: 100 percent", "boot-ui-adopting-100", None, "no screen today"),
    ("adopting", "step=4 name=Nova", "2. Adopting ends: the face with \"Hello, I'm Nova\"", "boot-ui-adopting-hello", None, "no hello today: the face just appears (the host draws a stand-in face here)"),
    ("adopting", "step=5", "2. Adopting, step 5: waiting for your computer to approve (the host closed the connection before its hello; 66 percent, no check, the dots keep turning; two 16 px rows broken between words)", "boot-ui-adopting-approve", None, "no screen today"),
    ("adopting", "step=6", "2. Adopting, step 6: check the dashboard (30 s after step 5; the same ring and dots)", "boot-ui-adopting-check", None, "no screen today"),
    ("connect_computer", "", "3. Connect to computer: start setup", "boot-ui-connect-computer-start", "cover-wifi-setup", "a new robot shows the Wi-Fi cover and says nothing about a computer"),
    ("connect_computer", "finish=1", "3. Connect to computer: finish setup", "boot-ui-connect-computer-finish", None, "no screen today"),
    ("wait_adopt", "", "3b. Waiting for adoption (plugged into a computer, the dashboard has not started the install; shown instead of 3 while a computer is on the USB port)", "boot-ui-wait-adopt", None, "no screen today"),
]
# The system screens that stay (round 1) and the three that title and caption added (quick settings, reset, change Wi-Fi): BEFORE is today's frame.
SCREENS = [
    ("boot", "Boot", "boot-ui-boot", "cover-connecting-wifi", "the boot cover is the Wi-Fi cover"),
    ("conn_wifi", "Connecting Wi-Fi (a later boot)", "boot-ui-connecting-wifi", "cover-connecting-wifi", "bars icon, one line"),
    ("conn_home", "Connecting Home", "boot-ui-connecting-home", "cover-connecting-home", "bars icon, one line"),
    ("update", "Update at 62 percent", "boot-ui-update-62", "cover-update-62", "text and a flat bar"),
    ("update_done", "Update installed", "boot-ui-update-installed", "cover-update-installed", "two plain lines"),
    ("update_refused", "Update refused", "boot-ui-update-refused", "cover-update-refused", "three plain lines"),
    ("error", "Generic error", "boot-ui-error", "cover-update-refused", "no generic error screen; the nearest is the refused update"),
    ("wifi_list", "Wi-Fi list", "boot-ui-wifi-list", "screen-settings-network", "a settings pane with one button"),
    ("settings", "Settings roots", "boot-ui-settings", "screen-settings-general", "tabs and sliders on black"),
    ("quick_settings", "Quick settings", "boot-ui-quick-settings", None, "the control sheet is a different, older screen (not drawn by the kit)"),
    ("reset", "Reset", "boot-ui-reset", None, "no reset screen today"),
    ("change_wifi", "Change Wi-Fi (Settings, Wi-Fi)", "boot-ui-change-wifi", "cover-wifi-setup", "the Wi-Fi cover, with no way back"),
]
# The animations of docs/design/unit-ui-motion.md: (name in boot_render `anims`, the screens that play it, what it shows). The loop and the frame rate come from the renderer.
ANIM_SCREENS = {
    "wifi_pulse": ("Wi-Fi setup, Change Wi-Fi", "boot-ui-wifi-setup"),
    "adopt_run": ("Adopting (the demo moves a step every 2 s)", "boot-ui-adopting-33"),
    "usb_plug": ("Connect to computer", "boot-ui-connect-computer-start"),
    "boot_logo": ("Boot", "boot-ui-boot"),
    "update_shine": ("Update progress (the demo climbs 5 percent every 300 ms)", "boot-ui-update-62"),
    "done_check": ("Update installed", "boot-ui-update-installed"),
    "reset_ring": ("Reset", "boot-ui-reset"),
    "dots": ("Connecting Wi-Fi, Connecting Home", "boot-ui-connecting-wifi"),
    "wait_dots": ("Waiting for adoption", "boot-ui-wait-adopt"),
}

# Flash, bytes of code of each screen's draw function on the unit (xtensa gcc 15, -Os, the unit's flags; nm -S of the probe object that references every entry point). A screen that is not listed was inlined
# into the shared draw_cb by the compiler (0 B of its own); draw_connecting serves two screens, draw_wifi_setup two.
FLASH_FN = {"wifi_setup": 625, "adopting": 722, "connect_computer": 183 + 729, "boot": 250, "conn_wifi": 72, "conn_home": 0, "update": 560, "update_done": 0, "update_refused": 0, "error": 99, "wifi_list": 295,
            "settings": 352, "quick_settings": 280, "reset": 193, "change_wifi": 0, "wait_adopt": 0}
# code of the motion core and its drawing helpers (the same nm -S): the frame functions, the shared easing and boxes, the dispatcher
FLASH_MOTION = {"wifi_pulse": 309, "adopt_run": 711 + 325, "usb_plug": 561 + 165, "boot_logo": 180, "update_shine": 482 + 64, "done_check": 99 + 325, "reset_ring": 0, "dots": 0, "wait_dots": 0}
FLASH_MOTION_SHARED = 105 + 33 + 33 + 71 + 145 + 56 + 194 + 843   # mum_sin, the two easings, mix, mum_union, mum_add, the ring box, the dispatcher (advance)
FLASH_TOTAL = {"text": 18508, "literal": 3116, "rodata": 7783, "probe": 1064, "object": 29407}   # sections of the probe object (code, literal pool, words and tables); the probe's own 1,045 B of code is not part of the kit
FLASH_SHARED_NOTE = ("the kit's shared code is counted once in the total, not per screen: the icon function alone is 3.7 KB (13 icons in one switch), the text and wrap helpers 0.6 KB, build 1.0 KB; "
                     "draw_connecting serves two screens and draw_wifi_setup two; the small screens (update installed, refused, the dots of Connecting Home) were folded into the shared draw callback by the compiler (0 B of their own)")

SCREEN_ARGS = {"update": "pct=62"}

RULE = {"entry_ms": 100, "motion_mean": 6500, "motion_worst": 16000, "objects": 12}
EST_MS_PER_1000_PX = 0.85   # the budget note's flat-box flush and draw cost on the b85 bench (docs/plan/games-visual-budget.md section 4)


def b64(path: Path) -> str:
    return base64.b64encode(path.read_bytes()).decode()


def run_render(script: str, perf: bool = False) -> list:
    env = dict(os.environ)
    if perf:
        env["PERF"] = "1"
    res = subprocess.run([str(RENDER)], input=script, text=True, capture_output=True, env=env, timeout=300)
    if res.returncode not in (0, None):
        sys.exit(f"boot_render failed: {res.stderr[-300:]}")
    return res.stdout.splitlines()


def parse_cost(lines: list) -> dict:
    out = {}
    for line in lines:
        if line.startswith("cost"):
            f = line.split()
            out[f[1]] = {f[i]: int(f[i + 1]) for i in range(2, len(f) - 1, 2)}
    return out


def measure(sid: str, args: str = "") -> dict:
    """The entry frame of a screen: host microseconds (relative), pixels flushed, LVGL objects."""
    args = args or SCREEN_ARGS.get(sid, "")
    head = f"screen {sid} en {args}\n"
    out = {}
    for line in run_render(head + "timeit 30\nobjcount\n", perf=True):
        if line.startswith("timeit"):
            f = line.split()
            out["entry_us"], out["entry_px"] = float(f[2]), int(f[4])
        elif line.startswith("objects"):
            out["objects"] = int(line.split()[1])
    return out


def anim_catalog() -> dict:
    """The animations the renderer plays: name -> fps, loop ms, entry ms, state bytes (the core's), the screen State's bytes."""
    out = {}
    for line in run_render("anims\n"):
        f = line.split()
        if f[0] == "anim":
            out[f[1]] = {"fps": int(f[3]), "loop": int(f[5]), "entry": int(f[7]), "state": int(f[9]), "screen_state": int(f[11]), "screen": f[13]}
    return out


def anim_cost(name: str, info: dict, frames: int = 0) -> dict:
    """Every frame of the loop at the animation's own frame rate (or its first `frames` frames: the entry): the changed pixels a frame, the 16 px tiles they touch, the pixels flushed to the glass, whether the
    frame drawn from the dirty rectangles equals a full redraw; and the host CPU time a frame (relative only)."""
    n = frames or info["loop"] * info["fps"] // 1000
    script = f"anim {name} 0\ndiffbegin\n" + "".join(f"anim {name} {i}\n" for i in range(1, n)) + f"diffend {name}\n"
    c = parse_cost(run_render(script, perf=True))[name]
    c["fps"] = info["fps"]
    t = [l for l in run_render(f"anim {name} 3\ntimeit frame 120\n", perf=True) if l.startswith("timeit frame")][0].split()
    c["cpu_us"] = float(t[3])
    return c


def anim_frames(name: str, info: dict) -> tuple:
    """The frames of one loop from the renderer (PNG bytes, the identical ones kept once) and the sequence that plays them at the animation's own rate."""
    n = info["loop"] * info["fps"] // 1000
    with tempfile.TemporaryDirectory(dir=ROOT / ".runs") as tmp:
        script = "".join(f"anim {name} {i}\nsnap {tmp}/{i}.png\n" for i in range(n))
        run_render(script)
        uniq, seq = {}, []
        for i in range(n):
            data = (Path(tmp) / f"{i}.png").read_bytes()
            key = hashlib.md5(data).hexdigest()
            if key not in uniq:
                uniq[key] = (len(uniq), data)
            seq.append(uniq[key][0])
    return [d for _, d in sorted(uniq.values())], seq


RING_FRAMES = 10   # the ring's move lasts 600 ms: 10 frames at 15 a second, then the caption's fade and the dots go on in the same rectangles


def ring_frames() -> dict:
    """Every frame of the adopting ring's move to a step (frame 1 to 10 after the step begins), one at a time: the changed pixels, the 16 by 16 tiles they touch and the pixels flushed (the dirty rectangles:
    the arc's box and the caption's row while it fades); and the hello frame (the one full frame)."""
    script = "anim adopt_run 0\n"
    for step in (1, 2, 3):
        base = step * 30   # the demo moves a step every 2 s: frame 30 at 15 a second
        for k in range(1, RING_FRAMES + 1):
            script += f"anim adopt_run {base + k - 1}\ndiffbegin\nanim adopt_run {base + k}\ndiffend s{step}f{k}\n"
    script += "anim adopt_run 130\ndiffbegin\nanim adopt_run 131\ndiffend hello\n"
    plain = parse_cost(run_render(script))
    flushed = parse_cost(run_render(script, perf=True))
    rows = {}
    for name, c in plain.items():
        f = flushed[name]
        rows[name] = {"changed": c["changed_px"], "tile": c["tile_px"], "flush": f["flushed_px_max"] if c["frames"] else 76800, "full": c["full_frames"], "full_tile": c["full_tile_px"]}
    return rows


def string_bytes() -> dict:
    out = {}
    for line in run_render("screens\n"):
        f = line.split()
        out[f[1]] = {"strings": int(f[3]), "bytes": int(f[5]), "objects_budget": int(f[7]), "anim": f[9], "title": f[11], "caption": f[13], "center": int(f[15])}
    return out


def string_proofs(core: str) -> list:
    """Every string longer than 24 characters in some language, with what the renderer measured: pixel width, the size it is drawn at, the rows it needs."""
    rows = re.findall(r'^\s*X\((\w+), (\d+), (\d),((?: "[^"]*",?){6})\)\s*\\?$', core, re.M)
    texts = {key: re.findall(r'"([^"]*)"', rest) for key, _px, _fb, rest in rows}
    langs = ["en", "es", "fr", "de", "pt", "it"]
    out = []
    for line in run_render("widths\n"):
        f = line.split()
        if f[0] != "word":
            continue
        _, key, lang, px, width, row, verdict, nrows, colrows = f
        text = texts[key][langs.index(lang)]
        if len(text) > 24:
            out.append((key, lang, text, len(text), int(px), int(width), int(row), int(nrows), verdict))
    return out


# ---- the token table and its contrast, from the patch text itself ----
def lin(c: int) -> float:
    c /= 255
    return c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4


def lum(h: int) -> float:
    return 0.2126 * lin(h >> 16 & 255) + 0.7152 * lin(h >> 8 & 255) + 0.0722 * lin(h & 255)


def contrast(a: int, b: int) -> float:
    x, y = lum(a), lum(b)
    return (max(x, y) + 0.05) / (min(x, y) + 0.05)


def core_text() -> str:
    text = PATCH.read_text().split("+++ b/firmware/main/hal/maipai_boot_ui_core.h\n", 1)[1].split("diff --git", 1)[0]
    text = "\n".join(l[1:] for l in text.splitlines() if l.startswith("+"))
    import subprocess, tempfile
    later = PATCH.parent / "UX37-update-wording-and-channel.patch"   # UX37 changes the header UX36 creates (the update screen's channel)
    mine = [b for b in later.read_text().split("diff --git ") if b.startswith("a/firmware/main/hal/maipai_boot_ui_core.h")]
    if mine:
        with tempfile.TemporaryDirectory() as d:
            f = Path(d) / "core.h"
            f.write_text(text + "\n")
            subprocess.run(["patch", "-s", str(f)], input="diff --git " + mine[0], text=True, check=True, capture_output=True)
            text = f.read_text()
    return text


def tokens_and_pairs(core: str):
    macros = {m.group(1): int(m.group(2), 16) for m in re.finditer(r"#define (MBU_C_\w+) (0x[0-9A-Fa-f]+)u", core)}

    def val(expr: str) -> int:
        expr = expr.strip()
        m = re.match(r"MBU_CHIP_TINT\((\w+)\)", expr)
        if m:
            c = macros[m.group(1)]
            card = macros["MBU_C_CARD"]
            return sum(((((c >> s) & 255) * 51 + ((card >> s) & 255) * 204 + 127) // 255) << s for s in (16, 8, 0))
        return macros[expr]
    pairs = []
    for m in re.finditer(r'\{"([^"]+)", (MBU_[\w()]+), (MBU_[\w()]+), (\d+)\},', core):
        pairs.append((m.group(1), val(m.group(2)), val(m.group(3)), int(m.group(4)) / 10))
    return macros, pairs


def swatch(h: int) -> str:
    return f'<span class="sw" style="background:#{h:06X}"></span>#{h:06X}'


PHONE_MOCK = """<div class="phonewrap"><div class="phone" role="img" aria-label="Mock of the robot's Wi-Fi page on a phone">
<div class="mockbadge">MOCK</div>
<div class="ph-bar"></div>
<h4>Set up Wi-Fi</h4>
<label class="ph-l">Networks</label>
<ul class="nets">
<li><span>Maple House</span>{lock}</li>
<li><span>Garden Guest</span>{lock}</li>
<li class="sel"><span>Attic-5G</span>{lock}</li>
<li><span>Other network</span><i>type a name</i></li>
</ul>
<label class="ph-l">Password</label>
<div class="pw"><span>&bull;&bull;&bull;&bull;&bull;&bull;&bull;&bull;</span><b>Show</b></div>
<div class="btn">Connect</div>
<div class="status">Connecting...</div>
<div class="ghost">Setup code <small>(the open point of the brief)</small><em>no setup code field: the spec decided on 2026-11-20 that the QR carries a random WPA2 hotspot password, so only someone who scanned the screen can open this page</em></div>
</div><p class="mocknote">Wi-Fi page (mock): drawn from the spec section "The robot's Wi-Fi page", not the real page. Networks come strongest first with a lock icon, a tap fills the name, the list ends with Other network (it reveals Network name). One status line: Connecting, Connected. You can close this page., Wrong password, Can't find that network, Could not connect. Try again.</p></div>"""
LOCK = '<svg viewBox="0 0 24 24" width="16" height="16" aria-hidden="true"><path fill="currentColor" d="M7 10V7a5 5 0 0 1 10 0v3h1a1 1 0 0 1 1 1v9a1 1 0 0 1-1 1H6a1 1 0 0 1-1-1v-9a1 1 0 0 1 1-1zm2 0h6V7a3 3 0 0 0-6 0z"/></svg>'


def verdict(c: dict, sid: str):
    est_ms = c["entry_px"] * EST_MS_PER_1000_PX / 1000
    host_ms = c["entry_us"] / 1000
    ok_entry = est_ms <= RULE["entry_ms"] and host_ms <= RULE["entry_ms"]
    ok_motion = c["motion_mean"] <= RULE["motion_mean"] and c["motion_worst"] <= RULE["motion_worst"]
    ok_obj = c["objects"] <= RULE["objects"]
    return ("pass" if (ok_entry and ok_motion and ok_obj) else "over"), est_ms, host_ms


def anim_ok(c: dict) -> bool:
    """The rule for one animation: changed pixels, 16 px tiles and flushed pixels a frame, mean and worst; and the dirty rectangles draw the same frame as a full redraw."""
    return (c["changed_px"] <= RULE["motion_mean"] and c["changed_px_max"] <= RULE["motion_worst"] and c["tile_px"] <= RULE["motion_mean"] and c["tile_px_max"] <= RULE["motion_worst"]
            and c["flushed_px_mean"] <= RULE["motion_mean"] and c["flushed_px_max"] <= RULE["motion_worst"] and c["mismatch_px"] == 0)


ROUND2 = ROOT / ".runs" / "ux36" / "round2"   # the frames of round 2 (before the title and caption split), kept by the lane; the sheet shows them when they are there


def main() -> int:
    if len(sys.argv) != 2:
        print(__doc__.split("Usage:")[1].split("\n")[0].strip())
        return 2
    out_path = Path(sys.argv[1])
    if not RENDER.exists():
        sys.exit(f"no renderer at {RENDER}: add UX36 to firmware/patches/ORDER locally, run bash scripts/virtual-unit/build-face.sh and bash scripts/virtual-unit/build-screens.sh, then run this again")
    wanted = [a for _, _, _, a, _, _ in SETUP] + [a for _, _, a, _, _ in SCREENS]
    for lang in ("es", "fr", "de", "pt", "it"):
        wanted += [f"boot-ui-wifi-setup-{lang}", f"boot-ui-adopting-33-{lang}", f"boot-ui-connect-computer-start-{lang}"]
    wanted += ["boot-ui-adopting-approve-es", "boot-ui-adopting-check-es"]   # UX36d: the two added captions in Spanish
    missing = [a for a in wanted if not (GOLD / f"{a}.png").exists()]
    if missing:
        sys.exit(f"no golden frame for {', '.join(missing)}: run scripts/virtual-unit/scenarios.py --update with those names")
    sb = string_bytes()
    core = core_text()
    macros, pairs = tokens_and_pairs(core)
    ring = ring_frames()
    proofs = string_proofs(core)
    catalog = anim_catalog()
    costs, entry_costs, playing = {}, {}, {}
    for name, info in catalog.items():
        costs[name] = anim_cost(name, info)
        if info["entry"]:
            entry_costs[name] = anim_cost(name, info, frames=max(2, info["entry"] * info["fps"] // 1000 + 1))
        playing[name] = anim_frames(name, info)
    with tempfile.TemporaryDirectory(dir=ROOT / ".runs") as tmp:
        icons = Path(tmp) / "icons.png"
        run_render(f"iconsheet {icons}\n")
        icon_b64 = b64(icons)
    qr_line = [l for l in run_render("screen wifi_setup en\nqrinfo\n") if l.startswith("qr ")]
    q = qr_line[0].split() if qr_line else []
    qr_src = f"{q[2]} modules a side, {q[4]} px a module, {q[6]} bytes of text, drawn by {q[8]}" if len(q) >= 9 else "size unknown"

    def img(name: str, alt: str) -> str:
        return f'<img src="data:image/png;base64,{b64(GOLD / (name + ".png"))}" alt="{html.escape(alt)}">'

    rows = []
    worst = []
    screen_anim = {s: sb[s]["anim"] for s in sb}

    def screen_motion(sid: str):
        """The animation a screen plays and its cost over a loop, or None."""
        a = screen_anim.get(sid, "none")
        return (a, costs[a]) if a in costs else (None, None)

    def row(sid, args, title, after, before, today, mock=False):
        c = measure(sid, args)
        a, ac = screen_motion(sid)
        c["motion_mean"] = ac["changed_px"] if ac else 0
        c["motion_worst"] = ac["changed_px_max"] if ac else 0
        status, est_ms, host_ms = verdict(c, sid)
        if ac and not anim_ok(ac):
            status = "over"
        fb = FLASH_FN[sid] + sb[sid]["bytes"]
        worst.append((f"{sid} {args}".strip(), host_ms, c["entry_px"], c["objects"], c["motion_mean"], c["motion_worst"], fb, est_ms, status))
        if sid == "adopting" and "step=4" in args:
            motion = "the check draws itself in the ring (400 ms), then the face screen appears in one full frame (see the note under the per-frame table)"
        elif a is None:
            motion = "static: 0 px"
        elif sid == "adopting":
            motion = f"{a}: the ring's move, the caption fade and the dots; see the per-frame table ({ac['changed_px']:,} px mean, {ac['changed_px_max']:,} worst over the demo)"
        else:
            motion = f"{a}: {ac['changed_px']:,} px mean, {ac['changed_px_max']:,} worst a frame at {ac['fps']} frames a second (flush {ac['flushed_px_mean']:,} / {ac['flushed_px_max']:,})"
        before_html = (f'<figure>{img(before, "today: " + today)}<figcaption>BEFORE ({html.escape(before)}.png): {html.escape(today)}</figcaption></figure>' if before
                       else f'<figure><div class="none">no screen today</div><figcaption>BEFORE: {html.escape(today)}</figcaption></figure>')
        r2 = ROUND2 / f"{after}.png"
        r2_html = (f'<figure><img src="data:image/png;base64,{b64(r2)}" alt="round 2, before the title and caption split"><figcaption>ROUND 2: before the title and caption split</figcaption></figure>' if r2.exists() else "")
        rows.append(f"""<section class="row {status}">
<h3>{html.escape(title)} <small>{html.escape(sid)}{(' ' + html.escape(args)) if args else ''}</small></h3>
<div class="pair">{before_html}{r2_html}
<figure>{img(after, title)}<figcaption>AFTER</figcaption></figure>{PHONE_MOCK.format(lock=LOCK) if mock else ''}</div>
<table class="cost"><tr><th>Entry frame</th><th>Objects</th><th>Motion</th><th>Flash share</th><th>RAM</th><th>Rule</th></tr>
<tr><td>{c['entry_us']:.0f} \u00b5s host (relative), {c['entry_px']:,} px flushed: about {est_ms:.0f} ms on the unit</td><td>{c['objects']} (limit {RULE['objects']})</td><td>{motion}</td>
<td>about {fb:,} B ({FLASH_FN[sid]} B code, {sb[sid]['bytes']} B words)</td><td>{'about 2.9 KB: ' if sid in ('wifi_setup', 'change_wifi') else 'none beyond '}{'the code image of lv_qrcode (about 1.9 KB), ' if sid in ('wifi_setup', 'change_wifi') else ''}the {c['objects']} objects and a 0.43 KB State while it shows</td>
<td class="v">{'inside' if status == 'pass' else 'OVER'}</td></tr></table></section>""")
        return c

    first = True
    for sid, args, title, after, before, today in SETUP:
        row(sid, args, title, after, before, today, mock=first)
        first = False
    setup_html = "".join(rows)
    rows.clear()
    for sid, title, after, before, today in SCREENS:
        row(sid, "", title, after, before, today)
    system_html = "".join(rows)

    # ---- the animations, playing ----
    anim_html = ""
    for name, info in catalog.items():
        screens_txt, still_name = ANIM_SCREENS[name]
        frames, seq = playing[name]
        still_b64 = b64(GOLD / (still_name + ".png"))
        imgs = "".join(f'<img class="f" hidden src="data:image/png;base64,{base64.b64encode(f).decode()}" alt="{name} frame {i}">' for i, f in enumerate(frames))
        c = costs[name]
        anim_html += f"""<section class="row {'pass' if anim_ok(c) else 'over'}"><h3>{html.escape(name)} <small>{html.escape(screens_txt)}</small></h3>
<div class="pair"><figure><div class="anim" data-anim="{name}" data-fps="{info['fps']}" data-seq="{','.join(map(str, seq))}"><img class="still" src="data:image/png;base64,{still_b64}" alt="{name} still">{imgs}
<div class="ctl"><button class="pp" type="button" aria-pressed="true">Pause</button> <span class="rate">{info['fps']} frames a second, a loop of {info['loop'] / 1000:g} s, {len(seq)} frames ({len(frames)} different)</span></div></div>
<figcaption>PLAYING: the renderer's own frames at the real frame rate (play / pause)</figcaption></figure>
<figure><img src="data:image/png;base64,{still_b64}" alt="{name} still"><figcaption>STILL: what quiet and night mode show (the last frame of the entry; reduced motion shows it too)</figcaption></figure></div>
<p class="lead">{html.escape(ANIM_WHAT[name])}</p></section>"""

    # ---- cost table of every animation ----
    base_cpu = costs["dots"]["cpu_us"] or 1.0
    cost_anim_rows = ""
    anim_fail = []
    for name, info in catalog.items():
        for label, c, frames_txt in [("loop", costs[name], f"{info['loop'] * info['fps'] // 1000} (the whole loop)")] + ([("entry", entry_costs[name], f"{max(2, info['entry'] * info['fps'] // 1000 + 1)} (the entry, {info['entry']} ms)")] if name in entry_costs else []):
            ok = anim_ok(c)
            if not ok:
                anim_fail.append(name)
            fallback = "not needed: it passes" if ok else "SHIP THE STILL: it failed the rule"
            full = f"; {c['full_frames']} full frame ({c['full_tile_px']:,} px, the hello, once a run)" if c["full_frames"] else ""
            cost_anim_rows += (f"<tr><td>{name}<br><small>{label}</small></td><td>{info['fps']}</td><td>{frames_txt}</td><td>{c['changed_px']:,} / {c['changed_px_max']:,}</td><td>{c['tile_px']:,} / {c['tile_px_max']:,}</td>"
                               f"<td>{c['flushed_px_mean']:,} / {c['flushed_px_max']:,}</td><td>{c['cpu_us']:.0f} \u00b5s ({c['cpu_us'] / base_cpu:.1f} x the dots)</td><td>{info['state']} B ({info['screen_state']} B screen State)</td>"
                               f"<td>{'0 px off' if c['mismatch_px'] == 0 else str(c['mismatch_px']) + ' px OFF'}{full}</td><td class='v'>{'inside' if ok else 'OVER'}</td><td>{fallback}</td></tr>")
    anim_verdict = ("Every animation is inside the rule: nothing needs its still fallback." if not anim_fail else
                    "These animations failed the rule and ship as their still: " + ", ".join(anim_fail) + ".")
    flash_motion_rows = "".join(f"<tr><td>{n}</td><td>{b:,} B</td></tr>" for n, b in FLASH_MOTION.items())

    # ---- the ring's per-frame table ----
    def cell(name: str) -> str:
        r = ring[name]
        return f"<td>{r['changed']}<br><small>{r['tile']:,} / {r['flush']:,}</small></td>"
    ring_rows = ""
    all_tile, all_flush = [], []
    for step, label in ((1, "step 1 to 2: 0 to 33 percent"), (2, "step 2 to 3: 33 to 66 percent"), (3, "step 3 to 4: 66 to 100 percent")):
        names = [f"s{step}f{f}" for f in range(1, RING_FRAMES + 1)]
        tiles = [ring[n]["tile"] for n in names]
        flushes = [ring[n]["flush"] for n in names]
        all_tile += tiles
        all_flush += flushes
        ring_rows += f"<tr><th>{label}</th>{''.join(cell(n) for n in names)}<td>{sum(tiles) // len(tiles):,} / {max(tiles):,}</td><td>{sum(flushes) // len(flushes):,} / {max(flushes):,}</td></tr>"
    hello = ring["hello"]
    ring_mean, ring_worst = sum(all_tile) // len(all_tile), max(all_tile)
    ring_ok = ring_mean <= RULE["motion_mean"] and ring_worst <= RULE["motion_worst"]
    ring_table = f"""<h2>Per-frame cost of the adopting ring</h2>
<p class="lead">The ring eases to each step's arc in 600 ms: 10 frames at 15 a second (ease-out, so the first frames move most), while the caption fades (200 ms out, 200 ms in) in the same pass. Each cell is one frame of the real renderer: <b>changed pixels</b>, then <small>pixels in 16 by 16 tiles / pixels flushed to the glass</small>. Rule: at most {RULE['motion_mean']:,} px mean and {RULE['motion_worst']:,} px worst a frame.</p>
<table class="ring"><tr><th>Step</th>{''.join(f'<th>frame {f}</th>' for f in range(1, RING_FRAMES + 1))}<th>mean / worst (tiles)</th><th>mean / worst (flush)</th></tr>{ring_rows}</table>
<p class="lead"><b>{'Inside the rule' if ring_ok else 'OVER the rule'}</b>: over these 30 frames the mean is {ring_mean:,} px and the worst {ring_worst:,} px in tiles (flush mean {sum(all_flush) // len(all_flush):,}, worst {max(all_flush):,}). After the ring has arrived only the dots (a 54 by 12 px box every 400 ms) change. The last step does not move the ring: the check draws itself in it (400 ms), holds 300 ms, and the face screen appears in one full frame of {hello['full_tile']:,} px (flush {hello['flush']:,}), the same one-off cost as any screen entry (about {hello['flush'] * EST_MS_PER_1000_PX / 1000:.0f} ms on the unit, rule 100 ms).</p>"""

    # ---- cost table (entry frames) ----
    cost_rows = ""
    for name, host_ms, px, obj, mm, mw, fb, est_ms, status in worst:
        cost_rows += f"<tr><td>{html.escape(name)}</td><td>{px:,}</td><td>{est_ms:.0f}</td><td>{host_ms * 1000:.0f}</td><td>{obj}</td><td>{mm:,} / {mw:,}</td><td>{fb:,}</td><td class='v'>{'inside' if status == 'pass' else 'OVER'}</td></tr>"
    entry_max = max(w[1] for w in worst)
    px_max = max(w[2] for w in worst)

    # ---- title and caption: the registry and the measured positions ----
    reg_rows = ""
    for sid in [s for s in sb]:
        r = sb[sid]
        cap = r["caption"] if r["caption"] != "none" else "none: " + {"wifi_list": "the networks are the content", "settings": "the rows are the content", "quick_settings": "the tiles are the content"}.get(sid, "")
        reg_rows += f"<tr><td>{sid}</td><td>{r['title']}</td><td>{cap}</td><td>{'centered' if r['center'] else 'left margin 16'}</td><td>{r['anim']}</td></tr>"
    tc_pairs = ""
    for sid, name in (("wifi_setup", "boot-ui-wifi-setup"), ("adopting", "boot-ui-adopting-33"), ("connect_computer", "boot-ui-connect-computer-finish"), ("boot", "boot-ui-boot"), ("update", "boot-ui-update-62"), ("wifi_list", "boot-ui-wifi-list"), ("settings", "boot-ui-settings")):
        r2 = ROUND2 / f"{name}.png"
        tc_pairs += (f'<div class="pair"><figure>' + (f'<img src="data:image/png;base64,{b64(r2)}" alt="round 2 {sid}"><figcaption>ROUND 2 (before): {sid}</figcaption>' if r2.exists() else '<div class="none">no round 2 frame kept</div>') +
                     f'</figure><figure>{img(name, "after " + sid)}<figcaption>AFTER: {sid}, title in the 32 px bar, caption in the row y 200 to 224</figcaption></figure></div>')

    # ---- tokens ----
    tok_rows = []
    names = [("base", "MBU_C_BASE", "the glass behind a screen"), ("card", "MBU_C_CARD", "a rounded card, the ring's inner disc"), ("text", "MBU_C_TEXT", "titles"), ("text2", "MBU_C_TEXT2", "captions, body hints, the cable"),
             ("muted", "MBU_C_MUTED", "small lines, disabled, the port"), ("accent", "MBU_C_ACCENT", "the one brand color: the ring, the plug, the title rule"), ("accent deep", "MBU_C_DEEP", "ring track, outlines, pressed pill"),
             ("accent pale", "MBU_C_PALE", "highlight edge, selected row, the shine"), ("good", "MBU_C_GOOD", "status only"), ("warn", "MBU_C_WARN", "status only: the Try again line"), ("bad", "MBU_C_BAD", "status only")]
    base, card = macros["MBU_C_BASE"], macros["MBU_C_CARD"]
    for n, k, use in names:
        v = macros[k]
        tok_rows.append(f"<tr><td>{n}</td><td>{swatch(v)}</td><td>{use}</td><td>{contrast(v, base):.1f}</td><td>{contrast(v, card):.1f}</td></tr>")
    pair_rows = "".join(f"<tr><td>{html.escape(n)}</td><td>{swatch(fg)}</td><td>{swatch(bg)}</td><td>{contrast(fg, bg):.1f}</td><td>{mn:.1f}</td><td class='v'>{'ok' if contrast(fg, bg) >= mn else 'FAIL'}</td></tr>" for n, fg, bg, mn in pairs)
    weakest = min(pairs, key=lambda p: contrast(p[1], p[2]) - p[3])

    # ---- languages ----
    strip = ""
    for lang in ("en", "es", "fr", "de", "pt", "it"):
        sfx = "" if lang == "en" else f"-{lang}"
        strip += (f'<div class="lang"><b>{lang}</b>{img("boot-ui-wifi-setup" + sfx, "wifi setup " + lang)}{img("boot-ui-adopting-33" + sfx, "adopting " + lang)}'
                  f'{img("boot-ui-connect-computer-start" + sfx, "connect computer " + lang)}</div>')
    proof_rows = "".join(f"<tr><td>{k}</td><td>{l}</td><td>{html.escape(tx)}</td><td>{n}</td><td>{px} px</td><td>{w} of {r} px</td><td>{nr}</td><td class='v'>{'fits' if v == 'fits' else 'OVER'}</td></tr>" for k, l, tx, n, px, w, r, nr, v in proofs)
    extras = (f'<figure>{img("boot-ui-adopting-100", "adopting at 100 percent")}<figcaption>the ring at 100 percent, one frame before the check</figcaption></figure>'
              f'<figure>{img("boot-ui-adopting-approve-es", "adopting step 5 in Spanish")}<figcaption>step 5 in Spanish (waiting for the computer to approve, two 16 px rows)</figcaption></figure>'
              f'<figure>{img("boot-ui-adopting-check-es", "adopting step 6 in Spanish")}<figcaption>step 6 in Spanish (check the dashboard)</figcaption></figure>')
    total_kb = (FLASH_TOTAL["object"] - FLASH_TOTAL["probe"]) / 1024
    motion_code = sum(FLASH_MOTION.values()) + FLASH_MOTION_SHARED
    frames_total = sum(len(playing[n][0]) for n in playing)
    state_screen = catalog["usb_plug"]["screen_state"]

    page = f"""<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><title>Robot setup and system screens: before and after, with motion (patch UX36)</title>
<style>
:root {{ color-scheme: light dark; --bg:#f6f7fb; --fg:#161a24; --card:#ffffff; --line:#cfd5e3; --muted:#5a6479; --ok:#1d7a3f; --bad:#b3261e; --btn:#e8ecf5; }}
@media (prefers-color-scheme: dark) {{ :root {{ --bg:#0e1118; --fg:#e8ecf5; --card:#171c28; --line:#2c3447; --muted:#9aa5bb; --ok:#58c47f; --bad:#ff7b72; --btn:#232a3b; }} }}
body {{ margin:0; padding:24px; background:var(--bg); color:var(--fg); font:15px/1.5 system-ui, sans-serif; max-width:1240px; margin-inline:auto; }}
h1 {{ font-size:26px; margin:0 0 4px; }} h2 {{ margin-top:36px; border-bottom:1px solid var(--line); padding-bottom:6px; }} h3 {{ margin:0 0 8px; }} h3 small {{ color:var(--muted); font-weight:400; }}
.lead {{ color:var(--muted); max-width:82ch; }}
.row {{ background:var(--card); border:1px solid var(--line); border-radius:12px; padding:14px 16px; margin:16px 0; }} .row.over {{ border-color:var(--bad); }}
.pair {{ display:flex; gap:20px; flex-wrap:wrap; align-items:flex-start; }} figure {{ margin:0; }} figure img, .none {{ width:320px; height:240px; border-radius:10px; border:1px solid var(--line); display:block; background:#000; }}
.none {{ display:flex; align-items:center; justify-content:center; color:#8c96aa; font-size:14px; box-sizing:border-box; }} figcaption {{ color:var(--muted); font-size:13px; margin-top:4px; max-width:320px; }}
.anim img.f, .anim img.still {{ width:320px; height:240px; border-radius:10px; border:1px solid var(--line); display:block; background:#000; }} .anim img[hidden] {{ display:none; }}
.ctl {{ margin-top:6px; font-size:13px; color:var(--muted); }} .ctl button {{ font:inherit; padding:2px 14px; border-radius:8px; border:1px solid var(--line); background:var(--btn); color:var(--fg); cursor:pointer; }} .ctl .rate {{ margin-left:6px; }}
table {{ border-collapse:collapse; width:100%; font-size:13px; margin-top:10px; }} th, td {{ border:1px solid var(--line); padding:5px 8px; text-align:left; vertical-align:top; }} th {{ background:color-mix(in srgb, var(--fg) 6%, transparent); }}
.ring td {{ text-align:center; }} .ring small {{ color:var(--muted); }}
.v {{ font-weight:700; }} .pass .v, td.v {{ color:var(--ok); }} .over .v {{ color:var(--bad); }}
.sw {{ display:inline-block; width:14px; height:14px; border:1px solid var(--line); vertical-align:-2px; margin-right:6px; }}
.lang {{ display:flex; gap:10px; align-items:center; margin:6px 0; flex-wrap:wrap; }} .lang b {{ width:26px; }} .lang img {{ width:320px; height:240px; border-radius:8px; border:1px solid var(--line); }}
.icons img {{ width:640px; height:480px; image-rendering:pixelated; border-radius:10px; border:1px solid var(--line); max-width:100%; }}
.cols {{ display:flex; gap:16px; flex-wrap:wrap; }} code {{ background:color-mix(in srgb, var(--fg) 8%, transparent); padding:1px 5px; border-radius:4px; }}
.phonewrap {{ width:300px; }} .phone {{ position:relative; width:280px; box-sizing:border-box; padding:14px 16px 18px; border:2px solid #2b3245; border-radius:26px; background:#fff; color:#1a2030; font:14px/1.4 system-ui, sans-serif; }}
.phone h4 {{ margin:6px 0 10px; font-size:18px; }} .ph-bar {{ width:70px; height:5px; border-radius:3px; background:#d5dae6; margin:0 auto 6px; }} .ph-l {{ display:block; font-size:12px; color:#586177; margin:10px 0 4px; }}
.nets {{ list-style:none; margin:0; padding:0; border:1px solid #d5dae6; border-radius:10px; overflow:hidden; }} .nets li {{ display:flex; justify-content:space-between; align-items:center; padding:9px 12px; border-top:1px solid #e5e9f1; }}
.nets li:first-child {{ border-top:0; }} .nets li.sel {{ background:#e6f1ff; font-weight:600; }} .nets i {{ color:#7b8499; font-size:12px; }} .nets svg {{ color:#586177; }}
.pw {{ display:flex; justify-content:space-between; border:1px solid #b9c1d3; border-radius:10px; padding:9px 12px; }} .pw b {{ color:#2a6fd6; }}
.btn {{ margin-top:12px; text-align:center; background:#2a6fd6; color:#fff; border-radius:10px; padding:10px; font-weight:600; }} .status {{ margin-top:10px; font-size:13px; color:#1a2030; text-align:center; }}
.ghost {{ margin-top:12px; border:1px dashed #b3261e; border-radius:10px; padding:8px 10px; color:#8a4a45; font-size:12px; text-decoration:none; background:#fff6f5; }} .ghost em {{ display:block; font-style:normal; margin-top:2px; }}
.mockbadge {{ position:absolute; top:10px; right:14px; font-size:11px; font-weight:700; letter-spacing:.08em; color:#b3261e; border:1px solid #b3261e; border-radius:6px; padding:0 6px; }} .mocknote {{ color:var(--muted); font-size:12px; margin:6px 0 0; }}
</style></head><body>
<h1>Robot setup and system screens: before and after, with motion</h1>
<p class="lead">Patch UX36: the screen kit of <code>docs/design/unit-ui-kit.md</code> (with its new Title and caption rule), the three setup screens of <code>docs/design/first-boot-screens.md</code> (revised 2026-11-20) and the motion of <code>docs/design/unit-ui-motion.md</code>, drawn by the unit's own LVGL code and fonts on the host renderer.
Every AFTER frame is a golden in <code>host/tests/golden/screens/boot-ui-*.png</code> (the still frame of its animation); every number below was measured by running the renderer (entry frames and every animation frame on the host, flash with the unit's compiler).
The Wi-Fi code on screen 1 is LVGL's own <code>lv_qrcode</code> ({html.escape(qr_src)}) carrying a placeholder WPA2 join text, <code>WIFI:T:WPA;S:stackchan-A1B2;P:k7Qm2xVd9R;;</code>; the system decoder reads that text back from the golden frame.</p>

<h2>Animations</h2>
<p class="lead">Every animation playing in a loop, from the renderer's own frames ({frames_total} different frames in all), at its real frame rate, beside its still. Play and pause work on each one; with <code>prefers-reduced-motion</code> the page starts every animation paused on its still.
Quiet and night mode show the still and run no loop. Moving parts sit on flat color, never on the gradient edge; text fades in 4 steps of its color; easing is ease-out for entering and the smooth step for loops; the one bounce is the plug's 2 px click.</p>
{anim_html}

<h2>Cost of every animation</h2>
<p class="lead">Measured by running every frame of a loop at the animation's own frame rate through the renderer (the display is asked to flush only the dirty rectangles). <b>changed px a frame</b> are pixels that differ from the frame before, <small>mean / worst</small>; the tile columns count them in 16 by 16 tiles, the flush columns the pixels the display is asked to send. Rule: at most {RULE['motion_mean']:,} px mean and {RULE['motion_worst']:,} px worst. The last column before the verdict says whether the frame drawn from the dirty rectangles equals a full redraw (0 px off). <b>CPU time a frame</b> is the host's time to run the core and draw the dirty rectangles: relative only, the unit is slower; state bytes are the animation's own state (the screen's State, 432 B, holds one).</p>
<table><tr><th>Animation</th><th>Frames a second</th><th>Frames measured</th><th>Changed px a frame (mean / worst)</th><th>16 px tiles (mean / worst)</th><th>Flushed px (mean / worst)</th><th>CPU time a frame</th><th>State bytes</th><th>Dirty rectangles vs a full redraw</th><th>Rule</th><th>Still fallback</th></tr>{cost_anim_rows}</table>
<p class="lead"><b>{html.escape(anim_verdict)}</b> The fallback of an animation that fails is its still frame: the screen then shows the golden still and runs no loop.</p>

<h2>The three setup screens</h2>
<p class="lead">The owner's final list: (1) Wi-Fi setup, (2) adopting, (3) connect to computer. Every other case shows the regular face screen. Nothing else is a setup screen: no pairing digits, no code box, no URL line, no error screens, no signal-bars icon.
Every screen has a title in the 32 px bar and a caption in the row y 200 to 224. Rule (<code>unit-ui-kit.md</code>, <code>games-visual-budget.md</code> section 4): entry frame at most {RULE['entry_ms']} ms; motion at most {RULE['motion_mean']:,} px mean and {RULE['motion_worst']:,} px worst a frame; at most {RULE['objects']} objects; no bitmaps.
The unit's entry time is estimated from the pixels flushed ({EST_MS_PER_1000_PX} ms per 1,000 px, the budget note's number). Host time is only relative (the slowest entry is {entry_max * 1000:.0f} \u00b5s); the unit's entry frame is bound by the flush. Every entry flushes the whole glass ({px_max:,} px), the one allowed full frame at screen entry.</p>
{setup_html}

{ring_table}

<h2>Title and caption</h2>
<p class="lead">The rule (owner, 2026-11-20): every screen has a <b>title</b> (20 px, text color, in the 32 px top bar, an accent rule 3 px high above it, baseline at y 24) and, separately, a calmer <b>caption</b> (16 px, or 20 px when it is the only instruction, text2 color, one line in the row y 200 to 224; a long one breaks into two 16 px rows that end at y 224). The two never share a style. A screen with no caption says why in the registry, and a test fails when a registered screen declares neither. The renderer checks both positions in pixels, in six languages.
BEFORE is the round 2 frame (kept by the lane), AFTER the frame now.</p>
<table><tr><th>Screen</th><th>Title key</th><th>Caption key</th><th>Title alignment</th><th>Animation</th></tr>{reg_rows}</table>
{tc_pairs}

<h2>Cost table</h2>
<table><tr><th>Screen</th><th>Entry flush px</th><th>Entry on the unit (est. ms)</th><th>Entry on the host (\u00b5s)</th><th>Objects</th><th>Motion changed px mean / worst</th><th>Flash share B</th><th>Rule</th></tr>{cost_rows}</table>
<p class="lead">Motion px are the changed pixels per frame of the screen's animation over a full loop (the table above); every limit is {RULE['motion_mean']:,} mean and {RULE['motion_worst']:,} worst.</p>

<h2>System screens</h2>
<p class="lead">Boot, connecting, update, generic error, the Wi-Fi list, the settings roots, and the three the title and caption rule added: quick settings, reset and Change Wi-Fi (the Wi-Fi setup screen with a Cancel pill and its own title). BEFORE is today's frame.</p>
{system_html}
<p class="lead">Not drawn here because the kit leaves them as they are: the face, the games and the game-over screen (the quality reference), and the first-run flow (language, name, brain, privacy).</p>
<div class="cols">{extras}</div>

<h2>Tokens and contrast</h2>
<table><tr><th>Token</th><th>Value</th><th>Use</th><th>on base</th><th>on card</th></tr>{''.join(tok_rows)}</table>
<p class="lead">Every text pair a screen really draws, computed (WCAG 2): the weakest margin is "{html.escape(weakest[0])}" at {contrast(weakest[1], weakest[2]):.1f} to 1 (limit {weakest[3]:.1f}). White on the accent is only 2.4 to 1, so the primary pill uses base-colored text on the accent. A fading text steps its color between the base and its own in 4 steps: the in-between steps are never a final state, so the table lists the end colors.</p>
<table><tr><th>Pair</th><th>Text</th><th>Background</th><th>Contrast</th><th>Least</th><th></th></tr>{pair_rows}</table>

<h2>Icons</h2>
<p class="lead">13 shapes from discs, rings, rects, lines and arcs; 48 px grid, 3 px strokes, scaled for small uses. Shown at twice their size. The new one is usb-cable (a plug with its cable turning right); the Wi-Fi code is not an icon, it is the real lv_qrcode. The signal-bars icon is retired: the Wi-Fi mark of the setup screens is a dot and three arcs that pulse, never the bars.</p>
<div class="icons"><img src="data:image/png;base64,{icon_b64}" alt="the 13 icons"></div>

<h2>Language strip: the three setup screens in six languages</h2>
{strip}
<p class="lead">Every string is at most 24 characters or has a proof below; text in a narrow column (the Wi-Fi setup column, the quick settings tiles) breaks at spaces and drops to 16 px if a word does not fit; a long caption breaks into two rows. Fr, de, pt and it are drafts for a speaker to read.</p>
<table><tr><th>String</th><th>Lang</th><th>Text</th><th>Chars</th><th>Drawn at</th><th>Width of the row</th><th>Rows</th><th></th></tr>{proof_rows}</table>

<h2>Resource statement</h2>
<p>Budget: <code>docs/dev/gate-numbers.md</code> (<code>docs/dev/resource-budget.md</code> is not written yet, and Tailscale is not in those numbers). Internal RAM free: median 86,000 B against a 40,000 B gate (46,000 B headroom), lowest 39,800 B against 24,000 B (15,800 B headroom); PSRAM about 1.8 MB headroom.</p>
<table><tr><th>Resource</th><th>Kit, screens and motion</th><th>Share of the headroom</th></tr>
<tr><td>Flash</td><td>about {total_kb:.1f} KB: {FLASH_TOTAL['text'] - FLASH_TOTAL['probe']:,} B code (of which the motion core and its drawing helpers are about {motion_code:,} B), {FLASH_TOTAL['literal']:,} B literal pool, {FLASH_TOTAL['rodata']:,} B words and tables (xtensa gcc 15 -Os with the unit's flags on a probe object that references the kit, the motion core and all 15 screens, less the probe's own {FLASH_TOTAL['probe']:,} B; an object-file size, so a few percent of it may link away). The QR encoder is LVGL's own and already built in (CONFIG_LV_USE_QRCODE=y in firmware/sdkconfig.defaults): this patch adds no encoder.</td><td>about {total_kb:.0f} KB; not in the RAM gates; the OTA slot gate (20 percent free) is checked by the release report</td></tr>
<tr><td>Internal RAM at rest</td><td>0 B: tables are const flash, nothing is static</td><td>0 percent</td></tr>
<tr><td>Internal RAM while a screen shows</td><td>2 to 4 LVGL objects (about 0.15 KB each; the canvas-based lv_qrcode a little more) plus a {state_screen} B State that holds the animation state (under 16 B) and no per-frame allocation, freed with the screen: 0.7 to 1.1 KB. The Wi-Fi setup screens add the code's 1-bit image (116 by 116 px: about 1.9 KB) and a 0.2 KB encoder scratch that lives only inside the entry call: about 2.9 KB at most</td><td>1.1 KB is under 3 percent of the 46,000 B median headroom; the Wi-Fi setup screen at 3.1 KB is about 7 percent of it and about 20 percent of the 15,800 B at the lowest (estimates, if LVGL's heap is internal RAM; the screen shows only while the robot waits for the owner's phone)</td></tr>
<tr><td>PSRAM</td><td>0 B</td><td>0 percent</td></tr>
<tr><td>Stack</td><td>the draw callback and the frame functions (a dirty list is 26 B, a state under 16 B); the wrap helper holds 3 lines of 96 B (about 0.45 KB)</td><td>inside the 1,024 B task margin of the display task</td></tr>
<tr><td>Animation off (quiet, night, or a screen without one)</td><td>costs nothing: no tick, no invalidate; the still is drawn once at entry</td><td>0 percent</td></tr></table>
<table><tr><th>Animation</th><th>Code of its frame function and drawing</th></tr>{flash_motion_rows}<tr><td>shared (easing, boxes, ring box, dispatcher)</td><td>{FLASH_MOTION_SHARED:,} B</td></tr></table>
<p class="lead">{html.escape(FLASH_SHARED_NOTE)}. The RAM figures are estimates from the object counts and the image size; nothing was measured on a unit, and the screens are header only until the firmware track wires the call sites and a 15 fps tick.</p>

<h2>What was left out, and what is a stand-in</h2>
<ul>
<li>The face on the hello frame is a stand-in (two eyes and a mouth from discs and arcs) in a black card. On the unit the face code draws the real face (and its own blink) and the hello is the caption under it.</li>
<li>The title bar is a reserved 32 px row with the 3 px accent rule above the text, not a filled band: a filled bar would break the 8 px glass-edge rule of the corners. The rule and the text sit at the specified positions (rule rows 3 to 5, baseline y 24); the test keeps the top 3 rows and the other edges clear.</li>
<li>Wi-Fi setup is laid out with the QR at the left and the pulsing mark and the name chip in the column on its right, because a mark above a 152 px code does not fit with a 32 px title bar and a caption row. The Wi-Fi arcs have no phone icon and no URL.</li>
<li>The adopting ring is calm inside: three dots while it works, a check that draws itself at the end. No percent number.</li>
<li>The update screen now shows a bar (the motion note's shine crosses the bar); the 160 px ring of round 1 is gone from it. The ring stays on adopting and reset.</li>
<li>Reset, Change Wi-Fi and Quick settings are minimal system screens drawn to carry the title and caption rule and the motion; their strings and layouts are my guess at what the firmware track will wire (quick settings has four tiles, Reset says it is erasing). The existing control sheet and settings pages of other patches are not touched.</li>
<li>The base-to-slightly-lighter gradient is off: the panel is 16 bit, so its steps show as bands that also change hue. The token and the code stay behind one switch (<code>MBU_GRADIENT</code>).</li>
<li>The Wi-Fi page mock is HTML drawn from the spec, not a screenshot: the page is the firmware track's. It has no setup code field (the spec decided that on 2026-11-20); the dashed block in the mock shows where the brief's open point would have sat.</li>
<li>Not done: the hotspot, the portal, the call sites and their 15 fps tick, any run on a unit, a gradient dither, a settings list that scrolls (the Wi-Fi list shows three rows and a scroll thumb), the face's own blink on the adopting screen (the face code's, not drawn by us).</li>
</ul>
<script>
(function () {{
  var reduce = window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches;
  [].forEach.call(document.querySelectorAll('.anim'), function (box) {{
    var imgs = [].slice.call(box.querySelectorAll('img.f')), still = box.querySelector('img.still'), seq = box.getAttribute('data-seq').split(',').map(Number);
    var fps = +box.getAttribute('data-fps'), btn = box.querySelector('button.pp'), i = 0, timer = null;
    function show(k) {{ still.hidden = true; imgs.forEach(function (im, j) {{ im.hidden = (j !== seq[k]); }}); }}
    function showStill() {{ imgs.forEach(function (im) {{ im.hidden = true; }}); still.hidden = false; }}
    function play() {{ if (timer) return; timer = setInterval(function () {{ i = (i + 1) % seq.length; show(i); }}, 1000 / fps); btn.textContent = 'Pause'; btn.setAttribute('aria-pressed', 'true'); }}
    function pause() {{ clearInterval(timer); timer = null; btn.textContent = 'Play'; btn.setAttribute('aria-pressed', 'false'); }}
    btn.addEventListener('click', function () {{ if (timer) pause(); else {{ play(); }} }});
    if (reduce) {{ pause(); showStill(); }} else {{ show(0); play(); }}
  }});
}})();
</script>
</body></html>"""
    out_path.write_text(page)
    print(f"wrote {out_path} ({len(page) // 1024} KB)")
    print("screen | entry host us | entry px | objects | motion mean/worst px | flash share B")
    for name, ms, px, obj, mm, mw, fb, est, st in worst:
        print(f"{name:30s} {ms * 1000:7.0f} {px:7,d} {obj:3d} {mm:6,d} {mw:7,d} {fb:5d}")
    print("animation | fps | frames | changed px mean/worst | tiles mean/worst | flushed mean/worst | cpu us | state bytes | verdict")
    for name, info in catalog.items():
        c = costs[name]
        print(f"{name:14s} {info['fps']:3d} {c['frames']:4d} {c['changed_px']:6,d} {c['changed_px_max']:7,d} {c['tile_px']:6,d} {c['tile_px_max']:7,d} {c['flushed_px_mean']:6,d} {c['flushed_px_max']:7,d} {c['cpu_us']:7.0f} {info['state']:3d} {'inside' if anim_ok(c) else 'OVER'}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
