#!/usr/bin/env python3
"""Render the sprite face from ONE parameter file and pack it for the unit (docs/design/faces/glass-fidelity-plan.md).

The unit used to draw the face from LVGL shapes and polylines, and nothing offline drew what the glass shows. Now every look is
rendered here, anti-aliased (supersampled), from docs/design/faces/board-face.json (the owner's Face Design Board numbers), and the
unit only places, blinks and swaps the finished sprites. The face is one color on black, so every sprite is an alpha mask (A8):
the unit fills it with the face color (which also dims it) and LVGL blends it.

    host/.venv/bin/python scripts/export-face-sprites.py                 # write the reference PNGs and the data patch
    host/.venv/bin/python scripts/export-face-sprites.py --check         # exit 1 when the data patch or a reference PNG is stale
    host/.venv/bin/python scripts/export-face-sprites.py --sheet out.png # also write a contact sheet of every state

Outputs (deterministic: the same JSON gives the same bytes):
  docs/images/face-sprites/<style>/<state>.png    the composite at rest (no gaze, no breath, no blink): what glass-diff compares to
  docs/images/face-sprites/boxes.json             where each sprite sits, for scripts/glass-diff.py
  firmware/patches/SF255a-board-face-sprite-data.patch   the new file maipai_facesprite_data.h (RLE masks and the index)

Needs numpy (a base dependency of the host package): run it with host/.venv/bin/python.
"""

from __future__ import annotations

import argparse
import json
import math
import struct
import sys
import zlib
from pathlib import Path

try:
    import numpy as np
except ImportError:  # pragma: no cover
    raise SystemExit("numpy is missing. Run this script with host/.venv/bin/python (numpy is a host dependency), then try again.")

ROOT = Path(__file__).resolve().parents[1]
PARAMS = ROOT / "docs" / "design" / "faces" / "board-face.json"
IMAGES = ROOT / "docs" / "images" / "face-sprites"
PATCH = ROOT / "firmware" / "patches" / "SF255a-board-face-sprite-data.patch"
HEADER_PATH = "firmware/main/hal/maipai_facesprite_data.h"
TAU = math.tau

# The layer each sprite kind goes to on the unit, and the order of the index (the C core uses the same numbers).
KIND_EYE_L, KIND_EYE_R, KIND_DECOR = 0, 1, 2


# ---------------------------------------------------------------- a tiny supersampled rasterizer (canvas semantics, one color)

class Layer:
    """One full-screen coverage plane at SS x SS samples per pixel. Values 0..1."""

    def __init__(self, w: int, h: int, ss: int):
        self.w, self.h, self.ss = w, h, ss
        self.a = np.zeros((h * ss, w * ss), dtype=np.float32)

    def grid(self, x0: float, y0: float, x1: float, y1: float):
        """Sample centres inside a box (pixel units), plus the slice they occupy."""
        ss = self.ss
        i0 = max(0, int(math.floor(x0 * ss)) - 1)
        j0 = max(0, int(math.floor(y0 * ss)) - 1)
        i1 = min(self.w * ss, int(math.ceil(x1 * ss)) + 1)
        j1 = min(self.h * ss, int(math.ceil(y1 * ss)) + 1)
        if i1 <= i0 or j1 <= j0:
            return None
        xs = (np.arange(i0, i1, dtype=np.float32) + 0.5) / ss
        ys = (np.arange(j0, j1, dtype=np.float32) + 0.5) / ss
        X, Y = np.meshgrid(xs, ys)
        return (slice(j0, j1), slice(i0, i1)), X, Y

    def paint(self, sl, hit, alpha: float = 1.0, clip=None):
        """Source-over one color: a = a + alpha*(1-a) where hit (and inside the clip)."""
        m = hit.astype(np.float32) * alpha
        if clip is not None:
            m = m * clip[sl]
        cur = self.a[sl]
        self.a[sl] = cur + m * (1.0 - cur)

    def erase(self, sl, hit, clip=None):
        """destination-out (black paint on a black screen)."""
        m = hit.astype(np.float32)
        if clip is not None:
            m = m * clip[sl]
        self.a[sl] = self.a[sl] * (1.0 - m)

    def pixels(self) -> "np.ndarray":
        ss = self.ss
        return self.a.reshape(self.h, ss, self.w, ss).mean(axis=(1, 3))


