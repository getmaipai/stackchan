"""Part library for the themed face pack sheets: eyes, mouths, noses, brows, heads and extras as flat SVG.

Every face in a pack is a spec (a dict of part ids plus a palette). Parts are drawn on the robot's 320 by 240 screen;
the upper 24 pixels stay clear for the status row. The variety rule (Jesse, 2026-12-01) is checked by variety():
no two faces in a pack share the same (eyes, mouth, nose) and no part id (other than "none") is used by more than 3 faces.
"""
import math

INK = "#1d1626"
MAX_USES = 3


def e(x, y, rx, ry, fill, extra=""):
    return '<ellipse cx="%g" cy="%g" rx="%g" ry="%g" fill="%s" %s/>' % (x, y, rx, ry, fill, extra)


def p(d, fill="none", stroke="none", sw=0, extra=""):
    return ('<path d="%s" fill="%s" stroke="%s" stroke-width="%g" stroke-linecap="round" stroke-linejoin="round" %s/>'
            % (d, fill, stroke, sw, extra))


def r(x, y, w, h, fill, rx=0, extra=""):
    return '<rect x="%g" y="%g" width="%g" height="%g" rx="%g" fill="%s" %s/>' % (x, y, w, h, rx, fill, extra)


def ln(x1, y1, x2, y2, col, w):
    return '<line x1="%g" y1="%g" x2="%g" y2="%g" stroke="%s" stroke-width="%g" stroke-linecap="round"/>' % (x1, y1, x2, y2, col, w)


def star(cx, cy, k, fill, points=4, inner=0.28):
    pts = []
    for i in range(points * 2):
        a = math.pi / points * i - math.pi / 2
        rad = k if i % 2 == 0 else k * inner
        pts.append("%.1f,%.1f" % (cx + math.cos(a) * rad, cy + math.sin(a) * rad))
    return '<polygon points="%s" fill="%s"/>' % (" ".join(pts), fill)


LX, RX, EY = 100, 220, 112


def _pair(fn):
    return "".join(fn(cx, sd) for cx, sd in ((LX, -1), (RX, 1)))


# ---- eyes: fn(pal, mood) -> svg ----
def eyes_oval_lash(P, m):
    def one(cx, sd):
        s = e(cx, EY, 26, 36, "#fff", 'stroke="%s" stroke-width="3"' % INK) + e(cx, EY + 4, 17, 25, P["iris"]) + e(cx, EY + 6, 9, 14, INK)
        s += e(cx - 6, EY - 8, 6, 6, "#fff")
        for k in (-1, 0, 1):
            s += ln(cx + sd * 22, EY - 22 + k * 9, cx + sd * 36, EY - 30 + k * 12, INK, 4)
        return s
    return _pair(one)


def eyes_star_pupil(P, m):
    return _pair(lambda cx, sd: e(cx, EY, 28, 30, "#fff", 'stroke="%s" stroke-width="3"' % INK) + star(cx, EY, 22, P["iris"], 5, 0.45) + e(cx - 4, EY - 5, 4, 4, "#fff"))


def eyes_glossy2(P, m):
    return _pair(lambda cx, sd: e(cx, EY, 32, 38, INK) + e(cx, EY + 2, 24, 30, P["iris"]) + e(cx - 9, EY - 14, 9, 11, "#fff") + e(cx + 10, EY + 16, 5, 5, "#ffffffcc"))


def eyes_half_lid(P, m):
    def one(cx, sd):
        s = e(cx, EY + 4, 28, 28, "#f4f6e6", 'stroke="%s" stroke-width="3"' % INK) + e(cx, EY + 8, 16, 16, P["iris"]) + e(cx, EY + 9, 8, 8, INK)
        return s + p("M%g %gQ%g %g %g %gL%g %gL%g %gZ" % (cx - 30, EY + 6, cx, EY - 24, cx + 30, EY + 6, cx + 32, EY - 28, cx - 32, EY - 28), P["lid"], INK, 3)
    return _pair(one)


