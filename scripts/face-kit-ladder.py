#!/usr/bin/env python3
"""Generate the simple-first face ladder sheet and neutral SVGs."""
import importlib.util
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
SPEC = importlib.util.spec_from_file_location("face_kit_art", ROOT / "scripts" / "face-kit-art.py")
K = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(K)
HTML = ROOT / "docs/dev/face-kit-ladder.html"
SVG_DIR = ROOT / "docs/images/face-color"

LEVELS = ["Two features: eyes and mouth.", "Three features: its one signature feature.",
          "Four features: add a mark only this character has.", "Five features: the full look."]

def build():
    out = ['<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Face ladder</title><style>', K.CSS,
           '.tile{min-width:220px}.g7{grid-template-columns:repeat(7,minmax(220px,1fr))}.scroll{overflow-x:auto}.rowhead{position:sticky;left:0;background:var(--bg);padding:6px;font-weight:600}',
           '</style></head><body><main><h1>Face ladder</h1><p>Level 1 keeps each character’s signature visible.</p>']
    for state, title in (("neutral", "Neutral faces"), ("happy", "Happy faces")):
        out.append('<h2>%s</h2>' % title)
        for level, description in enumerate(LEVELS if state == "neutral" else LEVELS[:1]):
            out.append('<section><h3>Level %d</h3><p>%s</p><div class="scroll"><div class="grid g7">' % (level, description))
            for character in K.CHARACTERS:
                recipe = K.LADDER[(character, level)]
                svg = K.face(recipe, state, label="%s level %d" % (character, level))
                out.append('<div class="cell tile">%s<b>%s</b><span>Level %d</span></div>' % (svg, character.capitalize(), level))
                if state == "neutral":
                    path = SVG_DIR / ('ladder-%s-L%d-neutral.svg' % (character, level))
                    FILES[path] = svg
            out.append('</div></div></section>')
    out.append('</main></body></html>\n')
    return ''.join(out)

FILES = {}
def main():
    page = build()
    FILES[HTML] = page
    bad = 0
    for path, content in FILES.items():
        if '--check' in sys.argv:
            if not path.exists() or path.read_text() != content:
                print('out of date:', path.relative_to(ROOT)); bad += 1
        else:
            path.parent.mkdir(parents=True, exist_ok=True); path.write_text(content)
    if '--check' in sys.argv: sys.exit(1 if bad else 0)
    print('wrote %d ladder files' % len(FILES))
if __name__ == '__main__': main()
