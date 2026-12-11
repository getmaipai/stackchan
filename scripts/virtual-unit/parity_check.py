#!/usr/bin/env python3
"""Prove the playground's picture equals the robot's.

Pixel mode: render the recipe the way the face kit server renders /face.png (scripts/virtual-unit/face_kit_server.py
through scripts/virtual-unit/face_kit_render.py), read the robot's 320 by 240 PNG capture, and report the mean
absolute RGB difference and the percent of pixels that differ by more than 24 in any channel.

Table mode: compare a robot look table and a playground look table (each a flat look, or {"host": <look>}) on the
first 13 ids, the 17 palette565 values and pack_version.

  python3 scripts/virtual-unit/parity_check.py --recipe atlas --pose neutral [--emotion NAME] --robot capture.png [--tolerance 4.0] [--diff out.png]
  python3 scripts/virtual-unit/parity_check.py --table robot_look.json playground_look.json
  python3 scripts/virtual-unit/parity_check.py --write-golden out.png --recipe atlas --pose neutral

Exits 0 when they match, 1 when they differ, 2 when it cannot run.
"""
import argparse
import json
import pathlib
import struct
import sys
import zlib

HERE = pathlib.Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import face_kit_render as R

ROOT = HERE.parents[1]
KIT = ROOT / "host" / "tests" / "golden" / "face-kit"
OUT = ROOT / ".runs" / "face-kit-parity"
PNG_SIGNATURE = b"\x89PNG\r\n\x1a\n"
DIFF_LIMIT = 24
CANVAS = (320, 240)


def _chunk(tag, data):
    return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)


def write_png(path, width, height, rgb):
    """Write rgb bytes as a non-interlaced 8-bit RGB PNG, the way face_kit_render.ppm_to_png writes one."""
    rows = b"".join(b"\x00" + rgb[y * width * 3:(y + 1) * width * 3] for y in range(height))
    png = (PNG_SIGNATURE
           + _chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0))
           + _chunk(b"IDAT", zlib.compress(rows, 9))
           + _chunk(b"IEND", b""))
    pathlib.Path(path).write_bytes(png)
    return png


def _paeth(a, b, c):
    p = a + b - c
    da, db, dc = abs(p - a), abs(p - b), abs(p - c)
    if da <= db and da <= dc:
        return a
    if db <= dc:
        return b
    return c


