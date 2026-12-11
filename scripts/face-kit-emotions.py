#!/usr/bin/env python3
"""Generate the emotion review sheet and its reference face SVGs."""
import importlib.util
import html
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
SPEC = importlib.util.spec_from_file_location("face_kit_art", ROOT / "scripts" / "face-kit-art.py")
K = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(K)
OUT = ROOT / "docs/dev/face-kit-emotions.html"
SVG_DIR = ROOT / "docs/images/face-color"
FACES = {
    "iris": ("Iris", K.FRIENDS["iris"][0]),
    "atlas": ("Atlas L1", K.LADDER[("atlas", 1)]),
    "glow": ("Glow", K.CALM["glow"][0]),
    "round": ("Round eyes", K.CALM["eyesonly"][0]),
    "bruno": ("Bruno L1", K.CHARACTERS["bruno"][0]),
    "clover": ("Clover L1", K.CHARACTERS["clover"][0]),
    "cosmo": ("Cosmo L1", K.CHARACTERS["cosmo"][0]),
    "daisy": ("Daisy L1", K.CHARACTERS["daisy"][0]),
    "ember": ("Ember L1", K.CHARACTERS["ember"][0]),
    "robo": ("Robo L1", K.CHARACTERS["robo"][0]),
    "bigeyes": ("Big eyes", K.CALM["bigeyes"][0]),
    "hose": ("Rubber hose", K.CALM["hose"][0]),
    "oval": ("Oval", K.CALM["oval"][0]),
    "simple": ("Simple dot", K.CALM["simple"][0]),
    "pixelbot": ("Pixel bot", K.CALM["pixelbot"][0]),
}
LARGE = ("angry", "sad", "laughing", "loving", "crying", "winking", "dizzy")
FILES = {}


def mapping(name, entry):
    anim = entry["anim"]
    anim_text = "none" if anim is None else "%s %s" % (anim["kind"], ", ".join("%s=%s" % (k, v) for k, v in anim.items() if k != "kind"))
    variant = entry["palette_variant"] or "none"
    needs = ", ".join(entry["needs"]) or "none"
    gaze = "none" if entry["gaze"] is None else str(entry["gaze"])
    return "eyes %d, brows %d, mouth %d, props %d; gaze %s; anim %s; palette %s; needs %s" % (
        entry["eyes"], entry["brows"], entry["mouth"], entry["props"], gaze, anim_text, variant, needs)


def build():
    out = ['<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">',
           '<title>Face kit emotions</title><style>', K.CSS,
           '.emotion-grid{display:grid;grid-template-columns:repeat(7,160px);gap:8px;min-width:max-content}.scroll{overflow-x:auto}'
           '.emotion-grid figure,.large figure{margin:0;background:var(--card);border:1px solid var(--line);border-radius:8px;padding:5px}'
           '.emotion-grid svg{display:block;width:160px;height:120px}.large{display:grid;grid-template-columns:repeat(3,320px);gap:10px;min-width:max-content}'
           '.large svg{display:block;width:320px;height:240px}figcaption{font-size:12px;color:var(--mut);padding:4px;line-height:1.35}'
           'h2{margin-top:24px}</style></head><body><main><h1>Face kit emotions</h1>'
           '<p>All 29 emotion table names across 15 faces. Large examples show angry, sad, laughing, loving, crying, winking and dizzy.</p>'
           '<nav><b>Jump to face:</b> %s</nav>' % " · ".join('<a href="#%s">%s</a>' % (html.escape(face_id),html.escape(title)) for face_id,(title,_recipe) in FACES.items()),
           '<section id="names"><h2>Names the host can send</h2><h3>Emotion table</h3><table><tr><th>Name</th><th>Mapping</th><th>Kind</th></tr>']
    for name, entry in K.EMOTIONS.items():
        if entry.get("helper"):
            continue
        out.append('<tr><td>%s</td><td>%s</td><td>%s</td></tr>' % (html.escape(name),html.escape(mapping(name,entry)),"base frame" if entry.get("base") else "emotion"))
    out.append('</table><h3>Aliases</h3><table><tr><th>Alias</th><th>Target</th><th>Kind</th></tr>')
    for alias, value in K.EMOTION_ALIASES.items():
        target = value["target"] if isinstance(value, dict) else value
        kind = "pose: true" if isinstance(value,dict) and value.get("pose") else "alias"
        out.append('<tr><td>%s</td><td>%s</td><td>%s</td></tr>' % (html.escape(alias),html.escape(target),kind))
    out.append('</table><h3>Host names and resolved targets</h3><table><tr><th>Host name</th><th>Target</th></tr>')
    for name,target in K.HOST_NAMES.items():
        out.append('<tr><td>%s</td><td>%s</td></tr>' % (html.escape(name),html.escape("frame " + target if name == "listening" else target)))
    out.append('</table><p>Unknown names fall back to neutral and are logged. Three tear helper frames support the crying animation and are not host emotion names.</p></section>')
    for face_id, (title, recipe) in FACES.items():
        out.append('<section id="%s"><h2>%s</h2><div class="scroll"><div class="emotion-grid">' % (html.escape(face_id),html.escape(title)))
        for name, entry in K.EMOTIONS.items():
            if entry.get("helper"):
                continue
            svg = K.face_emotion(recipe, name, 160, 120, "%s %s" % (title, name))
            out.append('<figure title="%s"><div>%s</div><figcaption><b>%s</b><br>%s</figcaption></figure>' %
                       (html.escape(name), svg, html.escape(name), html.escape(mapping(name, entry))))
            FILES[SVG_DIR / ("emotion-%s-%s.svg" % (face_id, name))] = K.face_emotion(recipe, name, label="%s %s" % (title, name))
        out.append('</div></div><h3>Large poses</h3><div class="scroll"><div class="large">')
        for name in LARGE:
            entry = K.EMOTIONS[name]
            out.append('<figure><div>%s</div><figcaption><b>%s</b><br>%s</figcaption></figure>' %
                       (K.face_emotion(recipe, name, 320, 240, "%s %s" % (title, name)), html.escape(name), html.escape(mapping(name, entry))))
        out.append('</div></div></section>')
    out.append('</main></body></html>\n')
    FILES[OUT] = ''.join(out)


def main():
    build()
    bad = 0
    for path, content in FILES.items():
        if "--check" in sys.argv:
            if not path.exists() or path.read_text() != content:
                print("out of date:", path.relative_to(ROOT))
                bad += 1
        else:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(content)
    if "--check" in sys.argv:
        sys.exit(1 if bad else 0)
    print("wrote %d files" % len(FILES))


if __name__ == "__main__":
    main()
