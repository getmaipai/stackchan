#!/usr/bin/env python3
"""Robo B at full screen: a chrome plate that fills the 320 by 240 screen (full), and a round head enlarged to touch the edges (round).

  python3 scripts/robo-b-full.py

Writes docs/dev/robo-b-<variant>/<state>.svg and docs/dev/robo-b-<variant>.png (six states). Review only.
"""
import importlib.util
import pathlib
import subprocess
import tempfile

ROOT = pathlib.Path(__file__).resolve().parent.parent
_spec = importlib.util.spec_from_file_location("robo_candidates", ROOT / "scripts" / "robo-candidates.py")
RC = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(RC)
STATES = ("neutral", "happy", "angry", "speaking", "sleepy", "thinking")
LEVELS = (0, 3, 6, 9, 13)          # the five speaking levels: gap between the tooth rows
STRIP = "#2c313a"                  # dark band behind the status icons, rows 0 to 27
EYES = ((98, 112), (222, 112))


def eye(cx, cy, state, key):
    r_sock, r_eye = 42, 29
    out = ['<circle cx="%s" cy="%s" r="%s" fill="%s" stroke="%s" stroke-width="4"/>' % (cx, cy, r_sock, RC.DARK, RC.EDGE)]
    if state == "thinking":
        cx, cy = cx + 9, cy - 9
    if state == "sleepy":
        out.append('<clipPath id="s%s"><circle cx="%s" cy="%s" r="%s"/></clipPath>' % (key, cx, cy, r_sock))
        out.append('<g clip-path="url(#s%s)">%s<rect x="%s" y="%s" width="100" height="44" fill="%s"/></g>' % (key, RC.red_eye(cx, cy + 12, r_eye, "neutral"), cx - 50, cy - 50, RC.DARK))
        out.append('<line x1="%s" y1="%s" x2="%s" y2="%s" stroke="%s" stroke-width="4" stroke-linecap="round"/>' % (cx - 30, cy - 6, cx + 30, cy - 6, RC.SHADE))
        return "".join(out)
    if state == "thinking":
        out.append('<clipPath id="t%s"><circle cx="%s" cy="%s" r="%s"/></clipPath>' % (key, cx - 9, cy + 9, r_sock - 2))
        out.append('<g clip-path="url(#t%s)">%s</g>' % (key, RC.red_eye(cx, cy, r_eye, state)))
    else:
        out.append(RC.red_eye(cx, cy, r_eye, state))
    if state == "angry":
        out.append(RC.lid(cx, cy, r_sock, r_sock, -1 if key == "l" else 1, "f" + key))
    return "".join(out)


def body(state, variant, level=2):
    plate = ('<rect width="320" height="240" fill="%s"/>' % RC.CHROME if variant == "full"
             else '<rect width="320" height="240" fill="%s"/><ellipse cx="160" cy="120" rx="160" ry="120" fill="%s"/>' % (RC.BG, RC.CHROME))
    b = [plate,
         '<path d="M 40 30 Q 160 54 280 30" fill="none" stroke="%s" stroke-width="6" stroke-linecap="round" opacity="0.9"/>' % RC.LIGHT,
         '<path d="M 98 62 Q 160 74 222 62" fill="none" stroke="%s" stroke-width="4" stroke-linecap="round"/>' % RC.SHADE]
    for x in (16, 304):
        b.append('<circle cx="%s" cy="134" r="8" fill="%s" stroke="%s" stroke-width="2.5"/>' % (x, RC.SHADE, RC.EDGE))
    b.append(eye(*EYES[0], state, "l") + eye(*EYES[1], state, "r"))
    if state == "angry":
        b.append('<line x1="62" y1="62" x2="134" y2="84" stroke="%s" stroke-width="7" stroke-linecap="round"/>' % RC.SHADE)
        b.append('<line x1="258" y1="62" x2="186" y2="84" stroke="%s" stroke-width="7" stroke-linecap="round"/>' % RC.SHADE)
    if state == "thinking":
        for i, r in enumerate((4, 6, 8)):
            b.append('<circle cx="%s" cy="%s" r="%s" fill="%s"/>' % (262 + i * 14, 58 - i * 10, r, RC.EDGE))
    if state == "happy":
        b.append('<path d="M 126 176 Q 160 204 194 176" fill="none" stroke="%s" stroke-width="22" stroke-linecap="round"/>' % RC.DARK)
        b.append('<path d="M 130 176 Q 160 200 190 176" fill="none" stroke="%s" stroke-width="10" stroke-linecap="round" stroke-dasharray="9 4"/>' % RC.TEETH)
    elif state == "thinking":
        b.append('<rect x="136" y="180" width="48" height="10" rx="5" fill="%s"/>' % RC.DARK)
    else:
        gap = {"neutral": 2, "angry": 0, "sleepy": 1}.get(state, LEVELS[level])
        b.append(RC.tooth_rows(112, 170, 96, gap, 6, 9))
    b.append('<rect width="320" height="28" fill="%s"/><line x1="0" y1="28" x2="320" y2="28" stroke="%s" stroke-width="2"/>' % (STRIP, RC.EDGE))
    return "".join(b)


