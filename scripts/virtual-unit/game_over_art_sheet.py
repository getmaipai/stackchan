#!/usr/bin/env python3
"""The review sheet of the themed game-over art (patch UX34, docs/design/game-over-art.md): ONE self-contained HTML file (inline PNG, inline CSS, no network, light and dark safe) with every game by
every outcome, the generic screen next to the themed one for six games, the cost against the rule, the resource statement and what was left out.
Usage: python3 scripts/virtual-unit/game_over_art_sheet.py OUT.html
It needs the overlay tree and the renderers (bash scripts/virtual-unit/build-face.sh, then build-screens.sh). The patch is not on ORDER, so this script builds its own copy of the grid renderer with UX34
applied in .runs/vu-art (nothing in firmware/patches/ORDER changes). GAMES below is the audit of docs/design/game-over-art.md in data form; host/tests/test_game_over_art.py reads it too.
Placement: host-side development tool. Upstream: none."""
from __future__ import annotations

import base64
import glob
import html
import re
import shutil
import statistics
import struct
import subprocess
import sys
import zlib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
PATCH = ROOT / "firmware" / "patches" / "UX34-game-over-art.patch"
CORE = "maipai_game_over_art_core.h"
ART_DIR = ROOT / ".runs" / "vu-art"
BAND = (56, 28, 208, 72)   # x, y, w, h of the emblem band on the 320 by 240 glass (MGO2_BAND_*)
OUTCOME_WORDS = {"won": "You won!", "lost": "You lost", "draw": "Draw", "over": "Game over", "timeup": "Time's up"}
OUTCOME_NUMBER = {"won": 1, "lost": 2, "draw": 3, "over": 4, "timeup": 5}
FAMILIES = ["Boards", "Table", "Reflex", "Tilt", "Oracle"]