def rrect_hit(X, Y, cx, cy, w, h, r):
    r = min(r, w / 2, h / 2)
    qx = np.abs(X - cx) - (w / 2 - r)
    qy = np.abs(Y - cy) - (h / 2 - r)
    out = np.hypot(np.maximum(qx, 0), np.maximum(qy, 0)) + np.minimum(np.maximum(qx, qy), 0) - r
    return out <= 0


def ellipse_hit(X, Y, cx, cy, rx, ry):
    return ((X - cx) / rx) ** 2 + ((Y - cy) / ry) ** 2 <= 1.0


def poly_hit(X, Y, pts):
    """Non-zero winding fill (canvas default)."""
    wn = np.zeros(X.shape, dtype=np.int32)
    n = len(pts)
    for k in range(n):
        x0, y0 = pts[k]
        x1, y1 = pts[(k + 1) % n]
        if y0 == y1:
            continue
        cross = (x1 - x0) * (Y - y0) - (X - x0) * (y1 - y0)
        up = (y0 <= Y) & (y1 > Y) & (cross > 0)
        dn = (y0 > Y) & (y1 <= Y) & (cross < 0)
        wn += up.astype(np.int32) - dn.astype(np.int32)
    return wn != 0


def stroke_hit(X, Y, pts, width):
    """A polyline stroked with round caps and joins."""
    hw2 = (width / 2.0) ** 2
    hit = np.zeros(X.shape, dtype=bool)
    if len(pts) == 1:
        return (X - pts[0][0]) ** 2 + (Y - pts[0][1]) ** 2 <= hw2
    for (x0, y0), (x1, y1) in zip(pts, pts[1:]):
        dx, dy = x1 - x0, y1 - y0
        L2 = dx * dx + dy * dy
        if L2 == 0:
            d2 = (X - x0) ** 2 + (Y - y0) ** 2
        else:
            t = np.clip(((X - x0) * dx + (Y - y0) * dy) / L2, 0.0, 1.0)
            d2 = (X - (x0 + t * dx)) ** 2 + (Y - (y0 + t * dy)) ** 2
        hit |= d2 <= hw2
    return hit


def bbox(pts, pad=0.0):
    xs = [p[0] for p in pts]
    ys = [p[1] for p in pts]
    return min(xs) - pad, min(ys) - pad, max(xs) + pad, max(ys) + pad


def quad(p0, c, p1, n=24):
    return [((1 - t) ** 2 * p0[0] + 2 * (1 - t) * t * c[0] + t * t * p1[0], (1 - t) ** 2 * p0[1] + 2 * (1 - t) * t * c[1] + t * t * p1[1])
            for t in (i / n for i in range(n + 1))]


def cubic(p0, c0, c1, p1, n=28):
    out = []
    for i in range(n + 1):
        t = i / n
        u = 1 - t
        out.append((u ** 3 * p0[0] + 3 * u * u * t * c0[0] + 3 * u * t * t * c1[0] + t ** 3 * p1[0],
                    u ** 3 * p0[1] + 3 * u * u * t * c0[1] + 3 * u * t * t * c1[1] + t ** 3 * p1[1]))
    return out


def arc(cx, cy, r, a0, a1, n=40):
    return [(cx + math.cos(a0 + (a1 - a0) * i / n) * r, cy + math.sin(a0 + (a1 - a0) * i / n) * r) for i in range(n + 1)]


def heart_pts(x, y, s):
    a = cubic((x, y + s * .48), (x - s * .95, y - s * .05), (x - s * .52, y - s * .72), (x, y - s * .22))
    b = cubic((x, y - s * .22), (x + s * .52, y - s * .72), (x + s * .95, y - s * .05), (x, y + s * .48))
    return a + b[1:]


def star_pts(x, y, r):
    return [(x + math.cos(i * TAU / 8 - math.pi / 2) * (r * .28 if i % 2 else r), y + math.sin(i * TAU / 8 - math.pi / 2) * (r * .28 if i % 2 else r)) for i in range(8)]


