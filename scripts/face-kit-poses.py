#!/usr/bin/env python3
"""Write the twelve-pose review sheet and its SVG face assets."""
import pathlib
import sys
import importlib.util
ROOT = pathlib.Path(__file__).resolve().parent.parent
SPEC = importlib.util.spec_from_file_location("face_kit_art", ROOT / "scripts/face-kit-art.py")
K = importlib.util.module_from_spec(SPEC); SPEC.loader.exec_module(K)
HTML = ROOT / "docs/dev/face-kit-poses.html"
SVG = ROOT / "docs/images/face-color"
FILES = {}


def build():
    chars = list(K.FRIENDS) + list(K.CHARACTERS)
    recipes = {c: K.FRIENDS[c][0] if c in K.FRIENDS else K.LADDER[(c, 1)] for c in chars}
    html = ['<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Face kit poses</title><style>', K.CSS,
            '.scroll{overflow-x:auto}.tiles{display:flex;gap:8px;width:max-content}.tile{width:320px;flex:none}.tile svg{display:block;width:320px;height:240px}.tile b{display:block;padding:4px}.overview{display:grid;grid-template-columns:100px repeat(12,minmax(160px,1fr));min-width:2100px;gap:4px;align-items:center}.overview svg{width:160px;height:120px;display:block}.name{position:sticky;left:0;background:var(--bg);font-weight:600;padding:4px}.frame{font-size:12px;color:var(--mut);text-align:center}',
            '</style></head><body><main><h1>Face kit poses</h1><p>All twelve frames for each character recipe.</p>']
    all_svgs = {}
    for c in chars:
        title = K.FRIENDS[c][1] if c in K.FRIENDS else c + "-L1"
        html.append('<section id="%s"><h2>%s</h2><div class="scroll"><div class="tiles">' % (c, title))
        for frame in K.FRAMES:
            svg = K.face_frame(recipes[c], frame, label="%s %s" % (c, frame))
            FILES[SVG / ('pose-%s-%s.svg' % (c, frame))] = svg
            all_svgs[c, frame] = svg
            html.append('<div class="tile">%s<b>%s</b></div>' % (svg, frame))
        html.append('</div></div></section>')
    html.append('<h2>Overview</h2><div class="scroll"><div class="overview"><span></span>')
    for frame in K.FRAMES: html.append('<span class="frame">%s</span>' % frame)
    for c in chars:
        html.append('<span class="name">%s</span>' % c)
        for frame in K.FRAMES:
            svg = K.face_frame(recipes[c], frame, 160, 120, "%s %s" % (c, frame))
            html.append(svg)
    html.append('</div></div></main></body></html>\n')
    FILES[HTML] = ''.join(html)


def main():
    build(); bad = 0
    for path, content in FILES.items():
        if '--check' in sys.argv:
            if not path.exists() or path.read_text() != content:
                print('out of date:', path.relative_to(ROOT)); bad += 1
        else:
            path.parent.mkdir(parents=True, exist_ok=True); path.write_text(content)
    if '--check' in sys.argv: sys.exit(1 if bad else 0)
    print('wrote %d pose files' % len(FILES))
if __name__ == '__main__': main()
