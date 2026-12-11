#!/usr/bin/env python3
"""Export the face kit as shape lists the bot's parts pack can be built from.

Reads the drawings of scripts/face-kit-art.py (the reference) and writes, under host/tests/golden/face-kit/:

  kit.json     every part of every shelf, plus `props` (the mood marks: thought dots, sweat drop, sleep z; not a shelf, one fixed set per state, drawn after the top piece), for each of the five states, as shapes in absolute face
               coordinates (320 by 240), with colors as slot indexes 0 to 16
  golden.json  whole faces (the seven characters, five states each; the eight objects and the twelve
               sample mixes, neutral), layer by layer in compose order, with the same shapes

Shape kinds: ellipse, rbox (round rect), line, polygon (3 to 12 points), qpath (start plus quadratic
control/end pairs, at most 5 per shape; longer paths are split). Colors are slot indexes in the order
bg, back, shade, white, iris, pupil, spark, brow, mouth, tongue, teeth, cheek, sig, sig2, nose, glass, circ.
Opacity is one of 100, 90, 50, 25. Strokes are centered with round caps: width in `sw`, color in `sc`.
Approximations are marked `"approx": true` (a rotated ellipse becomes a 12-point polygon, an elliptical
arc becomes quadratic pieces).

  python3 scripts/face-kit-export.py          write the files
  python3 scripts/face-kit-export.py --check  fail when the files differ
"""
import importlib.util
import json
import math
import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
OUT = ROOT / "host" / "tests" / "golden" / "face-kit"
_spec = importlib.util.spec_from_file_location("face_kit_art", ROOT / "scripts" / "face-kit-art.py")
K = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(K)

SLOTS = ["bg", "back", "shade", "white", "iris", "pupil", "spark", "brow", "mouth", "tongue", "teeth", "cheek", "sig", "sig2", "nose", "glass", "circ"]
SENT = {s: "#0000%02x" % (i + 1) for i, s in enumerate(SLOTS)}
SENT_PAL = dict(hue="slots", outline=False, head=SENT["bg"], **SENT)
K.PAL["__slots__"] = SENT_PAL
MAX_PAIRS = 5


def r1(v):
    v = round(v, 1)
    return int(v) if v == int(v) else v


def slot(color):
    if color in (None, "none"):
        return None
    m = re.fullmatch(r"#0000([0-9a-f]{2})", color)
    if not m:
        raise ValueError("a color that is not a palette slot: %s" % color)
    return int(m.group(1), 16) - 1


def attr(el, name, default=None):
    m = re.search(r' %s="([^"]*)"' % name, el)
    return m.group(1) if m else default


def num(el, name, default=0.0):
    v = attr(el, name)
    return float(v) if v is not None else default


def transform_of(el):
    t = attr(el, "transform", "")
    tr, rot = (0.0, 0.0), None
    m = re.search(r"translate\(([-0-9.]+) ([-0-9.]+)\)", t)
    if m:
        tr = (float(m.group(1)), float(m.group(2)))
    m = re.search(r"rotate\(([-0-9.]+) ([-0-9.]+) ([-0-9.]+)\)", t)
    if m:
        rot = (float(m.group(1)), float(m.group(2)), float(m.group(3)))
    return tr, rot


def style_of(el):
    d = {}
    d["fill"] = slot(attr(el, "fill", "none"))
    sc = attr(el, "stroke")
    if sc and sc != "none":
        d["sc"] = slot(sc)
        d["sw"] = r1(num(el, "stroke-width", 1))
    op = attr(el, "opacity")
    sop = attr(el, "stroke-opacity")
    if op is not None:
        d["op"] = int(round(float(op) * 100))
    if sop is not None:
        d["sop"] = int(round(float(sop) * 100))
    return d


def arc_to_q(x0, y0, rx, ry, large, sweep, x1, y1):
    """Circular arc (rx == ry) from (x0,y0) to (x1,y1) as quadratic segments of at most 45 degrees."""
    r = rx
    dx, dy = x1 - x0, y1 - y0
    d = math.hypot(dx, dy) / 2.0
    if d > r:
        r = d
    h = math.sqrt(max(0.0, r * r - d * d))
    mx, my = (x0 + x1) / 2.0, (y0 + y1) / 2.0
    ux, uy = -dy / (2 * d), dx / (2 * d)
    sign = 1 if bool(large) != bool(sweep) else -1
    cx, cy = mx + sign * h * ux, my + sign * h * uy
    a0 = math.atan2(y0 - cy, x0 - cx)
    a1 = math.atan2(y1 - cy, x1 - cx)
    da = a1 - a0
    if sweep and da < 0:
        da += 2 * math.pi
    if not sweep and da > 0:
        da -= 2 * math.pi
    n = max(1, int(math.ceil(abs(da) / (math.pi / 4))))
    step = da / n
    segs = []
    for i in range(n):
        s, e = a0 + step * i, a0 + step * (i + 1)
        k = 1.0 / math.cos(step / 2.0)
        m = (s + e) / 2.0
        segs.append([cx + r * k * math.cos(m), cy + r * k * math.sin(m), cx + r * math.cos(e), cy + r * math.sin(e)])
    return segs