def drop_pts(x, y, s):
    a = cubic((x, y - s), (x + s * .9, y), (x + s * .8, y + s * .9), (x, y + s * .9))
    b = cubic((x, y + s * .9), (x - s * .8, y + s * .9), (x - s * .9, y), (x, y - s))
    return a + b[1:]


def fill_poly(L: Layer, pts, alpha=1.0, clip=None, erase=False):
    g = L.grid(*bbox(pts, 1))
    if g is None:
        return
    sl, X, Y = g
    hit = poly_hit(X, Y, pts)
    (L.erase if erase else L.paint)(sl, hit, **({} if erase else {"alpha": alpha}), clip=clip)


def stroke(L: Layer, pts, width, alpha=1.0):
    g = L.grid(*bbox(pts, width))
    if g is None:
        return
    sl, X, Y = g
    L.paint(sl, stroke_hit(X, Y, pts, width), alpha)


def fill_circle(L: Layer, x, y, r, alpha=1.0, clip=None, erase=False):
    g = L.grid(x - r - 1, y - r - 1, x + r + 1, y + r + 1)
    if g is None:
        return
    sl, X, Y = g
    hit = ellipse_hit(X, Y, x, y, r, r)
    if erase:
        L.erase(sl, hit, clip=clip)
    else:
        L.paint(sl, hit, alpha, clip=clip)


# ---------------------------------------------------------------- the Board's face, one layer per sprite

def target(style: dict, spec: dict) -> dict:
    g = lambda k, d: spec.get(k, d)  # noqa: E731
    return {"ew": style["ew"] * g("sw", 1), "eh": style["eh"] * g("sh", 1), "gap": style["gap"], "ey": style["ey"] + g("dy", 0),
            "lid": g("lid", 0), "slant": g("slant", 0), "cheek": g("cheek", 0), "rScale": g("rScale", 1), "rLift": g("rLift", 0),
            "heart": g("heart", 0), "spiral": g("spiral", 0), "closed": g("closed", 0), "dim": g("dim", 1)}


def draw_eye(L: Layer, style: dict, P: dict, side: int, cx: float, cy: float, w: float, h: float, blink: float, gx: float, gy: float, alpha: float):
    """Cell.eye: a rounded box clipped, the face color, the pupil and glints, then the lid and the cheek cut away (black on black)."""
    hh = max(2.0, h * (1 - blink * .97))
    ww = w * (1 + .06 * blink)
    rad = min(ww, hh) / 2 * style["r"]
    g = L.grid(cx - ww / 2 - 4, cy - hh / 2 - 8, cx + ww / 2 + 4, cy + hh / 2 + 4)
    if g is None:
        return
    sl, X, Y = g
    ellipse = style.get("shape") == "ellipse"
    inside = (lambda X_, Y_: ellipse_hit(X_, Y_, cx, cy, ww / 2, hh / 2)) if ellipse else (lambda X_, Y_: rrect_hit(X_, Y_, cx, cy, ww, hh, rad))  # noqa: E731
    clip_hit = inside(X, Y)
    sub = Layer(L.w, L.h, L.ss)
    sub.paint(sl, clip_hit, 1.0)
    if style.get("pupil"):
        pr = min(ww, hh) * style["pupil_r"]
        lim = max(0.0, ww / 2 - pr) * .75
        px = cx + max(-lim, min(lim, gx * style["pupil_gx"]))
        py = cy + max(-hh * .25, min(hh * .25, gy * style["pupil_gy"])) + hh * style["pupil_dy"]
        fill_circle(sub, px, py, pr * (1 - blink * .2), erase=True)
        for gxk, gyk, grk in (style["glint1"], style["glint2"]):
            g2 = sub.grid(px + pr * gxk - pr * grk - 1, py + pr * gyk - pr * grk - 1, px + pr * gxk + pr * grk + 1, py + pr * gyk + pr * grk + 1)
            if g2 is not None:
                sl2, X2, Y2 = g2
                hit = ellipse_hit(X2, Y2, px + pr * gxk, py + pr * gyk, pr * grk, pr * grk) & inside(X2, Y2)
                sub.paint(sl2, hit, 1.0)
    top = cy - hh / 2
    if P["lid"] > .005 or abs(P["slant"]) > .005:
        x0, x1 = cx - ww / 2 - 3, cx + ww / 2 + 3
        yl = lambda x: top + P["lid"] * hh + P["slant"] * hh * .45 * (-side) * ((x - cx) / (ww / 2))  # noqa: E731
        fill_poly(sub, [(x0, top - 6), (x1, top - 6), (x1, yl(x1)), (x0, yl(x0))], erase=True)
    if P["cheek"] > .01:
        ecx, ecy, rx, ry = cx, cy + hh * (1.05 - .45 * P["cheek"]), ww * .85, hh * .55
        g3 = sub.grid(ecx - rx, ecy - ry, ecx + rx, ecy + ry)
        if g3 is not None:
            sl3, X3, Y3 = g3
            sub.erase(sl3, ellipse_hit(X3, Y3, ecx, ecy, rx, ry))
    cur = L.a[sl]
    L.a[sl] = cur + sub.a[sl] * alpha * (1 - cur)


