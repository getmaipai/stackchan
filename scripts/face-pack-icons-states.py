#!/usr/bin/env python3
"""States page for the Icons face pack: every face at the four detail levels, in all twelve frames and in eight emotions.

Writes docs/dev/face-pack-icons-states.html from the same parts the pack carries (scripts/face-kit-icons-art.py), so what you see
is what the robot is given. Open it in a browser and judge each face.

  python3 scripts/face-pack-icons-states.py          write the page
  python3 scripts/face-pack-icons-states.py --check  fail when the file differs
"""
import importlib.util
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
OUT = ROOT / "docs" / "dev" / "face-pack-icons-states.html"
_spec = importlib.util.spec_from_file_location("face_kit_icons_art", ROOT / "scripts" / "face-kit-icons-art.py")
IA = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(IA)
K = IA.K
EMOTIONS = ["angry", "sad", "loving", "crying", "laughing", "confused", "sleeping", "cool"]
FRAMES = K.FRAMES + ["speaking-small", "speaking-wide", "speaking-round"]


def tile(svg, label):
    return "<figure>%s<figcaption>%s</figcaption></figure>" % (svg, label)


def frame_svg(face, frame):
    if frame.startswith("speaking-"):
        mouth = {"small": 12, "wide": 13, "round": 14}[frame.split("-")[1]]
        return IA.face_svg(face, None, poses={"eyes": 0, "brows": 0, "mouth": mouth, "props": 0}, w=160, h=120)
    return IA.face_svg(face, None, frame=frame, w=160, h=120)


def build():
    rows = []
    for face in IA.FACES:
        levels = "".join(tile(IA.face_svg(face, lv, w=160, h=120), "L%d" % lv) for lv in range(4))
        frames = "".join(tile(frame_svg(face, fr), fr) for fr in FRAMES)
        emos = "".join(tile(IA.emotion_svg(face, e, w=160, h=120), e) for e in EMOTIONS)
        rows.append('<section id="%s"><h2>%s</h2><div class="g">%s</div><div class="g">%s</div><div class="g">%s</div></section>' % (face, IA.NAMES[face], levels, frames, emos))
    return ('<!doctype html><html lang="en"><head><meta charset="utf-8"><title>Icons face pack, states</title>'
            "<style>body{margin:0;padding:20px;background:#f4f1ea;font:14px system-ui,sans-serif;color:#1d1626}h1{margin:0 0 4px}h2{margin:22px 0 6px}"
            "p{margin:0 0 12px;color:#5b5568}.g{display:grid;grid-template-columns:repeat(auto-fill,minmax(150px,1fr));gap:8px;margin-bottom:8px}"
            "figure{margin:0;background:#fff;border-radius:8px;padding:6px;box-shadow:0 1px 3px #0002}svg{display:block;width:100%;height:auto;border-radius:6px}"
            "figcaption{font-size:12px;color:#5b5568;margin-top:3px}</style></head><body>"
            "<h1>Icons pack: levels, states and emotions</h1><p>Each face: detail levels L0 to L3, then the twelve frames and three speaking mouths at the full look, then eight emotions. "
            "Drawn from the pack's own parts.</p>" + "".join(rows) + "</body></html>\n")


def main():
    html = build()
    if "--check" in sys.argv:
        sys.exit(0 if OUT.exists() and OUT.read_text() == html else 1)
    OUT.write_text(html)
    print("wrote", OUT.relative_to(ROOT), len(html))


if __name__ == "__main__":
    main()
