#!/usr/bin/env python3
"""Acceptance check for the robot's V2 animation: compare robot captures with the playground's V2 frame for the same look, pose and part offsets.

A sequence file lists, per captured frame, the look the robot was told and where each part was (the firmware reports its part offsets):

  {"recipe": "atlas", "frames": [{"capture": "f001.png", "frame": "neutral",
                                   "offsets": {"eyeL": {"dx": 3, "dy": -1, "sx": 1.0, "sy": 0.6}, "mouth": {"dx": 2, "dy": 1}}}, ...]}

frame is a firmware frame name (neutral, listening, ...) or poses a list of 14 pose numbers; emotion and variant are accepted like /kitface.png.
Each frame is composed from the part layers (the same pictures the playground animates, cut from the firmware parts core) and compared with
the capture inside each part's box: the share of pixels that differ by more than 24 in any channel must stay under the part's tolerance.

  python3 scripts/virtual-unit/v2_accept.py --sequence seq.json --captures DIR [--tolerance 3.0] [--background 0.5]
  python3 scripts/virtual-unit/v2_accept.py --self-test      composes a few frames and checks them against themselves and a shifted copy

Exit 0 when every frame is within tolerance, 1 when one is not, 2 when it cannot run (no renderer, or a file is missing).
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
import face_kit_render as R  # noqa: E402
import parity_check as PC  # noqa: E402

ROOT = HERE.parents[1]
W, H = 320, 240
DIFF = 24
PARTS = ["top", "eyeL", "eyeR", "glasses", "browL", "browR", "mouth", "props"]
MOVING = ["top", "eyeL", "eyeR", "browL", "browR", "mouth", "props"]


def decode_rgba(png):
    i, idat = 8, b""
    while i < len(png):
        n = struct.unpack(">I", png[i:i + 4])[0]
        tag, data = png[i + 4:i + 8], png[i + 8:i + 8 + n]
        i += 12 + n
        if tag == b"IDAT":
            idat += data
    raw = zlib.decompress(idat)
    stride = W * 4 + 1
    return b"".join(raw[y * stride + 1:(y + 1) * stride] for y in range(H))


class Looks:
    """Layer pictures for one recipe, cut once and reused."""

    def __init__(self, tmp=None):
        self.tmp = pathlib.Path(tmp or ROOT / ".runs" / "v2-accept")
        self.tmp.mkdir(parents=True, exist_ok=True)
        self.exe = R.build(self.tmp)
        self.data = json.loads((R.KIT / "recipes.json").read_text())
        self.pack = R.KIT / "kit.mpk2"
        self.cache = {}

    def recipe(self, name):
        for key in ("recipes", "friends", "calm", "ladder"):
            for r in self.data[key]:
                if r["name"] == name:
                    return r
        raise ValueError("Unknown recipe '%s'. Open /faces for the names." % name)

    def poses_of(self, spec):
        if "poses" in spec:
            return list(spec["poses"])
        if "emotion" in spec:
            return list(R.emotion_poses(self.data, spec["emotion"])[0])
        return list(self.data["frames"][spec.get("frame", "neutral")]["poses"])

    def layers(self, name, poses, variant=""):
        other = poses[3]
        want = {"bg": (0, other), "top": (other, other), "eyeL": (poses[0], other), "eyeR": (poses[0], other), "glasses": (other, other),
                "browL": (poses[1], other), "browR": (poses[1], other), "mouth": (poses[2], other), "props": (poses[13], other)}
        rec = self.recipe(name)
        pals = R.variant_palettes(self.data, rec["palette"], variant) if variant else self.data["palettes"]
        out = {}
        for layer, (pose, oth) in want.items():
            key = (name, variant, layer, pose, oth)
            if key not in self.cache:
                png, box = R.layer_image(self.exe, self.pack, rec, pals, self.data["frames"], layer, pose, oth, self.tmp / "t.ppm", variant)
                self.cache[key] = (decode_rgba(png), box)
            out[layer] = self.cache[key]
        return out

    def plain(self, name, spec):
        rec = self.recipe(name)
        poses = self.poses_of(spec)
        return R.raw_rgb(R.render(self.exe, self.pack, rec, self.data["palettes"], poses, self.tmp / "p.ppm", self.data["frames"]))[2]


def compose(layers, offsets):
    """The V2 picture: the still background, then each part moved by its offsets (dx, dy, and scale sx, sy about the middle of its box)."""
    bg, _ = layers["bg"]
    out = bytearray(W * H * 3)
    for i in range(W * H):
        out[i * 3:i * 3 + 3] = bg[i * 4:i * 4 + 3]
    boxes = {}
    for name in PARTS:
        rgba, box = layers[name]
        x0, y0, bw, bh = box
        if bw <= 0:
            continue
        o = (offsets or {}).get(name, {}) if name in MOVING else {}
        dx, dy, sx, sy = o.get("dx", 0.0), o.get("dy", 0.0), o.get("sx", 1.0), o.get("sy", 1.0)
        cx, cy = x0 + bw / 2.0, y0 + bh / 2.0
        nx0, ny0 = cx + dx - bw * sx / 2.0, cy + dy - bh * sy / 2.0
        nx1, ny1 = cx + dx + bw * sx / 2.0, cy + dy + bh * sy / 2.0
        boxes[name] = (min(x0, int(nx0)) - 3, min(y0, int(ny0)) - 3, max(x0 + bw, int(nx1) + 1) + 3, max(y0 + bh, int(ny1) + 1) + 3)
        for y in range(max(0, int(ny0) - 1), min(H, int(ny1) + 2)):
            for x in range(max(0, int(nx0) - 1), min(W, int(nx1) + 2)):
                sxp = int(round((x + 0.5 - cx - dx) / sx + cx - 0.5))
                syp = int(round((y + 0.5 - cy - dy) / sy + cy - 0.5))
                if not (0 <= sxp < W and 0 <= syp < H):
                    continue
                p = (syp * W + sxp) * 4
                if rgba[p + 3]:
                    q = (y * W + x) * 3
                    out[q:q + 3] = rgba[p:p + 3]
    return bytes(out), boxes


def region_diff(a, b, box):
    x0, y0, x1, y1 = max(0, box[0]), max(0, box[1]), min(W, box[2]), min(H, box[3])
    total = changed = 0
    for y in range(y0, y1):
        for x in range(x0, x1):
            q = (y * W + x) * 3
            total += 1
            if abs(a[q] - b[q]) > DIFF or abs(a[q + 1] - b[q + 1]) > DIFF or abs(a[q + 2] - b[q + 2]) > DIFF:
                changed += 1
    return (100.0 * changed / total) if total else 0.0


def judge(composed, boxes, capture_rgb, tolerance=3.0, background=0.5, tolerances=None):
    """Per part and overall: the percent of changed pixels and whether it is within tolerance. A part box is where the part is or was."""
    tolerances = tolerances or {}
    rows = {}
    for name, box in boxes.items():
        pct = region_diff(composed, capture_rgb, box)
        rows[name] = {"changed_pct": round(pct, 2), "tolerance": tolerances.get(name, tolerance), "ok": pct <= tolerances.get(name, tolerance)}
    allpct = region_diff(composed, capture_rgb, (0, 0, W, H))
    rows["whole"] = {"changed_pct": round(allpct, 2), "tolerance": max(background, tolerance * 0.5), "ok": allpct <= max(background, tolerance * 0.5)}
    return rows


def check_sequence(seq, captures, tolerance=3.0, background=0.5, looks=None):
    looks = looks or Looks()
    name = seq["recipe"]
    results = []
    for f in seq["frames"]:
        poses = looks.poses_of(f)
        layers = looks.layers(name, poses, f.get("variant", ""))
        composed, boxes = compose(layers, f.get("offsets"))
        path = pathlib.Path(captures) / f["capture"]
        w, h, rgb = PC.read_png(path)
        if (w, h) != (W, H):
            raise ValueError("%s is %d by %d: robot captures must be %d by %d." % (path.name, w, h, W, H))
        rows = judge(composed, boxes, rgb, tolerance, background, f.get("tolerances"))
        results.append({"capture": f["capture"], "ok": all(r["ok"] for r in rows.values()), "parts": rows})
    return results


def self_test():
    looks = Looks()
    name = "atlas"
    layers = looks.layers(name, looks.poses_of({"frame": "neutral"}))
    composed, boxes = compose(layers, {})
    plain = looks.plain(name, {"frame": "neutral"})
    exact = judge(composed, boxes, plain)
    moved_cap, _ = compose(layers, {"eyeL": {"dx": 7, "dy": 0}})
    shifted = judge(composed, boxes, moved_cap)
    print("self-test: untouched frame %s, eye moved 7 px %s" % ("passes" if all(r["ok"] for r in exact.values()) else "FAILS",
                                                              "is caught" if not shifted["eyeL"]["ok"] else "is NOT caught"))
    return 0 if all(r["ok"] for r in exact.values()) and not shifted["eyeL"]["ok"] else 1


def main(argv=None):
    ap = argparse.ArgumentParser(description="Compare robot captures with the playground's V2 frames.")
    ap.add_argument("--sequence")
    ap.add_argument("--captures")
    ap.add_argument("--tolerance", type=float, default=3.0)
    ap.add_argument("--background", type=float, default=0.5)
    ap.add_argument("--self-test", action="store_true")
    a = ap.parse_args(argv)
    try:
        if a.self_test:
            return self_test()
        if not a.sequence or not a.captures:
            print("Give --sequence FILE and --captures DIR, or run --self-test.")
            return 2
        seq = json.loads(pathlib.Path(a.sequence).read_text())
        results = check_sequence(seq, a.captures, a.tolerance, a.background)
    except SystemExit as err:
        print("The parts core renderer cannot be built (%s): set MAIPAI_PARTS_CORE as the playground page says." % str(err).splitlines()[0])
        return 2
    except (OSError, ValueError, KeyError) as err:
        print("Cannot run: %s" % err)
        return 2
    bad = 0
    for r in results:
        worst = max(r["parts"].items(), key=lambda kv: kv[1]["changed_pct"] / max(kv[1]["tolerance"], 0.01))
        print("%s: %s (worst %s %.2f%% of %.2f%%)" % (r["capture"], "pass" if r["ok"] else "FAIL", worst[0], worst[1]["changed_pct"], worst[1]["tolerance"]))
        bad += not r["ok"]
    print("v2 acceptance: %d of %d frames pass" % (len(results) - bad, len(results)))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