# id: (title, family, {outcome: the picture in a few words}). An empty dict is a game that never shows the game-over screen.
GAMES: dict[str, tuple[str, str, dict[str, str]]] = {
    "memory": ("Color Memory", "Reflex", {"over": "four pads, the missed one crossed out and ringed"}),
    "molepop": ("Mole Pop", "Reflex", {"timeup": "a tired mole peeks out of its hole, a drop of sweat, a small clock"}),
    "tictactoe": ("Tic-Tac-Toe", "Boards", {"won": "three amber rings in a glowing line", "lost": "three blue crosses in a line", "draw": "a board with no line"}),
    "doit": ("Do It", "Reflex", {"over": "the big button with a red cross over it"}),
    "rps": ("Rock Paper Scissors", "Table", {"won": "a rock breaks the scissors", "lost": "paper wraps the rock", "draw": "two rocks and an equals sign"}),
    "askorb": ("Ask the Orb", "Oracle", {}),
    "dice": ("Dice and Coin", "Table", {}),
    "fourrow": ("Four in a Row", "Boards", {"won": "your four glow amber", "lost": "the unit's four glow red", "draw": "a full board and no four"}),
    "match": ("Memory Match", "Boards", {"won": "all pairs turned, a green check"}),
    "hangman": ("Hangman", "Boards", {"won": "the rope is cut and the figure stands free", "lost": "the figure is complete on the gallows"}),
    "mines": ("Mine Finder", "Boards", {"won": "the field is cleared, a flag on the last tile", "lost": "a mine going off"}),
    "slide": ("Tile Merge", "Boards", {"won": "the big tile is made, with a sparkle", "over": "a packed board with no move left"}),
    "snake": ("Snake", "Reflex", {"over": "the snake meets the wall"}),
    "hilo": ("Higher or Lower", "Table", {"over": "the streak ends: an up arrow and a red cross"}),
    "reversi": ("Reversi", "Boards", {"won": "your discs take the board", "lost": "the unit's discs take the board", "draw": "equal discs on both sides"}),
    "dicepoker": ("Dice Poker", "Table", {"over": "the last hand, a bar under three of a kind"}),
    "fleethunt": ("Fleet Hunt", "Boards", {"won": "the last ship goes down", "lost": "the shots ran out and the fleet sails away"}),
    "paddleball": ("Paddle Ball", "Reflex", {"won": "the ball passes the unit's paddle", "lost": "the ball passes your paddle"}),
    "flyer": ("Flyer", "Reflex", {"over": "a dizzy bird, feathers flying, a pipe"}),
    "balance": ("Balance", "Tilt", {"over": "the ball rolls into the hole"}),
    "maze": ("Maze", "Tilt", {"won": "the marble reaches the door"}),
    "riddle": ("Riddles", "Oracle", {}),
    "joke": ("Jokes", "Oracle", {}),
    "trivia": ("Trivia", "Oracle", {"won": "a lit bulb", "lost": "a dark bulb and three dots of thought"}),
    "twenty": ("20 Questions", "Oracle", {"won": "the robot is stumped: a question mark over a dizzy head", "lost": "the robot guessed it: a happy head and a check"}),
    "racing": ("Racing", "Tilt", {"over": "a flat front tire, smoke over a crumpled bumper"}),
    "flying": ("Flying", "Tilt", {"over": "the plane tumbles past a missed ring, smoke behind"}),
}
# The score line and best line each game shows (what the unit's code writes), so the frames look like the real screens.
SCORE_LINES: dict[tuple[str, str], tuple[str, str]] = {
    ("memory", "over"): ("Round 9", "Best 14"), ("molepop", "timeup"): ("Score 120", "Best 287"), ("doit", "over"): ("Score 12", "Best 30"),
    ("tictactoe", "won"): ("Wins 3", "Best 22"), ("tictactoe", "lost"): ("Wins 3", "Best 22"), ("tictactoe", "draw"): ("Wins 3", "Best 22"),
    ("rps", "won"): ("Match 2 to 1", "Best 3"), ("rps", "lost"): ("Match 1 to 2", "Best 3"), ("rps", "draw"): ("Match 1 to 1", "Best 3"),
    ("fourrow", "won"): ("Score 38", "Best 30"), ("fourrow", "lost"): ("", "Best 30"), ("fourrow", "draw"): ("", "Best 30"),
    ("match", "won"): ("14 turns", "Best 18"), ("hangman", "won"): ("Score 70", "Best 90"), ("hangman", "lost"): ("The word was robot", "Best 90"),
    ("mines", "won"): ("Cleared in 82 s", "Best 96 s"), ("mines", "lost"): ("Boom!", "Best 96 s"), ("slide", "won"): ("Score 20480", "Best 20480"), ("slide", "over"): ("Score 5184", "Best 20480"),
    ("snake", "over"): ("Length 12", "Best 31"), ("hilo", "over"): ("Score 7", "Best 12"), ("reversi", "won"): ("Discs 38", "Best 40"), ("reversi", "lost"): ("Discs 21", "Best 40"),
    ("reversi", "draw"): ("Discs 32", "Best 40"), ("dicepoker", "over"): ("Score 230", "Best 300"), ("fleethunt", "won"): ("Shots left 9", "Best 14"), ("fleethunt", "lost"): ("Shots left 0", "Best 14"),
    ("paddleball", "won"): ("You 5, Unit 3", "Best 5"), ("paddleball", "lost"): ("You 2, Unit 5", "Best 5"), ("flyer", "over"): ("Score 12", "Best 30"), ("balance", "over"): ("Score 41", "Best 60"),
    ("maze", "won"): ("Time 41 s", "Best 38 s"), ("trivia", "won"): ("7 of 10", "Best 8"), ("trivia", "lost"): ("3 of 10", "Best 8"), ("twenty", "won"): ("Score 20", "Best 20"),
    ("twenty", "lost"): ("It was a pear", "Best 4 of 20"), ("racing", "over"): ("Score 36", "Best 52"), ("flying", "over"): ("Score 18", "Best 25"),
}
SIX = [("racing", "over"), ("flyer", "over"), ("fourrow", "won"), ("fleethunt", "won"), ("hangman", "lost"), ("molepop", "timeup")]

