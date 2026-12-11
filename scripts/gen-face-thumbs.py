#!/usr/bin/env python3
"""Write the picker thumbnails: host/maipai_body/static/faces/<recipe>.png, one neutral picture per face the dashboard can offer.

A face that has a real on-glass capture (docs/images/on-glass) uses that capture, because it is what the robot draws. Every other face
is rendered by the firmware's own compositor (scripts/virtual-unit/face_kit_server.py, the same C core and the same pack the robot
loads) and written once; the dashboard serves these files, so no second server has to run. Run again after the pack or a capture changes.

Usage: python3 scripts/gen-face-thumbs.py [--check]   (--check exits 1 when a file is missing or out of date)
"""
from __future__ import annotations

import json
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
OUT = ROOT / "host/maipai_body/static/faces"
# recipe -> the real-glass capture the robot's screen produced (neutral state)
REAL = {
    "bigeyes": "docs/images/on-glass/bigeyes/neutral.png",
    "eyesonly": "docs/images/on-glass/sprites/v3-neutral.png",
}


def main() -> int:
    check = "--check" in sys.argv
    args = sys.argv[1:]
    only = args[args.index("--only-pack") + 1] if "--only-pack" in args else None   # one themed pack only (the pack builder calls this)
    root = pathlib.Path(args[args.index("--root") + 1]) if "--root" in args else ROOT   # a throwaway tree that mirrors the repo
    out_dir = root / "host/maipai_body/static/faces"
    sys.path.insert(0, str(ROOT / "scripts/virtual-unit"))
    import face_kit_server as server  # noqa: PLC0415  (builds the renderer on first use)

    lab = server.Lab()
    if only:
        return _themed(lab, server, only, root, out_dir, check)
    names = [e["name"] for e in lab.data["recipes"] + lab.data["ladder"] + lab.data["calm"] if e.get("kind") != "object"]
    bad = 0
    OUT.mkdir(parents=True, exist_ok=True)
    for name in names:
        if name in REAL:
            png = (ROOT / REAL[name]).read_bytes()
        else:
            rec = lab.recipes[name]
            png = lab.render(rec["ids"], rec["palette"], "neutral", {})
        target = OUT / f"{name}.png"
        if check:
            bad += not target.is_file() or target.read_bytes() != png
        else:
            target.write_bytes(png)
    for pack in sorted((ROOT / "host/maipai_body/face_packs").glob("*.mpk2")):
        names += _themed_names(lab, pack.stem)
        bad += _themed(lab, server, pack.stem, ROOT, OUT, check, quiet=True)
    print(f"{len(names)} thumbnails {'checked, ' + str(bad) + ' stale' if check else 'written'} in {OUT.relative_to(ROOT)}")
    return 1 if bad else 0


def _themed_names(lab, name):
    extra = ROOT / "host/maipai_body" / f"face_kit_recipes_{name}.json"
    if not extra.is_file():
        return []
    more = json.loads(extra.read_text())
    return [rec["name"] for rec in more["recipes"] + more["ladder"]]


def _themed(lab, server, name, root, out_dir, check, quiet=False):
    """The picker pictures of one themed tab pack: drawn from its own pack file with its own palettes, as the robot shows them after the install.
    Returns the number of stale files (check) or 0 (and, unless quiet, prints a line)."""
    import face_kit_render as render  # noqa: PLC0415

    pack = root / "host/maipai_body/face_packs" / f"{name}.mpk2"
    extra = root / "host/maipai_body" / f"face_kit_recipes_{name}.json"
    if not (pack.is_file() and extra.is_file()):
        return 0
    more = json.loads(extra.read_text())
    data = {**lab.data, "palettes": {**lab.data["palettes"], **more.get("palettes", {})}}
    out_dir.mkdir(parents=True, exist_ok=True)
    bad = 0
    for rec in more["recipes"] + more["ladder"]:
        ppm = render.render(lab.exe, pack, rec, data["palettes"], "neutral", server.OUT / "tmp.ppm", data["frames"])
        png = render.ppm_to_png(ppm)
        target = out_dir / f"{rec['name']}.png"
        if check:
            bad += not target.is_file() or target.read_bytes() != png
        else:
            target.write_bytes(png)
    if not quiet:
        print(f"{len(more['recipes']) + len(more['ladder'])} thumbnails for the {name} pack {f'checked, {bad} stale' if check else 'written'} in {out_dir}")
    return bad


if __name__ == "__main__":
    raise SystemExit(main())