def cubic_to_q(p0, p1, p2, p3):
    """A cubic as two quadratic pieces (split at the middle, control from the cubic's own control points)."""
    def mid(a, b):
        return ((a[0] + b[0]) / 2.0, (a[1] + b[1]) / 2.0)
    a, b, c = mid(p0, p1), mid(p1, p2), mid(p2, p3)
    ab, bc = mid(a, b), mid(b, c)
    m = mid(ab, bc)

    def q(s0, s1, s2, s3):
        return [(3 * (s1[0] + s2[0]) - s0[0] - s3[0]) / 4.0, (3 * (s1[1] + s2[1]) - s0[1] - s3[1]) / 4.0, s3[0], s3[1]]
    return [q(p0, a, ab, m), q(m, bc, c, p3)]


def parse_path(d):
    """Return a list of subpaths: (start, segments, closed, approx)."""
    toks = re.findall(r"[MLQCAZ]|-?[0-9.]+", d)
    subs = []
    i = 0
    cur = None
    pos = (0.0, 0.0)
    cmd = None
    approx = False
    while i < len(toks):
        t = toks[i]
        if t in "MLQCAZ":
            cmd = t
            i += 1
            if t == "Z":
                if cur:
                    cur[2] = True
                continue
        if cmd == "M":
            pos = (float(toks[i]), float(toks[i + 1]))
            i += 2
            cur = [pos, [], False, False]
            subs.append(cur)
            cmd = "L"
        elif cmd == "L":
            x, y = float(toks[i]), float(toks[i + 1])
            i += 2
            cur[1].append([(pos[0] + x) / 2.0, (pos[1] + y) / 2.0, x, y])
            pos = (x, y)
        elif cmd == "Q":
            cx, cy, x, y = (float(toks[i + k]) for k in range(4))
            i += 4
            cur[1].append([cx, cy, x, y])
            pos = (x, y)
        elif cmd == "C":
            c1x, c1y, c2x, c2y, x, y = (float(toks[i + k]) for k in range(6))
            i += 6
            cur[1] += cubic_to_q(pos, (c1x, c1y), (c2x, c2y), (x, y))
            cur[3] = True
            pos = (x, y)
        elif cmd == "A":
            rx, ry, _rot, large, sweep, x, y = (float(toks[i + k]) for k in range(7))
            i += 7
            cur[1] += arc_to_q(pos[0], pos[1], rx, ry, large, sweep, x, y)
            cur[3] = True
            pos = (x, y)
        else:
            raise ValueError("path command not handled: %s" % cmd)
    return subs


