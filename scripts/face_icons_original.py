"""The twelve approved Icons faces, drawn as in the first contact sheet (commit 69d8160a). Jesse approved them as drawn (2026-12-01).
Each draw function takes a mood (neutral or happy) and returns SVG for the 320 by 240 screen."""
import math

INK = "#1d1626"
BLUSH = "#ff8fa3"


def e(x, y, rx, ry, fill, extra=""):
    return '<ellipse cx="%g" cy="%g" rx="%g" ry="%g" fill="%s" %s/>' % (x, y, rx, ry, fill, extra)


def p(d, fill="none", stroke="none", sw=0, extra=""):
    return '<path d="%s" fill="%s" stroke="%s" stroke-width="%g" stroke-linecap="round" stroke-linejoin="round" %s/>' % (d, fill, stroke, sw, extra)


def r(x, y, w, h, fill, rx=0):
    return '<rect x="%g" y="%g" width="%g" height="%g" rx="%g" fill="%s"/>' % (x, y, w, h, rx, fill)


def blush(c=BLUSH, op=0.85):
    return e(48, 168, 17, 10, c, 'opacity="%g"' % op) + e(272, 168, 17, 10, c, 'opacity="%g"' % op)


def eye(cx, cy, rx=24, ry=28, iris="#3a2a1f", white="#ffffff", look=(0, 0), shine=True):
    out = e(cx, cy, rx, ry, white, 'stroke="%s" stroke-width="3"' % INK)
    ix, iy = cx + look[0], cy + look[1]
    out += e(ix, iy, rx * 0.62, ry * 0.62, iris)
    out += e(ix, iy, rx * 0.34, ry * 0.34, INK)
    if shine:
        out += e(ix - rx * 0.2, iy - ry * 0.22, rx * 0.16, ry * 0.16, "#fff")
    return out


def brow(x1, y1, x2, y2, col=INK, w=7):
    return p("M%g %gQ%g %g %g %g" % (x1, y1, (x1 + x2) / 2, min(y1, y2) - 10, x2, y2), stroke=col, sw=w)


def smile(y=190, w=34, col=INK, mood="neutral"):
    if mood == "happy":
        return p("M%g %gQ160 %g %g %g Q160 %g %g %g Z" % (160 - w, y - 4, y + 34, 160 + w, y - 4, y + 4, 160 - w, y - 4), "#c2185b", INK, 3) + e(160, y + 17, 15, 8, BLUSH)
    return p("M%g %gQ160 %g %g %g" % (160 - w / 2, y, y + 18, 160 + w / 2, y), stroke=col, sw=5)


def face_cracked(m):
    s = r(0, 0, 320, 240, "#b9bac4")
    s += p("M205 0 L205 60 L176 92 L176 130 L192 160", stroke=INK, sw=5)
    s += p("M235 150 L270 180 L270 240", stroke=INK, sw=5)
    s += blush("#ff9fb0", 0.7)
    s += eye(100, 112, 25, 28, "#5a3a22") + p("M62 82 L132 100", stroke=INK, sw=9)
    s += e(224, 112, 28, 30, "#fff", 'stroke="%s" stroke-width="3"' % INK) + e(224, 112, 22, 24, "#d5141a") + e(224, 112, 9, 10, "#5a0508") + e(217, 104, 5, 5, "#ffc9c9")
    s += p("M190 86 L262 66", stroke=INK, sw=9)
    return s + smile(190, 40, mood=m)


def face_goldroid(m):
    s = r(0, 0, 320, 240, "#f3bf2f")
    for cx in (100, 220):
        s += e(cx, 112, 40, 40, "#d3a21c", 'stroke="#a5760d" stroke-width="4"')
        for i in range(-30, 31, 10):
            s += '<line x1="%g" y1="%g" x2="%g" y2="%g" stroke="#a5760d" stroke-width="3"/>' % (cx + i, 112 - 36, cx + i, 112 + 36)
        s += e(cx, 112, 17, 17, "#fff", 'opacity="0.9"') + e(cx, 112, 11, 11, INK) + e(cx - 3, 108, 4, 4, "#fff")
    s += brow(66, 52, 134, 48, "#a5760d", 6) + brow(186, 48, 254, 52, "#a5760d", 6)
    s += blush("#ff9a8a", 0.7)
    return s + smile(188, 36, "#7a5206", m)


def face_sky(m):
    s = r(0, 0, 320, 240, "#e8e9f7")
    for cx in (100, 220):
        s += e(cx, 112, 34, 38, "#1b3f8f") + e(cx, 112, 28, 32, "#2f7ee0") + e(cx, 122, 17, 18, "#102a63") + e(cx - 8, 98, 8, 8, "#fff") + e(cx + 9, 130, 4, 4, "#bfe0ff")
    s += brow(62, 58, 130, 48, "#1f56b0", 6) + brow(190, 48, 258, 58, "#1f56b0", 6)
    s += blush()
    if m == "happy":
        return s + p("M138 180 Q160 232 182 180 Z", "#e0457b", "#1b3f8f", 4) + e(160, 192, 12, 6, "#ff8fa3")
    return s + p("M144 186 Q160 214 176 186", "#e0457b", "#1b3f8f", 4)