PINK = "#ff8a9a"
EYES_C = ((88, 130), (232, 130))


def eye_c(cx, cy, state, key):
    """Cuter eye: a warm pink glow, a dark socket, a red eye with a big and a small highlight."""
    r_sock, r_eye = 46, 33
    out = ['<circle cx="%s" cy="%s" r="%s" fill="%s" opacity="0.22"/><circle cx="%s" cy="%s" r="%s" fill="%s" opacity="0.3"/>' % (cx, cy, r_sock + 12, PINK, cx, cy, r_sock + 6, PINK),
           '<circle cx="%s" cy="%s" r="%s" fill="%s" stroke="%s" stroke-width="4"/>' % (cx, cy, r_sock, RC.DARK, RC.EDGE)]
    ex, ey = (cx + 9, cy - 9) if state == "thinking" else (cx, cy)
    clip = '<clipPath id="c%s"><circle cx="%s" cy="%s" r="%s"/></clipPath>' % (key, cx, cy, r_sock - 2)
    if state == "happy":
        d = "M %s %s Q %s %s %s %s" % (cx - 28, cy + 8, cx, cy - 34, cx + 28, cy + 8)
        out.append('<path d="%s" fill="none" stroke="%s" stroke-width="16" stroke-linecap="round" opacity="0.3"/><path d="%s" fill="none" stroke="%s" stroke-width="8" stroke-linecap="round"/><path d="%s" fill="none" stroke="%s" stroke-width="3" stroke-linecap="round"/>' % (d, RC.RED, d, RC.RED, d, RC.HOT))
        return "".join(out)
    dy = 14 if state == "sleepy" else 0
    eye = (RC.red_eye(ex, ey + dy, r_eye, "neutral")
           + '<circle cx="%s" cy="%s" r="9" fill="#fff"/><circle cx="%s" cy="%s" r="4.5" fill="#fff"/>' % (ex - 11, ey + dy - 12, ex + 12, ey + dy + 11))
    out.append(clip + '<g clip-path="url(#c%s)">%s</g>' % (key, eye))
    if state == "sleepy":
        out.append('<g clip-path="url(#c%s)"><rect x="%s" y="%s" width="100" height="50" fill="%s"/></g>' % (key, cx - 50, cy - 56, RC.DARK))
        out.append('<line x1="%s" y1="%s" x2="%s" y2="%s" stroke="%s" stroke-width="4" stroke-linecap="round"/>' % (cx - 34, cy - 6, cx + 34, cy - 6, RC.SHADE))
    if state == "angry":
        out.append(RC.lid(cx, cy, r_sock, r_sock, -1 if key == "l" else 1, "k" + key))
    return "".join(out)