def parse_element(el):
    """One SVG element to a list of shapes."""
    tag = re.match(r"<(\w+)", el).group(1)
    st = style_of(el)
    (tx, ty), rot = transform_of(el)
    out = []
    if tag == "rect":
        x, y, w, h = num(el, "x"), num(el, "y"), num(el, "width"), num(el, "height")
        out.append(dict(k="rbox", x=r1(x + tx), y=r1(y + ty), w=r1(w), h=r1(h), r=r1(num(el, "rx")), **st))
    elif tag == "circle":
        r = num(el, "r")
        out.append(dict(k="ellipse", cx=r1(num(el, "cx") + tx), cy=r1(num(el, "cy") + ty), rx=r1(r), ry=r1(r), **st))
    elif tag == "ellipse":
        cx, cy, rx, ry = num(el, "cx"), num(el, "cy"), num(el, "rx"), num(el, "ry")
        if rot:
            a = math.radians(rot[0])
            pts = []
            for i in range(12):
                t = 2 * math.pi * i / 12
                px, py = rx * math.cos(t), ry * math.sin(t)
                qx = rot[1] + (cx - rot[1]) * math.cos(a) - (cy - rot[2]) * math.sin(a) + px * math.cos(a) - py * math.sin(a)
                qy = rot[2] + (cx - rot[1]) * math.sin(a) + (cy - rot[2]) * math.cos(a) + px * math.sin(a) + py * math.cos(a)
                pts.append([r1(qx + tx), r1(qy + ty)])
            out.append(dict(k="polygon", pts=pts, approx=True, **st))
        else:
            out.append(dict(k="ellipse", cx=r1(cx + tx), cy=r1(cy + ty), rx=r1(rx), ry=r1(ry), **st))
    elif tag == "line":
        out.append(dict(k="line", x1=r1(num(el, "x1") + tx), y1=r1(num(el, "y1") + ty), x2=r1(num(el, "x2") + tx), y2=r1(num(el, "y2") + ty),
                        w=r1(num(el, "stroke-width", 1)), c=slot(attr(el, "stroke")), **{k: v for k, v in st.items() if k in ("op", "sop")}))
    elif tag == "polygon":
        pts = []
        for pt in attr(el, "points").split():
            a, b = pt.split(",")
            pts.append([r1(float(a) + tx), r1(float(b) + ty)])
        out.append(dict(k="polygon", pts=pts, **st))
    elif tag == "path":
        for start, segs, closed, approx in parse_path(attr(el, "d")):
            chunks = [segs[i:i + MAX_PAIRS] for i in range(0, len(segs), MAX_PAIRS)] or [[]]
            if closed and len(chunks) > 1:
                raise ValueError("a closed path with %d segments does not fit %d pairs: %s" % (len(segs), MAX_PAIRS, attr(el, "d")[:60]))
            pos = start
            for ch in chunks:
                shp = dict(k="qpath", x0=r1(pos[0] + tx), y0=r1(pos[1] + ty), segs=[[r1(a + (tx if j % 2 == 0 else ty)) for j, a in enumerate(sg)] for sg in ch],
                           closed=closed, **st)
                if approx:
                    shp["approx"] = True
                out.append(shp)
                if ch:
                    pos = (ch[-1][2], ch[-1][3])
    else:
        raise ValueError("element not handled: %s" % tag)
    return out


def shapes_of(elements):
    """Shapes of a layer. A group translate (the nightcap's) is applied to the shapes inside it."""
    import re as _re
    shapes = []
    stack = []
    for el in elements:
        if el.startswith("</"):
            if stack:
                stack.pop()
            continue
        if el.startswith("<g"):
            m = _re.search(r"translate\(([-0-9.]+) ([-0-9.]+)\)", el)
            stack.append((float(m.group(1)), float(m.group(2))) if m else (0.0, 0.0))
            continue
        el = K.quant(el)
        dx = sum(t[0] for t in stack)
        dy = sum(t[1] for t in stack)
        if dx or dy:
            el = _shift(el, dx, dy)
        shapes += parse_element(el)
    return shapes


def _shift(el, dx, dy):
    """The same element moved by a translate, written as its own transform so parse_element applies it."""
    t = 'translate(%s %s)' % (dx, dy)
    if ' transform="' in el:
        return el.replace(' transform="', ' transform="%s ' % t, 1)
    return el[:-2] + ' transform="%s"/>' % t if el.endswith("/>") else el


def ctx(state):
    return K.Ctx(SENT_PAL, state)


def part_shapes(shelf, part, state):
    c = ctx(state)
    fn = {"eyes": K.eyes, "brows": K.brows, "mouth": K.mouth, "nose": K.nose, "top": K.top, "glasses": K.glasses,
          "hat": K.hat, "facial": K.facial, "ears": K.ears, "neck": K.neck}
    if shelf == "cheeks":
        els = K.cheeks(part, c)
    elif shelf == "phones":
        els = K.phones(part, c, back=True) + ["<!--cups-->"] + K.phones(part, c)
        band = shapes_of(K._fit_banner("phones", False, K.phones(part, c, back=True)))
        cups = shapes_of(K._fit_banner("phones", False, K.phones(part, c)))
        return {"band": band, "cups": cups}
    elif shelf == "head":
        els = K.head_shape(part, c)
    else:
        els = fn[shelf](part, c)
    return shapes_of(K._fit_banner(shelf, False, els))


