#!/usr/bin/env python3
"""Drawing code for the Icons face pack: twelve original flat faces split into the kit's shelves.

Imports the kit drawing module (scripts/face-kit-art.py, as K) and the exporter (scripts/face-kit-export.py, as X) and adds parts of its
own; nothing in those files is edited. Every part is drawn in palette slots (the exporter's sentinel colors), so one part serves
every face that uses it and the face's own 17-color palette gives the colors.

Approved look: docs/dev/face-pack-icons-sheet.html (scripts/face-pack-sheet.py). Pose rules are the kit's (K.POSE_MODES): eyes 16
poses, brows 10, mouth 16, props 16, every other shelf 5. The head shelf holds one flat plate (id 1), so the robot does not shrink the
face (the head scale applies only when the head id is above 1).

  python3 scripts/face-kit-icons-art.py        prints the part counts and the size of the Icons pack
"""
import importlib.util
import math
import pathlib
import re

ROOT = pathlib.Path(__file__).resolve().parent.parent
_spec = importlib.util.spec_from_file_location("face_kit_export", ROOT / "scripts" / "face-kit-export.py")
X = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(X)
K = X.K
SLOTS = X.SLOTS
SENT = X.SENT
SENT_PAL = X.SENT_PAL

SHELF_ORDER = ["eyes", "brows", "mouth", "nose", "top", "glasses", "cheeks", "hat", "facial", "ears", "neck", "phones", "head"]
COMPOSE = ["ears", "top", "cheeks", "eyes", "glasses", "brows", "nose", "facial", "mouth", "hat", "neck"]
INK = "pupil"


# ---------------------------------------------------------------- palettes (17 slots each)
def blend(a, b, t):
    """a over b at opacity t, as a flat hex color (the pack avoids semi-transparent cheeks)."""
    return K.mix(b, a, t)


def palette(**kw):
    base = dict(bg="#888888", back="#101018", shade="#666666", white="#ffffff", iris="#3a2a1f", pupil="#1d1626", spark="#ffffff", brow="#1d1626", mouth="#1d1626",
                tongue="#e0457b", teeth="#fffaf0", cheek="#ff8fa3", sig="#ffffff", sig2="#ff8fa3", nose="#555555", glass="#444444", circ="#cccccc")
    base.update(kw)
    return base


PALETTES = {
    "cracked-bot": palette(bg="#b9bac4", back="#2b2c34", shade="#8e8f9b", iris="#5a3a22", cheek=blend("#ff9fb0", "#b9bac4", 0.7), sig="#ffffff", sig2="#d5141a", nose="#5a0508",
                           tongue="#c2185b", glass="#8e8f9b", circ="#ffc9c9"),
    "gold-droid": palette(bg="#f3bf2f", back="#2a1c04", shade="#d3a21c", iris="#d3a21c", brow="#8a600a", mouth="#6b4504", cheek=blend("#ff9a8a", "#f3bf2f", 0.7), tongue="#c2185b",
                          sig="#ffffff", sig2="#8a600a", nose="#8a600a", glass="#a5760d", circ="#d3a21c"),
    "sky-cutie": palette(bg="#e8e9f7", back="#1b2a55", shade="#c9cbe8", white="#ffffff", iris="#2f7ee0", pupil="#102a63", brow="#1f56b0", mouth="#1b3f8f", cheek="#ff9fb8",
                         tongue="#e0457b", sig="#1f56b0", sig2="#2f7ee0", glass="#1b3f8f", circ="#bfe0ff", nose="#c9cbe8"),
    "night-glare": palette(bg="#4a4955", back="#0d0d10", shade="#33323b", white="#ffb3b3", iris="#c9162b", pupil="#0d0d10", spark="#ffb3b3", brow="#050507", mouth="#050507",
                           cheek=blend("#9a4a58", "#4a4955", 0.8), tongue="#ff6a7a", teeth="#ffffff", sig="#ffffff", sig2="#c9162b", nose="#2a0509", glass="#33323b", circ="#ffb3b3"),
    "wise-elder": palette(bg="#9db36f", back="#2e3a14", shade="#6f8446", white="#f4f6e6", iris="#5c6330", pupil="#1d1626", brow="#4a5822", mouth="#3a4720", cheek=blend("#ff8fa3", "#9db36f", 0.85),
                          tongue="#d94a74", sig="#fbfbe8", sig2="#6f8446", nose="#6f8446", glass="#4a5822", circ="#d3e0a9"),
    "spark-cheeks": palette(bg="#ffe44d", back="#3a2a00", shade="#e0c030", iris="#7a5a1a", pupil="#2a1608", brow="#6b4a00", mouth="#2a1608", tongue="#e0457b",
                            cheek="#ef4136", sig="#2a1608", sig2="#ef4136", nose="#e0c030", glass="#e0c030", circ="#ff8fa3"),
    "star-eyes": palette(bg="#ffb4cc", back="#4a1030", shade="#e890ac", white="#ffffff", iris="#3d6fe8", pupil="#2a1530", brow="#7a2a4a", mouth="#7a2a4a", cheek=blend("#ff7fa0", "#ffb4cc", 0.8),
                         tongue="#e0457b", sig="#7a2a4a", sig2="#3d6fe8", nose="#e890ac", glass="#1b3a9a", circ="#bfe0ff"),
    "handlebar": palette(bg="#ffcba4", back="#3a1c08", shade="#f3a98a", white="#ffffff", iris="#2a76d2", pupil="#1d1626", brow="#4a2a12", mouth="#1d1626", cheek=blend("#ff9a8a", "#ffcba4", 0.7),
                         tongue="#e0457b", sig="#4a2a12", sig2="#4a2a12", nose="#f3a98a", glass="#2c180a", circ="#ffe0c8"),
    "swamp-pal": palette(bg="#b4c838", back="#2a3208", shade="#76901f", white="#ffffff", iris="#4a2e18", pupil="#1d1626", brow="#46581a", mouth="#46581a", cheek=blend("#ff9a8a", "#b4c838", 0.7),
                         tongue="#e0457b", sig="#46581a", sig2="#46581a", nose="#a4ba2e", glass="#76901f", circ="#d6e46c"),
    "moon-alien": palette(bg="#74b1e8", back="#0f1e3d", shade="#4f8fc8", white="#a9d4f5", iris="#4f78c8", pupil="#0f1e3d", brow="#1d3a7a", mouth="#1d3a7a", cheek=blend("#ff8fa3", "#74b1e8", 0.85),
                          tongue="#e0457b", sig="#ffffff", sig2="#1d3a7a", nose="#1d3a7a", glass="#4f8fc8", circ="#bfe0ff"),
    "ember-newt": palette(bg="#f79b3d", back="#3a1c04", shade="#d9802a", white="#ffffff", iris="#7a3d0a", pupil="#1d1626", brow="#6a3408", mouth="#6a3408", cheek="#ffc2a0",
                          tongue="#c2185b", sig="#ffffff", sig2="#6a3408", nose="#d9802a", glass="#6a3408", circ="#ffe0c0"),
    "mask-hero": palette(bg="#b79de0", back="#241a3a", shade="#8c70c0", white="#ffffff", iris="#5a4a88", pupil="#1d1626", brow="#3c2c68", mouth="#1d1626", cheek=blend("#ffa0c0", "#b79de0", 0.8),
                         tongue="#e0457b", sig="#ffffff", sig2="#3c2c68", nose="#8c70c0", glass="#1c1824", circ="#ffffff"),
}