def body_cuter(state, level=2):
    b = ['<rect width="320" height="240" fill="%s"/><rect width="320" height="240" rx="16" fill="%s"/>' % (RC.BG, RC.CHROME),
         '<path d="M 40 30 Q 160 52 280 30" fill="none" stroke="%s" stroke-width="6" stroke-linecap="round" opacity="0.9"/>' % RC.LIGHT,
         '<path d="M 100 64 Q 160 74 220 64" fill="none" stroke="%s" stroke-width="4" stroke-linecap="round"/>' % RC.SHADE]
    for x in (18, 302):
        b.append('<circle cx="%s" cy="150" r="8" fill="%s" stroke="%s" stroke-width="2.5"/>' % (x, RC.SHADE, RC.EDGE))
    # heart-shaped bolt between the eyes
    b.append('<path d="M 160 100 C 148 90 148 78 156 78 C 159 78 160 81 160 82 C 160 81 161 78 164 78 C 172 78 172 90 160 100 Z" fill="%s" stroke="%s" stroke-width="2"/>' % (RC.RED, RC.EDGE))
    b.append('<ellipse cx="156" cy="82" rx="2.5" ry="1.8" fill="#fff"/>')
    b.append(eye_c(*EYES_C[0], state, "l") + eye_c(*EYES_C[1], state, "r"))
    for x in (160 - 132, 160 + 132):
        b.append('<ellipse cx="%s" cy="196" rx="16" ry="9" fill="%s" opacity="0.55"/>' % (x, PINK))
    if state == "angry":
        b.append('<line x1="48" y1="66" x2="128" y2="88" stroke="%s" stroke-width="7" stroke-linecap="round"/>' % RC.SHADE)
        b.append('<line x1="272" y1="66" x2="192" y2="88" stroke="%s" stroke-width="7" stroke-linecap="round"/>' % RC.SHADE)
    if state == "thinking":
        for i, r in enumerate((4, 6, 8)):
            b.append('<circle cx="%s" cy="%s" r="%s" fill="%s"/>' % (262 + i * 14, 66 - i * 10, r, RC.EDGE))
    if state in ("neutral", "happy", "sleepy", "thinking"):
        w, up = {"neutral": (22, 8), "happy": (28, 14), "sleepy": (16, 4), "thinking": (14, 0)}[state]
        d = "M %s 200 Q 160 %s %s 200" % (160 - w, 200 + up, 160 + w)
        b.append('<path d="%s" fill="none" stroke="%s" stroke-width="12" stroke-linecap="round"/><path d="%s" fill="none" stroke="%s" stroke-width="4" stroke-linecap="round" opacity="0.9"/>' % (d, RC.DARK, d, RC.TEETH))
    else:
        gap = 0 if state == "angry" else LEVELS[level]
        b.append(RC.tooth_rows(134, 188, 52, gap, 4, 8))
    b.append('<rect width="320" height="28" rx="0" fill="%s"/><line x1="0" y1="28" x2="320" y2="28" stroke="%s" stroke-width="2"/>' % (STRIP, RC.EDGE))
    return "".join(b)


STEEL = ("#c1c8d0", "#b0b8c2", "#9ea7b2", "#8a93a0")   # brushed steel in four stepped bands
SK_DARK, SK_MID = "#0a0c10", "#5d6672"
T_EYES = ((92, 130), (228, 130))


def rivet(x, y):
    return '<circle cx="%s" cy="%s" r="5" fill="#7a8491" stroke="#3b414c" stroke-width="2"/><circle cx="%s" cy="%s" r="1.8" fill="#e9edf1"/>' % (x, y, x - 1.5, y - 1.5)