def eyes_tiny_dots(P, m):
    return _pair(lambda cx, sd: e(cx, EY, 9, 11, INK) + e(cx - 3, EY - 4, 3, 3, "#fff"))


def eyes_bulge(P, m):
    def one(cx, sd):
        cx = cx + sd * 10
        return e(cx, EY - 6, 36, 36, "#fff", 'stroke="%s" stroke-width="3"' % INK) + e(cx - sd * 8, EY - 4, 13, 13, INK) + e(cx - sd * 11, EY - 8, 4, 4, "#fff")
    return _pair(one)


def eyes_slit(P, m):
    return _pair(lambda cx, sd: e(cx, EY, 30, 28, P["iris"], 'stroke="%s" stroke-width="3"' % INK) + e(cx, EY, 5, 25, INK))


def eyes_squint(P, m):
    return _pair(lambda cx, sd: p("M%g %gQ%g %g %g %g" % (cx - 28, EY + 4, cx, EY - 26, cx + 28, EY + 4), stroke=INK, sw=8))


def eyes_x(P, m):
    return _pair(lambda cx, sd: ln(cx - 20, EY - 20, cx + 20, EY + 20, INK, 9) + ln(cx + 20, EY - 20, cx - 20, EY + 20, INK, 9))


def eyes_spiral(P, m):
    def one(cx, sd):
        d = "M%g %g" % (cx, EY)
        for i in range(1, 36):
            a = i * 0.5
            rad = 1.0 * i * 0.75
            d += "L%.1f %.1f" % (cx + math.cos(a) * rad, EY + math.sin(a) * rad)
        return e(cx, EY, 28, 28, "#fff", 'stroke="%s" stroke-width="3"' % INK) + p(d, stroke=P["iris"], sw=4)
    return _pair(one)


def eyes_sparkle(P, m):
    return _pair(lambda cx, sd: e(cx, EY, 30, 32, P["iris"], 'stroke="%s" stroke-width="3"' % INK) + star(cx - 4, EY - 4, 20, "#fff", 4, 0.22) + e(cx + 12, EY + 14, 4, 4, "#fff"))


def eyes_shades(P, m):
    return (p("M54 90 Q160 78 266 90 L262 126 Q240 150 210 132 L190 108 L130 108 L110 132 Q80 150 58 126 Z", INK, "#000", 3)
            + p("M72 98 L98 98 L88 118Z", "#ffffff55") + p("M192 98 L218 98 L208 118Z", "#ffffff55"))


def eyes_goggles(P, m):
    def one(cx, sd):
        s = e(cx, EY, 40, 40, P["frame"], 'stroke="%s" stroke-width="3"' % INK) + e(cx, EY, 32, 32, "#cfe8ff")
        for i in range(-28, 29, 8):
            s += ln(cx + i, EY - 30, cx + i, EY + 30, "#9bbbe0", 2)
        return s + e(cx, EY, 15, 15, "#fff") + e(cx, EY, 10, 10, INK) + e(cx - 3, EY - 3, 3, 3, "#fff")
    return ln(60, EY, 260, EY, P["frame"], 10) + _pair(one)


def eyes_monocle(P, m):
    s = e(LX, EY, 22, 24, "#fff", 'stroke="%s" stroke-width="3"' % INK) + e(LX, EY + 2, 12, 13, P["iris"]) + e(LX, EY + 2, 6, 7, INK)
    s += e(RX, EY, 32, 34, "#fff", 'stroke="%s" stroke-width="3"' % INK) + e(RX, EY + 2, 18, 20, P["iris"]) + e(RX, EY + 2, 9, 10, INK) + e(RX - 5, EY - 7, 5, 5, "#fff")
    s += e(RX, EY, 42, 44, "none", 'stroke="#c9a227" stroke-width="5"') + p("M%g %gQ%g %g %g %g" % (RX + 20, EY + 40, RX + 34, EY + 84, RX + 18, EY + 110), stroke="#c9a227", sw=3)
    return s