def face_night(m):
    s = r(0, 0, 320, 240, "#26252d")
    s += blush("#7a3b48", 0.8)
    for cx, sd in ((98, 1), (222, -1)):
        s += e(cx, 120, 30, 30, "#c9162b", 'stroke="#0d0d10" stroke-width="3"') + e(cx, 120, 15, 16, "#2a0509") + e(cx - 6 * sd, 112, 5, 5, "#ffb3b3")
    s += p("M52 84 L134 108 L134 90 L58 66 Z", INK, "#0d0d10", 3) + p("M268 84 L186 108 L186 90 L262 66 Z", INK, "#0d0d10", 3)
    if m == "happy":
        return s + p("M128 196 Q160 222 192 196", stroke="#e8e8ee", sw=5)
    return s + p("M130 200 Q160 188 190 200", stroke="#0d0d10", sw=5)


def face_elder(m):
    s = r(0, 0, 320, 240, "#9db36f")
    s += p("M104 38 Q160 22 216 38", stroke="#7d9150", sw=3) + p("M92 50 Q160 34 228 50", stroke="#7d9150", sw=3) + p("M110 62 Q160 48 210 62", stroke="#7d9150", sw=3)
    s += p("M30 86 Q60 56 128 90 Q80 78 30 100 Z", "#d3e0a9", "#7d9150", 3) + p("M290 86 Q260 56 192 90 Q240 78 290 100 Z", "#d3e0a9", "#7d9150", 3)
    s += blush()
    s += e(98, 126, 30, 30, "#f4f6e6", 'stroke="%s" stroke-width="3"' % INK) + e(98, 128, 20, 21, "#5c6330") + e(98, 128, 10, 11, INK) + e(92, 120, 5, 5, "#fff")
    s += e(222, 126, 30, 30, "#f4f6e6", 'stroke="%s" stroke-width="3"' % INK) + e(222, 128, 20, 21, "#5c6330") + e(222, 128, 10, 11, INK) + e(216, 120, 5, 5, "#fff")
    s += p("M70 100 Q98 88 128 102", "#9db36f", "#7d9150", 4) + p("M192 102 Q222 88 250 100", "#9db36f", "#7d9150", 4)
    if m == "happy":
        return s + p("M120 188 Q160 214 200 188", stroke="#4d5a2a", sw=5)
    return s + p("M130 190 Q160 204 190 190", stroke="#4d5a2a", sw=5)


def face_spark(m):
    s = r(0, 0, 320, 240, "#ffe44d")
    s += e(52, 168, 26, 26, "#ef4136") + e(268, 168, 26, 26, "#ef4136")
    s += brow(66, 58, 128, 52, "#7a5a06", 6) + brow(192, 52, 254, 58, "#7a5a06", 6)
    for cx in (98, 222):
        s += e(cx, 112, 22, 24, "#2a1608") + e(cx - 6, 104, 7, 7, "#fff")
    if m == "happy":
        return s + p("M124 172 Q160 238 196 172 Z", "#e0457b", INK, 4) + e(160, 196, 14, 8, "#ff8fa3")
    return s + p("M134 172 Q160 214 186 172 Q160 184 134 172 Z", "#e0457b", INK, 4)


def star(cx, cy, k, fill):
    pts = []
    for i in range(8):
        a = math.pi / 4 * i - math.pi / 2
        rad = k if i % 2 == 0 else k * 0.28
        pts.append("%.1f,%.1f" % (cx + math.cos(a) * rad, cy + math.sin(a) * rad))
    return '<polygon points="%s" fill="%s"/>' % (" ".join(pts), fill)


def face_stars(m):
    s = r(0, 0, 320, 240, "#ffb4cc")
    s += blush("#ff7fa0", 0.8)
    for cx in (100, 220):
        s += e(cx, 112, 22, 40, "#1b3a9a", 'stroke="#2a1530" stroke-width="4"') + e(cx, 120, 15, 30, "#3d6fe8") + star(cx, 100, 16, "#fff") + e(cx + 6, 140, 4, 4, "#bfe0ff")
    s += brow(68, 56, 132, 52, "#7a2a4a", 5) + brow(188, 52, 252, 56, "#7a2a4a", 5)
    if m == "happy":
        return s + p("M132 180 Q160 232 188 180 Z", "#e0457b", "#7a2a4a", 4)
    return s + p("M140 182 Q160 214 180 182", "#e0457b", "#7a2a4a", 4)


