#!/usr/bin/env python3
"""Compare what the glass shows with what was approved: a devcapture PNG of the unit against the exported sprite composite.

No face change is done until a real-glass capture of it passes this check AND someone has looked at both pictures
(AGENTS.md). The reference is the composite scripts/export-face-sprites.py wrote for that style and state
(docs/images/face-sprites/<style>/<state>.png), which is the Board's look by construction.

    host/.venv/bin/python scripts/glass-diff.py CAPTURE.png --style round_eyes --state neutral
    host/.venv/bin/python scripts/glass-diff.py CAPTURE.png --ref OTHER.png       # any two 320 by 240 pictures (e.g. a Board capture)
    host/.venv/bin/python scripts/glass-diff.py CAPTURE.png --style eyes_only --state sad --out diff.png

The status row (the top 26 px: icons and the link dot) is not compared. The face may sit a few pixels off its rest place
(gaze drift, breathing), so the capture is searched over a small shift (--shift, default 10 px across and 6 down or up) and
the best shift is scored. Score: the share of compared pixels whose brightness differs by more than --level (default 48 of 255)
after that shift. Pass when it is at most --tolerance (default 1.5 percent). Exit code: 0 pass, 1 fail, 2 bad input.
Prints one line; --out writes a picture: reference | capture | difference (red: lit on the glass only, cyan: lit in the reference only).
"""

from __future__ import annotations

import argparse
import struct
import sys
import zlib
from pathlib import Path

try:
    import numpy as np
except ImportError:  # pragma: no cover
    raise SystemExit("numpy is missing. Run this script with host/.venv/bin/python (numpy is a host dependency), then try again.")

ROOT = Path(__file__).resolve().parents[1]
IMAGES = ROOT / "docs" / "images" / "face-sprites"


def read_png(path: Path) -> "np.ndarray":
    """An 8-bit RGB, RGBA, gray or gray-alpha PNG as an H x W x 3 uint8 array (alpha composited over black)."""
    data = path.read_bytes()
    if data[:8] != b"\x89PNG\r\n\x1a\n":
        raise ValueError(f"{path} is not a PNG file")
    pos, idat, w = 8, b"", 0
    while pos < len(data):
        n = struct.unpack(">I", data[pos:pos + 4])[0]
        kind, body = data[pos + 4:pos + 8], data[pos + 8:pos + 8 + n]
        if kind == b"IHDR":
            w, h, depth, ctype, _, _, interlace = struct.unpack(">IIBBBBB", body)
            if depth != 8 or interlace != 0 or ctype not in (0, 2, 4, 6):
                raise ValueError(f"{path}: only 8-bit, non-interlaced gray or RGB PNGs are read (depth {depth}, color type {ctype})")
        elif kind == b"IDAT":
            idat += body
        pos += 12 + n
    ch = {0: 1, 2: 3, 4: 2, 6: 4}[ctype]
    raw = zlib.decompress(idat)
    stride = w * ch
    out = np.zeros((h, stride), dtype=np.int32)
    prev = np.zeros(stride, dtype=np.int32)
    for y in range(h):
        f = raw[y * (stride + 1)]
        line = np.frombuffer(raw, dtype=np.uint8, count=stride, offset=y * (stride + 1) + 1).astype(np.int32)
        cur = np.zeros(stride, dtype=np.int32)
        if f == 0:
            cur = line
        elif f == 2:
            cur = (line + prev) & 255
        else:
            for x in range(stride):
                a = cur[x - ch] if x >= ch else 0
                b = prev[x]
                c = prev[x - ch] if x >= ch else 0
                if f == 1:
                    p = a
                elif f == 3:
                    p = (a + b) >> 1
                else:
                    pa, pb, pc = abs(b - c), abs(a - c), abs(a + b - 2 * c)
                    p = a if pa <= pb and pa <= pc else (b if pb <= pc else c)
                cur[x] = (line[x] + p) & 255
        out[y] = cur
        prev = cur
    img = out.reshape(h, w, ch).astype(np.float32)
    if ch in (1, 2):
        rgb = np.repeat(img[..., :1], 3, axis=2)
    else:
        rgb = img[..., :3]
    if ch in (2, 4):
        rgb = rgb * (img[..., -1:] / 255.0)
    return np.clip(np.rint(rgb), 0, 255).astype(np.uint8)


def luma(rgb: "np.ndarray") -> "np.ndarray":
    return rgb.astype(np.float32).max(axis=2)