def check_palettes():
    """K.CONTRAST_RULES against every Icons palette: returns the list of problems."""
    out = []
    for name, p in PALETTES.items():
        for a, b, m in K.CONTRAST_RULES:
            bb = p["bg"] if b == "head" else p[b]
            if K.contrast(p[a], bb) < m:
                out.append("%s: %s on %s is %.2f, needs %.1f" % (name, a, b, K.contrast(p[a], bb), m))
    return out


# ---------------------------------------------------------------- helpers
def S(slot):
    return SENT[slot]


def sp(c):
    """The slot palette of a context (sentinel colors)."""
    return c.p


def gz(g, rx, ry):
    """A gaze offset limited so the pupil stays inside the eye."""
    return (max(-0.38 * rx, min(0.38 * rx, g[0] * 0.7)), max(-0.38 * ry, min(0.38 * ry, g[1] * 0.7)))


def stroke(color, w):
    return ' stroke="%s" stroke-width="%s"' % (color, K.f(w))


def heart(p, cx, cy, r):
    x, y = cx, cy
    k = r / 11.0
    return K.path("M %s %s C %s %s %s %s %s %s C %s %s %s %s %s %s Z" % (
        K.f(x), K.f(y + 11 * k), K.f(x - 12 * k), K.f(y), K.f(x - 11 * k), K.f(y - 8 * k), K.f(x), K.f(y - 2 * k),
        K.f(x + 11 * k), K.f(y - 8 * k), K.f(x + 12 * k), K.f(y), K.f(x), K.f(y + 11 * k)), fill=p["tongue"])


# ---------------------------------------------------------------- eyes
# Each draw function returns (elements, half width, half height) of one eye at scale s with the gaze offset g already limited.
def d_iris(rx, ry, ow=3, pr=0.62, pp=0.34, dy0=0, rot=0, base=(0, 0)):
    def draw(c, cx, cy, s, g, side):
        p = c.p
        w, h = rx * s, ry * s
        gx, gy = gz(g, w, h)
        gx, gy = gx + base[0] * s, gy + base[1] * s
        tr = ' transform="rotate(%s %s %s)"' % (K.f(rot * side), K.f(cx), K.f(cy)) if rot else ""
        els = [K.ell(cx, cy, w, h, p["white"], stroke(p["pupil"], ow) + tr)]
        els.append(K.ell(cx + gx, cy + dy0 * s + gy, w * pr, h * pr, p["iris"]))
        els.append(K.ell(cx + gx, cy + dy0 * s + gy, w * pp, h * pp, p["pupil"]))
        els.append(K.ell(cx + gx - w * 0.2, cy + dy0 * s + gy - h * 0.22, w * 0.16, h * 0.16, p["spark"]))
        return els, w + ow, h + ow
    return draw