def eyes_one_big(P, m):
    return e(160, EY + 4, 64, 54, "#fff", 'stroke="%s" stroke-width="4"' % INK) + e(160, EY + 6, 36, 36, P["iris"]) + e(160, EY + 6, 18, 18, INK) + e(146, EY - 8, 9, 9, "#fff")


def eyes_visor(P, m):
    return (r(48, 84, 224, 54, "#0e1722", 27, 'stroke="%s" stroke-width="4"' % P["frame"])
            + r(60, 92, 200, 38, "#133a4a", 19) + e(124, 111, 17, 17, P["iris"]) + e(124, 111, 7, 7, "#fff") + ln(170, 111, 250, 111, P["iris"] + "88", 6))


def eyes_closed_happy(P, m):
    return _pair(lambda cx, sd: p("M%g %gQ%g %g %g %g" % (cx - 26, EY + 10, cx, EY - 28, cx + 26, EY + 10), stroke=INK, sw=8))


def eyes_heart(P, m):
    def one(cx, sd):
        return p("M%g %gC%g %g %g %g %g %gC%g %g %g %g %g %gZ" % (cx, EY + 28, cx - 44, EY, cx - 26, EY - 40, cx, EY - 14, cx + 26, EY - 40, cx + 44, EY, cx, EY + 28), P["iris"], INK, 3) + e(cx - 12, EY - 12, 5, 5, "#fff")
    return _pair(one)


def eyes_cross(P, m):
    return _pair(lambda cx, sd: e(cx, EY, 26, 26, "#fff", 'stroke="%s" stroke-width="3"' % INK) + e(cx, EY, 11, 11, INK) + ln(cx - 30, EY, cx + 30, EY, INK, 3) + ln(cx, EY - 30, cx, EY + 30, INK, 3))


def eyes_tall(P, m):
    return _pair(lambda cx, sd: r(cx - 13, EY - 40, 26, 80, INK, 13) + e(cx - 4, EY - 22, 5, 7, "#fff"))


def eyes_sleepy_lines(P, m):
    return _pair(lambda cx, sd: p("M%g %gQ%g %g %g %g" % (cx - 26, EY - 6, cx, EY + 22, cx + 26, EY - 6), stroke=INK, sw=8))


EYES = {k[5:]: v for k, v in globals().items() if k.startswith("eyes_") and callable(v)}


# ---- mouths: fn(pal, mood, y) ----
def _mouth_y(m):
    return 190


def mouth_toothy_grin(P, m):
    y = 178
    shape = "M96 %gQ160 %g 224 %gQ160 %g 96 %gZ" % (y, y + 70, y, y + 6, y)
    return ('<clipPath id="tg"><path d="%s"/></clipPath>' % shape + p(shape, "#fff", "none", 0)
            + '<g clip-path="url(#tg)">' + ln(96, y + 18, 224, y + 18, INK, 3) + "".join(ln(x, y, x, y + 60, INK, 3) for x in (128, 160, 192)) + "</g>"
            + p(shape, "none", INK, 4))


def mouth_cat(P, m):
    return p("M122 188Q140 210 160 188Q180 210 198 188", stroke=INK, sw=5) + ln(160, 172, 160, 188, INK, 4)


def mouth_open_d(P, m):
    return p("M122 176L198 176Q198 224 160 224Q122 224 122 176Z", P["mouthin"], INK, 4) + e(160, 214, 20, 8, P["tongue"])


def mouth_smirk(P, m):
    return p("M128 196Q166 204 204 180", stroke=INK, sw=6) + ln(204, 180, 210, 172, INK, 5)


def mouth_flat(P, m):
    return ln(124, 196, 196, 196, INK, 7)


def mouth_tongue(P, m):
    return p("M118 184Q160 204 202 184", stroke=INK, sw=5) + p("M148 192L148 214Q160 232 172 214L172 192Z", P["tongue"], INK, 3) + ln(160, 196, 160, 212, "#b0204f", 3)


def mouth_buck(P, m):
    return p("M122 184Q160 206 198 184", stroke=INK, sw=5) + r(146, 192, 14, 22, "#fff", 3, 'stroke="%s" stroke-width="3"' % INK) + r(162, 192, 14, 22, "#fff", 3, 'stroke="%s" stroke-width="3"' % INK)