def score(ref: "np.ndarray", cap: "np.ndarray", top: int, shift_x: int, shift_y: int, level: float):
    """The best (share differing, dx, dy) over the shift window; the capture is moved by (dx, dy) before comparing."""
    h, w = ref.shape
    best = (2.0, 0, 0)
    m = max(shift_x, shift_y)
    region = (slice(top + m, h - m), slice(m, w - m))
    r = ref[region]
    for dy in range(-shift_y, shift_y + 1):
        for dx in range(-shift_x, shift_x + 1):
            c = cap[top + m + dy:h - m + dy, m + dx:w - m + dx]
            bad = np.abs(c - r) > level
            share = float(bad.mean())
            if share < best[0]:
                best = (share, dx, dy)
    return best


def diff_picture(ref_rgb, cap_rgb, top, dx, dy, level) -> "np.ndarray":
    h, w, _ = ref_rgb.shape
    moved = np.zeros_like(cap_rgb)
    ys, xs = slice(max(0, -dy), h - max(0, dy)), slice(max(0, -dx), w - max(0, dx))
    yd, xd = slice(max(0, dy), h - max(0, -dy)), slice(max(0, dx), w - max(0, -dx))
    moved[ys, xs] = cap_rgb[yd, xd]
    a, b = luma(ref_rgb), luma(moved)
    d = np.zeros_like(ref_rgb)
    d[(b - a) > level] = (255, 60, 60)
    d[(a - b) > level] = (60, 220, 255)
    d[:top] = 0
    sep = np.full((h, 4, 3), 90, dtype=np.uint8)
    return np.concatenate([ref_rgb, sep, moved, sep, d], axis=1)


def write_png(path: Path, rgb: "np.ndarray") -> None:
    h, w, _ = rgb.shape
    raw = b"".join(b"\x00" + rgb[y].tobytes() for y in range(h))

    def chunk(kind: bytes, body: bytes) -> bytes:
        return struct.pack(">I", len(body)) + kind + body + struct.pack(">I", zlib.crc32(kind + body) & 0xFFFFFFFF)

    path.write_bytes(b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0)) + chunk(b"IDAT", zlib.compress(raw, 9)) + chunk(b"IEND", b""))


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("capture", type=Path, help="the devcapture PNG (320 by 240) of the glass")
    ap.add_argument("--style", default="round_eyes", help="the sprite style (round_eyes or eyes_only)")
    ap.add_argument("--state", default="neutral", help="the state the unit showed (a name in docs/design/faces/board-face.json, or blink)")
    ap.add_argument("--ref", type=Path, help="compare against this PNG instead of the exported composite")
    ap.add_argument("--top", type=int, default=26, help="rows at the top not compared (the status row)")
    ap.add_argument("--shift", type=int, nargs=2, default=[10, 6], metavar=("X", "Y"), help="the largest shift searched, in pixels")
    ap.add_argument("--level", type=float, default=48.0, help="a pixel differs when its brightness differs by more than this (0 to 255)")
    ap.add_argument("--tolerance", type=float, default=1.5, help="pass when at most this percent of compared pixels differ")
    ap.add_argument("--out", type=Path, help="write reference | capture | difference to this PNG")
    a = ap.parse_args(argv)
    ref_path = a.ref or IMAGES / a.style / f"{a.state}.png"
    for p, what in ((a.capture, "capture"), (ref_path, "reference")):
        if not p.exists():
            print(f"glass-diff: the {what} {p} does not exist. Check the path (references come from scripts/export-face-sprites.py), then try again.")
            return 2
    try:
        ref_rgb, cap_rgb = read_png(ref_path), read_png(a.capture)
    except (ValueError, zlib.error) as e:
        print(f"glass-diff: {e}. Save the picture as an 8-bit PNG, then try again.")
        return 2
    if ref_rgb.shape != cap_rgb.shape:
        print(f"glass-diff: the capture is {cap_rgb.shape[1]}x{cap_rgb.shape[0]} and the reference {ref_rgb.shape[1]}x{ref_rgb.shape[0]}. Capture the full 320 by 240 screen, then try again.")
        return 2
    share, dx, dy = score(luma(ref_rgb), luma(cap_rgb), a.top, a.shift[0], a.shift[1], a.level)
    pct = share * 100.0
    ok = pct <= a.tolerance
    if a.out:
        write_png(a.out, diff_picture(ref_rgb, cap_rgb, a.top, dx, dy, a.level))
    print(f"glass-diff {'PASS' if ok else 'FAIL'}: {pct:.2f} percent of pixels differ (tolerance {a.tolerance}) at shift {dx:+d},{dy:+d}; "
          f"{a.capture.name} against {ref_path.relative_to(ROOT) if ref_path.is_relative_to(ROOT) else ref_path}")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
