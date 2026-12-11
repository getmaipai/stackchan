#!/usr/bin/env python3
"""Arcade-engine feasibility model: turns the operation counters the three demos write into milliseconds on the ESP32-S3 and prints the tables.
Placement: host-side feasibility spike (nothing here goes into firmware). Usage: python3 scripts/arcade-spike/model.py [OUTDIR]   (run build.sh first).

MEASURED constants come from the docs named in the lane brief; every other number is an ASSUMPTION and is marked so in the printed tables."""
import csv
import glob
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent

# ---- MEASURED (docs/plan/games-visual-budget.md, docs/design/history/fast-eyes-2026-11-16.md, brief) ----
W, H = 320, 240
FULL_PX = W * H                    # 76,800
WIRE_FLOOR_US = 0.4                # 16 bits at 40 MHz
WIRE_US = 0.5                      # measured link (fast-eyes doc)
LVGL_BOX_MS = 7.33                 # a flat 100 x 100 box through LVGL (b85 bench)
LVGL_FULL_MS = 56.0
CPU_HZ = 240e6
PSRAM_BPS = 30_000 / 2.1e-3        # 30 KB in 2.1 ms in the picture builder: about 14.3 MB/s, mixed read and write
STRIP_H = 16
STRIP_BYTES = W * STRIP_H * 2      # 10,240
LVGL_BUF_BYTES = 2 * 6_400         # two 10 row buffers today
GATE = {"internal_median_headroom": 86_000 - 40_000, "internal_lowest_headroom": 39_800 - 24_000, "largest_block_headroom": 38_900 - 24_000, "psram_headroom": 1_800_000}

# ---- ASSUMPTIONS (cycles at 240 MHz; labeled ASSUMPTION everywhere they are printed) ----
CYC = {  # name: (internal-resident source, PSRAM-resident source)
    "fill_px": (1, 1), "copy_px": (2, 6), "key_px": (3, 7), "sprite_px": (2, 6), "rle_runs": (8, 8), "scaled_px": (10, 14), "tex_px": (10, 14), "shade_px": (4, 4),
    "particle_px": (1, 1), "particles": (40, 40), "mults": (2, 2), "divs": (20, 20), "rows_math": (20, 20), "dda_steps": (12, 12), "clip_tests": (6, 6)}
STRIP_OVERHEAD_CYC = 300           # ASSUMPTION: handing a strip to the DMA queue and waiting on its buffer
TXN_US = 20.0                      # ASSUMPTION: window commands and DMA setup per transfer
ASSET_OPS = ("copy_px", "key_px", "sprite_px", "scaled_px", "tex_px")   # operations that read an asset (2 bytes a pixel)
USABLE = 0.75                      # ASSUMPTION: share of one core left for drawing (the rest: game logic, DMA kicks, bus contention)


def f1(x):
    return f"{x:,.1f}"


def cycles(ops, src):  # src 0 internal, 1 PSRAM-resident assets
    return sum(ops.get(k, 0) * c[src] for k, c in CYC.items())


def asset_bytes(ops):
    return 2 * sum(ops.get(k, 0) for k in ASSET_OPS)


def load(out: Path, name: str):
    p = out / name / "ops.csv"
    if not p.exists():
        return None
    frames = {}
    for r in csv.DictReader(open(p)):
        fr, st = int(r["frame"]), int(r["strip"])
        d = {k: int(v) for k, v in r.items() if k not in ("frame", "strip")}
        frames.setdefault(fr, {"setup": None, "strips": {}})
        if st < 0:
            frames[fr]["setup"] = d
        else:
            frames[fr]["strips"][st] = d
    meta = {}
    mp = out / name / "meta.txt"
    if mp.exists():
        for line in mp.read_text().split("\n"):
            if line.strip():
                k, v = line.split()
                meta[k] = int(v)
    return [frames[i] for i in sorted(frames)], meta