def draw_face_layers(style: dict, spec: dict, side_filter: int | None, blink: float, t: float, ss: int, W: int, H: int, face_only=True):
    """The Board's Cell.draw at rest for one state: returns (eye layer for side_filter) or the decor layer when side_filter is None and face_only is False."""
    P = target(style, spec)
    L = Layer(W, H, ss)
    dim = max(0.0, min(1.0, P["dim"]))
    ew, eh, ey, gap = P["ew"], P["eh"], P["ey"], P["gap"]
    gx, gy = spec.get("gx", 0), spec.get("gy", 0)
    Lx, Rx = 160 - gap / 2, 160 + gap / 2
    if side_filter is not None:
        side = side_filter
        eyeA = 1 - max(P["heart"], P["spiral"], P["closed"])
        if eyeA > .02:
            es = P["rScale"] if side > 0 else 1
            w, h = ew * es, eh * es
            cx = (Lx if side < 0 else Rx) + gx
            cy = ey + gy + (P["rLift"] if side > 0 else 0)
            draw_eye(L, style, P, side, cx, cy, w, h, blink, gx, gy, dim * eyeA)
        cx = Lx if side < 0 else Rx
        if P["closed"] > .02:
            lw = max(5.0, min(9.0, ew * .12))
            w = ew * .8
            stroke(L, quad((cx - w / 2, ey - 2), (cx, ey + 16), (cx + w / 2, ey - 2)), lw, dim * P["closed"])
        if P["heart"] > .02:
            s = min(ew, eh) * 1.05
            fill_poly(L, heart_pts(cx, ey + 2, s), dim * P["heart"])
        if P["spiral"] > .02:
            lw = max(3.0, min(6.0, ew * .07))
            R = max(14.0, min(ew, eh) * .5)
            pts = [(cx + math.cos(i * .25 + t * 5 * (-side)) * R * i / 64, ey + math.sin(i * .25 + t * 5 * (-side)) * R * i / 64) for i in range(65)]
            stroke(L, pts, lw, dim * P["spiral"])
        return L
    decor = spec.get("decor")
    if not decor:
        return L
    a = dim * .9
    if decor == "tears":
        for i in range(2):
            ph = ((t + i) % 2) / 2
            fill_poly(L, drop_pts((Rx if i else Lx) + ew * .18, ey + eh / 2 + 8 + ph * 46, 7), a * (1 - ph * ph))
    elif decor == "anger":
        x, y, s = Rx + ew / 2 + 8, ey - eh / 2 - 6, 1 + .12 * math.sin(t * 9)
        for i in range(4):
            ang = i * math.pi / 2
            ca, sa = math.cos(ang), math.sin(ang)
            pts = [(x + (px * ca - py * sa) * s, y + (px * sa + py * ca) * s) for px, py in ((4, -12), (4, -4), (12, -4))]
            stroke(L, pts, 4 * s, a)
    elif decor == "sparkles":
        for x, y, p in ((Lx - ew * .62, ey - eh * .55, 0), (Rx + ew * .62, ey - eh * .3, 1.3)):
            s = .5 + .5 * math.sin(t * 3 + p)
            fill_poly(L, star_pts(x, y, 6 + 8 * s), a)
    elif decor == "zzz":
        for i in range(3):
            ph = ((t / 3) + i / 3) % 1
            sz = 9 + i * 5
            x, y = 232 + ph * 22, 96 - ph * 54
            stroke(L, [(x - sz / 2, y - sz / 2), (x + sz / 2, y - sz / 2), (x - sz / 2, y + sz / 2), (x + sz / 2, y + sz / 2)], 3.5, a * math.sin(ph * math.pi))
    elif decor == "hearts":
        for i in range(3):
            ph = ((t / 2.6) + i / 3) % 1
            x, y = (78, 248, 160)[i] + math.sin(t * 2 + i) * 6, 214 - ph * 150
            fill_poly(L, heart_pts(x, y, 10 + i * 2), a * math.sin(ph * math.pi))
    elif decor == "stars":
        for i in range(3):
            an = t * 2.4 + i * TAU / 3
            fill_poly(L, star_pts(160 + math.cos(an) * 92, ey - eh * .78 + math.sin(an) * 14, 8), a)
    elif decor == "dots":
        for i in range(3):
            ph = ((t / 1.2) - i * .18) % 1
            b = max(0.0, math.sin(ph * math.pi * 1.6))
            fill_circle(L, 160 + (i - 1) * 26, 212 - b * 8, 6.5, a * (.35 + .65 * b))
    elif decor == "listen":
        for s in (-1, 1):
            for i in range(3):
                ph = ((t / 1.4) + i / 3) % 1
                r = 14 + ph * 30
                a0, a1 = (-math.pi * .38, math.pi * .38) if s < 0 else (math.pi * .62, math.pi * 1.38)
                stroke(L, arc(160 + s * 148, 120, r, a0, a1), 3.5, a * (1 - ph) * .8)
    elif decor == "sweat":
        ph = (t % 1.6) / 1.6
        fill_poly(L, drop_pts(Lx - ew * .6, ey - eh * .45 + ph * 18, 8), a)
    elif decor == "q":
        x, y = Rx + ew * .62, ey - eh * .5 - 14
        pts = arc(x, y, 10, math.pi * 1.05, math.pi * 2.45)
        pts += quad(pts[-1], (x + 1, y + 14), (x, y + 16))[1:]
        stroke(L, pts, 5, a)
        fill_circle(L, x, y + 28, 3, a)
    return L


