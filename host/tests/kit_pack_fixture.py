#!/usr/bin/env python3
"""TEST FIXTURE ONLY (the product builder is scripts/face-kit-pack.py of the playground track). Builds a small face kit pack for the unit-side tests (MPK2, firmware/main/hal/maipai_parts_core.h) from the playground's exported shape lists.

  python3 scripts/face-kit-pack.py kit KIT.json OUT.mpk [IDS.json]     every part of the 13 shelves (and the props) as one pack; IDS.json lists the part ids
  python3 scripts/face-kit-pack.py faces GOLDEN.json OUTDIR           one small pack per golden face (each layer is one part, drawn in file order) plus faces.json

KIT.json and GOLDEN.json come from `scripts/face-kit-export.py` of branch ux/face-color-set (host/tests/golden/face-kit/). Coordinates there are pixels in the
320 by 240 face space; they become eighths of a pixel. Colors are the 17 slot indexes. Each part is one box covering the whole face at the face center, so the
shapes keep their absolute coordinates, and each state (neutral, happy, thinking, surprised, sleepy) is one pose; a state that is null uses neutral's shapes.
Phones are one part with pose 0 the band and pose 1 the cups. An exported shape with a fill and an outline becomes two records (the fill, then the outline).
Placement: host-side development tool; the pack is an installable asset. Upstream: none."""
from __future__ import annotations

import json
import struct
import sys
from pathlib import Path

STATES = ["neutral", "happy", "thinking", "surprised", "sleepy"]
SHELVES = ["eyes", "brows", "mouth", "nose", "top", "glasses", "cheeks", "hat", "facial", "ears", "neck", "phones", "head", "props"]
ELLIPSE, RBOX, LINE, POLYGON, QPATH = 1, 2, 3, 4, 5
FLAG_CLOSED = 16
CENTER = 10
MAX_PARTS = 255
MAX_PACK = 65535


def e8(v: float) -> int:
    n = round(float(v) * 8)
    if not -12000 <= n <= 12000:
        raise SystemExit(f"A coordinate of {v} is outside the range a kit part can hold. Move the shape inside the face.")
    return n


def opacity(shape: dict, key: str = "op") -> int:
    v = shape.get(key, shape.get("op"))
    if v is None:
        return 100
    v = round(float(v))
    if not 1 <= v <= 100:
        raise SystemExit(f"An opacity of {v} is not 1 to 100. Fix the exported shape.")
    return v


def record(kind: int, color: int, flags: int, stroke: int, op: int, pts: list[tuple[float, float]]) -> bytes:
    if not 0 <= stroke <= 60:
        raise SystemExit(f"A stroke of {stroke} pixels is not 0 to 60. Fix the exported shape.")
    out = struct.pack("<6B", kind, color, flags, stroke, op, len(pts))
    for x, y in pts:
        out += struct.pack("<hh", e8(x), e8(y))
    return out


def encode_shape(s: dict) -> list[bytes]:
    """One exported shape as one or two records (the fill first, then the outline)."""
    k = s["k"]
    recs: list[bytes] = []
    fill, sc = s.get("fill"), s.get("sc")
    sw = round(s.get("sw") or 0)
    if k == "line":
        w = round(s["w"])
        return [record(LINE, s["c"], 0, max(1, w), opacity(s), [(s["x1"], s["y1"]), (s["x2"], s["y2"])])]
    if k == "ellipse":
        pts = [(s["cx"], s["cy"]), (s["rx"], s["ry"])]
        kind = ELLIPSE
    elif k == "rbox":
        pts = [(s["x"], s["y"]), (s["w"], s["h"]), (s["r"], 0)]
        kind = RBOX
    elif k == "polygon":
        pts = [tuple(p) for p in s["pts"]]
        if not 3 <= len(pts) <= 12:
            raise SystemExit(f"A polygon with {len(pts)} points is not 3 to 12. Simplify it in the exporter.")
        kind = POLYGON
    elif k == "qpath":
        pts = [(s["x0"], s["y0"])]
        for seg in s["segs"]:
            pts += [(seg[0], seg[1]), (seg[2], seg[3])]
        if not 1 <= len(s["segs"]) <= 5:
            raise SystemExit(f"A path with {len(s['segs'])} curves is not 1 to 5. Split it in the exporter.")
        kind = QPATH
    else:
        raise SystemExit(f"A shape of kind {k} is not one the kit knows. Fix the exporter.")
    if fill is not None:
        recs.append(record(kind, fill, 0, 0, opacity(s), pts))
    if sc is not None and sw > 0:
        recs.append(record(kind, sc, FLAG_CLOSED if (k == "qpath" and s.get("closed")) else 0, sw, opacity(s, "sop"), pts))
    return recs