def build_kit():
    frames = {}
    shelf_order = list(K.SHELVES) + ["props"]
    for frame, row in K.FRAME_POSES.items():
        frames[frame] = {"id": K.FRAMES.index(frame), "poses": [row.get(s, row["other"]) for s in shelf_order]}
    kit = {"slots": SLOTS, "anchors": {k: list(v) for k, v in K.ANCHORS.items()}, "shelves": list(K.SHELVES),
           "compose_order": ["backdrop", "head", "ears", "phones_band", "top", "props", "cheeks", "eyes", "glasses", "brows", "nose", "facial", "mouth", "hat", "neck", "phones"],
           "headed_scale": {"scale": 0.92, "about": [160, 120], "applies_after": "head"},
           "states": K.STATES, "frames": frames, "palettes": {}, "parts": {}}
    for name, p in K.PAL.items():
        if name == "__slots__":
            continue
        kit["palettes"][name] = {s: p[s] for s in SLOTS if s != "bg"}
        kit["palettes"][name]["bg"] = p["bg"]
    kit["props"] = {st: shapes_of(K._fit_banner("props", False, K.props(ctx(st)))) for st in K.STATES}
    for mode in K.POSE_MODES["props"][5:]: kit["props"][mode] = shapes_of(K._fit_banner("props", False, K.props(ctx(mode))))
    for shelf, parts in K.SHELVES.items():
        kit["parts"][shelf] = {}
        for part in parts:
            if part == "none":
                continue
            modes = K.POSE_MODES.get(shelf, K.STATES)
            per = {st: part_shapes(shelf, part, st) for st in modes}
            base = per["neutral"]
            kit["parts"][shelf][part] = {"neutral": base, **{st: (None if per[st] == base else per[st]) for st in modes if st != "neutral"}}
    return kit


def build_golden():
    gold = {"slots": SLOTS, "faces": [], "pose_samples": {}}

    def add(name, recipe, states):
        rec = dict(recipe)
        rec["palette"] = "__slots__"
        for st in states:
            lay = []
            if isinstance(st, tuple):
                label, pose_map = st
                layers = K.layers_poses(rec, pose_map)
            else:
                label = st
                layers = K.layers_frame(rec, st) if st in K.FRAMES else K.layers(rec, st)
            for lname, scaled, els in layers:
                shp = shapes_of(els)
                if shp:
                    lay.append({"layer": lname, "scaled": scaled, "shapes": shp})
            gold["faces"].append({"name": name, "palette": recipe["palette"], "state": label, "layers": lay})
    for k, (r, _a) in K.CHARACTERS.items():
        add(k, r, K.FRAMES)
    for k, (r, _title, _about) in K.FRIENDS.items():
        add(k, r, K.FRAMES)
    for k, (r, _title, _about) in K.CALM.items():
        add(k, r, K.FRAMES)
    anim = [("anim-half-lid", {"eyes": 12}), ("anim-mouth-small", {"mouth": 12}),
            ("anim-mouth-wide", {"mouth": 13}), ("anim-mouth-round", {"mouth": 14}),
            ("anim-brows-half-raise", {"brows": 5})]
    for k, (r, _a) in K.CHARACTERS.items():
        for label, poses in anim: add(k, r, [(label, poses)])
    for k, (r, _title, _about) in K.FRIENDS.items():
        for label, poses in anim: add(k, r, [(label, poses)])
    for k, (r, _title, _about) in K.CALM.items():
        for label, poses in anim: add(k, r, [(label, poses)])
    for k, (r, _a) in K.OBJECTS.items():
        add(k, r, ["neutral"])
    for n, r in K.SAMPLES:
        add(n, r, ["neutral"])
    for shelf in ("eyes", "brows", "mouth"):
        modes = K.POSE_MODES[shelf][13:] if shelf == "eyes" else K.POSE_MODES[shelf][6:] if shelf == "brows" else K.POSE_MODES[shelf][15:]
        gold["pose_samples"][shelf] = {
            mode: {part: part_shapes(shelf, part, mode) for part in K.SHELVES[shelf] if part != "none"}
            for mode in modes
        }
    gold["pose_samples"]["props"] = {
        mode: shapes_of(K.props(ctx(mode))) for mode in K.POSE_MODES["props"][7:]
    }
    return gold


def dump(obj):
    return json.dumps(obj, separators=(",", ":"), sort_keys=False) + "\n"


def main():
    kit, gold = dump(build_kit()), dump(build_golden())
    files = {OUT / "kit.json": kit, OUT / "golden.json": gold}
    bad = 0
    for pth, text in files.items():
        if "--check" in sys.argv:
            if not pth.exists() or pth.read_text() != text:
                print("out of date:", pth.relative_to(ROOT))
                bad += 1
        else:
            pth.parent.mkdir(parents=True, exist_ok=True)
            pth.write_text(text)
            print("wrote %s (%d KB)" % (pth.relative_to(ROOT), len(text) // 1024))
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
