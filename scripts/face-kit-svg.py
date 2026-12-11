#!/usr/bin/env python3
"""Build a themed face pack (MPK2) from the flat SVG faces of the contact sheets (scripts/face_parts.py specs).

Each face becomes three parts of the kit's own shelves, so the robot composes it like any kit face:
  cheeks shelf  the static look (hair, marks, nose, extras) over the plain head, one part per face, five identical poses
  eyes shelf    the face's eyes and brows, with the 16 poses the frame table uses (five states, closed, wide, worried, half lid, angry lid, droop, heart)
  mouth shelf   the face's mouth, with the 16 poses (five states, flat, speaking, small, wide, round, frown)
The head shelf holds the kit's plain full-screen head (part 1) and the props shelf the kit's mood marks (part 1), both copied from the Classic kit.
Every face has its own 17-color palette: the slots follow the kit's roles (0 and 1 the face color, 3 white, 7 and 5 ink, 9 tongue, 11 cheek).

  python3 scripts/face-kit-svg.py cartoon           write host/maipai_body/face_packs/cartoon.mpk2 and host/maipai_body/face_kit_recipes_cartoon.json
  python3 scripts/face-kit-svg.py cartoon --check   fail when the files differ
  python3 scripts/face-kit-svg.py cartoon --states  write docs/dev/face-pack-cartoon-states.html (every face, five states and four speaking levels)

scripts/face-kit-pack.py --pack <name> calls this file. Nothing here has run on a unit until the host installs the pack.
"""
import copy
import hashlib
import importlib.util
import json
import math
import pathlib
import re
import struct
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))