def d_cracked(c, cx, cy, s, g, side):
    if side < 0:
        return d_iris(25, 28)(c, cx, cy, s, g, side)
    p = c.p
    w, h = 28 * s, 30 * s
    gx, gy = gz(g, w, h)
    els = [K.ell(cx, cy, w, h, p["white"], stroke(p["pupil"], 3)), K.ell(cx + gx, cy + gy, 22 * s, 24 * s, p["sig2"]), K.ell(cx + gx, cy + gy, 9 * s, 10 * s, p["nose"]),
           K.disc(cx + gx - 7 * s, cy + gy - 8 * s, 5 * s, p["circ"])]
    return els, w + 3, h + 3


def d_goggle(c, cx, cy, s, g, side):
    p = c.p
    r = 40 * s
    gx, gy = gz(g, 17 * s, 17 * s)
    els = [K.disc(cx, cy, r, p["iris"], stroke(p["glass"], 4))]
    for i in (-20, 0, 20):
        els.append(K.line(cx + i * s, cy - 33 * s, cx + i * s, cy + 33 * s, p["glass"], 3))
    els += [K.disc(cx + gx, cy + gy, 17 * s, p["white"], ' opacity="0.9"'), K.disc(cx + gx, cy + gy, 11 * s, p["pupil"]), K.disc(cx + gx - 3 * s, cy + gy - 4 * s, 4 * s, p["spark"])]
    return els, r + 2, r + 2


def d_sky(c, cx, cy, s, g, side):
    p = c.p
    gx, gy = gz(g, 28 * s, 32 * s)
    els = [K.ell(cx, cy, 34 * s, 38 * s, p["glass"]), K.ell(cx, cy, 28 * s, 32 * s, p["iris"]), K.ell(cx + gx, cy + 10 * s + gy, 17 * s, 18 * s, p["pupil"]),
           K.disc(cx - 8 * s + gx, cy - 14 * s + gy, 8 * s, p["white"]), K.disc(cx + 9 * s + gx, cy + 18 * s + gy, 4 * s, p["circ"])]
    return els, 34 * s, 38 * s


def d_night(c, cx, cy, s, g, side):
    p = c.p
    gx, gy = gz(g, 30 * s, 30 * s)
    r = 30 * s
    els = [K.disc(cx, cy, r, p["iris"], stroke(p["pupil"], 3)), K.ell(cx + gx, cy + gy, 15 * s, 16 * s, p["nose"]), K.disc(cx + gx - 6 * side * s, cy + gy - 8 * s, 5 * s, p["spark"])]
    return els, r + 3, r + 3


def d_dot(c, cx, cy, s, g, side):
    p = c.p
    gx, gy = gz(g, 22 * s, 24 * s)
    els = [K.ell(cx + gx * 0.6, cy + gy * 0.6, 22 * s, 24 * s, p["pupil"]), K.disc(cx + gx * 0.6 - 6 * s, cy + gy * 0.6 - 8 * s, 7 * s, p["spark"])]
    return els, 22 * s, 24 * s


def d_star(c, cx, cy, s, g, side):
    p = c.p
    gx, gy = gz(g, 15 * s, 30 * s)
    gx, gy = gx * 0.5, gy * 0.5
    els = [K.ell(cx, cy, 22 * s, 40 * s, p["glass"], stroke(p["pupil"], 4)), K.ell(cx + gx, cy + 8 * s + gy, 15 * s, 30 * s, p["iris"]),
           K.star(cx + gx, cy - 12 * s + gy, 16 * s, p["white"]), K.disc(cx + 6 * s + gx, cy + 28 * s + gy, 4 * s, p["circ"])]
    return els, 22 * s + 4, 40 * s + 4


def d_newt(c, cx, cy, s, g, side):
    p = c.p
    w, h = 34 * s, 38 * s
    gx, gy = gz(g, 16 * s, 18 * s)
    bx = 10 if side < 0 else 8
    px, py = cx + (bx * s) + gx, cy - 6 * s + gy
    els = [K.ell(cx, cy, w, h, p["white"], stroke(p["pupil"], 3)), K.ell(px, py, 16 * s, 18 * s, p["pupil"]), K.disc(px - 5 * s, py - 8 * s, 5 * s, p["spark"])]
    return els, w + 3, h + 3


def d_moon(c, cx, cy, s, g, side):
    p = c.p
    gx, gy = gz(g, 28 * s, 36 * s)
    gx, gy = gx * 0.5, gy * 0.5
    rot = ' transform="rotate(%s %s %s)"' % (K.f(8 * side), K.f(cx + gx), K.f(cy + 2 * s + gy))
    els = [K.ell(cx, cy, 38 * s, 46 * s, p["white"]), K.ell(cx + gx, cy + 2 * s + gy, 28 * s, 36 * s, p["pupil"], rot),
           K.ell(cx - 10 * s + gx, cy - 14 * s + gy, 9 * s, 11 * s, p["spark"]), K.disc(cx + 8 * s + gx, cy + 18 * s + gy, 4 * s, p["circ"])]
    return els, 38 * s, 46 * s