def strip_us(ops, mode):
    """Render microseconds of one strip. mode: 'int' assets internal, 'psc' PSRAM assets at the assumed cycle cost, 'psb' PSRAM assets at the measured 14 MB/s bound."""
    if mode == "psc":
        return (cycles(ops, 1) + STRIP_OVERHEAD_CYC) / CPU_HZ * 1e6
    us = (cycles(ops, 0) + STRIP_OVERHEAD_CYC) / CPU_HZ * 1e6
    return us + (asset_bytes(ops) / PSRAM_BPS * 1e6 if mode == "psb" else 0)


def simulate(frames, mode, wire_us, nbuf=2, reps=4, dirty=False):
    """Two-buffer strip pipeline: the CPU renders strip i into a free buffer, the DMA sends it. Returns the steady-state frame time in us and the per-frame render and wire sums."""
    cpu_free, dma_free, buf_free, b, fin = 0.0, 0.0, [0.0] * nbuf, 0, []
    for _ in range(reps):
        for f in frames:
            cpu_free += cycles(f["setup"], 0) / CPU_HZ * 1e6
            for s in sorted(f["strips"]):
                ops = f["strips"][s]
                sent = ops["dirty_px"] if dirty else ops["sent_px"]
                start = max(cpu_free, buf_free[b])
                end = start + strip_us(ops, mode)
                if sent:
                    ws = max(end, dma_free)
                    dma_free = ws + sent * wire_us + TXN_US
                    buf_free[b] = dma_free
                else:
                    buf_free[b] = end
                cpu_free = end
                b = (b + 1) % nbuf
            fin.append(max(cpu_free, dma_free))
    n = len(frames)
    return (fin[-1] - fin[-n - 1]) / n


def load_demo(out, name):
    return load(out, name)


def frame_totals(f):
    tot = dict(f["setup"])
    for s in f["strips"].values():
        for k, v in s.items():
            tot[k] = tot.get(k, 0) + v
    return tot


def mean_ops(frames):
    tots = [frame_totals(f) for f in frames]
    return {k: sum(t[k] for t in tots) / len(tots) for k in tots[0]}


def written(o):
    return o["fill_px"] + o["copy_px"] + o["key_written"] + o["sprite_px"] + o["scaled_px"] + o["tex_px"] + o["particle_px"]


def count_lines(path):
    n = 0
    for line in open(path):
        s = line.strip()
        if s and not s.startswith("//") and not s.startswith("/*") and not s.startswith("*"):
            n += 1
    return n


def flash_kb(src):
    """Engine and per-frame functions only (art generation, file output and main excluded), compiled for the unit's CPU with -Os. Returns None when the compiler is not installed."""
    gccs = sorted(glob.glob(str(Path.home() / ".espressif/tools/xtensa-esp-elf/*/xtensa-esp-elf/bin/xtensa-esp32s3-elf-gcc")))
    if not gccs:
        return None
    gcc = gccs[-1]
    nm = gcc.replace("-gcc", "-nm")
    obj = ROOT / ".runs" / "arcade-spike" / (Path(src).stem + ".xt.o")
    r = subprocess.run([gcc, "-std=c99", "-Os", "-fno-inline", "-ffunction-sections", "-I", str(HERE), "-c", src, "-o", str(obj)], capture_output=True, text=True)
    if r.returncode:
        return None
    out = subprocess.run([nm, "-S", "--size-sort", "-t", "d", str(obj)], capture_output=True, text=True).stdout
    skip = ("make_", "main", "ac_out_", "ac_write_ppm", "ac_csv_", "ac_init_trig", "ac_sheet_build", "ac_art_", "car_art", "tree_art", "hero_art", "props_art", "build_", "stamp_line", "tile_find")
    total = 0
    for line in out.split("\n"):
        p = line.split()
        if len(p) == 4 and p[2] in "tT" and not p[3].startswith(skip):
            total += int(p[1])
    return total / 1024


def klass(ms):
    return "30 fps" if ms <= 1000 / 30 + 0.05 else "20 fps" if ms <= 50.05 else "15 fps" if ms <= 66.7 else "below 15 fps"