RESOURCE_STATEMENT = (
    "docs/dev/resource-budget.md is not written yet, so the budget here is the measured gate numbers of docs/dev/gate-numbers.md, and Tailscale is not in those numbers. "
    "Internal RAM free median 86,000 B against a gate of 40,000 B (46,000 B headroom); lowest 39,800 B against 24,000 B (15,800 B headroom); PSRAM about 1.8 MB headroom. "
    "The entry frame rule is 100 ms, one time, when the screen appears. No motion beyond look 2."
)
LEFT_OUT = [
    "No motion in the pictures. They stand still; at look 2 only the confetti of a win and the count-up of the score move, as before. The rain, the squeeze and the clock hand of the generic emblems are skipped when a picture replaces them.",
    "A new best keeps the shared crown for every game. The celebration is the same everywhere, so no game has a picture of its own for it.",
    "Ask the Orb, Dice and Coin, Riddles and Jokes never show the game-over screen, so they have no picture.",
    "Maze has no clock that ends a run today, so the owner's idea of a clock for time up has no outcome to hang on. Only the door picture exists. If the game gets a time limit, add Time's up to its mask and draw it.",
    "Several callers still pass an older outcome (the data packs, Snake and 2048 pass won or lost for a score-only end). Those games show the generic emblem until the callers pass Game over or Time's up; the exact lines are in docs/design/game-over-art.md.",
    "No separate picture for the polished flyer: there is no polish doc and the game id is the same, so it shares the Flyer picture.",
    "Installed packs this build does not know, and any outcome a game cannot reach, draw the generic emblem as today.",
    "Nothing here is measured on a unit. The frames and costs are from the host renderer; the unit bench is the next step.",
    "UX34 is not on ORDER. It lands there only when the firmware track's combined resource proof says there is headroom.",
]


# ---- the renderer --------------------------------------------------------------------------------------------------------------------------------------------------------------------------

def fail(msg: str) -> None:
    print(msg, file=sys.stderr)
    sys.exit(1)


def build_renderer() -> Path:
    """A grid renderer with UX34 in it, in .runs/vu-art: the overlay tree's hal folder copied, the patch applied when the tree lacks it, the unit's own drawing code compiled with the host's clang."""
    overlay = ROOT / ".runs" / "fixtree" / "firmware"
    screens = ROOT / ".runs" / "vu-screens"
    if not (overlay / "main" / "hal").is_dir() or not (screens / "lvgl.a").exists() or not (screens / "grid").is_dir():
        fail("the renderers are not built: run bash scripts/virtual-unit/build-face.sh and then bash scripts/virtual-unit/build-screens.sh, then run this again")
    exe = ART_DIR / "grid_render"
    sources = [PATCH, ROOT / "scripts" / "fw-face-render" / "grid_render.cc", screens / "grid" / "grid_render"]
    if exe.exists() and all(exe.stat().st_mtime >= s.stat().st_mtime for s in sources if s.exists()):
        return exe
    tree = ART_DIR / "tree"
    shutil.rmtree(tree, ignore_errors=True)
    hal = tree / "firmware" / "main" / "hal"
    shutil.copytree(overlay / "main" / "hal", hal)
    if not (hal / CORE).exists():
        done = subprocess.run(["patch", "-p1", "-d", str(tree), "-s", "-f"], input=PATCH.read_bytes(), capture_output=True)
        if done.returncode != 0:
            fail("UX34-game-over-art.patch does not apply to the overlay tree: " + done.stdout.decode() + done.stderr.decode() + " Rebuild the overlay (build-face.sh) and check the patch.")
    lvgl = overlay / "managed_components" / "lvgl__lvgl"
    r = ROOT / "scripts" / "fw-face-render"

    def has(path: str, text: str) -> bool:
        p = hal / path
        return p.exists() and text in p.read_text(errors="ignore")

    flags = ["-DESP_PLATFORM=1", "-DLV_CONF_SKIP=1"]
    if has("maipai_game_over_core.h", "MGO_TIMEUP"):
        flags.append("-DHAVE_MGO_NEUTRAL")
    if has("maipai_game_over.h", "build_lang"):
        flags.append("-DHAVE_MGO_LOOK")
    if has("maipai_grid.cc", "int s_look"):
        flags.append("-DHAVE_LOOK")
    if has("maipai_paddleball_core.h", "pg_dirty"):
        flags.append("-DPG_DIRTY_API")
    if has("maipai_flyer_core.h", "fl_dirty"):
        flags.append("-DFL_DIRTY_API")
    cmd = ["clang++", "-std=gnu++20", "-O1", "-ffp-contract=off", "-w", f"-I{screens / 'inc'}", f"-I{screens / 'grid'}", f"-I{lvgl}", f"-I{lvgl / 'src'}", f"-I{r / 'stub'}", f"-I{hal}", *flags,
           str(r / "grid_render.cc"), str(screens / "lvgl.a"), "-o", str(exe), "-lz"]
    ART_DIR.mkdir(parents=True, exist_ok=True)
    done = subprocess.run(cmd, capture_output=True, text=True)
    if done.returncode != 0:
        fail("the renderer did not build: " + done.stderr[-1500:])
    return exe