def d_mask(c, cx, cy, s, g, side):
    p = c.p
    w, h = 30 * s, 22 * s
    gx, gy = gz(g, 11 * s, 13 * s)
    rot = ' transform="rotate(%s %s %s)"' % (K.f(10 * side), K.f(cx), K.f(cy))
    els = [K.ell(cx, cy, w, h, p["white"], rot), K.ell(cx + 6 * side * s + gx, cy + 2 * s + gy, 11 * s, 13 * s, p["pupil"]), K.disc(cx + 2 * side * s + gx, cy - 4 * s + gy, 4 * s, p["spark"])]
    return els, w, h


EYE_SPECS = {
    "cracked": ([(100, 112, -1), (224, 112, 1)], d_cracked, "bg"),
    "goggle": ([(100, 112, -1), (220, 112, 1)], d_goggle, "bg"),
    "sky": ([(100, 112, -1), (220, 112, 1)], d_sky, "bg"),
    "night": ([(98, 120, -1), (222, 120, 1)], d_night, "bg"),
    "elder": ([(98, 126, -1), (222, 126, 1)], d_iris(30, 30, dy0=2, pr=0.67, pp=0.34), "bg"),
    "dot": ([(98, 112, -1), (222, 112, 1)], d_dot, "bg"),
    "star": ([(100, 112, -1), (220, 112, 1)], d_star, "bg"),
    "blue": ([(100, 106, -1), (220, 106, 1)], d_iris(26, 30), "bg"),
    "brown": ([(100, 108, -1), (220, 108, 1)], d_iris(26, 28), "bg"),
    "moon": ([(98, 112, -1), (222, 112, 1)], d_moon, "bg"),
    "newt": ([(100, 118, -1), (220, 118, 1)], d_newt, "bg"),
    "mask": ([(100, 108, -1), (220, 108, 1)], d_mask, "glass"),
}

# mode -> (scale, gaze, lid (outer, inner) or None, kind)
EYE_POSE = {
    "neutral": (1.0, (0, 0), None, "open"), "happy": (1.03, (0, -2), None, "open"), "thinking": (0.95, (9, -9), None, "open"),
    "surprised": (1.15, (0, 2), None, "open"), "sleepy": (0.95, (0, 6), (0.62, 0.62), "open"), "closed": (1.0, (0, 0), None, "closed"),
    "wide": (1.15, (0, 2), None, "open"), "worried": (0.95, (0, 6), (0.15, 0.15), "open"), "half_lid": (1.0, (0, 0), (0.5, 0.5), "open"),
    "angry_lid": (1.0, (0, 0), (0.2, 0.55), "open"), "droop": (0.95, (0, 6), (0.55, 0.1), "open"), "heart": (1.0, (0, 0), None, "heart"),
}


def eyes_part(name):
    pos, draw, lid_slot = EYE_SPECS[name]

    def fn(c):
        mode = c.name if c.name in EYE_POSE else "neutral"
        s, g, lid, kind = EYE_POSE[mode]
        p = c.p
        out = []
        for cx, cy, side in pos:
            if kind == "closed":
                out.append(K.path("M %s %s Q %s %s %s %s" % (K.f(cx - 24), K.f(cy), K.f(cx), K.f(cy + 14), K.f(cx + 24), K.f(cy)), stroke=p["white"] if lid_slot != "bg" else p["pupil"], sw=5))
                continue
            if kind == "heart":
                out.append(heart(p, cx, cy, 26))
                continue
            els, hw, hh = draw(c, cx, cy, s, g, side)
            out += els
            if lid:
                outer, inner = lid
                left, right = (outer, inner) if side < 0 else (inner, outer)
                top = cy - hh - 4
                yl, yr = cy - hh + left * 2 * hh, cy - hh + right * 2 * hh
                x0, x1 = cx - hw - 3, cx + hw + 3
                out.append(K.poly([(x0, top), (x1, top), (x1, yr), (x0, yl)], p[lid_slot]))
                out.append(K.line(x0 + 3, yl, x1 - 3, yr, p["pupil"], 4))
        return out
    return fn