def table(head, rows):
    print("| " + " | ".join(head) + " |")
    print("|" + "|".join("---" for _ in head) + "|")
    for r in rows:
        print("| " + " | ".join(str(c) for c in r) + " |")
    print()


def part_a():
    print("## A1. Two ways to render (generic full-screen frame)\n")
    print(f"Constants: wire {WIRE_US} us a pixel measured ({FULL_PX * WIRE_US / 1000:.1f} ms full screen), floor {WIRE_FLOOR_US} ({FULL_PX * WIRE_FLOOR_US / 1000:.1f} ms), PSRAM {PSRAM_BPS / 1e6:.1f} MB/s mixed (measured), transfer overhead {TXN_US:.0f} us (ASSUMPTION).\n")
    print("Pipeline S: strips of 16 rows in two internal buffers, DMA of strip i while strip i+1 is drawn. Frame time = max(render, wire) in steady state.")
    print("Pipeline F1: one 153,600 B back buffer in PSRAM, drawn whole, then flushed (serial: render + wire). F2: two such buffers (pipelined: max). Drawing into PSRAM costs 153,600 B / 14.3 MB/s = "
          f"{2 * FULL_PX / PSRAM_BPS * 1000:.1f} ms of write time on top of the CPU time (ASSUMPTION: the mixed rate also holds for pure writes).\n")
    wire = FULL_PX * WIRE_US / 1000 + 15 * TXN_US / 1000
    wire1 = FULL_PX * WIRE_US / 1000 + TXN_US / 1000
    psw = 2 * FULL_PX / PSRAM_BPS * 1000
    rows = []
    for r in (5, 10, 20, 30, 40, 50):
        s = max(r, wire); f1_ = r + psw + wire1; f2 = max(r + psw, wire1)
        rows.append([r, f1(s), f1(1000 / s), f1(f1_), f1(1000 / f1_), f1(f2), f1(1000 / f2)])
    table(["CPU render ms (assets in internal RAM)", "S frame ms", "S fps", "F1 frame ms", "F1 fps", "F2 frame ms", "F2 fps"], rows)
    table(["Pipeline", "Internal RAM added", "PSRAM added", "Notes"], [
        ["S, 2 x 16 rows", f"{2 * STRIP_BYTES:,} B", "0", "DMA-capable internal blocks of 10,240 B each; the largest-block gate has 14,900 B of headroom, so each fits, both together use the median headroom of 46,000 B by 45 percent"],
        ["S, reuse the two 10 row LVGL buffers while the game owns the display", f"0 (12,800 B already held)", "0", "needs LVGL paused or its buffers handed over: unknown, needs a bench step"],
        ["F1, one back buffer", "0 to one strip bounce buffer", f"{2 * FULL_PX:,} B", "whether the SPI DMA can read PSRAM directly on this firmware: unknown, needs a bench step (else add a bounce buffer: 10,240 B)"],
        ["F2, two back buffers", "0 to one strip bounce buffer", f"{4 * FULL_PX:,} B", "uses 17 percent of the 1.8 MB PSRAM headroom; cannot be tearing-free with one"]])

    print("## A2. Wire time and the frame-rate ceiling\n")
    cases = [("full screen 320 x 240", FULL_PX), ("half screen 320 x 120", FULL_PX // 2), ("25 percent dirty", FULL_PX // 4), ("100 x 100 dirty rect", 10_000), ("one 320 x 16 strip", W * 16)]
    rows = []
    for name, px in cases:
        a, b, c, d = px * WIRE_FLOOR_US / 1000, px * WIRE_US / 1000, px * WIRE_FLOOR_US / 2000, px * WIRE_US / 2000
        rows.append([name, f"{px:,}", f1(a), f1(1000 / a), f1(b), f1(1000 / b), f1(c), f1(d)])
    table(["Area", "Pixels", "ms at 0.4 us", "fps ceiling at 0.4", "ms at 0.5 us (measured)", "fps ceiling at 0.5", "ms at 80 MHz floor (0.2 us, UNTESTED)", "ms at 80 MHz measured-ratio (0.25 us, UNTESTED)"], rows)
    print(f"A fixed 30 fps (33.3 ms) full-screen frame is impossible at 40 MHz on the measured link: the wire alone takes {FULL_PX * WIRE_US / 1000:.1f} ms. Even at the 0.4 us floor it takes {FULL_PX * WIRE_FLOOR_US / 1000:.1f} ms and leaves {33.33 - FULL_PX * WIRE_FLOOR_US / 1000:.1f} ms for everything else, with zero margin for transfer overhead, so it is not a usable design point either.")
    print(f"The real full-screen ceiling is {1000 / (FULL_PX * WIRE_US / 1000):.1f} fps on the measured link ({1000 / (FULL_PX * WIRE_FLOOR_US / 1000):.1f} fps at the floor, render time zero). Through LVGL today the same full screen takes about {LVGL_FULL_MS:.0f} ms ({1000 / LVGL_FULL_MS:.1f} fps).")
    print(f"Largest area that still sends at 30 fps on the measured link: {int(33333 / WIRE_US):,} px ({int(33333 / WIRE_US) / FULL_PX * 100:.0f} percent, about {int(33333 / WIRE_US) // W} rows); at 20 fps: {int(50000 / WIRE_US):,} px (the full screen fits with {50 - FULL_PX * WIRE_US / 1000:.1f} ms spare for render); at 15 fps the full screen fits with {66.7 - FULL_PX * WIRE_US / 1000:.1f} ms spare.")
    print("An 80 MHz panel clock would halve every wire time above (full screen 15 to 19 ms, 52 to 65 fps ceiling). UNTESTED RISK: the panel's own limit is unknown to us, and the fast-eyes note says its data sheet limit is lower than 80 MHz; the design must not depend on it.\n")

    print("## A3. Maximum items per frame (CPU budget)\n")
    print(f"Formula: N = floor((USABLE x 240e6 / fps - C_fixed) / c). USABLE = {USABLE} (ASSUMPTION). C_fixed = one full-screen opaque layer ({FULL_PX} px x 2 cycles) + 15 strips x {STRIP_OVERHEAD_CYC} cycles = {FULL_PX * 2 + 15 * STRIP_OVERHEAD_CYC:,} cycles.")
    print("Cycle costs (ASSUMPTION, not measured): opaque copy or RLE pixel 2 cycles from internal RAM and 6 from PSRAM, RLE run header 8, clip test 6, scaled or textured pixel 10 from internal (the brief gives 8 to 12) and 14 from PSRAM, particle 1 per pixel plus 40 per particle, keyed tile pixel 3 (7 from PSRAM).")
    print("The PSRAM column is the lower of the cycle bound and the measured-bandwidth bound (14.3 MB/s x frame time x USABLE, 2 bytes a pixel). A fixed 30 fps column is only meaningful for a window of at most 66,666 px (see A2).\n")
    cfixed = FULL_PX * 2 + 15 * STRIP_OVERHEAD_CYC
    items = []   # name, cycles internal, cycles psram, bytes read from the asset
    def sprite(w, h, opaque_frac, runs_per_row):
        px = int(w * h * opaque_frac); runs = h * runs_per_row
        return (px * 2 + runs * 8 + 6, px * 6 + runs * 8 + 6, px * 2 + runs * 2)
    items.append(("sprite 24 x 24, opaque (1 run a row)",) + sprite(24, 24, 1.0, 1))
    items.append(("sprite 24 x 24, 50 percent transparent (2 runs a row)",) + sprite(24, 24, 0.5, 2))
    items.append(("sprite 48 x 48, opaque",) + sprite(48, 48, 1.0, 1))
    items.append(("sprite 48 x 48, 50 percent transparent",) + sprite(48, 48, 0.5, 2))
    px = 48 * 48; items.append(("scaled sprite, 48 x 48 on screen (rows x 12 + 2 divs)", px * 10 + 48 * 12 + 40, px * 14 + 48 * 12 + 40, px * 2))
    px = 24 * 24; items.append(("scaled sprite, 24 x 24 on screen", px * 10 + 24 * 12 + 40, px * 14 + 24 * 12 + 40, px * 2))
    items.append(("particle 2 x 2", 4 + 40 + 6, 4 + 40 + 6, 0))
    items.append(("particle 4 x 4", 16 + 40 + 6, 16 + 40 + 6, 0))
    items.append(("full-width opaque layer, 320 x 240", FULL_PX * 2, FULL_PX * 6, FULL_PX * 2))
    items.append(("full-width opaque layer, 320 x 64 band", W * 64 * 2, W * 64 * 6, W * 64 * 2))
    items.append(("full-width keyed (transparent) layer, 320 x 64 band", W * 64 * 3, W * 64 * 7, W * 64 * 2))
    rows = []
    for name, ci, cp, byt in items:
        cell = []
        for fps in (30, 20):
            budget = USABLE * CPU_HZ / fps - cfixed
            ni = int(budget // ci)
            npc = int(budget // cp)
            nbw = int((USABLE * PSRAM_BPS / fps) // byt) if byt else npc
            cell += [f"{ni:,}", f"{min(npc, nbw):,}"]
        rows.append([name, f"{ci:,.0f}", f"{cp:,.0f}"] + cell)
    table(["Item (per frame)", "cycles, internal", "cycles, PSRAM", "max at 30 fps, internal", "max at 30 fps, PSRAM", "max at 20 fps, internal", "max at 20 fps, PSRAM"], rows)
    print("Reading the table: the CPU is not the limit for sprites and particles at these costs; thousands fit. What ends the budget first is the wire (A2), the overdraw area a designer can keep readable, and the setup math of a 3D view (Part B).\n")


def part_b(out):
    print("## B. The three showpieces (full 320 x 240 view; 12 frames each, means per frame)\n")
    lines_core = count_lines(HERE / "arcade_core.h")
    rows, mem = [], []
    for demo, title in (("road", "road_demo"), ("runner", "runner_demo"), ("raycast", "raycast_demo")):
        r = load_demo(out, f"{demo}_240")
        if r is None:
            print(f"no counters for {demo}_240: run bash scripts/arcade-spike/build.sh first")
            return
        frames, meta = r
        o = mean_ops(frames)
        cpu_i = sum(cycles(frame_totals(f), 0) + len(f["strips"]) * STRIP_OVERHEAD_CYC for f in frames) / len(frames) / CPU_HZ * 1000
        cpu_p = sum(cycles(frame_totals(f), 1) + len(f["strips"]) * STRIP_OVERHEAD_CYC for f in frames) / len(frames) / CPU_HZ * 1000
        cpu_b = cpu_i + sum(asset_bytes(frame_totals(f)) for f in frames) / len(frames) / PSRAM_BPS * 1000
        sent = sum(s["sent_px"] for s in frames[0]["strips"].values())
        wire5, wire4 = sent * WIRE_US / 1000, sent * WIRE_FLOOR_US / 1000
        fi, fp, fb = (simulate(frames, m, WIRE_US) / 1000 for m in ("int", "psc", "psb"))
        worst = max(cycles(frame_totals(f), 0) + len(f["strips"]) * STRIP_OVERHEAD_CYC for f in frames) / CPU_HZ * 1000
        fl = flash_kb(str(HERE / f"{title}.c"))
        lines = count_lines(HERE / f"{title}.c")
        rows.append([demo, f"{written(o):,.0f}", f"{o['tex_px'] + o['scaled_px']:,.0f}", f"{o['sprite_px'] + o['particle_px']:,.0f}", f"{o['mults'] + o['divs']:,.0f}", f"{o['rows_math'] + o['dda_steps']:,.0f}", f1(cpu_i), f1(worst), f1(cpu_p), f1(cpu_b), f1(wire5), f"{wire5 / cpu_i:.0f}x / {wire5 / cpu_b:.0f}x", f1(fi), f1(1000 / fi), f1(fb), f1(1000 / fb)])
        tb, xb, sb = meta["tables_bytes"], meta["tex_bytes"], meta["sheet_bytes"]
        mem.append([demo, f"{tb:,}", f"{xb:,}", f"{sb:,}", f"{tb + xb + sb:,}", f"{tb:,}", f"{xb + sb:,}", lines, lines_core, f"{fl:.1f}" if fl is not None else "n/a"])
    table(["Demo", "pixels written", "texture + scaled fetches", "sprite + particle px", "mults + divs (setup)", "row math + DDA steps", "CPU ms, assets internal (mean)", "CPU ms, worst frame", "CPU ms, assets PSRAM (6 cycle)", "CPU ms, assets PSRAM (14 MB/s bound)", "wire ms at 0.5 us", "CPU cost factor that makes CPU the limit (internal / PSRAM bound)", "pipeline frame ms (internal)", "fps ceiling (internal)", "pipeline frame ms (PSRAM bound)", "fps ceiling (PSRAM bound)"], rows)
    print("Memory and code size (bytes). 'Internal, all resident' puts tables, textures and RLE sheets in internal RAM; 'internal, assets in PSRAM' keeps only the tables there. Strip buffers are extra: 20,480 B (2 x 16 rows) or 0 if the two LVGL buffers are reused.\n")
    table(["Demo", "tables (always internal)", "tile and texture bytes", "RLE sheet bytes", "internal, all resident", "internal, assets in PSRAM", "PSRAM, assets in PSRAM", "lines of C (demo)", "lines of C (core header, shared)", "flash KB estimate (Xtensa -Os, engine and frame code only)"], mem)
    print(f"Gate headroom for comparison: internal median {GATE['internal_median_headroom']:,} B, lowest-seen {GATE['internal_lowest_headroom']:,} B, largest block {GATE['largest_block_headroom']:,} B, PSRAM {GATE['psram_headroom']:,} B.\n")


def part_c(out):
    print("## C. Which view size reaches which rate (pipeline S, 0.5 us a pixel; assets internal / assets PSRAM at the 14 MB/s bound / sending only the changed area per strip)\n")
    rows = []
    for demo in ("road", "runner", "raycast"):
        for vh in (240, 192, 160):
            r = load_demo(out, f"{demo}_{vh}")
            if r is None:
                continue
            frames, _ = r
            a, b = simulate(frames, "int", WIRE_US) / 1000, simulate(frames, "psb", WIRE_US) / 1000
            fl = simulate(frames, "int", WIRE_FLOOR_US) / 1000
            dr = simulate(frames[1:], "int", WIRE_US, dirty=True) / 1000
            dpx = sum(sum(x["dirty_px"] for x in f["strips"].values()) for f in frames[1:]) / (len(frames) - 1)
            cpu = sum(cycles(frame_totals(f), 0) for f in frames) / len(frames) / CPU_HZ * 1000
            rows.append([demo, f"320 x {vh}", f"{W * vh:,}", f1(W * vh * WIRE_US / 1000), f1(cpu), f1(a), f1(1000 / a), klass(a), f1(b), f1(1000 / b), klass(b), f1(1000 / fl), f"{dpx:,.0f}", f1(dr), f1(1000 / dr), klass(dr)])
    table(["Demo", "View", "px sent", "wire ms", "CPU ms (internal)", "frame ms (internal)", "fps", "class", "frame ms (PSRAM bound)", "fps", "class", "fps at the 0.4 us floor", "changed-area px (mean, send only changes)", "frame ms (send only changes)", "fps", "class"], rows)


def main():
    out = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / ".runs" / "arcade-spike"
    if not out.exists():
        print(f"no folder {out}: run bash scripts/arcade-spike/build.sh first")
        return 1
    print("# Arcade engine spike: model output\n")
    part_a()
    part_b(out)
    part_c(out)
    return 0


if __name__ == "__main__":
    sys.exit(main())
