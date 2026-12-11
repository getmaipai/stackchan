#!/usr/bin/env python3
"""Turn the PPM frames the arcade-spike demos write into PNG files, and one contact sheet per demo (4 columns).
Placement: host-side feasibility spike. Usage: frames_to_png.py OUTDIR. Same PNG writer pattern as scripts/virtual-unit/thumbnails.py (zlib, no other library)."""
import struct
import sys
import zlib
from pathlib import Path


def write_png(path: Path, w: int, h: int, rows: list) -> None:
    raw = b"".join(b"\x00" + r for r in rows)

    def chunk(tag: bytes, body: bytes) -> bytes:
        return struct.pack(">I", len(body)) + tag + body + struct.pack(">I", zlib.crc32(tag + body))

    path.write_bytes(b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0)) + chunk(b"IDAT", zlib.compress(raw, 6)) + chunk(b"IEND", b""))


def read_ppm(path: Path):
    data = path.read_bytes()
    parts = data.split(b"\n", 3)
    w, h = (int(v) for v in parts[1].split())
    pix = parts[3]
    return w, h, [pix[y * w * 3:(y + 1) * w * 3] for y in range(h)]


def main() -> int:
    if len(sys.argv) != 2:
        print("usage: frames_to_png.py OUTDIR (the folder the demos wrote into)")
        return 2
    base = Path(sys.argv[1])
    folders = sorted(p for p in base.iterdir() if p.is_dir() and list(p.glob("frame_*.ppm")))
    if not folders:
        print(f"no frames in {base}: run build.sh first")
        return 1
    for d in folders:
        frames = []
        for f in sorted(d.glob("frame_*.ppm")):
            w, h, rows = read_ppm(f)
            write_png(f.with_suffix(".png"), w, h, rows)
            frames.append(rows)
        cols = 4
        nrows = (len(frames) + cols - 1) // cols
        sheet = []
        for r in range(nrows):
            for y in range(h):
                line = b""
                for c in range(cols):
                    i = r * cols + c
                    line += frames[i][y] if i < len(frames) else bytes(w * 3)
                sheet.append(line)
        write_png(d / "sheet.png", w * cols, h * nrows, sheet)
        print(f"{d.name}: {len(frames)} frames, sheet.png")
    return 0


if __name__ == "__main__":
    sys.exit(main())