# ---------------------------------------------------------------- brows
BROW_D = {
    "neutral": (0, 0, 0, 0), "happy": (-6, -6, -6, -6), "thinking": (-14, -14, 4, 4), "surprised": (-16, -16, -16, -16), "sleepy": (4, 4, 4, 4),
    "half_raise": (-8, -8, -8, -8), "angry": (-4, 12, -4, 12), "sad": (4, -10, 4, -10), "confused": (-10, -10, 6, 6), "smug": (-14, -14, 2, 2),
}
# face -> (kind, left (outer, inner), right (outer, inner), width, color slot, arch)
BROW_SPECS = {
    "cracked-bot": ("line", ((62, 82), (132, 100)), ((262, 66), (190, 86)), 9, "brow", 0),
    "gold-droid": ("arc", ((66, 52), (134, 48)), ((254, 52), (186, 48)), 6, "brow", 10),
    "sky-cutie": ("arc", ((62, 58), (130, 48)), ((258, 58), (190, 48)), 6, "brow", 10),
    "night-glare": ("slab", ((55, 75), (134, 99)), ((265, 75), (186, 99)), 18, "brow", 0),
    "wise-elder": ("arc", ((70, 100), (128, 102)), ((250, 100), (192, 102)), 4, "shade", 12),
    "spark-cheeks": ("arc", ((66, 58), (128, 52)), ((254, 58), (192, 52)), 6, "brow", 10),
    "star-eyes": ("arc", ((68, 56), (132, 52)), ((252, 56), (188, 52)), 5, "brow", 10),
    "handlebar": ("arc", ((60, 50), (134, 44)), ((260, 50), (186, 44)), 11, "brow", 10),
    "swamp-pal": ("arc", ((66, 56), (130, 48)), ((254, 56), (190, 48)), 9, "brow", 10),
    "ember-newt": ("arc", ((62, 62), (132, 54)), ((258, 62), (188, 54)), 6, "brow", 10),
    "mask-hero": ("arc", ((58, 54), (132, 62)), ((262, 54), (188, 62)), 6, "brow", 10),
}


def brows_part(face):
    kind, left, right, w, slot, arch = BROW_SPECS[face]

    def fn(c):
        d = BROW_D.get(c.name, BROW_D["neutral"])
        p = c.p
        out = []
        for side, ((ox, oy), (ix, iy)), dO, dI in ((-1, left, d[0], d[1]), (1, right, d[2], d[3])):
            oy2, iy2 = oy + dO, iy + dI
            if kind == "slab":
                h = w / 2.0
                out.append(K.poly([(ox, oy2 - h), (ix, iy2 - h), (ix, iy2 + h), (ox, oy2 + h)], p[slot]))
                continue
            (x1, y1), (x2, y2) = ((ox, oy2), (ix, iy2)) if side < 0 else ((ix, iy2), (ox, oy2))
            if kind == "line":
                out.append(K.line(x1, y1, x2, y2, p[slot], w))
            else:
                out.append(K.path("M %s %s Q %s %s %s %s" % (K.f(x1), K.f(y1), K.f((x1 + x2) / 2), K.f(min(y1, y2) - arch), K.f(x2), K.f(y2)), stroke=p[slot], sw=w))
        return out
    return fn


# ---------------------------------------------------------------- mouths
def _q(x0, y0, cx, cy, x1, y1, extra=""):
    return "M %s %s Q %s %s %s %s%s" % (K.f(x0), K.f(y0), K.f(cx), K.f(cy), K.f(x1), K.f(y1), extra)


def m_line(y, w, depth, sw, ink="mouth"):
    return lambda p: [K.path(_q(160 - w / 2.0, y, 160, y + depth, 160 + w / 2.0, y), stroke=p[ink], sw=sw)]


def m_lens(x0, y0, cy, x1, y1, ink, sw, closed=False):
    """A filled mouth (the open-mouth color) outlined in the face's ink; closed adds the straight top edge."""
    return lambda p: [K.path(_q(x0, y0, 160, cy, x1, y1, " Z" if closed else ""), fill=p["tongue"], stroke=p[ink], sw=sw)]


