#!/usr/bin/env python3
"""Generate Iris's full-size review sheet and pose assets."""
import html
import importlib.util
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
SPEC = importlib.util.spec_from_file_location("face_kit_art", ROOT / "scripts/face-kit-art.py")
K = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(K)
OUT = ROOT / "docs/dev/face-kit-iris.html"
FILES = {}


def build():
    recipe = K.FRIENDS["iris"][0]
    out = ['<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">',
           '<title>Iris face review</title><style>', K.CSS,
           '.scroll{overflow-x:auto}.frames{display:flex;gap:8px;width:max-content}.frame{width:320px;flex:none}.frame svg{display:block;width:320px;height:240px}.large{display:grid;grid-template-columns:repeat(4,320px);gap:10px;min-width:max-content}.large figure{margin:0;background:var(--card);border:1px solid var(--line);border-radius:8px;padding:6px}.large svg{display:block;width:320px;height:240px}.frame b{display:block;padding:4px}.orig{display:flex;gap:12px;width:max-content}.orig figure{width:240px;margin:0;padding:8px;background:var(--card);border-radius:8px}.orig svg{display:block;width:100%;height:auto}.orig p{font-size:13px}</style></head><body><main><h1>Iris</h1><p>Warm, curious and gently excited. All artwork is original flat vector art.</p>',
           '<h2>All twelve frames</h2><div class="scroll"><div class="frames">']
    for frame in K.FRAMES:
        svg = K.face_frame(recipe, frame, label="Iris " + frame)
        FILES[ROOT / "docs/images/face-color" / ("iris-frame-%s.svg" % frame)] = svg
        out.append('<div class="frame">%s<b>%s</b></div>' % (svg, html.escape(frame)))
    out.append('</div></div><h2>Large poses</h2><div class="scroll"><div class="large">')
    for name, poses in (("neutral", {}), ("happy", {"eyes": 1, "brows": 1, "mouth": 1}),
                         ("surprised", {"eyes": 3, "brows": 3, "mouth": 14}),
                         ("speaking", {"mouth": 6})):
        out.append('<figure>%s<figcaption>%s</figcaption></figure>' % (K.face_poses(recipe, poses, 640, 480, "Iris " + name), html.escape(name)))
    out.append('</div></div><h2>Originality</h2><div class="scroll"><div class="orig">')
    reference, differences = K.ORIGINALITY["iris"]
    for difference in differences:
        out.append('<figure>%s<p>%s</p></figure>' % (K.face(recipe, "neutral", 320, 240, "Iris"), html.escape(difference)))
    out.append('</div></div><p>Compared with %s, Iris has a dark plum-brown iris with an amber ring, rim light and three highlight pieces on warm cream sclera; rounder, wider-set eyes at x 96 and 224 with thin tapered bow brows; and a mint two-step edge glow on ink-blue with a smaller round mouth, coral tongue and rose edge.</p>' % html.escape(reference))
    out.append('</main></body></html>\n')
    FILES[OUT] = ''.join(out)


def main():
    build()
    bad = 0
    for path, content in FILES.items():
        if "--check" in sys.argv:
            if not path.exists() or path.read_text() != content:
                print("out of date:", path.relative_to(ROOT)); bad += 1
        else:
            path.parent.mkdir(parents=True, exist_ok=True); path.write_text(content)
    if "--check" in sys.argv:
        sys.exit(1 if bad else 0)
    print("wrote %d Iris review files" % len(FILES))


if __name__ == "__main__": main()