# ---------------------------------------------------------------- masks, RLE and the pack

def to_mask(L: Layer) -> "np.ndarray":
    return np.clip(np.rint(L.pixels() * 255.0), 0, 255).astype(np.uint8)


def crop(mask: "np.ndarray"):
    ys, xs = np.nonzero(mask)
    if len(xs) == 0:
        return None
    x0, x1, y0, y1 = int(xs.min()), int(xs.max()) + 1, int(ys.min()), int(ys.max()) + 1
    return x0, y0, x1 - x0, y1 - y0, mask[y0:y1, x0:x1]


def rle(mask: "np.ndarray") -> bytes:
    """Row-major tokens: 00nnnnnn n+1 zeros; 01nnnnnn n+1 full (255); 10nnnnnn n+1 literal bytes follow; 11fnnnnn nnnnnnnn a long run
    (13 bits + 1) of zeros (f 0) or full (f 1). Runs never cross a row end, so a row can be found by counting."""
    out = bytearray()
    for row in mask:
        row = row.tolist()
        i, n = 0, len(row)
        while i < n:
            v = row[i]
            if v in (0, 255):
                j = i
                while j < n and row[j] == v:
                    j += 1
                run = j - i
                while run > 0:
                    if run > 64:
                        k = min(run, 8192)
                        out += bytes([0xC0 | (0x20 if v == 255 else 0) | ((k - 1) >> 8), (k - 1) & 0xFF])
                    else:
                        k = run
                        out.append((0x40 if v == 255 else 0x00) | (k - 1))
                    run -= k
                i = j
            else:
                j = i
                while j < n and row[j] not in (0, 255) and j - i < 64:
                    j += 1
                out.append(0x80 | (j - i - 1))
                out += bytes(row[i:j])
                i = j
    return bytes(out)