def eye_t(cx, cy, state, key):
    """A deep dark socket with a bevel, a big red eye set inside it and one small highlight."""
    r_sock, r_eye = 45, 31
    out = ['<circle cx="%s" cy="%s" r="%s" fill="%s"/>' % (cx, cy + 3, r_sock + 5, "#6f7884"),
           '<circle cx="%s" cy="%s" r="%s" fill="%s" stroke="#1a1d22" stroke-width="5"/>' % (cx, cy, r_sock, SK_DARK)]
    ex, ey = (cx + 9, cy - 9) if state == "thinking" else (cx, cy)
    clip = '<clipPath id="t8%s"><circle cx="%s" cy="%s" r="%s"/></clipPath>' % (key, cx, cy, r_sock - 3)
    if state == "happy":
        d = "M %s %s Q %s %s %s %s" % (cx - 28, cy + 8, cx, cy - 34, cx + 28, cy + 8)
        out.append('<path d="%s" fill="none" stroke="%s" stroke-width="18" stroke-linecap="round" opacity="0.28"/><path d="%s" fill="none" stroke="%s" stroke-width="9" stroke-linecap="round"/><path d="%s" fill="none" stroke="%s" stroke-width="3" stroke-linecap="round"/>' % (d, RC.RED, d, RC.RED, d, RC.HOT))
        return "".join(out)
    dy = 15 if state == "sleepy" else 0
    eye = (RC.halo(ex, ey + dy, r_eye) + '<circle cx="%s" cy="%s" r="%s" fill="%s"/>' % (ex, ey + dy, r_eye, RC.RED)
           + '<circle cx="%s" cy="%s" r="%s" fill="%s"/>' % (ex, ey + dy, r_eye * 0.5, RC.HOT)
           + '<circle cx="%s" cy="%s" r="5" fill="#fff"/>' % (ex - 10, ey + dy - 11))
    out.append(clip + '<g clip-path="url(#t8%s)">%s</g>' % (key, eye))
    if state == "sleepy":
        out.append('<g clip-path="url(#t8%s)"><rect x="%s" y="%s" width="100" height="52" fill="%s"/></g>' % (key, cx - 50, cy - 58, SK_DARK))
        out.append('<line x1="%s" y1="%s" x2="%s" y2="%s" stroke="#6f7884" stroke-width="4" stroke-linecap="round"/>' % (cx - 36, cy - 6, cx + 36, cy - 6))
    if state == "angry":
        out.append(RC.lid(cx, cy, r_sock, r_sock, -1 if key == "l" else 1, "t" + key))
    return "".join(out)


def brow(cx, side, state):
    """The heavy brow ridge over a socket: a light top face and a dark underside, sloping toward the nose."""
    ox, ix = cx + 54 * side, cx - 46 * side
    oy, iy = {"angry": (68, 88), "happy": (64, 60), "sleepy": (74, 80), "thinking": (70, 74)}.get(state, (72, 78))
    pts = "%s,%s %s,%s %s,%s %s,%s" % (ox, oy, ix, iy, ix, iy + 17, ox, oy + 17)
    top = "%s,%s %s,%s %s,%s %s,%s" % (ox, oy, ix, iy, ix, iy + 6, ox, oy + 6)
    return '<polygon points="%s" fill="#6f7884" stroke="#3b414c" stroke-width="2.5" stroke-linejoin="round"/><polygon points="%s" fill="#e3e8ed"/>' % (pts, top)