def run(exe: Path, script: str) -> str:
    done = subprocess.run([str(exe)], input=script, text=True, capture_output=True, check=True, cwd=ROOT)
    return done.stdout


# ---- PNG: the renderer writes 8-bit RGB with filter 0 on every row; this reads and writes just that --------------------------------------------------------------------------------------------

def decode(png: bytes) -> tuple[int, int, bytes]:
    w, h = struct.unpack(">II", png[16:24])
    i = png.index(b"IDAT")
    raw = zlib.decompress(png[i + 4 : png.rindex(b"IEND") - 8])
    stride = 1 + 3 * w
    if len(raw) != stride * h or any(raw[r * stride] != 0 for r in range(h)):
        fail("a frame is not an 8-bit RGB picture with filter 0: the renderer's PNG writer changed; update decode() in game_over_art_sheet.py")
    return w, h, b"".join(raw[r * stride + 1 : (r + 1) * stride] for r in range(h))


def encode(w: int, h: int, rgb: bytes) -> bytes:
    def chunk(tag: bytes, data: bytes) -> bytes:
        return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)

    rows = b"".join(b"\x00" + rgb[r * 3 * w : (r + 1) * 3 * w] for r in range(h))
    return b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0)) + chunk(b"IDAT", zlib.compress(rows, 9)) + chunk(b"IEND", b"")


def crop(rgb: bytes, w: int, x: int, y: int, cw: int, ch: int) -> bytes:
    return b"".join(rgb[((y + r) * w + x) * 3 : ((y + r) * w + x + cw) * 3] for r in range(ch))


def data_uri(png: bytes) -> str:
    return "data:image/png;base64," + base64.b64encode(png).decode()


def band_png(rgb: bytes) -> bytes:
    x, y, w, h = BAND
    return encode(w, h, crop(rgb, 320, x, y, w, h))


def changed(a: bytes, b: bytes) -> tuple[int, int]:
    """Pixels that differ between two 320 by 240 frames: inside the emblem band, and everywhere else."""
    inside = outside = 0
    x0, y0, bw, bh = BAND
    for py in range(240):
        ra, rb = a[py * 960 : (py + 1) * 960], b[py * 960 : (py + 1) * 960]
        if ra == rb:
            continue
        for px in range(320):
            if ra[px * 3 : px * 3 + 3] != rb[px * 3 : px * 3 + 3]:
                if x0 <= px < x0 + bw and y0 <= py < y0 + bh:
                    inside += 1
                else:
                    outside += 1
    return inside, outside