# face -> dict(y, w, ink, neutral=fn(p)->els, happy=fn(p)->els)
MOUTH_SPECS = {
    "cracked-bot": dict(y=190, w=40, neutral=m_line(190, 40, 18, 5), happy=lambda p: [K.path(_q(120, 186, 160, 224, 200, 186, " Q 160 194 120 186 Z"), fill=p["tongue"], stroke=p["mouth"], sw=3),
                                                                                       K.ell(160, 207, 15, 8, p["cheek"])]),
    "gold-droid": dict(y=188, w=36, neutral=m_line(188, 36, 18, 5), happy=lambda p: [K.path(_q(124, 184, 160, 222, 196, 184, " Q 160 192 124 184 Z"), fill=p["tongue"], stroke=p["mouth"], sw=3),
                                                                                       K.ell(160, 205, 15, 8, p["cheek"])]),
    "sky-cutie": dict(y=186, w=32, neutral=m_lens(144, 186, 214, 176, 186, "glass", 4), happy=lambda p: [
        K.path(_q(138, 180, 160, 232, 182, 180, " Z"), fill=p["tongue"], stroke=p["glass"], sw=4), K.ell(160, 192, 12, 6, p["cheek"])]),
    "night-glare": dict(y=200, w=60, neutral=m_line(200, 60, -12, 5), happy=lambda p: [K.path(_q(128, 196, 160, 222, 192, 196), stroke=p["teeth"], sw=5)]),
    "wise-elder": dict(y=190, w=60, neutral=m_line(190, 60, 14, 5), happy=lambda p: [K.path(_q(120, 188, 160, 214, 200, 188), stroke=p["mouth"], sw=5)]),
    "spark-cheeks": dict(y=172, w=52, neutral=lambda p: [K.path(_q(134, 172, 160, 214, 186, 172, " Q 160 184 134 172 Z"), fill=p["tongue"], stroke=p["mouth"], sw=4)],
                         happy=lambda p: [K.path(_q(124, 172, 160, 238, 196, 172, " Z"), fill=p["tongue"], stroke=p["mouth"], sw=4), K.ell(160, 196, 14, 8, p["circ"])]),
    "star-eyes": dict(y=182, w=40, neutral=m_lens(140, 182, 214, 180, 182, "mouth", 4), happy=lambda p: [K.path(_q(132, 180, 160, 232, 188, 180, " Z"), fill=p["tongue"], stroke=p["mouth"], sw=4)]),
    "handlebar": dict(y=198, w=32, neutral=m_line(198, 32, 12, 4), happy=lambda p: [K.path(_q(136, 196, 160, 226, 184, 196, " Z"), fill=p["tongue"], stroke=p["mouth"], sw=3)]),
    "swamp-pal": dict(y=180, w=128, neutral=m_line(180, 128, 46, 6), happy=lambda p: [K.path(_q(90, 176, 160, 238, 230, 176, " Z"), fill=p["tongue"], stroke=p["mouth"], sw=4)]),
    "moon-alien": dict(y=184, w=48, neutral=m_lens(136, 184, 214, 184, 184, "mouth", 4), happy=lambda p: [K.path(_q(124, 182, 160, 236, 196, 182, " Z"), fill=p["tongue"], stroke=p["mouth"], sw=4)]),
    "ember-newt": dict(y=186, w=36, neutral=lambda p: [K.ell(160, 188, 8, 12, p["mouth"])], happy=lambda p: [K.path(_q(144, 184, 160, 214, 176, 184, " Z"), fill=p["tongue"], stroke=p["pupil"], sw=3)]),
    "mask-hero": dict(y=180, w=28, neutral=m_line(180, 28, 12, 4), happy=lambda p: [K.path(_q(132, 176, 160, 212, 188, 176, " Z"), fill=p["tongue"], stroke=p["pupil"], sw=3)]),
}


def mouth_part(face):
    spec = MOUTH_SPECS[face]
    y, w = spec["y"], spec["w"]
    w = max(w, 56)

    def fn(c):
        p, mode = c.p, c.name
        ink = p["mouth"]
        cx = 160
        if mode in ("neutral", "surprised_unused"):
            return spec["neutral"](p)
        if mode == "happy":
            return spec["happy"](p)
        if mode == "thinking":
            return [K.line(cx - 0.35 * w, y + 6, cx + 0.35 * w, y - 1, ink, 5)]
        if mode == "surprised" or mode == "round":
            r = 0.22 if mode == "round" else 0.2
            return [K.ell(cx, y + 14, max(8, r * w), max(11, 1.3 * r * w), ink)]
        if mode == "sleepy":
            return [K.path(_q(cx - 0.22 * w, y + 2, cx, y + 8, cx + 0.22 * w, y + 2), stroke=ink, sw=5)]
        if mode == "flat":
            return [K.line(cx - 0.4 * w, y + 5, cx + 0.4 * w, y + 5, ink, 5)]
        if mode == "speaking":
            return [K.path(_q(cx - 0.34 * w, y, cx, y + 0.9 * 36, cx + 0.34 * w, y, " Z"), fill=ink), K.ell(cx, y + 14, 0.18 * w, 5, p["tongue"])]
        if mode == "small":
            return [K.ell(cx, y + 8, max(6, 0.17 * w), 7, ink)]
        if mode == "wide":
            return [K.path(_q(cx - 0.55 * w, y - 2, cx, y + 40, cx + 0.55 * w, y - 2, " Z"), fill=ink), K.ell(cx, y + 17, 0.26 * w, 7, p["tongue"])]
        if mode == "frown":
            return [K.path(_q(cx - 0.4 * w, y + 12, cx, y - 8, cx + 0.4 * w, y + 12), stroke=ink, sw=5)]
        return spec["neutral"](p)
    return fn


# ---------------------------------------------------------------- other shelves
def mirror_path(d):
    """x to 320 - x on an absolute M/L/Q path."""
    toks = re.findall(r"[MLQZ]|-?[0-9.]+", d)
    out, i, cmd = [], 0, None
    while i < len(toks):
        if toks[i].isalpha():
            out.append(toks[i])
            cmd = toks[i]
            i += 1
            continue
        out.append(K.f(320 - float(toks[i])))
        out.append(toks[i + 1])
        i += 2
    return " ".join(out)


def p_blush(c):
    p = c.p
    return [K.ell(48, 168, 17, 10, p["cheek"]), K.ell(272, 168, 17, 10, p["cheek"])]


def p_round(c):
    p = c.p
    return [K.disc(52, 168, 26, p["sig2"]), K.disc(268, 168, 26, p["sig2"])]


def p_crack(c):
    p = c.p
    return [K.path("M 205 34 L 205 60 L 176 92 L 176 130 L 192 160", stroke=p["pupil"], sw=5), K.path("M 235 150 L 270 180 L 270 240", stroke=p["pupil"], sw=5)]


