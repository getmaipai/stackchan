#!/usr/bin/env python3
"""Virtual unit renderer for the face kit pack: draws recipes with the firmware's own parts core.

  python3 scripts/virtual-unit/face_kit_render.py [OUTDIR] [NAME ...]

Builds scripts/virtual-unit/face_kit_render.c against maipai_parts_core.h (taken from patch SF168 on origin/fw/faces,
or the file named by MAIPAI_PARTS_CORE), reads host/tests/golden/face-kit/kit.mpk2 and recipes.json, and writes one PNG
per recipe and state under OUTDIR (default .runs/vu-face-kit). Prints one line per face. Needs cc.
"""
import json
import os
import pathlib
import re
import struct
import subprocess
import sys
import zlib

ROOT = pathlib.Path(__file__).resolve().parents[2]
KIT = ROOT / "host" / "tests" / "golden" / "face-kit"
PATCH = "firmware/patches/SF168-face-parts-pack-core.patch"


def header_text():
    env = os.environ.get("MAIPAI_PARTS_CORE")
    if env:
        return pathlib.Path(env).read_text()
    out = subprocess.run(["git", "show", "origin/fw/faces:" + PATCH], cwd=ROOT, capture_output=True, text=True)
    if out.returncode != 0:
        raise SystemExit("The firmware parts core is not available. Fetch origin/fw/faces or set MAIPAI_PARTS_CORE to maipai_parts_core.h.")
    lines, on = [], False
    for ln in out.stdout.splitlines():
        if ln.startswith("+++ b/firmware/main/hal/maipai_parts_core.h"):
            on = True
            continue
        if on and ln.startswith("diff --git"):
            break
        if on and ln.startswith("+"):
            lines.append(ln[1:])
    return "\n".join(lines) + "\n"


def build(outdir):
    outdir.mkdir(parents=True, exist_ok=True)
    header = header_text()
    # The kit's firmware spec raises the core's pose cap without changing its layout.
    header = re.sub(r"#define MPP_MAX_POSES\s+\d+", "#define MPP_MAX_POSES 16", header)
    header = header.replace("more than 5 poses", "more than 16 poses")
    (outdir / "maipai_parts_core.h").write_text(header)
    exe = outdir / "face_kit_render"
    src = ROOT / "scripts" / "virtual-unit" / "face_kit_render.c"
    r = subprocess.run(["cc", "-std=c99", "-O2", "-I", str(outdir), "-o", str(exe), str(src)], capture_output=True, text=True)
    if r.returncode != 0:
        raise SystemExit("The renderer did not build:\n" + r.stderr[-1500:])
    return exe


def ppm_to_png(ppm):
    parts = ppm.split(b"\n", 3)
    w, h = (int(v) for v in parts[1].split())
    raw = parts[3]
    rows = b"".join(b"\x00" + raw[y * w * 3:(y + 1) * w * 3] for y in range(h))

    def chunk(tag, data):
        c = struct.pack(">I", len(data)) + tag + data
        return c + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)
    return b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0)) + chunk(b"IDAT", zlib.compress(rows, 9)) + chunk(b"IEND", b"")


def render(exe, pack, rec, pals, frame, ppm_path, frames=None):
    frames = frames or json.loads((KIT / "recipes.json").read_text())["frames"]
    if isinstance(frame, (list, tuple)):
        if len(frame) != 14 or any(not isinstance(v, int) or v < 0 or v > 15 for v in frame):
            raise ValueError("Animation poses must contain 14 numbers from 0 to 15.")
        poses = ",".join(str(v) for v in frame)
    else:
        if isinstance(frame, int):
            frame = next((name for name, value in frames.items() if value["id"] == frame), None)
        if frame not in frames:
            raise ValueError("Unknown pose. Open /poses for the names.")
        poses = ",".join(str(v) for v in frames[frame]["poses"])
    ids = ",".join(str(i) for i in rec["ids"])
    pal = ",".join(str(v) for v in pals[rec["palette"]])
    r = subprocess.run([str(exe), str(pack), str(ppm_path), str(rec.get("group_pct", 100)), poses, ids, pal], capture_output=True, text=True)
    if r.returncode != 0:
        raise SystemExit("%s: %s" % (rec.get("name", "face"), r.stderr.strip()))
    return ppm_path.read_bytes()


EMOTION_QUERY = ("emotion", "variant", "dx", "dy")