def mouth_fangs(P, m):
    return p("M116 188Q160 176 204 188", stroke=INK, sw=5) + p("M128 186L136 206L144 186Z", "#fff", INK, 3) + p("M176 186L184 206L192 186Z", "#fff", INK, 3)


def mouth_tiny_o(P, m):
    return e(160, 196, 10, 12, P["mouthin"], 'stroke="%s" stroke-width="4"' % INK)


def mouth_zigzag(P, m):
    return p("M112 196L130 182L148 200L166 182L184 200L202 184L214 196", stroke=INK, sw=5)


def mouth_sideways(P, m):
    return p("M118 200Q176 214 214 184", stroke=INK, sw=6) + e(204, 190, 10, 7, P["mouthin"], 'stroke="%s" stroke-width="3" transform="rotate(-32 204 190)"' % INK)


def mouth_wavy(P, m):
    return p("M112 196Q128 182 144 196T176 196T208 196", stroke=INK, sw=5)


def mouth_pout(P, m):
    return e(160, 198, 20, 10, P["mouthin"], 'stroke="%s" stroke-width="4"' % INK) + p("M144 197Q160 191 176 197", stroke="#ffffff88", sw=3)


def mouth_beak_smile(P, m):
    return p("M124 186Q160 220 196 186", stroke=INK, sw=6)


def mouth_gap(P, m):
    return p("M116 184Q160 222 204 184Z", "#fff", INK, 4) + r(152, 186, 16, 12, P["mouthin"], 0)


def mouth_big_smile(P, m):
    return p("M104 180Q160 236 216 180", stroke=INK, sw=7) + p("M104 180L98 172M216 180L222 172", stroke=INK, sw=5)


MOUTHS = {k[6:]: v for k, v in globals().items() if k.startswith("mouth_") and callable(v)}


# ---- noses: fn(pal) ----
def nose_none(P):
    return ""


def nose_dot(P):
    return e(160, 152, 5, 5, INK)


def nose_triangle(P):
    return p("M148 158L172 158L160 140Z", P["nose"], INK, 3)


def nose_big_round(P):
    return e(160, 150, 22, 18, P["nose"], 'stroke="%s" stroke-width="3"' % INK) + e(153, 144, 6, 4, "#ffffffaa")


def nose_button(P):
    return e(160, 152, 9, 7, P["nose"], 'stroke="%s" stroke-width="2.5"' % INK)


def nose_snout(P):
    return e(160, 158, 38, 24, P["nose"], 'stroke="%s" stroke-width="3"' % INK) + e(148, 156, 5, 7, INK) + e(172, 156, 5, 7, INK)


def nose_long(P):
    return p("M152 118Q144 156 140 162Q160 172 180 162Q172 156 168 118", P["nose"], INK, 3)


def nose_beak(P):
    return p("M138 140L182 140L160 176Z", "#f6b21c", INK, 3) + ln(144, 148, 176, 148, "#c68a0a", 2)


def nose_pig(P):
    return e(160, 156, 26, 18, P["nose"], 'stroke="%s" stroke-width="3"' % INK) + e(151, 156, 4, 6, INK) + e(169, 156, 4, 6, INK)


def nose_slits(P):
    return ln(150, 150, 152, 160, INK, 4) + ln(170, 150, 168, 160, INK, 4)


def nose_hook(P):
    return p("M158 126Q176 150 160 160Q150 160 148 154", stroke=INK, sw=5)


NOSES = {k[5:]: v for k, v in globals().items() if k.startswith("nose_") and callable(v)}


# ---- brows: fn(pal) ----
def brow_none(P):
    return ""


def _b(x1, y1, x2, y2, col, w, lift=10):
    return p("M%g %gQ%g %g %g %g" % (x1, y1, (x1 + x2) / 2, min(y1, y2) - lift, x2, y2), stroke=col, sw=w)


def brow_arched(P):
    return _b(64, 62, 132, 56, P["brow"], 6) + _b(188, 56, 256, 62, P["brow"], 6)