def p_wrinkles(c):
    p = c.p
    return [K.path("M 104 38 Q 160 22 216 38", stroke=p["shade"], sw=3), K.path("M 92 50 Q 160 34 228 50", stroke=p["shade"], sw=3), K.path("M 110 62 Q 160 48 210 62", stroke=p["shade"], sw=3)]


def p_tufts(c):
    p = c.p
    left = "M 30 86 Q 60 56 128 90 Q 80 78 30 100 Z"
    return [K.path(left, fill=p["circ"], stroke=p["shade"], sw=3), K.path(mirror_path(left), fill=p["circ"], stroke=p["shade"], sw=3)]


def p_ridges(c):
    p = c.p
    return [K.path("M 74 78 Q 96 44 126 76", stroke=p["shade"], sw=3), K.path("M 194 76 Q 224 44 246 78", stroke=p["shade"], sw=3)]


def p_mask(c):
    p = c.p
    left = "M 30 84 Q 60 62 120 80 Q 145 86 160 87 L 160 118 Q 140 142 106 142 Q 38 138 30 84 Z"
    return [K.path(left, fill=p["glass"]), K.path(mirror_path(left), fill=p["glass"])]


def p_nose_round(c):
    p = c.p
    return [K.ell(160, 150, 18, 12, p["nose"])]


def p_nose_swamp(c):
    p = c.p
    return [K.path("M 138 140 Q 160 126 182 140", stroke=p["shade"], sw=4), K.ell(160, 150, 26, 14, p["nose"], stroke(p["shade"], 4))]


def p_nose_moon(c):
    p = c.p
    return [K.ell(160, 152, 22, 15, p["nose"])]


def p_moustache(c):
    p = c.p
    return [K.path("M 160 170 Q 110 148 70 176 Q 104 204 160 184 Q 216 204 250 176 Q 210 148 160 170 Z", fill=p["brow"], stroke=p["glass"], sw=3)]


def p_flat_plate(c):
    return [K.rect(0, 0, 320, 240, c.p["bg"])]


# the parts each shelf holds in this pack (order sets the part ids; "none" is id 0 on every shelf but eyes and head, whose ids start at 1)
FACES = ["cracked-bot", "gold-droid", "sky-cutie", "night-glare", "wise-elder", "spark-cheeks", "star-eyes", "handlebar", "swamp-pal", "moon-alien", "ember-newt", "mask-hero"]
NAMES = {"cracked-bot": "Cracked Bot", "gold-droid": "Gold Droid", "sky-cutie": "Sky Cutie", "night-glare": "Night Glare", "wise-elder": "Wise Elder", "spark-cheeks": "Spark Cheeks",
         "star-eyes": "Star Eyes", "handlebar": "Handlebar", "swamp-pal": "Swamp Pal", "moon-alien": "Moon Alien", "ember-newt": "Ember Newt", "mask-hero": "Mask Hero"}

# face -> shelf -> part name (the full look, level 3)
LOOKS = {
    "cracked-bot": dict(eyes="cracked", brows="cracked-bot", mouth="cracked-bot", cheeks="blush", top="crack"),
    "gold-droid": dict(eyes="goggle", brows="gold-droid", mouth="gold-droid", cheeks="blush"),
    "sky-cutie": dict(eyes="sky", brows="sky-cutie", mouth="sky-cutie", cheeks="blush"),
    "night-glare": dict(eyes="night", brows="night-glare", mouth="night-glare", cheeks="blush"),
    "wise-elder": dict(eyes="elder", brows="wise-elder", mouth="wise-elder", cheeks="blush", top="wrinkles", ears="tufts"),
    "spark-cheeks": dict(eyes="dot", brows="spark-cheeks", mouth="spark-cheeks", cheeks="round"),
    "star-eyes": dict(eyes="star", brows="star-eyes", mouth="star-eyes", cheeks="blush"),
    "handlebar": dict(eyes="blue", brows="handlebar", mouth="handlebar", cheeks="blush", nose="round", facial="moustache"),
    "swamp-pal": dict(eyes="brown", brows="swamp-pal", mouth="swamp-pal", cheeks="blush", nose="swamp"),
    "moon-alien": dict(eyes="moon", mouth="moon-alien", cheeks="blush", nose="moon", top="ridges"),
    "ember-newt": dict(eyes="newt", brows="ember-newt", mouth="ember-newt", cheeks="blush"),
    "mask-hero": dict(eyes="mask", brows="mask-hero", mouth="mask-hero", cheeks="blush", top="mask"),
}
# which shelves each detail level adds (L0 is eyes, mouth and the plate)
LEVEL_SHELVES = [("eyes", "mouth"), ("brows",), ("cheeks", "nose"), ("top", "ears", "facial")]
LEVEL_OVERRIDE = {"mask-hero": [("eyes", "mouth", "top"), ("brows",), ("cheeks", "nose"), ("ears", "facial")]}


def level_look(face, level):
    keep = set()
    for stage in (LEVEL_OVERRIDE.get(face) or LEVEL_SHELVES)[:level + 1]:
        keep.update(stage)
    return {shelf: part for shelf, part in LOOKS[face].items() if shelf in keep}


