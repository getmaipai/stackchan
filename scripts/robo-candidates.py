#!/usr/bin/env python3
"""Render three chrome skull robot face studies (neutral, happy, angry, speaking) and one contact sheet.

  python3 scripts/robo-candidates.py

Writes docs/dev/robo-candidates/<id>-<state>.svg, docs/dev/robo-candidates.svg and, with macOS
quick look available, docs/dev/robo-candidates.png. Review only: nothing here reaches the kit.
"""
import pathlib
import subprocess
import tempfile

ROOT = pathlib.Path(__file__).resolve().parent.parent
OUT = ROOT / "docs" / "dev" / "robo-candidates"
SHEET = ROOT / "docs" / "dev" / "robo-candidates.svg"
PNG = ROOT / "docs" / "dev" / "robo-candidates.png"
STATES = ("neutral", "happy", "angry", "speaking")
BG, FLOOR = "#1b1f27", "#222733"
CHROME, LIGHT, SHADE, EDGE = "#cdd4dc", "#eef2f6", "#8b95a3", "#3b414c"
DARK, RED, HOT, TEETH = "#0b0d11", "#ff2a2a", "#ffd9d2", "#f1f3f5"
SKIN, SKIN_SHADE = "#efb98f", "#c98a62"


def halo(cx, cy, r):
    return "".join('<circle cx="%s" cy="%s" r="%s" fill="%s" opacity="0.22"/>' % (cx, cy, r + g, RED) for g in (10, 6, 3))


def red_eye(cx, cy, r, state):
    """A glowing red eye inside a socket; happy is an arch, angry gets a lid cut by the caller."""
    if state == "happy":
        d = "M %s %s Q %s %s %s %s" % (cx - r, cy + 4, cx, cy - r * 1.1, cx + r, cy + 4)
        return ('<path d="%s" fill="none" stroke="%s" stroke-width="%s" stroke-linecap="round" opacity="0.28"/>' % (d, RED, 14)
                + '<path d="%s" fill="none" stroke="%s" stroke-width="7" stroke-linecap="round"/>' % (d, RED)
                + '<path d="%s" fill="none" stroke="%s" stroke-width="2.5" stroke-linecap="round"/>' % (d, HOT))
    return (halo(cx, cy, r) + '<circle cx="%s" cy="%s" r="%s" fill="%s"/>' % (cx, cy, r, RED)
            + '<circle cx="%s" cy="%s" r="%s" fill="%s"/>' % (cx, cy, r * 0.5, HOT)
            + '<circle cx="%s" cy="%s" r="2.6" fill="#fff"/>' % (cx - r * 0.35, cy - r * 0.4))


def lid(cx, cy, rx, ry, side, key):
    """Angry lid: a dark wedge across the top of a socket, sloping down toward the nose, clipped to the socket."""
    x0, x1 = cx - rx - 2, cx + rx + 2
    inner, outer = (x1, x0) if side < 0 else (x0, x1)
    cid = "lid-%s" % key
    return ('<clipPath id="%s"><ellipse cx="%s" cy="%s" rx="%s" ry="%s"/></clipPath>' % (cid, cx, cy, rx, ry)
            + '<polygon clip-path="url(#%s)" points="%s,%s %s,%s %s,%s %s,%s" fill="%s"/>' % (
                cid, x0, cy - ry - 3, x1, cy - ry - 3, inner, cy - 2, outer, cy - ry - 3, DARK))


def tooth_rows(x, y, w, gap, n, h=7):
    """Two rows of square teeth with a dark gap between them; the gap is the speaking pose."""
    cw = w / n
    out = ['<rect x="%s" y="%s" width="%s" height="%s" rx="4" fill="%s"/>' % (x - 3, y - 3, w + 6, 2 * h + gap + 6, DARK)]
    for i in range(n):
        out.append('<rect x="%.1f" y="%s" width="%.1f" height="%s" rx="1.5" fill="%s"/>' % (x + i * cw + 1, y, cw - 2, h, TEETH))
        out.append('<rect x="%.1f" y="%.1f" width="%.1f" height="%s" rx="1.5" fill="%s"/>' % (x + i * cw + 1, y + h + gap, cw - 2, h, TEETH))
    return "".join(out)


def svg(label, body):
    return ('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 320 240" width="320" height="240" role="img" aria-label="%s">'
            '<rect width="320" height="240" fill="%s"/><rect y="206" width="320" height="34" fill="%s"/>%s</svg>\n' % (label, BG, FLOOR, body))


SKULL = ("M 160 38 C 110 38 80 68 80 110 C 80 132 90 143 99 150 L 106 178 Q 110 200 132 203 L 188 203 "
         "Q 210 200 214 178 L 221 150 C 230 143 240 132 240 110 C 240 68 210 38 160 38 Z")