def brow_angry(P):
    return ln(62, 54, 134, 80, P["brow"], 9) + ln(258, 54, 186, 80, P["brow"], 9)


def brow_worried(P):
    return ln(64, 78, 134, 54, P["brow"], 7) + ln(256, 78, 186, 54, P["brow"], 7)


def brow_thick(P):
    return _b(60, 58, 136, 52, P["brow"], 13, 4) + _b(184, 52, 260, 58, P["brow"], 13, 4)


def brow_raised(P):
    return _b(64, 66, 132, 62, P["brow"], 6, 4) + _b(188, 38, 256, 52, P["brow"], 6, 14)


def brow_unibrow(P):
    return _b(70, 62, 250, 62, P["brow"], 12, 10)


def brow_dots(P):
    return e(100, 60, 6, 6, P["brow"]) + e(220, 60, 6, 6, P["brow"])


BROWS = {k[5:]: v for k, v in globals().items() if k.startswith("brow_") and callable(v)}


# ---- heads: fn(pal) -> svg drawn first; background is pal["bg"], rim is pal["rim"] ----
def head_full(P):
    return r(0, 0, 320, 240, P["bg"])


def _frame(P, inner):
    return r(0, 0, 320, 240, P["rim"]) + inner


def head_round(P):
    return _frame(P, e(160, 130, 150, 112, P["bg"]))


def head_square_tv(P):
    return _frame(P, r(14, 28, 292, 204, P["bg"], 30))


def head_bean(P):
    return _frame(P, p("M20 140Q10 40 120 30Q230 20 300 80Q316 190 220 226Q110 240 20 140Z", P["bg"]))


def head_hexagon(P):
    return _frame(P, '<polygon points="70,30 250,30 308,130 250,232 70,232 12,130" fill="%s"/>' % P["bg"])


def head_egg(P):
    return _frame(P, p("M160 26Q282 26 296 140Q290 232 160 232Q30 232 24 140Q38 26 160 26Z", P["bg"]))


def head_pill(P):
    return _frame(P, r(8, 36, 304, 190, P["bg"], 95))


def head_shield(P):
    return _frame(P, p("M20 34L300 34L300 130Q300 210 160 234Q20 210 20 130Z", P["bg"]))


def head_cloud(P):
    return _frame(P, p("M60 60Q70 28 120 36Q160 14 200 36Q250 26 262 66Q310 80 300 130Q312 190 262 196Q250 232 200 220Q160 240 120 220Q70 232 56 196Q8 190 20 130Q10 80 60 60Z", P["bg"]))


HEADS = {k[5:]: v for k, v in globals().items() if k.startswith("head_") and callable(v)}


# ---- extras (hair, ears, horns, cracks, freckles, stripes, marks): fn(pal) ----
def x_none(P):
    return ""


def x_crack(P):
    return p("M205 0L205 60L176 92L176 130L192 160", stroke=INK, sw=5) + p("M235 150L270 180L270 240", stroke=INK, sw=5)


def x_cheeks(P):
    return e(48, 168, 26, 26, P["cheek"]) + e(272, 168, 26, 26, P["cheek"])


def x_blush(P):
    return e(60, 166, 18, 10, P["cheek"], 'opacity="0.85"') + e(260, 166, 18, 10, P["cheek"], 'opacity="0.85"')


def x_freckles(P):
    s = ""
    for dx in (-14, 0, 14):
        for dy in (0, 10):
            s += e(62 + dx, 158 + dy + (dx % 3), 3, 3, P["cheek"]) + e(258 + dx, 158 + dy + (dx % 3), 3, 3, P["cheek"])
    return s


def x_stripes(P):
    return "".join(p("M%g 30L%g 70" % (x, x + 6), stroke=P["cheek"], sw=9) for x in (136, 160, 184)) + p("M22 150L52 156M22 172L52 172", stroke=P["cheek"], sw=7) + p("M298 150L268 156M298 172L268 172", stroke=P["cheek"], sw=7)