def _unique(shelf):
    out = []
    for face in FACES:
        part = LOOKS[face].get(shelf)
        if part and part not in out:
            out.append(part)
    return out


SHELVES = {
    "eyes": _unique("eyes"),
    "brows": ["none"] + _unique("brows"),
    "mouth": _unique("mouth"),
    "nose": ["none"] + _unique("nose"),
    "top": ["none"] + _unique("top"),
    "glasses": ["none"],
    "cheeks": ["none"] + _unique("cheeks"),
    "hat": ["none"],
    "facial": ["none"] + _unique("facial"),
    "ears": ["none"] + _unique("ears"),
    "neck": ["none"],
    "phones": ["none"],
    "head": ["flat"],
}
PART_FN = {
    "eyes": {n: eyes_part(n) for n in SHELVES["eyes"]},
    "brows": {n: brows_part(n) for n in SHELVES["brows"] if n != "none"},
    "mouth": {n: mouth_part(n) for n in SHELVES["mouth"]},
    "nose": {"round": p_nose_round, "swamp": p_nose_swamp, "moon": p_nose_moon},
    "top": {"crack": p_crack, "wrinkles": p_wrinkles, "ridges": p_ridges, "mask": p_mask},
    "cheeks": {"blush": p_blush, "round": p_round},
    "facial": {"moustache": p_moustache},
    "ears": {"tufts": p_tufts},
    "head": {"flat": p_flat_plate},
}


def part_id(shelf, name):
    parts = SHELVES[shelf]
    i = parts.index(name)
    return i if "none" in parts and shelf != "head" else i + 1


# ---------------------------------------------------------------- the kit structure the pack builder reads
def part_els(shelf, name, mode):
    """The drawing of one part in one pose, in palette slots, moved clear of the banner row like every kit part."""
    c = K.Ctx(SENT_PAL, mode if mode in K.STATE else "neutral")
    c.name = mode
    els = PART_FN[shelf][name](c)
    return K._fit_banner(shelf, False, [K.quant(e) for e in els])


def props_els(mode, pal=None):
    """The mood marks (K.props) with the mark color taken from the face's own slot: white becomes `sig`."""
    pl = dict(SENT_PAL)
    pl["white"] = SENT["sig"]
    c = K.Ctx(pl, mode)
    return K._fit_banner("props", False, [K.quant(e) for e in K.props(c)])


def build_kit():
    kit = {"parts": {}, "props": {}}
    for shelf, names in SHELVES.items():
        kit["parts"][shelf] = {}
        for name in names:
            if name == "none":
                continue
            modes = K.POSE_MODES.get(shelf, K.STATES)
            per = {m: X.shapes_of(part_els(shelf, name, m)) for m in modes}
            base = per["neutral"]
            kit["parts"][shelf][name] = {"neutral": base, **{m: (None if per[m] == base else per[m]) for m in modes if m != "neutral"}}
    for m in K.POSE_MODES["props"]:
        kit["props"][m] = X.shapes_of(props_els(m))
    return kit


# ---------------------------------------------------------------- whole faces as SVG (preview only: the pack carries the shapes)
def hexed(el, pal):
    return re.sub(r"#0000([0-9a-f]{2})", lambda m: pal[SLOTS[int(m.group(1), 16) - 1]], el)


def face_svg(face, level, frame=None, poses=None, w=320, h=240):
    """The face at a detail level (0 to 3, or None for the full look) in a frame name or an explicit {shelf: pose index} map, as one SVG string."""
    look = LOOKS[face] if level is None else level_look(face, level)
    pal = PALETTES[face]
    if poses is None:
        poses = K.FRAME_POSES[frame or "neutral"]
    body = [K.rect(0, 0, 320, 240, pal["bg"])]
    layers = [(s, look[s]) for s in COMPOSE if s in look]

    def mode(shelf):
        n = poses.get(shelf, poses.get("other", 0))
        modes = K.POSE_MODES.get(shelf, K.STATES)
        return modes[n] if 0 <= n < len(modes) else "neutral"
    for shelf in ("ears", "top"):
        for s_, part in layers:
            if s_ == shelf:
                body += part_els(shelf, part, mode(shelf))
    body += props_els(mode("props"))
    for shelf in ("cheeks", "eyes", "glasses", "brows", "nose", "facial", "mouth"):
        for s_, part in layers:
            if s_ == shelf:
                body += part_els(shelf, part, mode(shelf))
    return '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 320 240" width="%d" height="%d">%s</svg>' % (w, h, hexed("".join(body), pal))


def emotion_svg(face, emotion, level=None, w=320, h=240):
    entry = K.EMOTIONS[emotion]
    return face_svg(face, level, poses={"eyes": entry["eyes"], "brows": entry["brows"], "mouth": entry["mouth"], "props": entry["props"]}, w=w, h=h)


if __name__ == "__main__":
    for line_ in check_palettes():
        print("contrast:", line_)
    print({s: len(v) for s, v in SHELVES.items()})