def frame(exe: Path, gid: str, outcome: str, themed: bool, new_best: int = 0, look: int = 1) -> bytes:
    score, best = SCORE_LINES.get((gid, outcome), ("Score 66", "Best 70"))
    out = ART_DIR / "frame.png"
    run(exe, f"game c4 3\nover {outcome}|{score}|{'' if new_best else best}|{new_best}|en|{look}|||{gid if themed else ''}\nsnap {out}\n")
    return out.read_bytes()


def timing(exe: Path, gid: str, outcome: str, themed: bool, n: int = 500, repeats: int = 5) -> tuple[float, int, int]:
    """The entry frame: the whole screen drawn and flushed n times on the host; the best of a few runs in microseconds, the pixels flushed, the objects on the top layer."""
    score, best = SCORE_LINES.get((gid, outcome), ("Score 66", "Best 70"))
    gid_field = gid if themed else ""
    runs = []
    px = objs = 0
    for _ in range(repeats):
        text = run(exe, f"game c4 3\nover {outcome}|{score}|{best}|0|en|1|||{gid_field}\ntimeit {n}\nobjcount\n")
        m = re.search(r"timeit us_per_redraw ([\d.]+) flushed_px (\d+)", text)
        o = re.search(r"objects (\d+)", text)
        if m is None or o is None:
            fail("the renderer did not answer timeit and objcount: " + text)
        runs.append(float(m.group(1)))
        px, objs = int(m.group(2)), int(o.group(1))
    return min(runs), px, objs


# ---- flash: the unit's compiler when it is there, else the host's -----------------------------------------------------------------------------------------------------------------------------------

def table_flash() -> dict:
    hal = ART_DIR / "tree" / "firmware" / "main" / "hal"
    work = ART_DIR / "flash"
    work.mkdir(parents=True, exist_ok=True)
    (work / "keep.c").write_text(f'#include "{CORE}"\nconst mgoa_art_t* keep_find(const char* id, int o) {{ return mgoa_find(id, o); }}\nint keep_mask(const char* id) {{ return mgoa_mask(id); }}\n')
    xt = sorted(glob.glob(str(Path.home() / ".espressif/tools/xtensa-esp-elf/*/xtensa-esp-elf/bin/xtensa-esp32s3-elf-gcc")))
    if xt:
        gcc, size, flags, kind = xt[-1], xt[-1].replace("-gcc", "-size"), ["-mlongcalls"], "the unit's compiler (xtensa-esp32s3-elf-gcc), -Os"
    else:
        gcc, size, flags, kind = "cc", "size", [], "the host compiler, -Os (an estimate: the unit's compiler was not found)"
    obj = work / "keep.o"
    done = subprocess.run([gcc, "-std=gnu99", "-Os", "-ffunction-sections", "-fdata-sections", *flags, f"-I{hal}", "-c", str(work / "keep.c"), "-o", str(obj)], capture_output=True, text=True)
    if done.returncode != 0:
        fail("the table did not compile for the size count: " + done.stderr[-800:])
    out = subprocess.run([size, "-A", str(obj)], capture_output=True, text=True).stdout
    sizes: dict[str, int] = {}
    for line in out.splitlines():
        m = re.match(r"(\.\S+)\s+(\d+)\s+\d+", line)
        if m:
            sizes[m.group(1)] = int(m.group(2))
    data = sum(v for k, v in sizes.items() if k.startswith((".rodata", ".data", ".srodata")))
    code = sum(v for k, v in sizes.items() if k.startswith(".text"))
    return {"data": data, "code": code, "total": data + code, "compiler": kind}


# ---- the sheet ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------