def _load(name, path):
    spec = importlib.util.spec_from_file_location(name, ROOT / "scripts" / path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


PK = _load("face_kit_pack_mod", "face-kit-pack.py")
X, K = PK.X, PK.K
parts = _load("face_parts_mod", "face_parts.py")
specs = _load("face_pack_specs_mod", "face_pack_specs.py")

PACK_VERSION = 14          # the robot reads kit versions up to 14 (MPP_KIT_MAX_VERSION)
INK = "#1d1626"
LEFT, RIGHT, EYE_Y, MOUTH_X, MOUTH_Y = 100, 220, 112, 160, 196
DEFAULTS = {0: "#e8e9f7", 1: "#e8e9f7", 2: "#e8e9f7", 3: "#ffffff", 4: "#2f7ee0", 5: INK, 6: "#ffffff", 7: INK, 8: INK, 9: "#ff6b8e",
            10: "#ffffff", 11: "#ff8fa3", 12: "#ff7043", 13: "#ffd54f", 14: "#f3a98a", 15: "#5b6270", 16: "#aeb2d6"}
FREE_SLOTS = [4, 5, 6, 8, 10, 12, 13, 14, 15, 16]
SHELF_COUNT = 14

# ---------------------------------------------------------------- colors and shapes


def hex6(tok):
    tok = tok.lower()
    if len(tok) == 4:
        tok = "#" + "".join(c * 2 for c in tok[1:])
    if len(tok) == 9:
        return tok[:7], int(tok[7:9], 16) / 255.0
    return tok, None


def sentinel(slot):
    return "#0000%02x" % (slot + 1)


def colors_of(svg):
    found = []
    for tok in re.findall(r'#[0-9a-fA-F]{3,8}\b', svg):
        c = hex6(tok)[0]
        if c not in found:
            found.append(c)
    return found


def slot_map(face_colors, bg):
    """Face color -> slot. bg takes 0, white 3, ink 7; the others take the free slots in order."""
    m = {bg: 0}
    m.setdefault("#ffffff", 3)
    m.setdefault(INK, 7)
    free = list(FREE_SLOTS)
    for c in face_colors:
        if c in m:
            continue
        if not free:
            raise ValueError("a face uses more than 17 colors; draw it with fewer")
        m[c] = free.pop(0)
    return m


def recolor(el, cmap):
    """Each color in the element to its slot sentinel; an alpha in the color becomes an opacity."""
    alpha = []

    def one(m):
        c, a = hex6(m.group(0))
        if a is not None:
            alpha.append(a)
        return sentinel(cmap[c])
    out = re.sub(r'#[0-9a-fA-F]{3,8}\b', one, el)
    if alpha and ' opacity="' not in out:
        out = out[:-2] + ' opacity="%.2f"/>' % alpha[0] if out.endswith("/>") else out
    return out


def flatten_clip(d):
    """A closed M/Q path as a list of points (for the teeth clip)."""
    toks = re.findall(r"[MQLZ]|-?[0-9.]+", d)
    pts, i, cur = [], 0, None
    cmd = None
    while i < len(toks):
        t = toks[i]
        if t in "MQLZ":
            cmd = t
            i += 1
            continue
        if cmd in ("M", "L"):
            cur = (float(toks[i]), float(toks[i + 1]))
            pts.append(cur)
            i += 2
        elif cmd == "Q":
            cx, cy, x, y = (float(toks[i + k]) for k in range(4))
            i += 4
            for s in range(1, 9):
                u = s / 8.0
                pts.append(((1 - u) ** 2 * cur[0] + 2 * (1 - u) * u * cx + u * u * x, (1 - u) ** 2 * cur[1] + 2 * (1 - u) * u * cy + u * u * y))
            cur = (x, y)
        else:
            i += 1
    return pts


def long_closed_to_polygon(el):
    """A closed path of more than five curve pieces (a hair shape) as a polygon of at most 12 points: the kit's path shape holds five."""
    d = re.search(r' d="([^"]+)"', el).group(1)
    if "Z" not in d or len(re.findall(r"[QL]", d)) <= 5:
        return el
    pts = flatten_clip(d)
    n = 12
    keep = [pts[int(i * len(pts) / n)] for i in range(n)] if len(pts) > n else pts
    attrs = re.sub(r' (d|stroke-linecap|stroke-linejoin)="[^"]*"', "", el[len("<path"):])
    return '<polygon points="%s"%s' % (" ".join("%.1f,%.1f" % q for q in keep), attrs)


def inside(poly, x, y):
    c = False
    j = len(poly) - 1
    for i in range(len(poly)):
        xi, yi = poly[i]
        xj, yj = poly[j]
        if (yi > y) != (yj > y) and x < (xj - xi) * (y - yi) / (yj - yi + 1e-9) + xi:
            c = not c
        j = i
    return c


def clip_line(el, poly, inset=3.0):
    """A line clipped to a polygon: the longest run of sample points inside (the teeth lines of a grin)."""
    g = lambda n: float(re.search(r' %s="([-0-9.]+)"' % n, el).group(1))
    x1, y1, x2, y2 = g("x1"), g("y1"), g("x2"), g("y2")
    run, best, cur = None, None, []
    for k in range(121):
        u = k / 120.0
        x, y = x1 + (x2 - x1) * u, y1 + (y2 - y1) * u
        if inside(poly, x, y):
            cur.append((x, y))
        else:
            if cur and (best is None or len(cur) > len(best)):
                best = cur
            cur = []
    if cur and (best is None or len(cur) > len(best)):
        best = cur
    if not best or len(best) < 3:
        return None
    (ax, ay), (bx, by) = best[0], best[-1]
    n = math.hypot(bx - ax, by - ay) or 1
    ax, ay = ax + (bx - ax) / n * inset, ay + (by - ay) / n * inset
    bx, by = bx - (bx - ax) / n * inset, by - (by - ay) / n * inset
    return re.sub(r' (x1|y1|x2|y2)="[-0-9.]+"', lambda m: ' %s="%.1f"' % (m.group(1), {"x1": ax, "y1": ay, "x2": bx, "y2": by}[m.group(1)]), el)


def elements(svg):
    """The drawn elements of an SVG fragment: a clip group is resolved here (its lines are cut to the clip path), defs are dropped."""
    els = re.findall(r"<[^>]+>", svg)
    out, i = [], 0
    clip = None
    while i < len(els):
        el = els[i]
        if el.startswith("<clipPath"):
            clip = flatten_clip(re.search(r' d="([^"]+)"', els[i + 1]).group(1))
            i += 3
            continue
        if el.startswith("<g") and "clip-path" in el:
            j = i + 1
            while not els[j].startswith("</g"):
                if clip and els[j].startswith("<line"):
                    cut = clip_line(els[j], clip)
                    if cut:
                        out.append(cut)
                else:
                    out.append(els[j])
                j += 1
            i = j + 1
            continue
        out.append(long_closed_to_polygon(el) if el.startswith("<path") else el)
        i += 1
    return out


def shapes(svg, cmap):
    return X.shapes_of([recolor(e, cmap) for e in elements(svg)])


# ---------------------------------------------------------------- shape helpers


def bbox(shs):
    xs, ys = [], []
    for s in shs:
        k = s["k"]
        if k == "ellipse":
            xs += [s["cx"] - s["rx"], s["cx"] + s["rx"]]
            ys += [s["cy"] - s["ry"], s["cy"] + s["ry"]]
        elif k == "rbox":
            xs += [s["x"], s["x"] + s["w"]]
            ys += [s["y"], s["y"] + s["h"]]
        elif k == "line":
            xs += [s["x1"], s["x2"]]
            ys += [s["y1"], s["y2"]]
        elif k == "polygon":
            xs += [p[0] for p in s["pts"]]
            ys += [p[1] for p in s["pts"]]
        elif k == "qpath":
            xs += [s["x0"]] + [g[2] for g in s["segs"]]
            ys += [s["y0"]] + [g[3] for g in s["segs"]]
    return (min(xs), min(ys), max(xs), max(ys)) if xs else (0, 0, 0, 0)


def mapxy(shs, f, kscale=1.0):
    """Every shape with each point moved by f(x, y); sizes scale by kscale."""
    out = copy.deepcopy(shs)
    for s in out:
        k = s["k"]
        if k == "ellipse":
            s["cx"], s["cy"] = f(s["cx"], s["cy"])
            s["rx"], s["ry"] = s["rx"] * kscale, s["ry"] * kscale
        elif k == "rbox":
            x0, y0 = f(s["x"], s["y"])
            s["x"], s["y"], s["w"], s["h"], s["r"] = x0, y0, s["w"] * kscale, s["h"] * kscale, s["r"] * kscale
        elif k == "line":
            s["x1"], s["y1"] = f(s["x1"], s["y1"])
            s["x2"], s["y2"] = f(s["x2"], s["y2"])
        elif k == "polygon":
            s["pts"] = [list(f(p[0], p[1])) for p in s["pts"]]
        elif k == "qpath":
            s["x0"], s["y0"] = f(s["x0"], s["y0"])
            s["segs"] = [list(f(g[0], g[1])) + list(f(g[2], g[3])) for g in s["segs"]]
        for key in ("sw", "w"):
            if key in s and k != "rbox":
                s[key] = max(1, s[key] * (kscale if kscale > 1 else 1))
        if k == "rbox" and "sw" in s:
            s["sw"] = max(1, s["sw"])
    return rnd(out)


def rnd(shs):
    def r(v):
        v = round(v * 8) / 8.0
        return int(v) if v == int(v) else v
    for s in shs:
        for key, v in list(s.items()):
            if isinstance(v, float):
                s[key] = r(v)
            elif key == "pts":
                s[key] = [[r(a), r(b)] for a, b in v]
            elif key == "segs":
                s[key] = [[r(a) for a in g] for g in v]
    return shs


def shift(shs, dx, dy):
    return mapxy(shs, lambda x, y: (x + dx, y + dy))


def per_eye(shs, fn):
    """Apply fn(shapes_of_one_eye, center_x) to the left and right eye shapes (split at x = 160) and join them."""
    left = [s for s in shs if (sum(bbox([s])[0::2]) / 2.0) < 160]
    right = [s for s in shs if s not in left]
    return fn(left, LEFT) + fn(right, RIGHT)


def scaled(shs, k):
    return per_eye(shs, lambda g, cx: mapxy(g, lambda x, y: (cx + (x - cx) * k, EYE_Y + (y - EYE_Y) * k), k) if g else [])


def arc(cx, cy, w, h, slot, sw):
    return dict(k="qpath", x0=cx - w, y0=cy, segs=[[cx, cy - h, cx + w, cy]], closed=False, sc=slot, sw=sw, fill=None)


def lid(shs, frac, bg_slot=0):
    """A lid over the top share of both eyes in the face color, with a lid line."""
    out = list(shs)
    for cx in (LEFT, RIGHT):
        mine = [s for s in shs if (sum(bbox([s])[0::2]) / 2.0 < 160) == (cx == LEFT)]
        if not mine:
            continue
        x0, y0, x1, y1 = bbox(mine)
        edge = y0 + (y1 - y0) * frac
        out.append(dict(k="rbox", x=x0 - 3, y=y0 - 5, w=x1 - x0 + 6, h=edge - y0 + 5, r=0, fill=bg_slot))
        out.append(dict(k="line", x1=x0 - 1, y1=edge, x2=x1 + 1, y2=edge, w=5, c=7))
    return out


def slant(shs, outer_low):
    """An angry lid (outer_low False: the inner end is low) or a droop (outer_low True): a cut over the top of each eye."""
    out = list(shs)
    for cx in (LEFT, RIGHT):
        mine = [s for s in shs if (sum(bbox([s])[0::2]) / 2.0 < 160) == (cx == LEFT)]
        if not mine:
            continue
        x0, y0, x1, y1 = bbox(mine)
        h = (y1 - y0) * 0.42
        outer_is_left = cx == LEFT
        ya = y0 - 2 + (h if outer_low == outer_is_left else 0)   # height of the cut at the left end
        yb = y0 - 2 + (0 if outer_low == outer_is_left else h)   # height of the cut at the right end
        out.append(dict(k="polygon", pts=[[x0 - 3, y0 - 6], [x1 + 3, y0 - 6], [x1 + 3, yb], [x0 - 3, ya]], fill=0))
        out.append(dict(k="line", x1=x0 - 3, y1=ya, x2=x1 + 3, y2=yb, w=5, c=7))
    return out


def heart(cx, cy, k=1.0):
    def p(dx, dy):
        return cx + dx * k, cy + dy * k
    x0, y0 = p(0, 16)
    segs = [list(p(-30, -2)) + list(p(-14, -14)), list(p(-4, -20)) + list(p(0, -6)), list(p(4, -20)) + list(p(14, -14)), list(p(30, -2)) + list(p(0, 16))]
    return dict(k="qpath", x0=x0, y0=y0, segs=segs, closed=True, fill=11)


def ellipse_mouth(rx, ry, mouth_in_slot):
    return [dict(k="ellipse", cx=MOUTH_X, cy=MOUTH_Y, rx=rx, ry=ry, fill=mouth_in_slot, sc=7, sw=4)]


# ---------------------------------------------------------------- poses


def eye_poses(eyes, brows):
    base = eyes + brows
    happy = [arc(LEFT, EYE_Y + 8, 26, 26, 7, 8), arc(RIGHT, EYE_Y + 8, 26, 26, 7, 8)] + brows
    closed = [arc(LEFT, EYE_Y + 2, 24, -8, 7, 7), arc(RIGHT, EYE_Y + 2, 24, -8, 7, 7)] + brows
    hearts = [heart(LEFT, EYE_Y), heart(RIGHT, EYE_Y)]
    return [base, happy, shift(base, 7, -7), scaled(eyes, 1.12) + brows, lid(eyes, 0.55) + brows,
            closed, scaled(eyes, 1.22) + shift(brows, 0, -5), shift(eyes, 0, 3) + shift(brows, 0, -6),
            base, base, base, base,
            lid(eyes, 0.4) + brows, slant(eyes, False) + brows, slant(eyes, True) + brows, hearts]


def shape_count(poses):
    """The shape records a part's distinct poses add up to (a fill plus an outline is two records); the format holds 200."""
    seen, total = set(), 0
    for lst in poses:
        key = json.dumps(lst, sort_keys=True)
        if key not in seen:
            seen.add(key)
            total += sum(2 if (s.get("fill") is not None and s.get("sc") is not None) else 1 for s in lst)
    return total


# poses a busy face gives up first (index, the pose it shows instead), so the part stays under 200 shape records
GIVE_UP = [(6, 3), (7, 2), (2, 0), (3, 0), (14, 13), (13, 0), (12, 4), (4, 0)]


def fit_poses(poses, limit=190):
    poses = list(poses)
    for idx, instead in GIVE_UP:
        if shape_count(poses) <= limit:
            break
        poses[idx] = poses[instead]
    if shape_count(poses) > limit:
        raise ValueError("a face's eyes have too many shapes (%d); draw them simpler" % shape_count(poses))
    return poses


def mouth_poses(mouth, tongue_slot):
    mouth_in = 8 if tongue_slot is None else tongue_slot
    smile = [dict(k="qpath", x0=MOUTH_X - 40, y0=MOUTH_Y - 8, segs=[[MOUTH_X, MOUTH_Y + 40, MOUTH_X + 40, MOUTH_Y - 8], [MOUTH_X, MOUTH_Y - 6, MOUTH_X - 40, MOUTH_Y - 8]],
                  closed=True, fill=mouth_in, sc=7, sw=4)]
    frown = [arc(MOUTH_X, MOUTH_Y + 8, 28, -14, 7, 6)]
    flat = [dict(k="line", x1=MOUTH_X - 30, y1=MOUTH_Y, x2=MOUTH_X + 30, y2=MOUTH_Y, w=7, c=7)]
    sleepy = [arc(MOUTH_X, MOUTH_Y, 16, 6, 7, 5)]
    return [mouth, smile, shift(mouth, 8, -2), ellipse_mouth(12, 16, mouth_in), sleepy,
            flat, ellipse_mouth(20, 14, mouth_in), mouth, mouth, mouth, mouth, mouth,
            ellipse_mouth(14, 8, mouth_in), ellipse_mouth(28, 22, mouth_in), ellipse_mouth(16, 16, mouth_in), frown]


# ---------------------------------------------------------------- one face


def build_face(spec):
    """Everything one face needs: palette, cheeks (static look), eyes and mouth pose lists, plus the checks the sheet reports."""
    P = dict(parts.DEFAULT_PAL)
    P.update(spec["pal"])
    bg = hex6(P["bg"])[0]
    back_x = ("muzzle", "eye_patches", "stripes", "stars_bg", "hearts_bg", "snow", "sunray", "wrinkles", "circuit", "dpad")
    extras = spec.get("extras", [])
    hair = [x for x in extras if x.startswith("hair_") or x in ("horns", "antenna", "halo", "ears", "long_ears")]   # the top shelf: what sits on the head
    deco_svg = "".join(parts.EXTRAS[x](P) for x in extras if x in back_x and x not in hair) \
        + "".join(parts.EXTRAS[x](P) for x in extras if x not in back_x and x not in hair)
    nose_svg = parts.NOSES[spec.get("nose", "none")](P)
    top_svg = "".join(parts.EXTRAS[x](P) for x in hair)
    eyes_svg = parts.EYES[spec["eyes"]](P, "neutral")
    brows_svg = parts.BROWS[spec.get("brow", "none")](P)
    mouth_svg = parts.MOUTHS[spec["mouth"]](P, "neutral")
    allsvg = deco_svg + nose_svg + top_svg + eyes_svg + brows_svg + mouth_svg + parts.head_full(P)
    cmap = slot_map(colors_of(allsvg), bg)
    deco, nose, top, eyes, brows, mouth = (shapes(s, cmap) if s else [] for s in (deco_svg, nose_svg, top_svg, eyes_svg, brows_svg, mouth_svg))
    # the upper 24 pixels belong to the status row: a hair shape that reaches into it is squashed to fit below it
    def below_status_row(group):
        """Nothing may be drawn in the upper 24 pixels (the status row): an ellipse that reaches in moves down (an ear, an antenna ball, a halo),
        another shape that straddles the edge is squashed to fit below it, and one that lies wholly inside the row (a sun ray tip) is dropped."""
        fixed = []
        for s in group:
            x0, y0, x1, y1 = bbox([s])
            if s.get("fill") == 0 or y0 >= 24:
                fixed.append(s)
            elif s["k"] == "ellipse":
                fixed.append(shift([s], 0, 24 - y0)[0])
            elif y1 > 24 + 2:
                fixed.append(mapxy([s], lambda x, y, y0=y0, y1=y1: (x, 24 + (y - y0) * (y1 - 24) / (y1 - y0)))[0])
        return fixed
    deco, nose, top = below_status_row(deco), below_status_row(nose), below_status_row(top)
    # face scales of the polished sheet (bolder features): the same tables the sheet uses
    ek, mk = parts.EYE_SCALE.get(spec["eyes"], 1.0), parts.MOUTH_SCALE.get(spec["mouth"], 1.0)
    if ek != 1.0:
        eyes = mapxy(eyes, lambda x, y: (160 + (x - 160) * ek, 112 + (y - 112) * ek), ek)
    if mk != 1.0:
        mouth = mapxy(mouth, lambda x, y: (160 + (x - 160) * mk, 195 + (y - 195) * mk), mk)
    mouth_in = cmap.get(hex6(P["mouthin"])[0], 8)
    pal = dict(DEFAULTS)
    pal[0] = pal[1] = pal[2] = bg
    for c, sl in cmap.items():
        pal[sl] = c
    return dict(id=spec["id"], name=spec["name"], palette=[pal[i] for i in range(17)], deco=deco, nose=nose, top=top, eyes=fit_poses(eye_poses(eyes, brows)),
                mouth=mouth_poses(mouth, mouth_in), neutral_eyes=eyes + brows, neutral_mouth=mouth)


def top_row_violations(face):
    """Shapes of the static look that reach into the status row (the upper 24 pixels)."""
    return [s for s in face["deco"] + face["nose"] + face["top"] if bbox([s])[1] < 24 and s.get("fill") != 0]


# ---------------------------------------------------------------- the pack


def build_pack(pack):
    info = specs.PACKS[pack]
    faces = [build_face(sp) for sp in info["faces"]]
    kit = X.build_kit()
    blobs = []
    head_shapes = [{"k": "rbox", "x": 0, "y": 0, "w": 320, "h": 240, "r": 0, "fill": 0},
                   {"k": "rbox", "x": 0, "y": 206, "w": 320, "h": 34, "r": 0, "fill": 2, "op": 50}]
    blobs.append((PK.SHELF_NUM["head"], 1, PK.encode_part("head", [head_shapes] * 5)))
    props = [kit["props"][st] for st in K.POSE_MODES["props"]]
    blobs.append((PK.PROPS_SHELF, 1, PK.encode_part("props", props)))
    for i, f in enumerate(faces, 1):
        for shelf, key in (("cheeks", "deco"), ("nose", "nose"), ("top", "top")):
            if f[key]:   # a face without that feature has no part on the shelf (id 0)
                blobs.append((PK.SHELF_NUM[shelf], i, PK.encode_part(shelf, [f[key]] * 5)))
        blobs.append((PK.SHELF_NUM["eyes"], i, PK.encode_part("eyes", f["eyes"])))
        blobs.append((PK.SHELF_NUM["mouth"], i, PK.encode_part("mouth", f["mouth"])))
    n = len(blobs)
    start = 12 + 8 * n
    total = start + sum(len(b) for _s, _i, b in blobs)
    if total > 65535:
        raise ValueError("the pack is %d bytes and the asset kind holds 65,535." % total)
    index, body = b"", b""
    for shelf, pid, blob in blobs:
        index += struct.pack("<BBHHBB", shelf, pid, start + len(body), len(blob), 0, 0)
        body += blob
    return b"MPK2" + bytes([2, n, PACK_VERSION, 0]) + struct.pack("<I", total) + index + body, faces


def ids_for(i, face, level=3):
    """The 14 shelf ids of face number i (1-based) at a detail level, as in the Classic kit: L0 eyes and mouth, L1 adds the nose,
    L2 adds the marks on the face (freckles, scar, mustache), L3 adds what sits on the head. The face's own recipe is the full look (L3)."""
    ids = [0] * 14
    ids[PK.SHELF_NUM["eyes"]] = i
    ids[PK.SHELF_NUM["mouth"]] = i
    ids[PK.SHELF_NUM["head"]] = 1
    ids[PK.PROPS_SHELF] = 1
    for shelf, key, need in (("nose", "nose", 1), ("cheeks", "deco", 2), ("top", "top", 3)):
        if level >= need and face[key]:
            ids[PK.SHELF_NUM[shelf]] = i
    return ids


def build_recipes(pack, faces):
    def pal565(f):
        return [PK.rgb565(c) for c in f["palette"]]
    recipes, ladder = [], []
    for i, f in enumerate(faces, 1):
        recipes.append({"ids": ids_for(i, f), "kind": "character", "name": f["id"], "palette": f["id"], "palette565": pal565(f)})
        for level in (0, 1, 2, 3):
            ladder.append({"character": f["id"], "ids": ids_for(i, f, level), "kind": "ladder", "level": level, "name": "%s-L%d" % (f["id"], level),
                           "palette": f["id"], "palette565": pal565(f)})
    return {"recipes": recipes, "calm": [], "ladder": ladder, "palettes": {f["id"]: pal565(f) for f in faces}}


# ---------------------------------------------------------------- preview


def svg_of(shs, pal):
    out = []
    col = lambda s: pal[s]

    def fo(s, key):
        v = s.get(key)
        return "none" if v is None else col(v)
    for s in shs:
        op = ' opacity="%g"' % (s.get("op", 100) / 100.0)
        k = s["k"]
        stroke = ' stroke="%s" stroke-width="%g" stroke-linecap="round" stroke-linejoin="round"' % (fo(s, "sc"), s.get("sw", 1)) if s.get("sc") is not None else ""
        if k == "ellipse":
            out.append('<ellipse cx="%g" cy="%g" rx="%g" ry="%g" fill="%s"%s%s/>' % (s["cx"], s["cy"], s["rx"], s["ry"], fo(s, "fill"), stroke, op))
        elif k == "rbox":
            out.append('<rect x="%g" y="%g" width="%g" height="%g" rx="%g" fill="%s"%s%s/>' % (s["x"], s["y"], s["w"], s["h"], s["r"], fo(s, "fill"), stroke, op))
        elif k == "line":
            out.append('<line x1="%g" y1="%g" x2="%g" y2="%g" stroke="%s" stroke-width="%g" stroke-linecap="round"%s/>' % (s["x1"], s["y1"], s["x2"], s["y2"], col(s["c"]), s["w"], op))
        elif k == "polygon":
            out.append('<polygon points="%s" fill="%s"%s%s/>' % (" ".join("%g,%g" % tuple(p) for p in s["pts"]), fo(s, "fill"), stroke, op))
        elif k == "qpath":
            d = "M%g %g" % (s["x0"], s["y0"]) + "".join("Q%g %g %g %g" % tuple(g) for g in s["segs"]) + ("Z" if s.get("closed") else "")
            out.append('<path d="%s" fill="%s"%s%s/>' % (d, fo(s, "fill"), stroke, op))
    return "".join(out)


def states_html(pack, faces):
    rows = []
    cols = [("neutral", 0, 0), ("happy", 1, 1), ("thinking", 2, 2), ("surprised", 3, 3), ("sleepy", 4, 4), ("closed", 5, 0), ("angry", 13, 5), ("heart", 15, 1),
            ("small", 0, 12), ("mid", 0, 6), ("wide", 0, 13), ("round", 0, 14)]
    for f in faces:
        cells = []
        for label, ei, mi in cols:
            body = svg_of([{"k": "rbox", "x": 0, "y": 0, "w": 320, "h": 240, "r": 0, "fill": 0}] + f["deco"] + f["nose"] + f["top"] + f["eyes"][ei] + f["mouth"][mi], f["palette"])
            cells.append('<figure><svg viewBox="0 0 320 240">%s<rect width="320" height="24" fill="#0000001a"/></svg><figcaption>%s</figcaption></figure>' % (body, label))
        rows.append('<section><h2>%s</h2><div class="r">%s</div></section>' % (f["name"], "".join(cells)))
    return ("<!doctype html><html lang=\"en\"><head><meta charset=\"utf-8\"><title>%s pack, states and speaking levels</title><style>"
            "body{margin:0;padding:20px;background:#f4f1ea;font:14px system-ui,sans-serif;color:#1d1626}h1{margin:0 0 10px}h2{margin:14px 0 4px;font-size:16px}"
            ".r{display:grid;grid-template-columns:repeat(6,1fr);gap:8px}figure{margin:0}svg{display:block;width:100%%;height:auto;border-radius:8px}"
            "figcaption{font-size:11px;color:#5b5568;text-align:center}</style></head><body><h1>%s pack as the robot composes it: five states, closed, angry, heart and four speaking levels</h1>%s</body></html>\n"
            % (pack.title(), pack.title(), "".join(rows)))


# ---------------------------------------------------------------- entry points


def paths(name, root=None):
    """Where a pack's files go: the repo, or a throwaway tree (root) that mirrors it."""
    base = pathlib.Path(root) if root else ROOT
    return {"pack": base / "host" / "maipai_body" / "face_packs" / ("%s.mpk2" % name),
            "recipes": base / "host" / "maipai_body" / ("face_kit_recipes_%s.json" % name),
            "html": base / "docs" / "dev" / ("face-pack-%s-states.html" % name),
            "tabs": base / "host" / "maipai_body" / "face_tabs.json",
            "versions": base / "docs" / "design" / "kit-pack-versions.json"}


def tabs_text(root, tab, face_ids):
    """face_tabs.json with the faces of one tab set (the file is copied from the repo into a throwaway tree first)."""
    src = paths(tab, root)["tabs"]
    data = json.loads((src if src.exists() else ROOT / "host" / "maipai_body" / "face_tabs.json").read_text())
    for entry in data["tabs"]:
        if entry["id"] == tab:
            entry["faces"] = list(face_ids)
            break
    else:   # a test-only tab (--as) in a throwaway tree
        data["tabs"].append({"id": tab, "label": tab.title(), "pack": tab, "faces": list(face_ids)})
    return json.dumps(data, indent=2) + "\n"


def versions_text(root, tab, data):
    src = paths(tab, root)["versions"]
    reg = json.loads((src if src.exists() else ROOT / "docs" / "design" / "kit-pack-versions.json").read_text())
    reg.setdefault("packs", {})[tab] = {"version": PACK_VERSION, "sha256": hashlib.sha256(data).hexdigest()}
    return json.dumps(reg, indent=2) + "\n"


USAGE = ("usage: face-kit-pack.py --pack <tab> [--check | --dry-run | --out-dir DIR] [--as NAME]\n"
         "  <tab> is one of: %s (icons is built by its own art code)\n"
         "  --dry-run  print the size and the ladder counts only, write nothing\n"
         "  --out-dir  write everything under DIR (a tree mirroring the repo) instead of the repo; --as NAME writes it under another tab name")


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    tab = next((a for a in argv if not a.startswith("--") and (argv.index(a) == 0 or argv[argv.index(a) - 1] not in ("--out-dir", "--as"))), None)
    if tab not in specs.PACKS:
        print(USAGE % ", ".join(specs.PACKS))
        return 2
    if PACK_VERSION > 14:
        print("The pack version %d is above 14, which the robot's software cannot read. Lower PACK_VERSION in scripts/face-kit-svg.py." % PACK_VERSION)
        return 1
    arg = lambda name: argv[argv.index(name) + 1] if name in argv else None
    root, name = arg("--out-dir"), arg("--as") or tab
    try:
        data, faces = build_pack(tab)
    except ValueError as error:
        print("The %s pack cannot be built: %s Remove a face or simplify its eyes or mouth, then run again." % (tab, error))
        return 1
    recipes = json.dumps(build_recipes(tab, faces), separators=(",", ":"), sort_keys=True) + "\n"
    if "--dry-run" in argv:
        levels = {len({e["level"] for e in json.loads(recipes)["ladder"] if e["character"] == f["id"]}) for f in faces}
        print("%s: %d faces, %d of 65535 bytes, version %d, ladder levels per face %s (dry run, nothing written)" % (tab, len(faces), len(data), PACK_VERSION, sorted(levels)))
        return 0
    out = paths(name, root)
    want = {"pack": data, "recipes": recipes.encode(), "html": states_html(name, faces).encode(),
            "tabs": tabs_text(root, name, [f["id"] for f in faces]).encode(), "versions": versions_text(root, name, data).encode()}
    bad = 0
    for key, body in want.items():
        pth = out[key]
        if "--check" in argv:
            if not pth.exists() or pth.read_bytes() != body:
                print("out of date:", pth.relative_to(root or ROOT))
                bad += 1
        else:
            pth.parent.mkdir(parents=True, exist_ok=True)
            pth.write_bytes(body)
            print("wrote %s (%d bytes)" % (pth.relative_to(root or ROOT), len(body)))
    if "--check" not in argv:
        thumbs = [sys.executable, str(ROOT / "scripts" / "gen-face-thumbs.py"), "--only-pack", name]
        if root:
            thumbs += ["--root", str(root)]
        subprocess.run(thumbs, check=True)
    for f in faces:
        if top_row_violations(f):
            print("status row: %s has shapes above y=24" % f["id"])
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
