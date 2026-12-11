#!/usr/bin/env python3
"""Render the old Big eyes variant across states with the kit-real renderer, and compare it with the goldens made from the commit before 228135b0.

Intent: the owner never asked for the old Big eyes to change (2026-11-26). Commit 228135b0 took the pupil, glints and ring out of the shared shape code and SF250 put its
mouth behind a switch; SF253 restored both. The goldens in host/tests/golden/bigeyes-classic were rendered from the tree as it was before 228135b0 (the pre-228135b0 SF244 text
on the SF248 state), so this check fails if the Big eyes ever look different again.
Usage:
  bigeyes_classic.py render RENDERER OUTDIR [--variant]   render the states (--variant: send the variant switch first, for builds that have it)
  bigeyes_classic.py check RENDERER                       render the Big eyes variant of a current build and compare with the goldens (exit 1 on a difference)
  bigeyes_classic.py golden RENDERER                      (re)write the goldens from a renderer built from the commit before 228135b0 (no variant switch)
Placement: host-side development tool. Upstream: none."""
from __future__ import annotations

import importlib.util
import json
import shutil
import struct
import sys
import tempfile
import time
import zlib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
GOLDEN = ROOT / "host" / "tests" / "golden" / "bigeyes-classic"
TOLERANCE = 0.004  # the share of pixels that may differ

STATES = (("neutral", 0), ("happy", 1), ("angry", 2), ("sad", 3), ("doubt", 4), ("sleepy", 5), ("surprised", 6), ("tired", 7), ("sleeping", 9), ("love", 10))
WORDS = ("winking", "crying", "laughing", "shocked", "silly", "serene", "excited")


def _kit_real():
    spec = importlib.util.spec_from_file_location("kit_real", ROOT / "scripts" / "virtual-unit" / "kit_real.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod.KitReal


def _hex565(v: int) -> str:
    r, g, b = (v >> 11) & 31, (v >> 5) & 63, v & 31
    return f"{((r << 3) | (r >> 2)):02x}{((g << 2) | (g >> 4)):02x}{((b << 3) | (b >> 2)):02x}"


def render(renderer: Path, out: Path, variant: bool) -> None:
    pack = ROOT / "docs" / "design" / "base-kit.mpk2"
    recipes = json.loads((ROOT / "docs" / "design" / "base-kit-recipes.json").read_text())
    stock = next(r for r in recipes["calm"] if r["name"] == "bigeyes")
    ids = ",".join(str(v) for v in stock["ids"][:13])
    palette = ",".join(_hex565(v) for v in stock["palette565"])
    out.mkdir(parents=True, exist_ok=True)
    kit = _kit_real()(renderer)
    try:
        if not kit.probe():
            raise SystemExit("The renderer was not built with MAIPAI_RENDER_KITREAL=1. Build it that way and run this again.")
        if not kit.compose(pack, ids, palette)["ok"]:
            raise SystemExit("The renderer could not compose the base kit. Check docs/design/base-kit.mpk2 and run this again.")
        if variant:  # before the first tick, so the live face starts as the Big eyes, as it did before the variant switch existed
            kit.face_options(1, True, False, False)
        kit.advance(600)

        def snap(tag: str) -> None:
            path = out / f"{tag}.png"
            path.unlink(missing_ok=True)
            kit.snap(path)
            for _ in range(40):
                if path.exists() and path.stat().st_size > 100:
                    break
                time.sleep(0.1)
            time.sleep(0.1)

        for name, emotion in STATES:
            kit.emotion(emotion)
            kit.advance(1800)
            snap(name)
        kit.emotion(0)
        kit.advance(1500)
        kit.speaking(True)
        kit.advance(900)
        snap("speaking")
        kit.advance(130)
        snap("speaking-b")
        kit.speaking(False)
        kit.listening(True)
        kit.advance(1500)
        snap("listening")
        kit.listening(False)
        kit.thinking(True)
        kit.advance(1500)
        snap("thinking")
        kit.thinking(False)
        kit.advance(1000)
        for word in WORDS:
            kit.named(word, 20000)
            kit.advance(1400)
            snap(word)
            kit.named(word, 0)
            kit.advance(900)
    finally:
        kit.close()


def pixels(path: Path) -> bytes:
    data = path.read_bytes()
    pos, comp, ihdr = 8, bytearray(), None
    while pos < len(data):
        n = struct.unpack(">I", data[pos:pos + 4])[0]
        kind = data[pos + 4:pos + 8]
        if kind == b"IHDR":
            ihdr = struct.unpack(">IIBBBBB", data[pos + 8:pos + 8 + n])
        elif kind == b"IDAT":
            comp.extend(data[pos + 8:pos + 8 + n])
        pos += 12 + n
    assert ihdr is not None and ihdr[2:5] == (8, 2, 0), "expected an 8 bit RGB PNG"
    width, height = ihdr[0], ihdr[1]
    raw = zlib.decompress(bytes(comp))
    stride = 1 + width * 3
    return b"".join(raw[y * stride + 1:(y + 1) * stride] for y in range(height))


def differing_share(a: Path, b: Path) -> float:
    pa, pb = pixels(a), pixels(b)
    if len(pa) != len(pb):
        return 1.0
    diff = sum(1 for i in range(0, len(pa), 3) if pa[i:i + 3] != pb[i:i + 3])
    return diff / (len(pa) // 3)


def check(renderer: Path) -> list[str]:
    """Renders the default face of a current build (no switch) and compares it with the goldens."""
    problems: list[str] = []
    with tempfile.TemporaryDirectory() as tmp:
        render(renderer, Path(tmp), variant=False)   # the default boot: no switch sent, a fresh boot must look like the original (SF254)
        for golden in sorted(GOLDEN.glob("*.png")):
            share = differing_share(golden, Path(tmp) / golden.name)
            if share > TOLERANCE:
                problems.append(f"{golden.stem}: {share * 100:.2f} percent of the pixels differ from the Big eyes of the commit before 228135b0")
    if not any(GOLDEN.glob("*.png")):
        problems.append("host/tests/golden/bigeyes-classic has no goldens: render them with `bigeyes_classic.py golden RENDERER`")
    return problems


def main(argv: list[str]) -> int:
    if len(argv) >= 3 and argv[0] == "render":
        render(Path(argv[1]), Path(argv[2]), variant="--variant" in argv)
        return 0
    if len(argv) == 2 and argv[0] == "check":
        problems = check(Path(argv[1]))
        print("\n".join(problems) if problems else "bigeyes-classic: ok (the Big eyes match the commit before 228135b0)")
        return 1 if problems else 0
    if len(argv) == 2 and argv[0] == "golden":
        shutil.rmtree(GOLDEN, ignore_errors=True)
        render(Path(argv[1]), GOLDEN, variant=False)
        print(f"wrote {len(list(GOLDEN.glob('*.png')))} goldens to {GOLDEN}")
        return 0
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