def skull_a(state):
    """A: the endoskeleton skull. Dark sockets with red eyes, brow ridge, cheekbones, nose hole, a grin of teeth."""
    b = ['<path d="%s" fill="%s" stroke="%s" stroke-width="3" stroke-linejoin="round"/>' % (SKULL, CHROME, EDGE),
         '<path d="M 98 70 Q 160 40 222 70" fill="none" stroke="%s" stroke-width="5" stroke-linecap="round" opacity="0.9"/>' % LIGHT]
    for cx, side in ((121, -1), (199, 1)):
        b.append('<ellipse cx="%s" cy="112" rx="23" ry="19" fill="%s" stroke="%s" stroke-width="3"/>' % (cx, DARK, EDGE))
        b.append(red_eye(cx, 112, 10, state))
        if state == "angry":
            b.append(lid(cx, 112, 23, 19, side, "a%d" % cx))
        ox, ix = cx + 25 * side, cx - 25 * side
        ot, it = (80, 90) if state == "angry" else (84, 84)
        b.append('<polygon points="%s,%s %s,%s %s,%s %s,%s" fill="%s" stroke="%s" stroke-width="2" stroke-linejoin="round"/>' % (
            ox, ot, ix, it, ix, it + 8, ox, ot + 8, SHADE, EDGE))
    b.append('<path d="M 160 134 L 150 152 L 170 152 Z" fill="%s"/>' % DARK)
    b.append('<path d="M 96 146 Q 118 150 126 140" fill="none" stroke="%s" stroke-width="4" stroke-linecap="round"/>' % SHADE)
    b.append('<path d="M 224 146 Q 202 150 194 140" fill="none" stroke="%s" stroke-width="4" stroke-linecap="round"/>' % SHADE)
    gap = {"neutral": 2, "happy": 3, "angry": 0, "speaking": 11}[state]
    if state == "happy":
        b.append('<path d="M 126 166 Q 160 190 194 166" fill="none" stroke="%s" stroke-width="22" stroke-linecap="round"/>' % DARK)
        b.append('<path d="M 130 166 Q 160 188 190 166" fill="none" stroke="%s" stroke-width="12" stroke-linecap="round" stroke-dasharray="7 3"/>' % TEETH)
    else:
        b.append(tooth_rows(132, 168, 56, gap, 5, 7 if gap < 6 else 6))
    return "".join(b)


def head_b(state):
    """B: chibi. One big round head, huge red eyes, a tiny jaw with four teeth, a seam and two bolts."""
    b = ['<ellipse cx="160" cy="118" rx="86" ry="78" fill="%s" stroke="%s" stroke-width="3"/>' % (CHROME, EDGE),
         '<path d="M 96 74 Q 160 44 224 74" fill="none" stroke="%s" stroke-width="5" stroke-linecap="round" opacity="0.9"/>' % LIGHT,
         '<path d="M 122 58 Q 160 66 198 58" fill="none" stroke="%s" stroke-width="3" stroke-linecap="round"/>' % SHADE,
         '<circle cx="86" cy="130" r="5" fill="%s" stroke="%s" stroke-width="2"/>' % (SHADE, EDGE),
         '<circle cx="234" cy="130" r="5" fill="%s" stroke="%s" stroke-width="2"/>' % (SHADE, EDGE)]
    for cx, side in ((121, -1), (199, 1)):
        b.append('<circle cx="%s" cy="110" r="28" fill="%s" stroke="%s" stroke-width="3"/>' % (cx, DARK, EDGE))
        b.append(red_eye(cx, 110, 17, state))
        if state == "angry":
            b.append(lid(cx, 110, 28, 28, side, "b%d" % cx))
            b.append('<line x1="%s" y1="%s" x2="%s" y2="%s" stroke="%s" stroke-width="5" stroke-linecap="round"/>' % (cx - 26, 82 if side < 0 else 96, cx + 26, 96 if side < 0 else 82, SHADE))
    gap = {"neutral": 2, "happy": 3, "angry": 0, "speaking": 9}[state]
    if state == "happy":
        b.append('<path d="M 138 164 Q 160 182 182 164" fill="none" stroke="%s" stroke-width="16" stroke-linecap="round"/>' % DARK)
        b.append('<path d="M 142 164 Q 160 179 178 164" fill="none" stroke="%s" stroke-width="7" stroke-linecap="round" stroke-dasharray="6 3"/>' % TEETH)
    else:
        b.append(tooth_rows(140, 168, 40, gap, 4, 6))
    return "".join(b)