def body_t800(state, level=3):
    b = ['<rect width="320" height="240" fill="#6f7884"/>']
    for y0, y1, col in ((28, 84, STEEL[0]), (84, 148, STEEL[1]), (148, 206, STEEL[2]), (206, 240, STEEL[3])):
        b.append('<rect y="%s" width="320" height="%s" fill="%s"/>' % (y0, y1 - y0, col))
    # temple panel seams, rivets and a scratch
    for x in (36, 284):
        b.append('<line x1="%s" y1="46" x2="%s" y2="176" stroke="%s" stroke-width="3"/><line x1="%s" y1="46" x2="%s" y2="176" stroke="#e3e8ed" stroke-width="1.5" opacity="0.7"/>' % (x, x, SK_MID, x + 3, x + 3))
    for x, y in ((18, 50), (302, 50), (18, 190), (302, 190), (52, 40), (268, 40)):
        b.append(rivet(x, y))
    b.append('<path d="M 238 56 L 266 80" stroke="#5d6672" stroke-width="2.5" stroke-linecap="round"/><path d="M 246 52 L 270 72" stroke="#e3e8ed" stroke-width="1.5" stroke-linecap="round"/>')
    # cheekbone shadows
    for cx in (T_EYES[0][0], T_EYES[1][0]):
        b.append('<path d="M %s 186 Q %s 204 %s 186" fill="none" stroke="%s" stroke-width="9" stroke-linecap="round" opacity="0.55"/>' % (cx - 36, cx, cx + 36, SK_MID))
    # nose hole
    b.append('<path d="M 160 148 L 148 170 L 172 170 Z" fill="%s" stroke="#3b414c" stroke-width="2"/>' % SK_DARK)
    b.append(eye_t(*T_EYES[0], state, "l") + eye_t(*T_EYES[1], state, "r"))
    b.append(brow(T_EYES[0][0], -1, state) + brow(T_EYES[1][0], 1, state))
    if state == "thinking":
        for i, r in enumerate((4, 6, 8)):
            b.append('<circle cx="%s" cy="%s" r="%s" fill="#3b414c"/>' % (262 + i * 14, 62 - i * 10, r))
    # exposed metal jaw with square teeth
    if state == "happy":
        gap, w, n = 3, 104, 7
    elif state == "thinking":
        gap, w, n = 0, 56, 4
    else:
        gap, w, n = {"neutral": 2, "angry": 0, "sleepy": 1}.get(state, LEVELS[level]), 88, 6
    x = 160 - w / 2
    b.append(RC.tooth_rows(x, 192, w, gap, n, 8))
    if state == "happy":
        for sx in (x - 4, x + w + 4):
            b.append('<line x1="%s" y1="193" x2="%s" y2="186" stroke="#3b414c" stroke-width="4" stroke-linecap="round"/>' % (sx, sx + (-4 if sx < 160 else 4)))
    b.append('<rect width="320" height="28" fill="%s"/><line x1="0" y1="28" x2="320" y2="28" stroke="%s" stroke-width="2"/>' % (STRIP, RC.EDGE))
    return "".join(b)


def render(variant):
    stem = "robo-t800" if variant == "t800" else "robo-b-" + variant
    out = ROOT / "docs" / "dev" / stem
    png = ROOT / "docs" / "dev" / (stem + ".png")
    sheet_svg = out / "sheet.svg"
    out.mkdir(parents=True, exist_ok=True)
    cells = []
    for i, state in enumerate(STATES):
        content = body_t800(state) if variant == "t800" else body_cuter(state) if variant == "cuter" else body(state, variant)
        (out / (state + ".svg")).write_text('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 320 240" width="320" height="240" role="img" aria-label="Robo B %s, %s">%s</svg>\n' % (variant, state, content))
        x, y = 20 + i % 3 * 420, 253 + 24 + i // 3 * 340
        cells.append('<svg x="%d" y="%d" width="400" height="300" viewBox="0 0 320 240">%s</svg>' % (x, y, content))
        cells.append('<text x="%d" y="%d" font-family="sans-serif" font-size="16" fill="#f5f6f7">%s / %s</text>' % (x, y - 8, variant, state))
    sheet_svg.write_text('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1280 1280" width="1280" height="1280"><rect width="1280" height="1280" fill="#10131a"/>%s</svg>\n' % "".join(cells))
    with tempfile.TemporaryDirectory() as tmp:
        subprocess.run(["qlmanage", "-t", "-s", "1280", "-o", tmp, str(sheet_svg)], check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        (pathlib.Path(tmp) / "sheet.svg.png").replace(png)
    subprocess.run(["sips", "-c", "770", "1280", str(png)], check=True, stdout=subprocess.DEVNULL)
    sheet_svg.unlink()
    print(png.relative_to(ROOT))


if __name__ == "__main__":
    for v in ("full", "round", "cuter", "t800"):
        render(v)
