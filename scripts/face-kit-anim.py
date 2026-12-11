#!/usr/bin/env python3
"""Generate the compact animation pose sheet for character and calm recipes."""
import importlib.util
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
SPEC = importlib.util.spec_from_file_location("face_kit_art", ROOT / "scripts/face-kit-art.py")
K = importlib.util.module_from_spec(SPEC); SPEC.loader.exec_module(K)
OUT = ROOT / "docs/dev/face-kit-anim.html"
TILES = [("neutral", {}), ("half-lid", {"eyes": 12}), ("mouth small", {"mouth": 12}),
         ("mouth mid", {"mouth": 6}), ("mouth wide", {"mouth": 13}),
         ("mouth round", {"mouth": 14}), ("brows half-raise", {"brows": 5})]


def build():
    rows = []
    recipes = [(name + "-L1", K.LADDER[(name, 1)]) for name in K.CHARACTERS]
    recipes += [(title, recipe) for recipe, title, _about in K.FRIENDS.values()]
    recipes += [(title, recipe) for recipe, title, _about in K.CALM.values()]
    for name, recipe in recipes:
        rows.append('<section><h2>%s</h2><div class="tiles">' % name)
        for label, poses in TILES:
            rows.append('<figure>%s<figcaption>%s</figcaption></figure>' %
                        (K.face_poses(recipe, poses, 160, 120, name + " " + label), label))
        rows.append('</div></section>')
    return ('<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">'
            '<title>Face kit animation poses</title><style>%s .tiles{display:grid;grid-template-columns:repeat(7,160px);gap:8px;overflow-x:auto;min-width:max-content}'
            'figure{margin:0;background:var(--card);border:1px solid var(--line);border-radius:8px;padding:4px}figure svg{display:block;width:160px;height:120px}'
            'figcaption{font-size:12px;color:var(--mut);padding:4px}section{overflow-x:auto}h2{margin-top:22px}</style></head><body><main><h1>Face kit animation poses</h1>'
            '<p>Each row shows one recipe at neutral and at the animation poses available in the kit.</p>%s</main></body></html>\n') % (K.CSS, ''.join(rows))


def main():
    text = build()
    if "--check" in sys.argv:
        if not OUT.exists() or OUT.read_text() != text:
            print("out of date:", OUT.relative_to(ROOT)); sys.exit(1)
        return
    OUT.parent.mkdir(parents=True, exist_ok=True); OUT.write_text(text)
    print("wrote %s (%d KB)" % (OUT.relative_to(ROOT), len(text) // 1024))


if __name__ == "__main__": main()