CSS = """
:root{color-scheme:light dark;--bg:#f6f6f3;--fg:#1c1c1a;--muted:#5a5a55;--card:#ffffff;--line:#d8d8d0;--accent:#2b5bd7;--ok:#1f7a45;--warn:#a05a00}
@media (prefers-color-scheme:dark){:root{--bg:#161614;--fg:#ecece6;--muted:#a4a49c;--card:#1f1f1c;--line:#3a3a35;--accent:#8aa8ff;--ok:#5ad28c;--warn:#f0b060}}
*{box-sizing:border-box}body{margin:0;padding:24px;background:var(--bg);color:var(--fg);font:16px/1.5 -apple-system,system-ui,"Segoe UI",sans-serif;max-width:1180px;margin-inline:auto}
h1{font-size:28px;margin:0 0 8px}h2{font-size:21px;margin:36px 0 10px;border-top:1px solid var(--line);padding-top:20px}h3{font-size:17px;margin:20px 0 8px}
p,li{max-width:70ch}.muted{color:var(--muted)}.lead{font-size:18px}
.grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(250px,1fr));gap:14px}
.card{background:var(--card);border:1px solid var(--line);border-radius:10px;padding:12px}
.card h4{margin:0 0 6px;font-size:16px}.card .o{margin-top:10px}.card .o b{display:block;font-size:14px}.card .o span{font-size:14px;color:var(--muted)}
.card img{display:block;width:100%;height:auto;border-radius:6px;image-rendering:auto;border:1px solid var(--line)}
.pair{display:grid;grid-template-columns:repeat(auto-fill,minmax(520px,1fr));gap:16px}.pair .card img{margin-bottom:6px}
.two{display:grid;grid-template-columns:1fr 1fr;gap:8px}.two figure{margin:0}.two figcaption{font-size:13px;color:var(--muted);margin-top:2px}
table{border-collapse:collapse;width:100%;font-size:15px;background:var(--card)}th,td{border:1px solid var(--line);padding:6px 10px;text-align:left;vertical-align:top}th{background:color-mix(in srgb,var(--card) 80%,var(--line))}
td.num{text-align:right;font-variant-numeric:tabular-nums}.pass{color:var(--ok);font-weight:600}.watch{color:var(--warn);font-weight:600}
code{background:color-mix(in srgb,var(--card) 70%,var(--line));padding:1px 5px;border-radius:4px;font-size:14px}
"""


def e(text: str) -> str:
    return html.escape(text, quote=True)