def unrle(data: bytes, w: int, h: int) -> "np.ndarray":
    out = bytearray()
    i = 0
    while i < len(data):
        b = data[i]
        tag = b >> 6
        if tag == 0:
            out += bytes((b & 0x3F) + 1)
            i += 1
        elif tag == 1:
            out += b"\xff" * ((b & 0x3F) + 1)
            i += 1
        elif tag == 2:
            k = (b & 0x3F) + 1
            out += data[i + 1:i + 1 + k]
            i += 1 + k
        else:
            k = (((b & 0x1F) << 8) | data[i + 1]) + 1
            out += (b"\xff" if b & 0x20 else b"\x00") * k
            i += 2
    return np.frombuffer(bytes(out), dtype=np.uint8).reshape(h, w)


def png_bytes(rgb: "np.ndarray") -> bytes:
    h, w, _ = rgb.shape
    raw = b"".join(b"\x00" + rgb[y].tobytes() for y in range(h))

    def chunk(kind: bytes, data: bytes) -> bytes:
        return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data) & 0xFFFFFFFF)

    return b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0)) + chunk(b"IDAT", zlib.compress(raw, 9)) + chunk(b"IEND", b"")


def composite(sprites, W, H, face_rgb) -> "np.ndarray":
    """Black screen, each sprite filled with the face color and blended over (source over), as LVGL does on the unit."""
    acc = np.zeros((H, W), dtype=np.float32)
    for (x, y, w, h, m) in sprites:
        a = m.astype(np.float32) / 255.0
        cur = acc[y:y + h, x:x + w]
        acc[y:y + h, x:x + w] = cur + a * (1 - cur)
    rgb = np.stack([acc * c for c in face_rgb], axis=-1)
    return np.clip(np.rint(rgb), 0, 255).astype(np.uint8)


def build(params: dict):
    W, H = params["screen"]["w"], params["screen"]["h"]
    ss, t = params["supersample"], params["snapshot_t"]
    face = params["screen"]["face_rgb"]
    styles = params["styles"]
    states = list(params["states"].keys())
    blobs: list[bytes] = []
    blob_at: dict[bytes, int] = {}
    entries = []      # (style_idx, state_idx or 0xFF for blink, level, kind, x, y, w, h, blob_idx, mirror)
    refs = {}
    boxes = {}

    def add_blob(data: bytes) -> int:
        if data not in blob_at:
            blob_at[data] = len(blobs)
            blobs.append(data)
        return blob_at[data]

    def add_sprite(si, st, level, kind, cr, mirror_of=None):
        if cr is None:
            return None
        x, y, w, h, m = cr
        if mirror_of is not None:
            entries.append((si, st, level, kind, x, y, w, h, mirror_of, 1))
            return
        data = rle(m)
        assert np.array_equal(unrle(data, w, h), m), "RLE round trip failed"
        entries.append((si, st, level, kind, x, y, w, h, add_blob(data), 0))

    for si, (sname, style) in enumerate(styles.items()):
        refs[sname] = {}
        boxes[sname] = {}
        for sti, state in enumerate(states):
            spec = params["states"][state]
            left = crop(to_mask(draw_face_layers(style, spec, -1, 0.0, t, ss, W, H)))
            right = crop(to_mask(draw_face_layers(style, spec, 1, 0.0, t, ss, W, H)))
            decor = crop(to_mask(draw_face_layers(style, spec, None, 0.0, t, ss, W, H)))
            add_sprite(si, sti, 0, KIND_EYE_L, left)
            mirrored = (left is not None and right is not None and left[2:4] == right[2:4] and np.array_equal(left[4][:, ::-1], right[4])
                        and left[1] == right[1] and abs((left[0] + left[2] / 2) + (right[0] + right[2] / 2) - W) <= 1)
            if mirrored:
                add_sprite(si, sti, 0, KIND_EYE_R, right, mirror_of=entries[-1][8])
            else:
                add_sprite(si, sti, 0, KIND_EYE_R, right)
            add_sprite(si, sti, 0, KIND_DECOR, decor)
            parts = [p for p in (left, right, decor) if p is not None]
            refs[sname][state] = composite(parts, W, H, face)
            boxes[sname][state] = {"eye_l": list(left[:4]) if left else None, "eye_r": list(right[:4]) if right else None, "decor": list(decor[:4]) if decor else None}
        # blink frames: the neutral eye squashed toward the closed pill (shared by every state; the unit swaps in the state's own eye when it opens)
        for li, level in enumerate(params["blink_levels"], start=1):
            left = crop(to_mask(draw_face_layers(style, {}, -1, level, t, ss, W, H)))
            right = crop(to_mask(draw_face_layers(style, {}, 1, level, t, ss, W, H)))
            add_sprite(si, 0xFF, li, KIND_EYE_L, left)
            add_sprite(si, 0xFF, li, KIND_EYE_R, right, mirror_of=entries[-1][8] if np.array_equal(left[4][:, ::-1], right[4]) else None)
        refs[sname]["blink"] = composite([crop(to_mask(draw_face_layers(style, {}, s, params["blink_levels"][-1], t, ss, W, H))) for s in (-1, 1)], W, H, face)
    return states, blobs, entries, refs, boxes