def x_cat_ears(P):
    return p("M26 70L40 4L100 38Z", P["rim"], INK, 3) + p("M294 70L280 4L220 38Z", P["rim"], INK, 3) + p("M42 52L48 20L74 38Z", P["cheek"]) + p("M278 52L272 20L246 38Z", P["cheek"])


def x_round_ears(P):
    return e(34, 40, 28, 28, P["rim"], 'stroke="%s" stroke-width="3"' % INK) + e(286, 40, 28, 28, P["rim"], 'stroke="%s" stroke-width="3"' % INK) + e(34, 40, 14, 14, P["cheek"]) + e(286, 40, 14, 14, P["cheek"])


def x_long_ears(P):
    return p("M64 92Q40 30 76 26Q108 36 104 92Z", P["rim"], INK, 3) + p("M256 92Q280 30 244 26Q212 36 216 92Z", P["rim"], INK, 3)


def x_big_ears(P):
    return p("M30 86Q-6 60 18 24Q58 50 78 80Z", P["rim"], INK, 3) + p("M290 86Q326 60 302 24Q262 50 242 80Z", P["rim"], INK, 3)


def x_horns(P):
    return p("M70 52Q40 20 52 -4Q90 14 104 46Z", "#f4e6c4", INK, 3) + p("M250 52Q280 20 268 -4Q230 14 216 46Z", "#f4e6c4", INK, 3)


def x_antenna(P):
    return ln(160, 28, 160, 6, INK, 5) + e(160, 6, 8, 8, P["cheek"], 'stroke="%s" stroke-width="3"' % INK)


def x_bolts(P):
    return r(10, 96, 14, 36, "#9aa0ac", 3, 'stroke="%s" stroke-width="3"' % INK) + r(296, 96, 14, 36, "#9aa0ac", 3, 'stroke="%s" stroke-width="3"' % INK)


def x_hair_tuft(P):
    return p("M140 36Q130 8 150 6Q150 20 160 28Q166 8 186 10Q176 24 184 38Z", P["hair"], INK, 3)


def x_hair_bangs(P):
    return p("M30 26Q160 -10 290 26L290 62Q230 36 160 70Q90 36 30 62Z", P["hair"], INK, 3)


def x_hair_spikes(P):
    return p("M40 40L58 2L88 36L116 -4L146 34L178 -6L206 34L238 0L262 38L284 6L290 44Z", P["hair"], INK, 3)


def x_hair_bowl(P):
    return p("M14 80Q10 20 160 14Q310 20 306 80Q290 50 250 54Q200 70 160 52Q120 70 70 54Q30 50 14 80Z", P["hair"], INK, 3)


def x_mohawk(P):
    return p("M130 40L136 -10L150 24L160 -16L170 24L184 -10L190 40Z", P["hair"], INK, 3)


def x_mustache(P):
    return p("M160 172Q110 150 70 178Q104 206 160 188Q216 206 250 178Q210 150 160 172Z", P["hair"], INK, 3)


def x_wrinkles(P):
    return "".join(p("M%g %gQ160 %g %g %g" % (x0, y, y - 14, 320 - x0, y), stroke=P["rim"], sw=3) for x0, y in ((104, 38), (92, 50), (110, 62)))


def x_scar(P):
    return ln(66, 70, 98, 150, "#c24a4a", 5) + ln(60, 100, 82, 96, "#c24a4a", 4) + ln(68, 124, 90, 120, "#c24a4a", 4)


def x_tears(P):
    return p("M78 150Q70 170 78 178Q86 170 78 150Z", "#7fc8ff") + p("M242 150Q234 170 242 178Q250 170 242 150Z", "#7fc8ff")


def x_sweat(P):
    return p("M278 50Q268 72 278 82Q290 72 278 50Z", "#7fc8ff", INK, 2)


def x_ear_phones(P):
    return p("M30 120Q30 24 160 24Q290 24 290 120", stroke=INK, sw=8) + r(14, 100, 26, 52, P["cheek"], 10, 'stroke="%s" stroke-width="3"' % INK) + r(280, 100, 26, 52, P["cheek"], 10, 'stroke="%s" stroke-width="3"' % INK)