def face_handlebar(m):
    s = r(0, 0, 320, 240, "#ffcba4")
    s += blush("#ff9a8a", 0.7)
    s += brow(60, 50, 134, 44, "#4a2a12", 11) + brow(186, 44, 260, 50, "#4a2a12", 11)
    for cx in (100, 220):
        s += eye(cx, 106, 26, 30, "#2a76d2")
    s += e(160, 150, 18, 12, "#f3a98a")
    s += p("M160 170 Q110 148 70 176 Q104 204 160 184 Q216 204 250 176 Q210 148 160 170 Z", "#4a2a12", "#2c180a", 3)
    if m == "happy":
        return s + p("M136 196 Q160 226 184 196 Z", "#e0457b", INK, 3)
    return s + p("M144 198 Q160 210 176 198", stroke=INK, sw=4)


def face_swamp(m):
    s = r(0, 0, 320, 240, "#b4c838")
    s += blush("#ff9a8a", 0.7)
    s += brow(66, 56, 130, 48, "#53671a", 9) + brow(190, 48, 254, 56, "#53671a", 9)
    s += eye(100, 108, 26, 28, "#4a2e18") + eye(220, 108, 26, 28, "#4a2e18")
    s += p("M138 140 Q160 126 182 140", stroke="#76901f", sw=4) + e(160, 150, 26, 14, "#a4ba2e", 'stroke="#76901f" stroke-width="4"')
    if m == "happy":
        return s + p("M90 176 Q160 238 230 176 Z", "#e0457b", "#53671a", 4)
    return s + p("M96 180 Q160 226 224 180", stroke="#53671a", sw=6)


def face_moon(m):
    s = r(0, 0, 320, 240, "#74b1e8")
    s += p("M74 78 Q96 44 126 76", stroke="#5aa0dc", sw=3) + p("M194 76 Q224 44 246 78", stroke="#5aa0dc", sw=3)
    s += blush()
    s += e(98, 112, 38, 46, "#a9d4f5") + e(222, 112, 38, 46, "#a9d4f5")
    s += e(98, 114, 28, 36, "#0f1e3d", 'transform="rotate(-8 98 114)"') + e(222, 114, 28, 36, "#0f1e3d", 'transform="rotate(8 222 114)"')
    s += e(88, 98, 9, 11, "#fff") + e(212, 98, 9, 11, "#fff") + e(106, 130, 4, 4, "#bfe0ff") + e(230, 130, 4, 4, "#bfe0ff")
    s += e(160, 152, 22, 15, "#1d3a7a")
    if m == "happy":
        return s + p("M124 182 Q160 236 196 182 Z", "#e0457b", "#1d3a7a", 4)
    return s + p("M136 184 Q160 214 184 184", "#e0457b", "#1d3a7a", 4)


def face_newt(m):
    s = r(0, 0, 320, 240, "#f79b3d")
    s += blush("#ffc2a0", 0.9)
    s += brow(62, 62, 132, 54, "#7a3d0a", 6) + brow(188, 54, 258, 62, "#7a3d0a", 6)
    s += e(100, 118, 34, 38, "#fff", 'stroke="%s" stroke-width="3"' % INK) + e(220, 118, 34, 38, "#fff", 'stroke="%s" stroke-width="3"' % INK)
    s += e(110, 112, 16, 18, "#2a1608") + e(228, 112, 16, 18, "#2a1608") + e(105, 104, 5, 5, "#fff") + e(223, 104, 5, 5, "#fff")
    if m == "happy":
        return s + p("M144 184 Q160 214 176 184 Z", "#e0457b", INK, 3)
    return s + e(160, 188, 8, 12, "#7a3d0a")


def face_mask(m):
    s = r(0, 0, 320, 240, "#b79de0")
    s += blush("#ffa0c0", 0.8)
    s += p("M30 84 Q60 62 120 80 Q160 92 200 80 Q260 62 290 84 Q282 138 214 142 Q180 142 160 118 Q140 142 106 142 Q38 138 30 84 Z", "#1c1824", "#0d0b12", 3)
    for cx, sd in ((100, 1), (220, -1)):
        s += e(cx, 108, 30, 22, "#fff", 'transform="rotate(%d %g 108)"' % (10 * sd, cx)) + e(cx + 6 * sd, 110, 11, 13, INK) + e(cx + 2 * sd, 104, 4, 4, "#fff")
    s += brow(58, 54, 132, 62, "#4c3a78", 6) + brow(188, 62, 262, 54, "#4c3a78", 6)
    if m == "happy":
        return s + p("M132 176 Q160 212 188 176 Z", "#e0457b", INK, 3)
    return s + p("M146 180 Q160 192 174 180", stroke=INK, sw=4)