def header_text(params: dict, states, blobs, entries) -> str:
    total = sum(len(b) for b in blobs)
    names = list(params["styles"].keys())
    lines = [
        "/* Generated by scripts/export-face-sprites.py from docs/design/faces/board-face.json (patch SF255a). Do not edit: change the JSON and run the script. */",
        "#pragma once",
        "#include <stdint.h>",
        "",
        f"#define MFS_STYLE_COUNT {len(names)}   /* " + ", ".join(f"{i} {n}" for i, n in enumerate(names)) + " */",
        f"#define MFS_STATE_COUNT {len(states)}",
        f"#define MFS_BLINK_LEVELS {len(params['blink_levels'])}",
        f"#define MFS_FACE_RGB565 0x{((params['screen']['face_rgb'][0] >> 3) << 11) | ((params['screen']['face_rgb'][1] >> 2) << 5) | (params['screen']['face_rgb'][2] >> 3):04X}u",
        f"#define MFS_DATA_BYTES {total}u",
        "",
        "/* The state names, in index order (the unit's state table maps its emotions and flags to these). */",
        "static const char* const MFS_STATE_NAMES[MFS_STATE_COUNT] = {" + ", ".join(f'"{s}"' for s in states) + "};",
        "static const char* const MFS_STYLE_NAMES[MFS_STYLE_COUNT] = {" + ", ".join(f'"{s}"' for s in names) + "};",
        f"static const uint8_t MFS_STYLE_VARIANT[MFS_STYLE_COUNT] = {{{', '.join(str(params['styles'][n]['variant']) for n in names)}}};",
        f"static const int16_t MFS_STYLE_DRIFT[MFS_STYLE_COUNT] = {{{', '.join(str(params['styles'][n]['drift']) for n in names)}}};",
        "",
        "/* One sprite: style, state (255 a blink frame), blink level (0 open, 1..MFS_BLINK_LEVELS), kind (0 left eye, 1 right eye, 2 decor),",
        " * where it sits on the 320 by 240 screen at rest, its size, the blob it decodes from and mirror (1: the blob drawn flipped left to right). */",
        "typedef struct { uint8_t style, state, level, kind; int16_t x, y, w, h; uint16_t blob; uint8_t mirror; } mfs_sprite_t;",
        f"static const mfs_sprite_t MFS_SPRITES[{len(entries)}] = {{",
    ]
    for e in entries:
        lines.append("    {" + ", ".join(str(v) for v in e) + "},")
    lines += ["};", f"#define MFS_SPRITE_COUNT {len(entries)}u", ""]
    offs, at = [], 0
    for b in blobs:
        offs.append(at)
        at += len(b)
    lines.append(f"static const uint32_t MFS_BLOB_OFF[{len(blobs) + 1}] = {{{', '.join(str(o) for o in offs + [at])}}};")
    lines.append(f"#define MFS_BLOB_COUNT {len(blobs)}u")
    lines.append(f"static const uint8_t MFS_DATA[{total}] = {{")
    data = b"".join(blobs)
    for i in range(0, len(data), 24):
        lines.append("    " + ",".join(f"0x{v:02x}" for v in data[i:i + 24]) + ",")
    lines += ["};", ""]
    return "\n".join(lines)


