#!/usr/bin/env python3
"""Generate the six calm kit faces, their frame SVGs and review sheet."""
import importlib.util
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
SPEC = importlib.util.spec_from_file_location("face_kit_art", ROOT / "scripts/face-kit-art.py")
K = importlib.util.module_from_spec(SPEC); SPEC.loader.exec_module(K)
HTML = ROOT / "docs/dev/face-kit-calm.html"
SVG = ROOT / "docs/images/face-color"
FILES = {}


def build():
    out = ['<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Calm kit faces</title><style>', K.CSS,
           '.scroll{overflow-x:auto}.tiles{display:flex;gap:8px;width:max-content}.tile{width:320px;flex:none}.tile svg{display:block;width:320px;height:240px}.tile b{display:block;padding:4px}.overview{display:grid;grid-template-columns:95px repeat(%d,160px);min-width:%dpx;gap:5px;align-items:center}.overview svg{width:160px;height:120px;display:block}.name{position:sticky;left:0;background:var(--bg);font-weight:600;padding:4px}.frame{font-size:12px;color:var(--mut);text-align:center}.first{max-width:75ch}' % (len(K.CALM), 95+len(K.CALM)*160),
           '</style></head><body><main><h1>Calm kit faces</h1><p>Seven simple faces, drawn from kit parts and shown at the robot screen size of 320 by 240.</p><h2>Neutral faces</h2><div class="scroll"><div class="tiles">']
    cache = {}
    for name, (recipe, title, _about) in K.CALM.items():
        svg = K.face_frame(recipe, "neutral", label=title)
        cache[name, "neutral"] = svg
        FILES[SVG / ("calm-%s-neutral.svg" % name)] = svg
        out.append('<div class="tile">%s<b>%s</b></div>' % (svg, title))
    out.append('</div></div>')
    for name, (_recipe, title, _about) in K.CALM.items():
        out.append('<section><h2>%s</h2><div class="scroll"><div class="tiles">' % title)
        for frame in K.FRAMES:
            svg = cache.get((name, frame)) or K.face_frame(K.CALM[name][0], frame, label="%s %s" % (title, frame))
            cache[name, frame] = svg
            FILES[SVG / ("calm-%s-%s.svg" % (name, frame))] = svg
            out.append('<div class="tile">%s<b>%s</b></div>' % (svg, frame))
        out.append('</div></div></section>')
    out.append('<h2>All poses</h2><div class="scroll"><div class="overview"><span></span>')
    for name, (_recipe, title, _about) in K.CALM.items(): out.append('<span class="frame">%s</span>' % title)
    for frame in K.FRAMES:
        out.append('<span class="name">%s</span>' % frame)
        for name, (recipe, title, _about) in K.CALM.items():
            out.append(K.face_frame(recipe, frame, 160, 120, "%s %s" % (title, frame)))
    out.append('</div></div><h2>Originality</h2><table><tr><th>Face</th><th>Differences</th></tr><tr><td>a desk-robot face made only of two glowing eyes</td><td><ol><li>our own palette: mint eyes and mint two-step halo on an ink-blue screen</li><li>our own shapes: rounded rectangles 52 by 62 with 18 px corners and halo grown 8 and 16 px, with polygon tilt for worried and arcs for happy</li><li>our own vocabulary: a halo ring pulse instead of a mouth for speaking and a small bar mark between the eyes for muted and error</li></ol></td></tr></table><h2>Which one first?</h2><p class="first">Oval is the recommended first-boot face: one ink on a near-black screen, oval eyes and a thin mouth read from across a room, and no highlights or tiny details vanish at distance. Every pose stays readable as only the eye shape and mouth line change. Simple is the alternative when an even calmer face is wanted.</p></main></body></html>\n')
    FILES[HTML] = ''.join(out)


def main():
    build(); bad = 0
    for path, content in FILES.items():
        if '--check' in sys.argv:
            if not path.exists() or path.read_text() != content:
                print('out of date:', path.relative_to(ROOT)); bad += 1
        else:
            path.parent.mkdir(parents=True, exist_ok=True); path.write_text(content)
    if '--check' in sys.argv: sys.exit(1 if bad else 0)
    print('wrote %d files' % len(FILES))


if __name__ == '__main__': main()