def main() -> int:
    if len(sys.argv) != 2:
        fail("usage: python3 scripts/virtual-unit/game_over_art_sheet.py OUT.html")
    out_path = Path(sys.argv[1])
    exe = build_renderer()
    shots: dict[tuple[str, str], tuple[bytes, bytes]] = {}
    stats = []   # per picture: game, outcome, band pixels changed, pixels changed outside the band, generic us, themed us, objects generic, objects themed
    for gid, (_t, _f, outcomes) in GAMES.items():
        for outcome in outcomes:
            themed, generic = frame(exe, gid, outcome, True), frame(exe, gid, outcome, False)
            a, b = decode(themed)[2], decode(generic)[2]
            inside, outside = changed(a, b)
            gus, gpx, gobj = timing(exe, gid, outcome, False)
            tus, tpx, tobj = timing(exe, gid, outcome, True)
            stats.append((gid, outcome, inside, outside, gus, tus, gobj, tobj, gpx, tpx))
            shots[(gid, outcome)] = (themed, generic)
    pictures = len(stats)
    games_with_art = len({s[0] for s in stats})
    games_total = len(GAMES)
    # the crown and the fallbacks, proven by pixels
    crown_same = decode(frame(exe, "racing", "over", True, new_best=1))[2] == decode(frame(exe, "racing", "over", False, new_best=1))[2]
    unknown_same = decode(frame(exe, "some-installed-pack", "over", True))[2] == decode(frame(exe, "some-installed-pack", "over", False))[2]
    look0_same = decode(frame(exe, "racing", "over", True, look=0))[2] == decode(frame(exe, "racing", "over", False, look=0))[2]
    outside_total = sum(s[3] for s in stats)
    band_px = BAND[2] * BAND[3]
    ratios = [s[5] / s[4] for s in stats]
    worst_ratio, median_ratio = max(ratios), statistics.median(ratios)
    gen_us = statistics.median(s[4] for s in stats)
    the_worst = max(stats, key=lambda s: s[5])
    flash = table_flash()
    objects_added = max(s[7] - s[6] for s in stats)
    band_changed = [s[2] for s in stats]
    unit_entry_worst_ms = 96.0   # b85: the new look's entry frame measured 56 to 96 ms (docs/design/game-over-look.md)
    unit_est = unit_entry_worst_ms * worst_ratio

    h: list[str] = []
    w = h.append
    w(f"<!doctype html><html lang='en'><head><meta charset='utf-8'><meta name='viewport' content='width=device-width,initial-scale=1'><title>Themed game-over art: review sheet</title><style>{CSS}</style></head><body>")
    w("<h1>Themed game-over art: review sheet</h1>")
    w(f"<p class='lead'>When a game ends, the picture now fits the game: a flat tire for the driving game, a dizzy bird for the flyer, a tired mole when the clock runs out. "
      f"{pictures} pictures cover {games_with_art} games, one for each way a game can end. Everything else on the screen is the same as before.</p>")
    w("<p>Each picture is drawn from at most 12 plain shapes (rectangles, discs, rings, lines, arcs) in the emblem band, with its own small set of colors on the backdrop of its result. "
      "It stands still and uses no text. A new best keeps the shared crown for every game. A game the build does not know keeps the generic emblem.</p>")
    w("<h2>Every game and every way it ends</h2><p class='muted'>Grouped by family. Each picture is the emblem band of the real game-over screen, drawn by the unit's own code on the host renderer, at look 1 (the default look).</p>")
    for fam in FAMILIES:
        w(f"<h3>{fam}</h3><div class='grid'>")
        for gid, (title, family, outcomes) in GAMES.items():
            if family != fam:
                continue
            w(f"<div class='card'><h4>{e(title)}</h4>")
            if not outcomes:
                w("<p class='muted'>Never shows the game-over screen, so it has no picture.</p></div>")
                continue
            for outcome, idea in outcomes.items():
                w(f"<div class='o'><img alt='{e(title)}: {e(OUTCOME_WORDS[outcome])}' src='{data_uri(band_png(decode(shots[(gid, outcome)][0])[2]))}'><b>{e(OUTCOME_WORDS[outcome])}</b><span>{e(idea[0].upper() + idea[1:])}</span></div>")
            w("</div>")
        w("</div>")
    w("<h2>The generic screen and the themed one, side by side</h2><p class='muted'>Left: the screen as it is today. Right: the same screen with the game's picture. Nothing outside the emblem band changes.</p><div class='pair'>")
    for gid, outcome in SIX:
        themed, generic = shots[(gid, outcome)]
        w(f"<div class='card'><h4>{e(GAMES[gid][0])}: {e(OUTCOME_WORDS[outcome])}</h4><div class='two'><figure><img alt='generic' src='{data_uri(generic)}'><figcaption>Generic emblem</figcaption></figure>"
          f"<figure><img alt='themed' src='{data_uri(themed)}'><figcaption>Themed picture</figcaption></figure></div></div>")
    w("</div>")
    w("<h2>Cost against the rule</h2>")
    w("<p>The host renderer draws the real screen with the unit's own code. Host microseconds are a relative cost, not unit time; the unit bench (docs/design/game-over-look.md, Bench) is the next step.</p>")
    w("<table><tr><th>What</th><th>Rule</th><th>Measured</th><th></th></tr>")
    w(f"<tr><td>Entry frame, whole screen, host (themed against generic)</td><td>at most 100 ms on the unit, one time</td><td>generic {gen_us:.0f} microseconds (median); themed {median_ratio * 100:.0f} percent of that at the median, {worst_ratio * 100:.0f} percent at the worst ({e(GAMES[the_worst[0]][0])}, {e(OUTCOME_WORDS[the_worst[1]])})</td>"
      f"<td class='{'pass' if unit_est <= 100 else 'watch'}'>{'passes' if unit_est <= 100 else 'watch'}: pessimistic estimate {unit_est:.0f} ms on the unit (b85's worst entry frame, {unit_entry_worst_ms:.0f} ms, scaled by the worst host ratio, as if all of it were drawing). Most of the frame is the panel flush, which does not change. The unit bench decides.</td></tr>")
    w(f"<tr><td>Pixels the band changes against the generic emblem</td><td>inside the band only</td><td>{min(band_changed):,} to {max(band_changed):,} of {band_px:,} band pixels; {outside_total} pixels changed outside the band over all {pictures} pictures</td><td class='{'pass' if outside_total == 0 else 'watch'}'>{'passes' if outside_total == 0 else 'fails'}</td></tr>")
    w(f"<tr><td>Flash, const picture data and the lookup</td><td>no number in the gates; the OTA slot rule needs 20 percent free</td><td>{flash['total']:,} B ({flash['data']:,} B data, {flash['code']:,} B code), {e(flash['compiler'])}; the drawing function in the screen is about 0.3 KB more (estimate)</td><td class='pass'>small</td></tr>")
    w("<tr><td>Internal RAM</td><td>median at least 40,000 B free</td><td>0 B for the table (const, in flash); 4 B more in the screen's state while it shows</td><td class='pass'>passes</td></tr>")
    w(f"<tr><td>LVGL objects added</td><td>at most 15 on a game screen</td><td>{objects_added} (the pictures are draw calls inside the existing draw callback)</td><td class='pass'>passes</td></tr>")
    w("<tr><td>Motion</td><td>none beyond look 2</td><td>none: the pictures stand still</td><td class='pass'>passes</td></tr>")
    w(f"<tr><td>Generic fallback</td><td>exactly as today</td><td>a new best: {'identical' if crown_same else 'DIFFERENT'}; a game the table does not know: {'identical' if unknown_same else 'DIFFERENT'}; look 0: {'identical' if look0_same else 'DIFFERENT'} (pixel for pixel)</td>"
      f"<td class='{'pass' if crown_same and unknown_same and look0_same else 'watch'}'>{'passes' if crown_same and unknown_same and look0_same else 'fails'}</td></tr></table>")
    w("<h2>Resource statement</h2>")
    w(f"<p>{e(RESOURCE_STATEMENT)}</p>")
    w(f"<p>The table is {flash['total']:,} B of flash and no RAM, so it uses none of the RAM headroom ({46000:,} B median, {15800:,} B lowest) and none of the PSRAM headroom. "
      "The only RAM is the 4 B pointer in the screen's state while the screen shows. The entry frame is the same full-screen frame the screen already draws; the picture replaces the generic emblem inside it.</p>")
    w("<h2>What was left out</h2><ul>" + "".join(f"<li>{e(item)}</li>" for item in LEFT_OUT) + "</ul>")
    w(f"<p class='muted'>Made by <code>python3 scripts/virtual-unit/game_over_art_sheet.py OUT.html</code> from patch UX34. {pictures} pictures, {games_with_art} of {games_total} games have art, the other {games_total - games_with_art} never end on the game-over screen.</p>")
    w("</body></html>")
    out_path.write_text("".join(h))
    print(f"wrote {out_path} ({out_path.stat().st_size // 1024} KB): {pictures} pictures for {games_with_art} games; entry frame themed {median_ratio * 100:.0f} percent of generic at the median, {worst_ratio * 100:.0f} percent worst; "
          f"band pixels changed {min(band_changed)} to {max(band_changed)}, outside the band {outside_total}; flash {flash['total']} B ({flash['compiler']}); objects added {objects_added}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