def x_tusks(P):
    return p("M130 200L120 232L146 206Z", "#fff", INK, 3) + p("M190 200L200 232L174 206Z", "#fff", INK, 3)


def x_leaf(P):
    return p("M160 30Q190 -10 226 6Q200 40 160 30Z", "#5aa84a", INK, 3) + ln(160, 30, 214, 12, INK, 2)


def x_halo(P):
    return e(160, 14, 52, 9, "none", 'stroke="#ffd84a" stroke-width="7"')


def x_snow(P):
    return "".join(star(x, y, 8, "#ffffff", 6, 0.3) for x, y in ((30, 60), (290, 70), (54, 210), (268, 206), (160, 232)))


def x_stars_bg(P):
    return "".join(star(x, y, k, "#ffffffcc", 4, 0.3) for x, y, k in ((34, 56, 9), (288, 52, 11), (46, 206, 7), (276, 204, 9)))


def x_hearts_bg(P):
    return "".join(p("M%g %gC%g %g %g %g %g %gC%g %g %g %g %g %gZ" % (x, y + 6 * k, x - 9 * k, y - 4 * k, x - 5 * k, y - 12 * k, x, y - 5 * k, x + 5 * k, y - 12 * k, x + 9 * k, y - 4 * k, x, y + 6 * k), "#ffffffbb") for x, y, k in ((34, 56, 1.6), (288, 54, 1.9), (46, 206, 1.3), (276, 204, 1.6)))


def x_gem(P):
    return '<polygon points="160,30 172,44 160,58 148,44" fill="%s" stroke="%s" stroke-width="3"/>' % (P["cheek"], INK)


def x_sunray(P):
    return "".join(ln(160 + math.cos(a) * 128, 112 + math.sin(a) * 100, 160 + math.cos(a) * 150, 112 + math.sin(a) * 118, "#ffffff99", 6) for a in [i * math.pi / 6 for i in range(12)])


def x_bandage(P):
    return r(70, 142, 40, 14, "#f2d3a6", 3, 'stroke="%s" stroke-width="2" transform="rotate(-12 90 150)"' % INK)


def x_circuit(P):
    return p("M20 200L60 200L76 184L120 184", stroke=P["cheek"], sw=3) + p("M300 200L260 200L244 184L200 184", stroke=P["cheek"], sw=3) + e(120, 184, 4, 4, P["cheek"]) + e(200, 184, 4, 4, P["cheek"])


def x_dpad(P):
    return r(24, 190, 40, 12, P["cheek"], 2) + r(38, 176, 12, 40, P["cheek"], 2) + e(268, 186, 9, 9, P["cheek"]) + e(290, 204, 9, 9, P["cheek"])


def x_muzzle(P):
    return e(160, 178, 78, 52, P["muz"], 'stroke="%s" stroke-width="3"' % INK)


def x_eye_patches(P):
    return e(100, 112, 50, 58, P["patch"], 'transform="rotate(-18 100 112)"') + e(220, 112, 50, 58, P["patch"], 'transform="rotate(18 220 112)"')


def x_forehead_mark(P):
    return p("M160 28L184 62L160 92L136 62Z", P["cheek"], INK, 3)


EXTRAS = {k[2:]: v for k, v in globals().items() if k.startswith("x_") and callable(v)}


# bolder features: most eyes and mouths are drawn larger (Jesse approved the polished Cartoon sheet, 2026-12-01)
EYE_SCALE = {"tiny_dots": 1.7, "tall": 1.25, "squint": 1.3, "closed_happy": 1.3, "sleepy_lines": 1.3, "heart": 1.2, "star_pupil": 1.2,
             "half_lid": 1.15, "slit": 1.15, "sparkle": 1.2, "x": 1.3, "cross": 1.15, "oval_lash": 1.1, "spiral": 1.15}