def _hex565(hexcolor):
    r, g, b = (int(hexcolor[i:i + 2], 16) for i in (1, 3, 5))
    return ((r >> 3) << 11) | ((g >> 2) << 5) | (b >> 3)


def emotion_poses(data, name):
    """The 14 shelf poses of an emotion (a table name, an alias or a base frame) and its resolved name."""
    target = data.get("emotion_aliases", {}).get(name, name)
    if isinstance(target, dict):
        target = target["target"]
    entry = data.get("emotions", {}).get(target)
    if entry is None and target in data["frames"]:
        return list(data["frames"][target]["poses"]), target
    if entry is None:
        raise ValueError("Unknown emotion '%s'. Open /faces for the names." % name)
    poses = [0] * 14
    poses[0], poses[1], poses[2], poses[6], poses[13] = entry["eyes"], entry["brows"], entry["mouth"], entry.get("cheeks", 0), entry["props"]
    return poses, target


def variant_palettes(data, palette_name, variant):
    """The palette table with one palette's slots replaced by a named variant (no change when that palette has none)."""
    known = {v for per in data.get("variants", {}).values() for v in per}
    if variant not in known:
        raise ValueError("Unknown variant '%s'. Open /faces for the names." % variant)
    swap = (data.get("variants", {}).get(palette_name) or {}).get(variant)
    pals = dict(data["palettes"])
    if swap:
        values = list(pals[palette_name])
        for slot, color in swap.items():
            values[data["slots"].index(slot)] = _hex565(color)
        pals[palette_name] = values
    return pals


def shift_ppm(ppm, dx, dy, back_rgb):
    """Move the whole picture by dx, dy pixels and fill the uncovered edge with the back color, as the firmware does when it moves the image."""
    head, _, rest = ppm.partition(b"255\n")
    w, h = (int(v) for v in head.split(b"\n")[1].split())
    row = lambda y: rest[y * w * 3:(y + 1) * w * 3]
    blank = bytes(back_rgb) * w
    out = []
    for y in range(h):
        sy = y - dy
        if not 0 <= sy < h:
            out.append(blank)
            continue
        r = row(sy)
        if dx > 0:
            r = bytes(back_rgb) * dx + r[: (w - dx) * 3]
        elif dx < 0:
            r = r[-dx * 3:] + bytes(back_rgb) * (-dx)
        out.append(r)
    return head + b"255\n" + b"".join(out)


def apply_query(data, rec, q):
    """Read emotion=, variant=, dx= and dy= from a parsed query (dict of lists). Returns (poses or None, palettes, dx, dy); raises ValueError with the sentence to answer."""
    poses, pals, dx, dy = None, data["palettes"], 0, 0
    if "emotion" in q:
        poses, _ = emotion_poses(data, q["emotion"][0])
    if "variant" in q:
        pals = variant_palettes(data, rec["palette"], q["variant"][0])
    for key in ("dx", "dy"):
        if key in q:
            try:
                v = int(q[key][0])
            except ValueError:
                v = 99
            if not -12 <= v <= 12:
                raise ValueError("dx and dy are whole numbers from -12 to 12.")
            if key == "dx":
                dx = v
            else:
                dy = v
    return poses, pals, dx, dy


def render_with(exe, pack, rec, data, frame, ppm_path, frames, extra):
    """render() plus the emotion query pieces from apply_query: frame may be replaced by an emotion's poses, a variant palette and a shift."""
    poses, pals, dx, dy = extra
    ppm = render(exe, pack, rec, pals, poses if poses is not None else frame, ppm_path, frames)
    if dx or dy:
        back = pals[rec["palette"]][1]
        ppm = shift_ppm(ppm, dx, dy, ((back >> 11 & 31) * 255 // 31, (back >> 5 & 63) * 255 // 63, (back & 31) * 255 // 31))
    return ppm


def main():
    args = [a for a in sys.argv[1:]]
    outdir = pathlib.Path(args.pop(0)) if args and (args[0].startswith("/") or args[0].startswith(".")) else ROOT / ".runs" / "vu-face-kit"
    names = set(args)
    exe = build(outdir)
    data = json.loads((KIT / "recipes.json").read_text())
    states = data["frames"]
    n = 0
    for rec in data["recipes"]:
        if names and rec["name"] not in names:
            continue
        for st in states:
            ppm = render(exe, KIT / "kit.mpk2", rec, data["palettes"], st, outdir / "tmp.ppm", states)
            (outdir / ("%s-%s.png" % (rec["name"], st))).write_bytes(ppm_to_png(ppm))
            n += 1
    print("drew %d faces with the firmware core into %s" % (n, outdir))


if __name__ == "__main__":
    main()


# ---------------------------------------------------------------- part layers (the V2 animation draws each moving part on its own)
LAYER_SHELF = {"top": 4, "eyeL": 0, "eyeR": 0, "glasses": 5, "browL": 1, "browR": 1, "mouth": 2, "props": 13}   # index in the 14 ids and 14 poses of a recipe
LAYER_NAMES = ["bg", "top", "eyeL", "eyeR", "glasses", "browL", "browR", "mouth", "props"]
_LAYER_CACHE = {}


def raw_rgb(ppm):
    parts = ppm.split(b"\n", 3)
    w, h = (int(v) for v in parts[1].split())
    return w, h, parts[3]


def rgba_to_png(w, h, rgba):
    rows = b"".join(b"\x00" + rgba[y * w * 4:(y + 1) * w * 4] for y in range(h))

    def chunk(tag, data):
        c = struct.pack(">I", len(data)) + tag + data
        return c + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)
    return b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 6, 0, 0, 0)) + chunk(b"IDAT", zlib.compress(rows, 6)) + chunk(b"IEND", b"")