def patch_text(header: str) -> str:
    body = header.split("\n")
    if body and body[-1] == "":
        body = body[:-1]
    head = [
        "# Intent: the sprite face's data: every look of the Board's Big eyes and Eyes only faces as anti-aliased alpha masks (RLE), rendered by scripts/export-face-sprites.py from docs/design/faces/board-face.json. Generated: never edit by hand, run the script.",
        "# Placement: unit (firmware/main/hal/maipai_facesprite_data.h, new; const data in flash, nothing in RAM until a sprite is decoded into PSRAM).",
        "# Upstream: none (MaiPai own code).",
        "# Check after a flash: nothing by itself; SF255b shows it.",
        "# Kconfig: none",
        "",
        f"diff --git a/{HEADER_PATH} b/{HEADER_PATH}",
        "new file mode 100644",
        "--- /dev/null",
        f"+++ b/{HEADER_PATH}",
        f"@@ -0,0 +1,{len(body)} @@",
    ]
    return "\n".join(head + ["+" + ln for ln in body]) + "\n"


def contact_sheet(refs, states) -> "np.ndarray":
    names = list(refs.keys())
    cols = len(states) + 1
    tile_w, tile_h, pad = 160, 120, 4
    sheet = np.full(((tile_h + pad) * len(names), (tile_w + pad) * cols, 3), 40, dtype=np.uint8)
    for r, n in enumerate(names):
        for c, st in enumerate(states + ["blink"]):
            img = refs[n][st]
            small = img.reshape(120, 2, 160, 2, 3).mean(axis=(1, 3)).astype(np.uint8)
            y, x = r * (tile_h + pad), c * (tile_w + pad)
            sheet[y:y + tile_h, x:x + tile_w] = small
    return sheet


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--params", type=Path, default=PARAMS)
    ap.add_argument("--check", action="store_true", help="exit 1 when an output is stale")
    ap.add_argument("--sheet", type=Path, help="also write a contact sheet PNG of every style and state")
    a = ap.parse_args(argv)
    params = json.loads(a.params.read_text())
    states, blobs, entries, refs, boxes = build(params)
    header = header_text(params, states, blobs, entries)
    patch = patch_text(header)
    outputs = {PATCH: patch.encode()}
    for sname, by_state in refs.items():
        for st, img in by_state.items():
            outputs[IMAGES / sname / f"{st}.png"] = png_bytes(img)
    outputs[IMAGES / "boxes.json"] = (json.dumps({"states": states, "boxes": boxes, "face_rgb": params["screen"]["face_rgb"],
                                                  "status_row_h": params["screen"]["status_row_h"]}, indent=1, sort_keys=True) + "\n").encode()
    stale = [p for p, data in outputs.items() if not p.exists() or p.read_bytes() != data]
    total = sum(len(b) for b in blobs)
    if a.check:
        if stale:
            print("stale: " + ", ".join(str(p.relative_to(ROOT)) for p in stale) + ". Run host/.venv/bin/python scripts/export-face-sprites.py, then commit the outputs.")
            return 1
        print(f"face sprites current: {len(entries)} sprites, {len(blobs)} blobs, {total} bytes")
        return 0
    for p, data in outputs.items():
        p.parent.mkdir(parents=True, exist_ok=True)
        if not p.exists() or p.read_bytes() != data:
            p.write_bytes(data)
    if a.sheet:
        a.sheet.write_bytes(png_bytes(contact_sheet(refs, states)))
    print(f"face sprites: {len(params['styles'])} styles x {len(states)} states, {len(entries)} sprites, {len(blobs)} blobs, {total} bytes of flash; {len(stale)} files changed")
    return 0


if __name__ == "__main__":
    sys.exit(main())