MOUTH_SCALE = {"cat": 1.3, "tiny_o": 1.5, "flat": 1.2, "smirk": 1.2, "zigzag": 1.2, "wavy": 1.25, "pout": 1.4, "fangs": 1.25, "buck": 1.3,
               "sideways": 1.1, "beak_smile": 1.2, "tongue": 1.2, "gap": 1.2, "open_d": 1.15}


def _scaled(svg, k, cx, cy):
    if k == 1.0:
        return svg
    return '<g transform="translate(%g %g) scale(%g) translate(%g %g)">%s</g>' % (cx, cy, k, -cx, -cy, svg)


def render(spec, mood="neutral"):
    """Return the face as the inside of an SVG element. spec: head, eyes, mouth, nose, brow, extras, pal.
    A spec with a draw key is one of the hand-drawn Icons faces (scripts/face_icons_original.py)."""
    if spec.get("draw"):
        import face_icons_original as _o
        return getattr(_o, "face_" + spec["draw"])(mood)
    P = dict(DEFAULT_PAL)
    P.update(spec["pal"])
    s = head_full(P)  # the face fills the whole screen with one background color: no separate head shape (Jesse, 2026-12-01)
    back = [x for x in spec.get("extras", []) if x in ("stripes", "stars_bg", "hearts_bg", "snow", "sunray", "wrinkles", "circuit", "dpad", "muzzle", "eye_patches")]
    for x in back:
        s += EXTRAS[x](P)
    s += _scaled(EYES[spec["eyes"]](P, mood), EYE_SCALE.get(spec["eyes"], 1.0), 160, 112)
    s += BROWS[spec.get("brow", "none")](P)
    s += NOSES[spec.get("nose", "none")](P)
    s += _scaled(MOUTHS[spec["mouth"]](P, mood), MOUTH_SCALE.get(spec["mouth"], 1.0), 160, 195)
    for x in spec.get("extras", []):
        if x not in back:
            s += EXTRAS[x](P)
    return s


DEFAULT_PAL = {"bg": "#e8e9f7", "rim": "#aeb2d6", "iris": "#2f7ee0", "lid": "#b9c28e", "frame": "#5b6270", "brow": "#3a2a1f",
               "nose": "#f3a98a", "cheek": "#ff8fa3", "hair": "#4a2a12", "mouthin": "#8a1c3d", "tongue": "#ff6b8e", "muz": "#fff3e0", "patch": "#2a2a34"}


def parts_of(spec):
    """Every non-none part id of a face, as (kind, id) pairs."""
    out = [("eyes", spec["eyes"]), ("mouth", spec["mouth"]), ("head", spec.get("head", "full"))]
    for kind in ("nose", "brow"):
        v = spec.get(kind, "none")
        if v != "none":
            out.append((kind, v))
    out += [("extra", x) for x in spec.get("extras", [])]
    return out


def variety(specs):
    """Check the variety rule. Returns (problems, report_line)."""
    problems = []
    seen = {}
    for sp in specs:
        key = (sp["eyes"], sp["mouth"], sp.get("nose", "none"))
        if key in seen:
            problems.append("%s and %s share eyes, mouth and nose %s" % (seen[key], sp["id"], key))
        seen[key] = sp["id"]
    use = {}
    for sp in specs:
        for part in set(parts_of(sp)):
            use.setdefault(part, []).append(sp["id"])
    for (kind, pid), ids in sorted(use.items()):
        if pid in ("none", "full") and kind != "eyes":
            continue
        if len(ids) > MAX_USES:
            problems.append("%s %s is used by %d faces (max %d): %s" % (kind, pid, len(ids), MAX_USES, ", ".join(ids)))
    worst = max((len(v) for (k, i), v in use.items() if i not in ("none", "full")), default=0)
    ecount = len({sp["eyes"] for sp in specs})
    mcount = len({sp["mouth"] for sp in specs})
    ncount = len({sp.get("nose", "none") for sp in specs})
    line = ("%d faces, %d different eyes, %d mouths, %d noses, no repeated eyes+mouth+nose, busiest part used by %d faces (limit %d): %s"
            % (len(specs), ecount, mcount, ncount, worst, MAX_USES, "PASS" if not problems else "FAIL"))
    return problems, line