def read_png(path):
    """Read a non-interlaced 8-bit RGB or RGBA PNG. Returns (width, height, rgb bytes) with the alpha dropped."""
    data = pathlib.Path(path).read_bytes()
    if not data.startswith(PNG_SIGNATURE):
        raise ValueError("not a PNG: %s" % path)
    width = height = bit_depth = color_type = interlace = None
    idat = b""
    pos = 8
    while pos + 12 <= len(data):
        length = int.from_bytes(data[pos:pos + 4], "big")
        tag = data[pos + 4:pos + 8]
        payload = data[pos + 8:pos + 8 + length]
        pos += 12 + length
        if tag == b"IHDR":
            width, height, bit_depth, color_type = struct.unpack(">IIBB", payload[:10])
            interlace = payload[12]
        elif tag == b"IDAT":
            idat += payload
        elif tag == b"IEND":
            break
    if width is None or height is None:
        raise ValueError("not a PNG (no IHDR): %s" % path)
    if interlace != 0:
        raise ValueError("interlaced PNGs are not supported: %s" % path)
    if bit_depth != 8 or color_type not in (2, 6):
        raise ValueError("the capture must be an 8-bit RGB or RGBA PNG: %s" % path)
    channels = 3 if color_type == 2 else 4
    stride = width * channels
    raw = zlib.decompress(idat)
    if len(raw) < height * (stride + 1):
        raise ValueError("the PNG is truncated: %s" % path)
    out = bytearray(width * height * 3)
    prev = bytearray(stride)
    start = 0
    for y in range(height):
        filter_type = raw[start]
        row = bytearray(raw[start + 1:start + 1 + stride])
        start += 1 + stride
        if filter_type == 1:
            for x in range(stride):
                left = row[x - channels] if x >= channels else 0
                row[x] = (row[x] + left) & 0xFF
        elif filter_type == 2:
            for x in range(stride):
                row[x] = (row[x] + prev[x]) & 0xFF
        elif filter_type == 3:
            for x in range(stride):
                left = row[x - channels] if x >= channels else 0
                row[x] = (row[x] + (left + prev[x]) // 2) & 0xFF
        elif filter_type == 4:
            for x in range(stride):
                left = row[x - channels] if x >= channels else 0
                upleft = prev[x - channels] if x >= channels else 0
                row[x] = (row[x] + _paeth(left, prev[x], upleft)) & 0xFF
        elif filter_type != 0:
            raise ValueError("unknown PNG filter %d" % filter_type)
        if channels == 3:
            out[y * width * 3:(y + 1) * width * 3] = row
        else:
            for x in range(width):
                out[(y * width + x) * 3:(y * width + x) * 3 + 3] = row[x * 4:x * 4 + 3]
        prev = row
    return width, height, bytes(out)


def compare_png(a_rgb, b_rgb, width, height, tolerance):
    """Mean absolute RGB difference and the percent of pixels differing by more than 24 in any channel."""
    size = width * height * 3
    if len(a_rgb) != size or len(b_rgb) != size:
        raise ValueError("both pictures must be %d by %d RGB" % (width, height))
    total = 0
    changed = 0
    for i in range(0, size, 3):
        da = abs(a_rgb[i] - b_rgb[i])
        db = abs(a_rgb[i + 1] - b_rgb[i + 1])
        dc = abs(a_rgb[i + 2] - b_rgb[i + 2])
        total += da + db + dc
        if da > DIFF_LIMIT or db > DIFF_LIMIT or dc > DIFF_LIMIT:
            changed += 1
    changed_pct = changed * 100.0 / (width * height)
    return {"mean": total / size, "changed_pct": changed_pct, "ok": changed_pct <= tolerance}


def diff_rgb(a_rgb, b_rgb, width, height):
    """Red where a pixel differs by more than 24 in any channel, the original dimmed to 40 percent elsewhere."""
    out = bytearray(width * height * 3)
    for i in range(0, len(a_rgb), 3):
        different = (abs(a_rgb[i] - b_rgb[i]) > DIFF_LIMIT
                     or abs(a_rgb[i + 1] - b_rgb[i + 1]) > DIFF_LIMIT
                     or abs(a_rgb[i + 2] - b_rgb[i + 2]) > DIFF_LIMIT)
        if different:
            out[i:i + 3] = b"\xff\x00\x00"
        else:
            out[i:i + 3] = bytes((a_rgb[i] * 2 // 5, a_rgb[i + 1] * 2 // 5, a_rgb[i + 2] * 2 // 5))
    return bytes(out)


def _look(doc):
    if isinstance(doc, dict) and isinstance(doc.get("host"), dict):
        return doc["host"]
    return doc


def compare_tables(a, b):
    """The differing fields between two look tables as one line each; empty when they are equal."""
    a, b = _look(a), _look(b)
    diffs = []
    for index in range(13):
        va, vb = a["ids"][index], b["ids"][index]
        if va != vb:
            diffs.append("ids[%d]: robot %s, playground %s" % (index, va, vb))
    for index in range(17):
        va, vb = a["palette565"][index], b["palette565"][index]
        if va != vb:
            diffs.append("palette565[%d]: robot %s, playground %s" % (index, va, vb))
    if a.get("pack_version") != b.get("pack_version"):
        diffs.append("pack_version: robot %s, playground %s" % (a.get("pack_version"), b.get("pack_version")))
    return diffs


def _data():
    return json.loads((KIT / "recipes.json").read_text())


def _recipe(data, name):
    recipes = {r["name"]: r for r in data["recipes"] + data.get("friends", []) + data["ladder"] + data["calm"]}
    if name not in recipes:
        raise ValueError("Unknown recipe '%s'. Open /recipes for the names." % name)
    return recipes[name]


def render_playground(recipe, pose, emotion=None):
    """Render the recipe exactly the way the face kit server renders /face.png. Returns (width, height, rgb bytes).
    Raises RuntimeError with a sentence when the renderer is unavailable."""
    try:
        data = _data()
        rec = _recipe(data, recipe)
        q = {"emotion": [emotion]} if emotion else {}
        extra = R.apply_query(data, {"palette": rec["palette"]}, q)
        exe = R.build(OUT)
        ppm = R.render_with(exe, KIT / "kit.mpk2", {"ids": rec["ids"], "palette": rec["palette"], "group_pct": 100},
                            data, pose, OUT / "tmp.ppm", data["frames"], extra)
    except (SystemExit, OSError, FileNotFoundError) as err:
        message = str(err)
        if "parts core" in message or "cc" in message:
            raise RuntimeError("The renderer needs cc and the firmware parts core: fetch origin/fw/faces or set MAIPAI_PARTS_CORE to maipai_parts_core.h.")
        raise RuntimeError("The renderer did not run: %s" % message)
    head, _, rest = ppm.partition(b"255\n")
    width, height = (int(v) for v in head.split(b"\n")[1].split())
    return width, height, rest


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--recipe")
    ap.add_argument("--pose", default="neutral")
    ap.add_argument("--emotion")
    ap.add_argument("--robot")
    ap.add_argument("--tolerance", type=float, default=4.0)
    ap.add_argument("--diff")
    ap.add_argument("--table", nargs=2, metavar=("ROBOT_JSON", "PLAYGROUND_JSON"))
    ap.add_argument("--write-golden", metavar="PATH")
    args = ap.parse_args()
    if args.table:
        try:
            looks = [json.loads(pathlib.Path(p).read_text()) for p in args.table]
        except (OSError, ValueError) as err:
            print("The look tables did not read: %s" % err)
            return 2
        diffs = compare_tables(looks[0], looks[1])
        if diffs:
            for line in diffs:
                print(line)
            return 1
        print("parity: tables match")
        return 0
    if not args.recipe:
        print("Set --recipe (or --table) and the renderer needs cc and the firmware parts core: set MAIPAI_PARTS_CORE to maipai_parts_core.h.")
        return 2
    try:
        width, height, rgb = render_playground(args.recipe, args.pose, args.emotion)
    except RuntimeError as err:
        print(str(err))
        return 2
    except ValueError as err:
        print(str(err))
        return 2
    if args.write_golden:
        write_png(args.write_golden, width, height, rgb)
        print("wrote the playground's render of %s %s to %s" % (args.recipe, args.pose, args.write_golden))
        return 0
    if not args.robot:
        print("Set --robot to the capture PNG (320 by 240, 8-bit RGB or RGBA).")
        return 2
    try:
        rw, rh, rrgb = read_png(args.robot)
    except (OSError, ValueError) as err:
        print(str(err))
        return 2
    if (rw, rh) != CANVAS:
        print("The robot capture is %d by %d, the playground renders %d by %d." % (rw, rh, width, height))
        return 2
    result = compare_png(rgb, rrgb, width, height, args.tolerance)
    if args.diff:
        write_png(args.diff, width, height, diff_rgb(rgb, rrgb, width, height))
    word = "pass" if result["ok"] else "FAIL"
    print("parity: %s mean=%.2f changed=%.2f%% (tolerance %.1f)" % (word, result["mean"], result["changed_pct"], args.tolerance))
    return 0 if result["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