def part_bytes(runs: list[list[dict]], pose_for: list[int]) -> bytes:
    """A part from shape runs (one per distinct pose) and the run each pose uses."""
    shapes: list[bytes] = []
    starts: list[tuple[int, int]] = []
    for run in runs:
        first = len(shapes)
        for s in run:
            shapes += encode_shape(s)
        starts.append((first, len(shapes) - first))
    if len(shapes) > 200:
        raise SystemExit(f"A part with {len(shapes)} shape records is over 200. Split the part.")
    poses = b"".join(struct.pack("<4B", starts[i][0], starts[i][1], 0, 0) for i in pose_for)
    head = struct.pack("<4BHHhh", len(shapes), len(pose_for), CENTER, 0, 320, 240, 0, 0)
    return head + poses + b"".join(shapes)


def build_pack(parts: list[tuple[int, int, bytes]], kit: int = 1) -> bytes:
    """parts: (shelf, id, part bytes)."""
    if not 1 <= len(parts) <= MAX_PARTS:
        raise SystemExit(f"A kit of {len(parts)} parts is not 1 to {MAX_PARTS}.")
    data_start = 12 + 8 * len(parts)
    index, blob, off = b"", b"", data_start
    for shelf, pid, body in parts:
        index += struct.pack("<BBHHH", shelf, pid, off, len(body), 0)
        blob += body
        off += len(body)
    total = data_start + len(blob)
    if total > MAX_PACK:
        raise SystemExit(f"The kit is {total} bytes, over the {MAX_PACK} byte cap. Remove parts or shapes.")
    return b"MPK2" + struct.pack("<BBBBI", 2, len(parts), kit, 0, total) + index + blob


def state_runs(states: dict) -> tuple[list[list[dict]], list[int]]:
    runs, pose_for = [], []
    neutral = states["neutral"]
    for st in STATES:
        shapes = states.get(st)
        if shapes is None:
            shapes = neutral
        if st == "neutral" or shapes is not neutral:
            runs.append(shapes)
            pose_for.append(len(runs) - 1)
        else:
            pose_for.append(0)
    return runs, pose_for


def kit_pack(kit: dict) -> tuple[bytes, dict]:
    parts: list[tuple[int, int, bytes]] = []
    ids: dict[str, dict[str, int]] = {}
    for shelf_name, named in kit["parts"].items():
        shelf = SHELVES.index(shelf_name)
        ids[shelf_name] = {}
        for pid, (name, states) in enumerate(named.items(), start=1):
            if shelf_name == "phones":
                neutral = states["neutral"]
                body = part_bytes([neutral["band"], neutral["cups"]], [0, 1])
            else:
                runs, pose_for = state_runs(states)
                body = part_bytes(runs, pose_for)
            parts.append((shelf, pid, body))
            ids[shelf_name][name] = pid
    props = kit.get("props")
    if props:
        runs, pose_for = state_runs(props)
        parts.append((SHELVES.index("props"), 1, part_bytes(runs, pose_for)))
        ids["props"] = {"props": 1}
    return build_pack(parts), ids


def faces_packs(golden: dict, outdir: Path) -> list[dict]:
    """One pack per golden face: each layer is one part (shelf 12, ids 1 to n), drawn in file order."""
    outdir.mkdir(parents=True, exist_ok=True)
    manifest = []
    for f in golden["faces"]:
        parts = [(12, i, part_bytes([layer["shapes"]], [0])) for i, layer in enumerate(f["layers"], start=1)]
        name = f"{f['name']}-{f['state']}"
        (outdir / f"{name}.mpk").write_bytes(build_pack(parts))
        manifest.append({"name": name, "palette": f["palette"], "scaled": [bool(l["scaled"]) for l in f["layers"]], "layers": [l["layer"] for l in f["layers"]]})
    (outdir / "faces.json").write_text(json.dumps(manifest, indent=1))
    return manifest


def main(argv: list[str]) -> int:
    if len(argv) >= 4 and argv[1] == "kit":
        pack, ids = kit_pack(json.loads(Path(argv[2]).read_text()))
        Path(argv[3]).write_bytes(pack)
        if len(argv) > 4:
            Path(argv[4]).write_text(json.dumps(ids, indent=1))
        print(f"kit pack: {len(pack)} bytes, {sum(len(v) for v in ids.values())} parts")
        return 0
    if len(argv) == 4 and argv[1] == "faces":
        m = faces_packs(json.loads(Path(argv[2]).read_text()), Path(argv[3]))
        print(f"{len(m)} face packs in {argv[3]}")
        return 0
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv))
