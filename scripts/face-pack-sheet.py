#!/usr/bin/env python3
"""Contact sheets for the themed face packs: original flat faces drawn from the part library, for review before any art enters the kit.

Writes docs/dev/face-pack-<pack>-sheet.html (inline SVG, open it in a browser). Each face is shown on the robot's 320 by 240
screen; the upper 24 pixels are the status row. A variety line on each sheet reports the variety rule (scripts/face_parts.py).

  python3 scripts/face-pack-sheet.py [pack ...]   write the sheets (all packs when none is named)
  python3 scripts/face-pack-sheet.py --check      fail when a sheet differs
"""
import importlib
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
parts = importlib.import_module("face_parts")
specs = importlib.import_module("face_pack_specs")


def svg(spec):
    return ('<svg viewBox="0 0 320 240" xmlns="http://www.w3.org/2000/svg" role="img"><g>%s</g>'
            '<rect x="0" y="0" width="320" height="24" fill="#00000012"/></svg>' % parts.render(spec))


def build(pack):
    info = specs.PACKS[pack]
    problems, line = parts.variety(info["faces"])
    cards = []
    for sp in info["faces"]:
        used = "eyes %s, mouth %s, nose %s" % (sp["eyes"], sp["mouth"], sp.get("nose", "none"))
        cards.append('<figure id="%s">%s<figcaption><b>%s</b><span>%s</span><small>%s</small></figcaption></figure>'
                     % (sp["id"], svg(sp), sp["name"], sp["note"], used))
    css = ("body{margin:0;padding:24px;background:#f4f1ea;font:15px system-ui,sans-serif;color:#1d1626}h1{margin:0 0 4px}p{margin:0 0 12px;color:#5b5568}"
           ".v{display:inline-block;margin:0 0 20px;padding:6px 12px;border-radius:8px;background:%s;color:#fff;font-weight:600}"
           ".g{display:grid;grid-template-columns:repeat(auto-fill,minmax(300px,1fr));gap:18px}figure{margin:0;background:#fff;border-radius:14px;padding:12px;box-shadow:0 1px 4px #0002}"
           "svg{display:block;width:100%%;height:auto;border-radius:10px}figcaption{display:flex;flex-direction:column;margin-top:8px}"
           "figcaption span{color:#5b5568;font-size:13px}figcaption small{color:#8a8398;font-size:12px}" % ("#2e7d32" if not problems else "#c62828"))
    return ("<!doctype html><html lang=\"en\"><head><meta charset=\"utf-8\"><title>%s face pack, contact sheet</title><style>%s</style></head><body>"
            "<h1>%s pack: %d original faces</h1><p>%s Review only; nothing here is in the kit yet. The gray strip on top is the status row.</p>"
            "<div class=\"v\">Variety: %s</div><div class=\"g\">%s</div></body></html>\n"
            % (info["title"], css, info["title"], len(info["faces"]), info["blurb"], line, "".join(cards)))


def out_path(pack):
    return ROOT / "docs" / "dev" / ("face-pack-%s-sheet.html" % pack)


def main():
    names = [a for a in sys.argv[1:] if not a.startswith("--")] or list(specs.PACKS)
    bad = False
    for pack in names:
        html = build(pack)
        if "--check" in sys.argv:
            bad |= not (out_path(pack).exists() and out_path(pack).read_text() == html)
        else:
            out_path(pack).write_text(html)
            print("wrote", out_path(pack).relative_to(ROOT), len(html))
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