def half_c(state):
    """C: half cartoon skin, half exposed endoskeleton. A friendly eye on the skin side, one red scanning eye on the metal side."""
    b = ['<defs><clipPath id="l"><path d="M 0 0 L 160 0 L 154 70 L 166 104 L 152 140 L 163 176 L 156 240 L 0 240 Z"/></clipPath></defs>',
         '<path d="%s" fill="%s" stroke="%s" stroke-width="3" stroke-linejoin="round"/>' % (SKULL, CHROME, EDGE),
         '<g clip-path="url(#l)"><path d="%s" fill="%s"/></g>' % (SKULL, SKIN),
         '<path d="M 160 38 L 154 70 L 166 104 L 152 140 L 163 176 L 156 203" fill="none" stroke="%s" stroke-width="3" stroke-linejoin="round"/>' % SKIN_SHADE,
         '<path d="M 80 110 C 80 68 110 38 160 38" fill="none" stroke="%s" stroke-width="3"/>' % EDGE]
    # skin side: a plain round eye
    sq = "M 106 112 Q 121 98 136 112" if state == "happy" else None
    if sq:
        b.append('<path d="%s" fill="none" stroke="%s" stroke-width="6" stroke-linecap="round"/>' % (sq, DARK))
    else:
        b.append('<ellipse cx="121" cy="112" rx="15" ry="%s" fill="#fff" stroke="%s" stroke-width="2.5"/>' % (17 if state != "angry" else 12, SKIN_SHADE))
        b.append('<circle cx="123" cy="113" r="7" fill="%s"/><circle cx="126" cy="109" r="2.4" fill="#fff"/>' % DARK)
    if state == "angry":
        b.append('<line x1="102" y1="88" x2="140" y2="100" stroke="%s" stroke-width="6" stroke-linecap="round"/>' % SKIN_SHADE)
    # metal side: one big red eye in a socket with a scanning ring
    b.append('<circle cx="199" cy="112" r="26" fill="%s" stroke="%s" stroke-width="3"/>' % (DARK, EDGE))
    b.append(red_eye(199, 112, 15, state))
    b.append('<circle cx="199" cy="112" r="21" fill="none" stroke="%s" stroke-width="2.5" stroke-dasharray="9 5" opacity="0.9"/>' % RED)
    if state == "angry":
        b.append(lid(199, 112, 26, 26, 1, "c"))
        b.append('<line x1="176" y1="100" x2="224" y2="86" stroke="%s" stroke-width="6" stroke-linecap="round"/>' % SHADE)
    # mouth: skin lip on the left, teeth across the middle
    gap = {"neutral": 2, "happy": 3, "angry": 0, "speaking": 10}[state]
    if state == "happy":
        b.append('<path d="M 128 166 Q 160 190 192 166" fill="none" stroke="%s" stroke-width="20" stroke-linecap="round"/>' % DARK)
        b.append('<path d="M 132 166 Q 160 187 188 166" fill="none" stroke="%s" stroke-width="10" stroke-linecap="round" stroke-dasharray="7 3"/>' % TEETH)
    else:
        b.append(tooth_rows(132, 168, 56, gap, 5, 7 if gap < 6 else 6))
    return "".join(b)


CANDIDATES = (("robo-a", "A  skull", skull_a), ("robo-b", "B  chibi", head_b), ("robo-c", "C  half skin, half metal", half_c))


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    cells, paths = [], []
    for r, (ident, title, fn) in enumerate(CANDIDATES):
        for c, state in enumerate(STATES):
            body = fn(state)
            target = OUT / ("%s-%s.svg" % (ident, state))
            target.write_text(svg("%s, %s" % (ident, state), body))
            paths.append(target)
            x, y = c * 320, r * 250 + 24 + 253
            cells.append('<g transform="translate(%d %d)">%s</g>' % (x, y, svg("", body).replace('<svg ', '<svg x="0" y="0" ', 1)))
            cells.append('<text x="%d" y="%d" font-family="sans-serif" font-size="14" fill="#f5f6f7">%s / %s</text>' % (x + 8, y - 8, title, state))
    sheet = '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1280 1280" width="1280" height="1280"><rect width="1280" height="1280" fill="#10131a"/>%s</svg>\n' % "".join(cells)
    SHEET.write_text(sheet)
    with tempfile.TemporaryDirectory() as tmp:
        subprocess.run(["qlmanage", "-t", "-s", "1280", "-o", tmp, str(SHEET)], check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        (pathlib.Path(tmp) / (SHEET.name + ".png")).replace(PNG)
    subprocess.run(["sips", "-c", "774", "1280", str(PNG)], check=True, stdout=subprocess.DEVNULL)
    print("\n".join(str(p.relative_to(ROOT)) for p in paths + [SHEET, PNG]))


if __name__ == "__main__":
    main()