def layer_image(exe, pack, rec, pals, frames, layer, pose, other, ppm_path, variant=""):
    """One moving part of the face as an RGBA PNG plus its box (x, y, w, h), cut out with the firmware parts core itself: the face is drawn twice,
    with and without the part (a shelf whose id is 0 draws nothing), and the pixels that differ are the part. layer is bg (everything that does
    not move, drawn with no eyes, brows or mouth), eyeL, eyeR, browL, browR, mouth or props; pose is that shelf's pose, other the pose number of
    the head features (top, hat, ears, glasses, cheeks, nose, facial hair), so a raised tuft belongs to the background of its own frame."""
    if layer not in LAYER_NAMES:
        raise ValueError("Unknown layer '%s': use %s." % (layer, ", ".join(LAYER_NAMES)))
    if not isinstance(pose, int) or not 0 <= pose <= 15 or not isinstance(other, int) or not 0 <= other <= 4:
        raise ValueError("pose is a whole number from 0 to 15 and other from 0 to 4.")
    key = (tuple(rec["ids"]), rec.get("palette"), variant, layer, pose, other)
    if key in _LAYER_CACHE:
        return _LAYER_CACHE[key]
    ids = list(rec["ids"])
    base = [0] * 14
    for i in range(3, 13):
        base[i] = other

    def draw(keep, poses):
        r = dict(rec)
        r["ids"] = [v if (i in keep or (i > 2 and i not in (4, 5))) else 0 for i, v in enumerate(ids)]   # the glasses sit in front of the eyes and the top (hair, ears, antenna) can move on its own: layers of their own
        return raw_rgb(render(exe, pack, r, pals, poses, ppm_path, frames))
    w, h, bg = draw(set(), base)
    if layer == "bg":
        rgba = b"".join(bg[i:i + 3] + b"\xff" for i in range(0, len(bg), 3))
        out = (rgba_to_png(w, h, rgba), (0, 0, w, h))
    else:
        shelf = LAYER_SHELF[layer]
        poses = list(base)
        poses[shelf] = pose
        _, _, part = draw({shelf} if shelf < 3 or shelf in (4, 5) else set(), poses)
        side = layer[-1] if layer in ("eyeL", "eyeR", "browL", "browR") else ""
        rgba = bytearray(w * h * 4)
        x0, y0, x1, y1 = w, h, -1, -1
        for y in range(h):
            for x in range(w):
                o = (y * w + x) * 3
                if part[o:o + 3] == bg[o:o + 3]:
                    continue
                if (side == "L" and x >= w // 2) or (side == "R" and x < w // 2):
                    continue
                p = (y * w + x) * 4
                rgba[p:p + 4] = part[o:o + 3] + b"\xff"
                x0, y0, x1, y1 = min(x0, x), min(y0, y), max(x1, x), max(y1, y)
        box = (x0, y0, x1 - x0 + 1, y1 - y0 + 1) if x1 >= 0 else (w // 2, h // 2, 0, 0)
        out = (rgba_to_png(w, h, bytes(rgba)), box)
    if len(_LAYER_CACHE) > 600:
        _LAYER_CACHE.clear()
    _LAYER_CACHE[key] = out
    return out
