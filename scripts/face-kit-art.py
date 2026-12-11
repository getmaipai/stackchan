#!/usr/bin/env python3
"""Original full-color face kit: shared parts, seven characters, twelve sample mixes.

A face is a recipe: one part from each shelf (eyes, brows, mouth, nose, top, glasses, cheeks)
plus a named palette. Everything is flat rectangles, discs, rings, arcs and polygons on one
background color. Writes:

  docs/images/face-color/<character>-<state>.svg   320 by 240, the robot LCD
  docs/dev/face-kit-sheet.html                     one self-contained review page

  python3 scripts/face-kit-art.py            write the files
  python3 scripts/face-kit-art.py --check    fail when a file differs or a recipe breaks a rule

Rules the recipes must pass (BANNED below): no combination that echoes a specific character of
the owner's reference poster. See docs/design/face-color-set.md.
"""
import math
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
OUT_SVG = ROOT / "docs" / "images" / "face-color"
OUT_SHEET = ROOT / "docs" / "dev" / "face-kit-sheet.html"
W, H = 320, 240
EX, EY, MY = 100, 112, 180
STATES = ["neutral", "happy", "thinking", "surprised", "sleepy"]
FRAMES = ["neutral", "happy", "thinking", "surprised", "sleepy", "speaking", "listening", "muted", "camera_off", "quiet", "error", "blink"]

SHELVES = {
    "eyes": ["round", "shiny", "sleepy", "glowing", "spiral", "sparkle", "slit", "visor", "ring", "hose", "oval", "dot", "pixel", "bubble", "glow", "glossy", "bigeye", "scanner"],
    "brows": ["none", "soft", "angry", "worried", "raised", "bow", "ridge"],
    "mouth": ["smile", "teeth", "tongue", "fangs", "flat", "tiny", "thin", "hose", "pixel", "hidden", "pulse", "pal", "cute", "jaw"],
    "nose": ["none", "dot", "button", "round", "snout", "hole"],
    "top": ["none", "tuft", "spikes", "swoop", "bob", "ears", "antenna", "horns", "cap", "skull", "seam"],
    "glasses": ["none", "round", "square", "goggles", "shades", "monocle", "plate"],
    "cheeks": ["none", "blush", "freckles", "circuit", "stripes", "plates"],
    "hat": ["none", "ballcap", "beanie", "headband", "bow", "tophat"],
    "facial": ["none", "moustache", "beard", "goatee", "stubble", "sideburns"],
    "ears": ["none", "studs", "hoops", "pointed", "round"],
    "neck": ["none", "scarf", "bowtie", "collar"],
    "phones": ["none", "over", "buds"],
    "head": ["none", "mug", "lamp", "teapot", "moth", "kite", "acorn", "jellyfish", "hex", "glow2"],
}
POSE_MODES = {shelf: STATES[:] for shelf in list(SHELVES) + ["props"]}
POSE_MODES.update({"eyes": STATES + ["closed", "wide", "worried"] + ["neutral"] * 4 + ["half_lid", "angry_lid", "droop", "heart"],
                   "mouth": STATES + ["flat", "speaking"] + ["neutral"] * 5 + ["small", "wide", "round", "frown"],
                   "props": STATES + ["quiet_bars", "error_mark", "anger_mark", "tear", "hearts", "question", "sparkle", "blush", "tear_1", "tear_2", "tear_3"]})
POSE_MODES["brows"] = STATES + ["half_raise", "angry", "sad", "confused", "smug"]
ANIM = {"eyes_half_lid": 12, "mouth_levels": {"small": 12, "mid": 6, "wide": 13, "round": 14}, "brows_half_raise": 5}

EMOTIONS = {
    "neutral": {"eyes": 0, "brows": 0, "mouth": 0, "props": 0, "cheeks": 0, "gaze": None, "anim": None, "palette_variant": None, "needs": [], "base": True},
    "happy": {"eyes": 1, "brows": 1, "mouth": 1, "props": 0, "cheeks": 0, "gaze": None, "anim": None, "palette_variant": None, "needs": [], "base": True},
    "laughing": {"eyes": 1, "brows": 1, "mouth": 13, "props": 0, "cheeks": 0, "gaze": None, "anim": {"kind": "bounce", "dy": [0, -5, 0, -5, 0], "ms": 110}, "palette_variant": None, "needs": []},
    "funny": {"eyes": 1, "brows": 5, "mouth": 13, "props": 11, "cheeks": 0, "gaze": None, "anim": None, "palette_variant": None, "needs": []},
    "sad": {"eyes": 14, "brows": 7, "mouth": 15, "props": 0, "cheeks": 0, "gaze": None, "anim": None, "palette_variant": None, "needs": []},
    "angry": {"eyes": 13, "brows": 6, "mouth": 15, "props": 7, "cheeks": 0, "gaze": None, "anim": {"kind": "shake", "dx": [-4, 4, -3, 3, 0], "ms": 55}, "palette_variant": "angry", "needs": []},
    "crying": {"eyes": 14, "brows": 7, "mouth": 15, "props": 8, "cheeks": 0, "gaze": None, "anim": {"kind": "tear", "frames": ["crying", "crying_tear1", "crying_tear2", "crying_tear3"], "ms": 250}, "palette_variant": None, "needs": []},
    "loving": {"eyes": 15, "brows": 0, "mouth": 1, "props": 9, "cheeks": 0, "gaze": None, "anim": None, "palette_variant": None, "needs": []},
    "embarrassed": {"eyes": 4, "brows": 7, "mouth": 12, "props": 12, "cheeks": 0, "gaze": [-14, 3], "anim": None, "palette_variant": None, "needs": []},
    "surprised": {"eyes": 3, "brows": 3, "mouth": 14, "props": 0, "cheeks": 0, "gaze": None, "anim": None, "palette_variant": None, "needs": [], "base": True},
    "shocked": {"eyes": 3, "brows": 3, "mouth": 14, "props": 0, "cheeks": 0, "gaze": None, "anim": {"kind": "shake", "dx": [-3, 3, -2, 2, 0], "ms": 60}, "palette_variant": None, "needs": []},
    "thinking": {"eyes": 2, "brows": 2, "mouth": 2, "props": 0, "cheeks": 0, "gaze": None, "anim": None, "palette_variant": None, "needs": [], "base": True},
    "winking": {"eyes": 1, "brows": 0, "mouth": 1, "props": 0, "cheeks": 0, "gaze": None, "anim": None, "palette_variant": None, "needs": ["per_eye_pose"]},
    "cool": {"eyes": 12, "brows": 9, "mouth": 1, "props": 0, "cheeks": 0, "gaze": None, "anim": None, "palette_variant": None, "needs": []},
    "relaxed": {"eyes": 12, "brows": 0, "mouth": 0, "props": 0, "cheeks": 0, "gaze": None, "anim": None, "palette_variant": None, "needs": []},
    "delicious": {"eyes": 1, "brows": 5, "mouth": 13, "props": 11, "cheeks": 0, "gaze": None, "anim": None, "palette_variant": None, "needs": []},
    "kissy": {"eyes": 12, "brows": 0, "mouth": 14, "props": 9, "cheeks": 0, "gaze": None, "anim": None, "palette_variant": None, "needs": []},
    "confident": {"eyes": 0, "brows": 9, "mouth": 1, "props": 0, "cheeks": 0, "gaze": None, "anim": None, "palette_variant": None, "needs": []},
    "sleepy": {"eyes": 4, "brows": 4, "mouth": 4, "props": 0, "cheeks": 0, "gaze": None, "anim": None, "palette_variant": None, "needs": [], "base": True},
    "silly": {"eyes": 2, "brows": 8, "mouth": 13, "props": 0, "cheeks": 0, "gaze": None, "anim": None, "palette_variant": None, "needs": []},
    "confused": {"eyes": 2, "brows": 8, "mouth": 5, "props": 10, "cheeks": 0, "gaze": None, "anim": None, "palette_variant": None, "needs": []},
    "tired": {"eyes": 14, "brows": 4, "mouth": 4, "props": 0, "cheeks": 0, "gaze": None, "anim": None, "palette_variant": None, "needs": []},
    "sleeping": {"eyes": 5, "brows": 0, "mouth": 4, "props": 4, "cheeks": 0, "gaze": None, "anim": None, "palette_variant": None, "needs": []},
    "content": {"eyes": 1, "brows": 0, "mouth": 0, "props": 0, "cheeks": 0, "gaze": None, "anim": None, "palette_variant": None, "needs": []},
    "joy": {"eyes": 1, "brows": 1, "mouth": 13, "props": 11, "cheeks": 0, "gaze": None, "anim": {"kind": "bounce", "dy": [0, -3, 0, -3, 0], "ms": 120}, "palette_variant": None, "needs": []},
    "excited": {"eyes": 3, "brows": 3, "mouth": 13, "props": 11, "cheeks": 0, "gaze": None, "anim": {"kind": "bounce", "dy": [0, -5, 0, -5, 0], "ms": 100}, "palette_variant": None, "needs": []},
    "curious": {"eyes": 6, "brows": 5, "mouth": 12, "props": 0, "cheeks": 0, "gaze": [10, -6], "anim": None, "palette_variant": None, "needs": []},
    "worried": {"eyes": 7, "brows": 7, "mouth": 5, "props": 0, "cheeks": 0, "gaze": None, "anim": None, "palette_variant": None, "needs": []},
    "dizzy": {"eyes": 2, "brows": 8, "mouth": 5, "props": 11, "cheeks": 0, "gaze": [8, -8], "anim": {"kind": "shake", "dx": [-3, 3, -3, 3, 0], "ms": 70}, "palette_variant": None, "needs": []},
    "crying_tear1": {"eyes": 14, "brows": 7, "mouth": 15, "props": 13, "cheeks": 0, "gaze": None, "anim": None, "palette_variant": None, "needs": [], "helper": True},
    "crying_tear2": {"eyes": 14, "brows": 7, "mouth": 15, "props": 14, "cheeks": 0, "gaze": None, "anim": None, "palette_variant": None, "needs": [], "helper": True},
    "crying_tear3": {"eyes": 14, "brows": 7, "mouth": 15, "props": 15, "cheeks": 0, "gaze": None, "anim": None, "palette_variant": None, "needs": [], "helper": True},
}
FALLBACK_EMOTIONS = []
EMOTION_ALIASES = {"love": "loving", "wink": "winking", "doubt": "confused", "doubtful": "confused",
                   "serene": "relaxed", "closing": "sleepy", "listening": {"target": "listening", "pose": True}}
HOST_NAMES = {"joy": "joy", "content": "content", "excited": "excited", "curious": "curious", "love": "loving",
              "worried": "worried", "doubt": "confused", "serene": "relaxed", "sleeping": "sleeping",
              "tired": "tired", "closing": "sleepy", "dizzy": "dizzy", "listening": "listening", "wink": "winking"}
EMOTION_UNKNOWN = {"fallback": "neutral", "log": True}
EMOTION_NOTES = ["per_eye_pose for winking"]
ANIMATED_EMOTIONS = ["angry", "laughing", "crying"]
RUNTIME_MOTION = {"angry": "shake", "shocked": "shake", "laughing": "bounce", "joy": "bounce", "excited": "bounce"}


# ---------------------------------------------------------------- palettes
def _rgb(c):
    return tuple(int(c[i:i + 2], 16) for i in (1, 3, 5))


def mix(a, b, t):
    x, y = _rgb(a), _rgb(b)
    return "#%02x%02x%02x" % tuple(round(x[i] + (y[i] - x[i]) * t) for i in range(3))


def pal(hue, bg, iris, accent, pupil="#171321", tongue="#ff8fa3", light=False, **overrides):
    result = dict(hue=hue, bg=bg, head=bg, back=mix(bg, "#0a0a14", 0.8), outline=light, shade=mix(bg, "#000000", 0.22), white="#fbf8f2", iris=iris, pupil=pupil, spark="#ffffff",
                brow=mix(bg, "#000000", 0.68), mouth=mix(bg, "#000000", 0.72), tongue=tongue, teeth="#fffaf0",
                cheek=mix(bg, "#ffffff", 0.35), sig=mix(bg, "#ffffff", 0.7), sig2=accent, nose=mix(bg, "#000000", 0.45),
                glass="#f4efe4", circ=mix(bg, "#ffffff", 0.55))
    result.update(overrides)
    return result


PAL = {
    "teal": pal("teal", "#238c93", "#2d4f8f", "#ffd9a0"),
    "copper": pal("copper", "#b8663a", "#ffb347", "#e8e2d2"),
    "mint": pal("mint", "#46b985", "#a7e22e", "#ffb3c1"),
    "coral": pal("coral", "#ef7b63", "#4a2a22", "#ffd36b"),
    "lilac": pal("lilac", "#9c84d4", "#5d4aa0", "#ffd36b"),
    "rose": pal("pink", "#d8456f", "#ffb347", "#ffd36b"),
    "sand": pal("yellow", "#e0b24a", "#3f6f3a", "#7a3f2a"),
    "slate": pal("slate", "#5c6b7a", "#7fe0d0", "#ffd36b"),
    "plum": pal("plum", "#7a3f7a", "#ffcf5a", "#ff8fa3"),
    "forest": pal("green", "#3d7a4f", "#ffd36b", "#c8f0a8"),
    "ocean": pal("blue", "#2f6fb5", "#ffe08a", "#ffffff"),
    "sunset": pal("orange", "#e8913a", "#2f5f9a", "#fff2c4"),
    "steel": pal("steel", "#4f7f95", "#ffd36b", "#e8f1f5"),
    "cream": pal("cream", "#efe3c8", "#7a4a2a", "#e8b04a", light=True),
    "dusk": pal("dusk", "#6f6d93", "#ffe6a0", "#d8d4f0"),
    "bark": pal("tan", "#a8743a", "#2f4a2a", "#6b4420"),
    "orchid": pal("pink", "#d589c0", "#3a2a6a", "#fff0b0"),
    # Robo: a full-screen brushed-steel skull plate in four stepped bands, deep dark sockets with red eyes, a dark strip behind the status icons.
    "chrome": pal("silver", "#b0b8c2", "#ff2a2a", "#e3e8ed", white="#0a0c10", pupil="#ffd9d2", spark="#ffffff", brow="#4f5967", mouth="#0a0c10", tongue="#ff5a6a", teeth="#f1f3f5",
                  cheek="#4f5967", sig="#4f5967", sig2="#e3e8ed", nose="#3b414c", shade="#8a93a0", back="#b0b8c2", head="#b0b8c2", glass="#6f7884", circ="#e3e8ed",
                  outline=False, socket="#6f7884"),
    # Big eyes: a pure black screen, white eyes. Tints are slots (sig red, sig2 blue, cheek pink, nose dim) because a pose chooses its own colors; brow is black so the shared error mark glyph reads on its white triangle.
    "bigeyes": pal("black", "#000000", "#000000", "#ffc0db", white="#ffffff", brow="#000000", mouth="#ffffff", pupil="#000000", spark="#ffffff", tongue="#ffffff", teeth="#ffffff", back="#000000", shade="#000000",
                   cheek="#ffc0db", sig="#ffada1", sig2="#b2ccff", nose="#c5c5c5", glass="#ffffff", circ="#ffffff"),
    "hose": pal("cream", "#f3e6c9", "#191713", "#c9aa72", white="#191713", brow="#191713", mouth="#191713", pupil="#191713", spark="#ffffff", tongue="#d95774", teeth="#fffaf0", back="#dfd1ae", shade="#e7d8b9"),
    "oval": pal("black", "#090a0c", "#090a0c", "#24262a", white="#f1f2f3", brow="#f1f2f3", mouth="#f1f2f3", pupil="#090a0c", spark="#ffffff", back="#050607", shade="#15171a"),
    "simple": pal("charcoal", "#292c31", "#292c31", "#555b64", white="#e8e9eb", brow="#e8e9eb", mouth="#e8e9eb", pupil="#17191d", spark="#ffffff", back="#1c1e22", shade="#34383e"),
    "pixelbot": pal("phosphor", "#07130f", "#07130f", "#214a36", white="#8cff9a", brow="#8cff9a", mouth="#8cff9a", pupil="#244a31", spark="#c8ffd0", back="#030a07", shade="#10221a"),
    "eyesonly": pal("plum", "#211528", "#211528", "#49314f", white="#f0eafa", brow="#d7c5e7", mouth="#d7c5e7", pupil="#17101d", spark="#ffffff", back="#130d18", shade="#2c1c34"),
    "glow": pal("glowmint", "#07101a", "#0b1824", "#38d9c0", white="#a8f5e6", brow="#a8f5e6", mouth="#a8f5e6", pupil="#a8f5e6", spark="#a8f5e6", tongue="#a8f5e6", teeth="#a8f5e6", back="#04080e", shade="#0b1824", sig="#38d9c0"),
    "iris": pal("ink", "#0e1424", "#3b2030", "#ffb347", pupil="#1a0f1c", tongue="#ff6b6b", white="#fff4e2", back="#090d18", brow="#d8b894", mouth="#1b0f14", cheek="#f0a0a0", teeth="#fff4e2", sig="#4fd1c5"),
}


# ---------------------------------------------------------------- state table
STATE = {
    "neutral": dict(es=1.0, gaze=(0, 0), lid=0.0, brow=(0, 0), tilt=0, mood="neutral"),
    "happy": dict(es=1.0, gaze=(0, 0), lid=0.0, brow=(-6, -6), tilt=0, mood="happy"),
    "thinking": dict(es=0.95, gaze=(9, -9), lid=0.0, brow=(-14, 4), tilt=-6, mood="thinking"),
    "surprised": dict(es=1.2, gaze=(0, 2), lid=0.0, brow=(-16, -16), tilt=0, mood="surprised"),
    "sleepy": dict(es=0.95, gaze=(0, 6), lid=0.62, brow=(4, 4), tilt=0, mood="sleepy"),
    "closed": dict(es=1.0, gaze=(0, 0), lid=0.0, brow=(0, 0), tilt=0, mood="neutral"),
    "wide": dict(es=1.12, gaze=(0, -2), lid=0.0, brow=(0, 0), tilt=0, mood="neutral"),
    "worried": dict(es=0.95, gaze=(0, 6), lid=0.15, brow=(0, 0), tilt=0, mood="neutral"),
    "flat": dict(es=1.0, gaze=(0, 0), lid=0.0, brow=(0, 0), tilt=0, mood="neutral"),
    "speaking": dict(es=1.0, gaze=(0, 0), lid=0.0, brow=(0, 0), tilt=0, mood="neutral"),
    "quiet_bars": dict(es=1.0, gaze=(0, 0), lid=0.0, brow=(0, 0), tilt=0, mood="neutral"),
    "error_mark": dict(es=1.0, gaze=(0, 0), lid=0.0, brow=(0, 0), tilt=0, mood="neutral"),
    "half_lid": dict(es=1.0, gaze=(0, 0), lid=0.5, brow=(0, 0), tilt=0, mood="neutral"),
    "half_raise": dict(es=1.0, gaze=(0, 0), lid=0.0, brow=(-8, -8), tilt=0, mood="neutral"),
    "small": dict(es=1.0, gaze=(0, 0), lid=0.0, brow=(0, 0), tilt=0, mood="neutral"),
    "wide": dict(es=1.0, gaze=(0, 0), lid=0.0, brow=(0, 0), tilt=0, mood="neutral"),
    "round": dict(es=1.0, gaze=(0, 0), lid=0.0, brow=(0, 0), tilt=0, mood="neutral"),
    "animation_base": dict(es=1.0, gaze=(0, 0), lid=0.0, brow=(0, 0), tilt=0, mood="neutral"),
    "muted": dict(es=1.0, gaze=(0, 0), lid=0.0, brow=(0, 0), tilt=0, mood="neutral"),
}
for _pose_mode in ("angry_lid", "droop", "heart", "angry", "sad", "confused", "smug", "frown", "anger_mark", "tear", "hearts", "question", "sparkle", "blush", "tear_1", "tear_2", "tear_3"):
    STATE.setdefault(_pose_mode, dict(STATE["neutral"]))

_POSE_ROW = {"neutral": (0, 0, 0, 0), "happy": (1, 1, 1, 1), "thinking": (2, 2, 2, 2),
             "surprised": (3, 3, 3, 3), "sleepy": (4, 4, 4, 4), "speaking": (0, 0, 6, 0),
             "listening": (6, 3, 12, 0), "muted": (0, 7, 5, 0), "camera_off": (5, 0, 0, 0),
             "quiet": (4, 4, 4, 5), "error": (7, 2, 5, 6), "blink": (5, 0, 0, 0)}
FRAME_POSES = {name: {"eyes": row[0], "brows": row[1], "mouth": row[2], "props": row[3],
                      "other": FRAMES.index(name) if FRAMES.index(name) < 5 else 0}
               for name, row in _POSE_ROW.items()}


# ---------------------------------------------------------------- drawing helpers
def f(n):
    return ("%.1f" % n).rstrip("0").rstrip(".")


def disc(cx, cy, r, fill, extra=""):
    return '<circle cx="%s" cy="%s" r="%s" fill="%s"%s/>' % (f(cx), f(cy), f(r), fill, extra)


def rect(x, y, w, h, fill, rx=0, extra=""):
    return '<rect x="%s" y="%s" width="%s" height="%s" rx="%s" fill="%s"%s/>' % (f(x), f(y), f(w), f(h), f(rx), fill, extra)


def ell(cx, cy, rx, ry, fill, extra=""):
    return '<ellipse cx="%s" cy="%s" rx="%s" ry="%s" fill="%s"%s/>' % (f(cx), f(cy), f(rx), f(ry), fill, extra)


def path(d, fill="none", stroke="none", sw=0, extra=""):
    s = ' stroke="%s" stroke-width="%s" stroke-linecap="round" stroke-linejoin="round"' % (stroke, f(sw)) if stroke != "none" else ""
    return '<path d="%s" fill="%s"%s%s/>' % (d, fill, s, extra)


def line(x1, y1, x2, y2, color, sw):
    return '<line x1="%s" y1="%s" x2="%s" y2="%s" stroke="%s" stroke-width="%s" stroke-linecap="round"/>' % (
        f(x1), f(y1), f(x2), f(y2), color, f(sw))


def poly(pts, fill, extra=""):
    return '<polygon points="%s" fill="%s"%s/>' % (" ".join("%s,%s" % (f(x), f(y)) for x, y in pts), fill, extra)


def star(cx, cy, k, fill):
    return poly([(cx, cy - k), (cx + k * 0.3, cy - k * 0.3), (cx + k, cy), (cx + k * 0.3, cy + k * 0.3),
                 (cx, cy + k), (cx - k * 0.3, cy + k * 0.3), (cx - k, cy), (cx - k * 0.3, cy - k * 0.3)], fill)


def pline(points, color, sw, extra=""):
    d = "M " + " L ".join("%s %s" % (f(x), f(y)) for x, y in points)
    return path(d, stroke=color, sw=sw, extra=extra)


class Ctx:
    def __init__(self, p, name, gaze=None):
        self.p, self.name, self.st = p, name, dict(STATE[name])
        if gaze is not None:
            self.st["gaze"] = tuple(gaze)


# ---------------------------------------------------------------- eyes
def arch(cx, cy, rx, color, sw=13):
    a = rx * 0.9
    return path("M %s %s Q %s %s %s %s" % (f(cx - a), f(cy + 14), f(cx), f(cy - 30), f(cx + a), f(cy + 14)), stroke=color, sw=sw)


def eye_one(kind, c, cx, cy, side):
    p, st, s = c.p, c.st, c.st["es"]
    gx, gy = st["gaze"]
    if kind in ("sleepy", "glowing", "spiral", "sparkle") and c.name in ("angry_lid", "droop", "heart"):
        if c.name == "heart":
            rx, ry = (64,52) if kind == "sleepy" else (60,60) if kind == "glowing" else (64,64)
            rx, ry = min(37,rx/2*s*1.1), min(34,ry/2*s*1.1)
            heart_y = cy + (8 if kind == "sleepy" else 5)
            base = []
            if kind == "glowing":
                base += [ell(cx,cy,rx+4,min(rx+4,37),p["shade"]),ell(cx,cy,rx*.98,rx*.98,p["iris"],' opacity="0.28"')]
            base.append(ell(cx,cy,rx,ry,p["white"]))
            heart = "M %s %s C %s %s %s %s %s %s C %s %s %s %s %s %s Z" % (cx,heart_y+14,cx-16,heart_y+5,cx-14,heart_y-9,cx,heart_y-2,cx+14,heart_y-9,cx+16,heart_y+5,cx,heart_y+14)
            color = p["iris"] if kind in ("glowing", "spiral") else p["spark"] if kind == "sparkle" else p["pupil"]
            base += [path(heart, fill=color)]
            if kind == "glowing":
                base.append(disc(cx,cy,rx*.16,p["pupil"]))
            if kind == "sleepy":
                base += [poly([(cx-36,cy-36),(cx+36,cy-36),(cx+36,cy+4),(cx,cy+12),(cx-36,cy+2)],p["head"]),pline([(cx-36,cy+2),(cx,cy+12),(cx+36,cy+4)],p["brow"],4)]
            return base
        base = eye_one(kind, Ctx(p, "neutral"), cx, cy, side)
        if c.name == "droop":
            edge = ([(cx-37,cy+2),(cx,cy-7),(cx+37,cy-16)] if side < 0 else
                    [(cx-37,cy-16),(cx,cy-7),(cx+37,cy+2)])
        else:
            edge = ([(cx-37,cy-22),(cx,cy-9),(cx+37,cy+4)] if side < 0 else
                    [(cx-37,cy+4),(cx,cy-9),(cx+37,cy-22)])
        base += [poly([(cx-37,cy-37),(cx+37,cy-37),edge[-1],edge[1],edge[0]],p["head"]),pline(edge,p["brow"],4)]
        return base
    if c.name == "closed":
        rx0 = min(37, 33 * s)
        if kind == "glowing":
            return [path("M %s %s Q %s %s %s %s" % (f(cx - rx0 * 0.85), f(EY + 4), f(cx), f(EY + 18), f(cx + rx0 * 0.85), f(EY + 4)), stroke=p["iris"], sw=6, extra=' opacity="0.5"')]
        rx0 = min(37, {"round": 33, "shiny": 37, "sleepy": 35, "spiral": 35, "sparkle": 35, "slit": 46}[kind] * s * 1.1)
        return [path("M %s %s Q %s %s %s %s" % (f(cx - rx0 * 0.85), f(EY + 4), f(cx), f(EY + 18), f(cx + rx0 * 0.85), f(EY + 4)), stroke=p["brow"], sw=6)]
    small = c.name == "surprised"
    o = []
    base = {"round": (60, 60), "shiny": (68, 68), "sleepy": (64, 52), "glowing": (60, 60), "spiral": (64, 64),
            "sparkle": (64, 64), "slit": (46, 78)}[kind]
    rx, ry = base[0] / 2 * s * 1.1, base[1] / 2 * s * 1.1
    if kind != "slit":
        rx, ry = min(rx, 37), min(ry, 34)
    if c.name == "happy":
        return [arch(cx, cy, rx, p["iris"] if kind == "glowing" or getattr(c, "socket", False) else p["white"])]
    if kind == "glowing":
        o.append(ell(cx, cy, rx + 4, min(rx + 4, 37), p["shade"]))
        glow_y = cy + gy * 0.5
        glow_ry = min(rx * 0.98, max(0, min(glow_y - 75, 149 - glow_y)))
        o.append(ell(cx + gx * 0.5, glow_y, rx * 0.98, glow_ry, p["iris"], ' opacity="0.28"'))
        o.append(disc(cx + gx * 0.5, cy + gy * 0.5, rx * 0.72, p["iris"]))
        o.append(disc(cx + gx * 0.5, cy + gy * 0.5, rx * (0.2 if small else 0.34), p["pupil"]))
    else:
        if getattr(c, "socket", False) and kind == "round":   # Robo: a lit bevel under a deep dark socket
            o += [disc(cx, cy + 3, min(rx, ry) + 5, p["glass"])]
        o.append(ell(cx, cy, rx, ry, p["white"], (' stroke="%s" stroke-width="3" stroke-opacity="0.5"' % p["brow"]) if p["outline"] else ""))
        ir = min(20, {"round": 20, "shiny": 27, "sleepy": 21, "spiral": 25, "sparkle": 22, "slit": 20}[kind] * s) if c.name == "angry_lid" else {"round": 20, "shiny": 27, "sleepy": 21, "spiral": 25, "sparkle": 22, "slit": 20}[kind] * s
        if getattr(c, "socket", False) and kind == "round":
            ir = min(ir * 1.2, rx - 6)
        ix = cx + max(-max(0, rx - ir - 3), min(max(0, rx - ir - 3), gx))
        iy = cy + max(-max(0, ry - ir - 3), min(max(0, ry - ir - 3), gy))
        if kind == "spiral":
            pts = []
            for i in range(0, 25):
                t = i / 24.0
                a = t * 3.0 * 2 * math.pi
                pts.append((cx + math.cos(a) * rx * 0.86 * t, cy + math.sin(a) * ry * 0.86 * t))
            o.append(pline(pts, p["iris"], 5))
        else:
            o.append(disc(ix, iy, ir, p["iris"]))
            if kind == "slit":
                o.append(rect(ix - 3, iy - ir * 0.9, 6, ir * 1.8, p["pupil"], rx=3))
            else:
                o.append(disc(ix, iy, ir * (0.42 if small else 0.62), p["pupil"]))
            if kind == "shiny":
                o.append(path("M %s %s A %s %s 0 0 0 %s %s" % (f(ix - ir * 0.62), f(iy + ir * 0.5), f(ir * 0.8), f(ir * 0.8),
                                                                 f(ix + ir * 0.62), f(iy + ir * 0.5)), stroke=p["spark"], sw=3, extra=' opacity="0.5"'))
                o.append(disc(ix - ir * 0.36, iy - ir * 0.4, ir * 0.34, p["spark"]))
                o.append(disc(ix + ir * 0.4, iy + ir * 0.2, ir * 0.16, p["spark"]))
            elif kind == "sparkle":
                o.append(star(ix + ir * 0.1, iy - ir * 0.05, ir * 0.55, p["spark"]))
                o.append(disc(ix + ir * 0.5, iy + ir * 0.5, ir * 0.13, p["spark"]))
            elif kind != "spiral":
                o.append(disc(ix - ir * 0.38, iy - ir * 0.42, ir * 0.3, p["spark"]))
                o.append(disc(ix + ir * 0.34, iy + ir * 0.38, ir * 0.14, p["spark"]))
    lid = st["lid"]
    if kind == "sleepy" and c.name != "animation_base":
        lid = max(lid, {"surprised": 0.1, "thinking": 0.3}.get(c.name, 0.5))
    if lid > 0:
        top = cy - ry - 3
        edge = top + (ry * 2 + 6) * lid
        o.append(rect(cx - rx, top, rx * 2, edge - top, p["head"]))
        o.append(pline([(cx - rx, edge), (cx + rx, edge)], p["brow"], 5))
    return o


def eyes(kind, c, sides=None):
    if kind == "scanner":   # Robo's eyes: round eyes in deep dark sockets with a lit bevel, a bigger iris and the iris color for the happy arch
        c.socket = True
        kind = "round"
    if kind == "bigeye":
        return bigeye_art(c, sides)
    if kind == "glow":
        return glow_eyes(c, sides)
    if kind == "glossy":
        return glossy_eyes(c, sides)
    if c.name in ("angry_lid", "droop", "heart") and kind in ("shiny", "bubble", "visor", "slit", "round"):
        p = c.p
        out = []
        if kind == "visor":
            for cx, side in ((EX, -1), (W - EX, 1)):
                if sides is not None and side not in sides: continue
                if c.name == "heart":
                    d = "M %s 127 C %s 114 %s 96 %s 105 C %s 96 %s 114 %s 127 Z" % (cx, cx-17, cx-16, cx, cx+16, cx+17, cx)
                    out += [path(d, fill=p["sig"], extra=' opacity="0.25"'), path(d, fill=p["sig"], extra=' opacity="0.5"'), path(d, fill=p["white"])]
                else:
                    r = 6 if c.name == "droop" else 10
                    cy = 119 if c.name == "droop" else 112
                    out += [ell(cx, cy, r+5, r+5, p["sig"], ' opacity="0.25"'), ell(cx, cy, r+2, r+2, p["sig"], ' opacity="0.5"')]
                    if c.name == "angry_lid":
                        out.append(poly([(cx-17,cy-6),(cx+17,cy-13),(cx+17,cy+1),(cx-17,cy+8)], p["sig"]))
                    else:
                        out.append(disc(cx, cy, r, p["sig"]))
            return out
        if kind in ("round", "slit"):
            for cx, side in ((EX, -1), (W - EX, 1)):
                if sides is not None and side not in sides: continue
                if kind == "slit":
                    rx, ry, cy = 25, 41, 112
                    out.append(ell(cx, cy, rx, ry, p["white"]))
                    ix, iy = cx, cy+8
                    if c.name == "heart":
                        d = "M %s %s C %s %s %s %s %s %s C %s %s %s %s %s %s Z" % (ix,iy+16,ix-12,iy+8,ix-11,iy-5,ix,iy,ix+11,iy-5,ix+12,iy+8,ix,iy+16)
                        out.append(path(d, fill=p["pupil"]))
                    else:
                        out.append(rect(ix-3, iy-17, 6, 34, p["pupil"], rx=3))
                    if c.name == "angry_lid":
                        lid = [(cx-rx,cy-ry),(cx+rx,cy-ry),(cx+rx,cy-10),(cx,cy+4),(cx-rx,cy-22)] if side < 0 else [(cx-rx,cy-ry),(cx+rx,cy-ry),(cx+rx,cy-22),(cx,cy+4),(cx-rx,cy-10)]
                        out += [poly(lid,p["head"]),pline([lid[-1],lid[-2]],p["brow"],4)]
                    elif c.name == "droop":
                        edge = [(cx-rx,cy-6),(cx,cy-14),(cx+rx,cy-24)] if side < 0 else [(cx-rx,cy-24),(cx,cy-14),(cx+rx,cy-6)]
                        out += [poly([(cx-rx,cy-ry),(cx+rx,cy-ry),edge[-1],edge[1],edge[0]],p["head"]),pline(edge,p["brow"],4)]
                else:
                    rx, ry, cy = 37, 34, 112
                    if c.name == "heart":
                        d = "M %s 137 C %s 119 %s 92 %s 106 C %s 92 %s 119 %s 137 Z" % (cx,cx-31,cx-28,cx,cx+28,cx+31,cx)
                        out.append(path(d,fill=p["white"]))
                    else:
                        out.append(ell(cx,cy,rx,ry,p["white"]))
                        ix, iy = cx, 121 if c.name == "droop" else 116
                        out += [disc(ix,iy,18,p["iris"]),disc(ix,iy,11,p["pupil"]),disc(ix-7,iy-8,5,p["spark"])]
                        if c.name == "angry_lid":
                            lid = [(cx-rx,cy-ry),(cx+rx,cy-ry),(cx+rx,cy-5),(cx,cy+10),(cx-rx,cy-17)] if side < 0 else [(cx-rx,cy-ry),(cx+rx,cy-ry),(cx+rx,cy-17),(cx,cy+10),(cx-rx,cy-5)]
                            out += [poly(lid,p["head"]),pline([lid[-1],lid[-2]],p["brow"],4)]
                        elif c.name == "droop":
                            edge = [(cx-rx,cy-5),(cx,cy-12),(cx+rx,cy-22)] if side < 0 else [(cx-rx,cy-22),(cx,cy-12),(cx+rx,cy-5)]
                            out += [poly([(cx-rx,cy-ry),(cx+rx,cy-ry),edge[-1],edge[1],edge[0]],p["head"]),pline(edge,p["brow"],4)]
            return out
        for cx, side in ((EX, -1), (W - EX, 1)):
            if sides is not None and side not in sides: continue
            if c.name == "heart":
                color = p["white"]
                out.append(path("M %s %s C %s %s %s %s %s %s C %s %s %s %s %s %s Z" %
                                (cx, 137, cx-32, 119, cx-29, 92, cx, 106, cx+29, 92, cx+32, 119, cx, 137), fill=color))
            else:
                rx, ry = ((33, 30) if kind == "shiny" else (34, 36)) if c.name == "droop" else ((37, 34) if kind == "shiny" else (38, 40))
                top = 78 if c.name == "droop" else 78
                out.append(ell(cx, 112, rx, ry, p["white"]))
                ix, iy = cx, 128 if c.name == "angry_lid" else 116
                iris_r = 20 if kind == "bubble" or c.name == "angry_lid" else 27
                out += [disc(ix, iy, iris_r, p["iris"]), disc(ix, iy, iris_r * 0.62, p["pupil"])]
                if kind == "shiny": out.append(disc(ix-10, iy-11, 8, p["spark"]))
                if c.name == "angry_lid":
                    # The lid edge slopes down toward the nose on each eye.
                    pts = ([(cx-rx, top), (cx+rx, top), (cx+rx, 102), (cx, 122), (cx-rx, 91)] if side < 0 else
                           [(cx-rx, top), (cx+rx, top), (cx+rx, 91), (cx, 122), (cx-rx, 102)])
                    out.append(poly(pts, p["head"]))
                    out.append(pline([pts[-1], pts[-2]], p["brow"], 5))
                elif c.name == "droop":
                    edge = ([(cx-rx, 110), (cx, 106), (cx+rx, 98)] if side < 0 else
                            [(cx-rx, 98), (cx, 106), (cx+rx, 110)])
                    out.append(poly([(cx-rx, 76), (cx+rx, 76), edge[-1], edge[1], edge[0]], p["head"]))
                    out.append(pline(edge, p["brow"], 4))
                else:
                    out.append(poly([(cx-rx, 76), (cx+rx, 76), (cx+rx, 99), (cx, 108), (cx-rx, 99)], p["head"]))
                    out.append(pline([(cx-rx, 99), (cx, 108), (cx+rx, 99)], p["brow"], 4))
        return out
    if c.name == "half_lid":
        base = eyes(kind, Ctx(c.p, "animation_base"))
        if kind == "visor": centers, cy, rx, ry = (EX, W - EX), 112, 20, 14
        elif kind == "ring": centers, cy, rx, ry = (90, 230), 102, 36, 36
        elif kind == "hose": centers, cy, rx, ry = (102, 218), 108, 26, 42
        elif kind == "oval": centers, cy, rx, ry = (96, 224), 110, 28, 36
        elif kind == "dot": centers, cy, rx, ry = (100, 220), 112, 10, 10
        elif kind == "pixel": centers, cy, rx, ry = (94, 226), 110, 32, 32
        elif kind == "bubble": centers, cy, rx, ry = (90, 230), 120, 38, 40
        elif kind == "slit": centers, cy, rx, ry = (EX, W-EX), 112, 25.3, 42.9
        else:
            centers, cy = (EX, W-EX), 112
            rx, ry = {"round": (37,34), "shiny": (37,34), "sleepy": (37,28.6), "glowing": (37,34), "spiral": (37,34), "sparkle": (37,34)}[kind]
        for cx in centers:
            top, edge = cy-ry, cy
            base += [rect(cx-rx, top, 2*rx, edge-top, c.p["head"]), line(cx-rx, edge, cx+rx, edge, c.p["brow"], 5)]
        return base
    if kind in ("ring", "hose", "oval", "dot", "pixel", "bubble"):
        return calm_eyes(kind, c, sides)
    p = c.p
    if kind == "visor":
        o = [rect(36, EY - 30, 248, 60, p["shade"], rx=30), rect(36, EY - 30, 248, 60, "none", rx=30, extra=' stroke="%s" stroke-width="5"' % p["sig"])]
        for cx in (EX, W - EX):
            if c.name == "closed":
                o.append(rect(cx - 20, EY - 3, 40, 6, p["iris"], rx=3))
            elif c.name == "happy":
                o.append(path("M %s %s Q %s %s %s %s" % (f(cx - 22), f(EY + 8), f(cx), f(EY - 24), f(cx + 22), f(EY + 8)), stroke=p["iris"], sw=9))
            elif c.name == "sleepy":
                o.append(rect(cx - 24, EY - 3, 48, 7, p["iris"], rx=3))
            else:
                r = 14 * c.st["es"] * (1.3 if c.name == "surprised" else 1.12 if c.name == "wide" else 1)
                gx, gy = c.st["gaze"]
                o.append(disc(cx + gx * 0.5, EY + gy * 0.5, r + 7, p["iris"], ' opacity="0.3"'))
                o.append(disc(cx + gx * 0.5, EY + gy * 0.5, r, p["iris"]))
                o.append(disc(cx + gx * 0.5 - r * 0.3, EY + gy * 0.5 - r * 0.3, r * 0.3, p["spark"]))
        return o
    o = []
    for cx, side in ((EX, -1), (W - EX, 1)):
        if sides is not None and side not in sides: continue
        o += eye_one(kind, c, cx, EY, side)
    return o


def _rr_points(cx, cy, w, h, r, theta_deg):
    """A rounded rectangle as a 12-point polygon (three points per corner), rotated about its center."""
    a = math.radians(theta_deg)
    hw, hh = w / 2.0, h / 2.0
    r = min(r, hw, hh)
    corners = [(hw - r, -hh + r, -90), (hw - r, hh - r, 0), (-hw + r, hh - r, 90), (-hw + r, -hh + r, 180)]
    pts = []
    for ccx, ccy, start in corners:
        for k in range(3):
            t = math.radians(start + 45 * k)
            pts.append((ccx + r * math.cos(t), ccy + r * math.sin(t)))
    return [(cx + x * math.cos(a) - y * math.sin(a), cy + x * math.sin(a) + y * math.cos(a)) for x, y in pts]


GLOW_RINGS = (21, 16, 11, 7, 3)   # halo steps, outermost first: five stacked 25 percent layers fall off from the core to a faint bloom


def _glow_halo(sig, shape):
    """The halo as concentric stepped rings (the parts core has no gradient fill): shape(g) draws the eye shape grown by g pixels, drawn at 25 percent, so
    the sum of the layers is strongest next to the core and fades to a faint outer bloom."""
    return [shape(g) for g in GLOW_RINGS]


def _glow_rect(p, x, y, w, h, r):
    """A rounded-rectangle glow: the halo rings, the bright shape and a hotter core inset by 8 px."""
    out = _glow_halo(p["sig"], lambda g: rect(x - g, y - g, w + 2 * g, h + 2 * g, p["sig"], rx=r + g, extra=' opacity="0.25"'))
    out.append(rect(x, y, w, h, p["white"], rx=r))
    if w > 24 and h > 24:
        out.append(rect(x + 8, y + 8, w - 16, h - 16, p["spark"], rx=max(r - 6, 3), extra=' opacity="0.9"'))
    return out


def _glow_stroke(p, d, sw):
    """A glow made of one stroked path (happy arcs, the closed bar): rings are the same path drawn wider."""
    out = _glow_halo(p["sig"], lambda g: path(d, stroke=p["sig"], sw=sw + 2 * g, extra=' opacity="0.25"'))
    out.append(path(d, stroke=p["white"], sw=sw))
    out.append(path(d, stroke=p["spark"], sw=max(sw - 8, 4), extra=' opacity="0.9"'))
    return out


def _glow_poly(p, shape):
    out = _glow_halo(p["sig"], lambda g: poly(shape, p["sig"], ' stroke="%s" stroke-width="%s" stroke-linejoin="round" opacity="0.25"' % (p["sig"], 2 * g)))
    out.append(poly(shape, p["white"]))
    return out


def scanner_eyes(c, sides=None):
    """Robo's eyes: two narrow red lights deep in dark sockets, each with a stepped red halo around a hot core."""
    p, mode = c.p, c.name
    gx, gy = c.st["gaze"]
    out = []
    for side, cx in ((-1, EX), (1, W - EX)):
        if sides is not None and side not in sides:
            continue
        cy = 112
        out.append(rect(cx - 40, 92, 80, 40, p["back"], rx=12, extra=' stroke="%s" stroke-width="3"' % p["nose"]))
        sx, sy = cx + gx * 0.5, cy + gy * 0.5
        if mode == "heart":
            d = "M %s 126 C %s 116 %s 98 %s 107 C %s 98 %s 116 %s 126 Z" % (cx, cx - 18, cx - 16, cx, cx + 16, cx + 18, cx)
            out += [path(d, fill=p["iris"], stroke=p["iris"], sw=2 * g, extra=' opacity="0.25"') for g in (8, 4)]
            out.append(path(d, fill=p["iris"]))
            continue
        if mode == "happy":
            d = "M %s 120 Q %s 100 %s 120" % (cx - 26, cx, cx + 26)
            out += [path(d, stroke=p["iris"], sw=7 + 2 * g, extra=' opacity="0.25"') for g in (8, 4)]
            out += [path(d, stroke=p["iris"], sw=7), path(d, stroke=p["pupil"], sw=3, extra=' opacity="0.9"')]
            continue
        # width, height, vertical shift, tilt of the inner end (negative: inner end up), outer end drop
        w, h, dy, tilt, outer = 60, 10, 0, 0, 0
        if mode == "thinking":
            w, h, dy = (54, 6, -6) if side < 0 else (60, 12, 0)
            sx += 6
        elif mode == "surprised":
            w, h = 52, 22
        elif mode == "sleepy":
            w, h, dy = 50, 4, 6
        elif mode == "closed":
            w, h, dy = 56, 2, 4
        elif mode == "wide":
            w, h = 56, 26
        elif mode == "worried":
            w, h, tilt = 56, 10, -9
        elif mode == "half_lid":
            w, h, dy = 56, 6, 4
        elif mode == "angry_lid":
            w, h, tilt = 58, 8, 8
        elif mode == "droop":
            w, h, dy, outer = 52, 7, 8, 5
        x0, x1 = sx - w / 2, sx + w / 2
        # the inner end is the one toward the middle of the screen
        yin = sy + dy + tilt
        yout = sy + dy + outer
        yl, yr = (yout, yin) if side < 0 else (yin, yout)
        k = min(8, w / 4)
        pts = [(x0, yl), (x0 + k, yl - h / 2), (x1 - k, yr - h / 2), (x1, yr), (x1 - k, yr + h / 2), (x0 + k, yl + h / 2)]
        core = [(x0 + 4, yl), (x0 + k + 2, yl - h / 5), (x1 - k - 2, yr - h / 5), (x1 - 4, yr), (x1 - k - 2, yr + h / 5), (x0 + k + 2, yl + h / 5)]
        dim = ' opacity="0.5"' if mode == "closed" else ""
        for g in (10, 5):
            out.append(poly(pts, p["iris"], ' stroke="%s" stroke-width="%s" stroke-linejoin="round" opacity="0.25"' % (p["iris"], 2 * g)))
        out.append(poly(pts, p["iris"], dim))
        if h >= 5:
            out.append(poly(core, p["pupil"], ' opacity="0.9"'))
    return out


def glow_eyes(c, sides=None):
    p, mode = c.p, c.name
    out = []
    for side, cx in ((-1,100),(1,220)):
        if sides is not None and side not in sides: continue
        cy = 112
        if mode in ("angry_lid", "droop", "heart"):
            if mode == "heart":
                d = "M %s 136 C %s 117 %s 91 %s 105 C %s 90 %s 117 %s 136 Z" % (cx, cx-31, cx-27, cx, cx+27, cx+31, cx)
                out += _glow_halo(p["sig"], lambda g: path(d, fill=p["sig"], stroke=p["sig"], sw=2 * g, extra=' opacity="0.25"'))
                out.append(path(d, fill=p["white"]))
            else:
                rx, ry = (27, 29) if mode == "droop" else (26, 30)
                y = 116 if mode == "droop" else 110
                if mode == "droop":
                    left_edge = y+ry if side < 0 else y+ry-12
                    right_edge = y+ry-12 if side < 0 else y+ry
                    shape = [(cx-rx,y-ry),(cx+rx,y-ry),(cx+rx,right_edge),(cx,y+ry-4),(cx-rx,left_edge)]
                else:
                    shape = [(cx-rx,y-ry),(cx+rx,y-ry),(cx+rx,y+ry-12),(cx,y+ry),(cx-rx,y+ry-12)]
                out += _glow_poly(p, shape)
                if mode == "angry_lid":
                    lid = ([(cx-rx,y-ry),(cx+rx,y-ry),(cx+rx,y-2),(cx,y+12),(cx-rx,y-8)] if cx == 100 else
                           [(cx-rx,y-ry),(cx+rx,y-ry),(cx+rx,y-8),(cx,y+12),(cx-rx,y-2)])
                    out += [poly(lid,p["head"]),pline([lid[-1],lid[-2]],p["sig"],4)]
            continue
        if mode == "happy":
            out += _glow_stroke(p, "M %s 122 Q %s 86 %s 122" % (cx-26, cx, cx+26), 14)
        elif mode == "closed":
            out += _glow_rect(p, cx-24, 116, 48, 8, 4)
        elif mode == "sleepy":
            x, y, w, h = cx-26, 113, 52, 30
            out += _glow_poly(p, [(x+4,y),(x+w-4,y),(x+w,y+4),(x+w,y+h-15),(x+w-15,y+h),(x+15,y+h),(x,y+h-15),(x,y+4)])
        elif mode == "half_lid":
            x, y, w, h = cx-26, 112, 52, 31
            out += _glow_halo(p["sig"], lambda g: rect(cx-26-g, 112-g, 52+2*g, 31+2*g, p["sig"], rx=14+g, extra=' opacity="0.25"'))
            out.append(path("M %s %s L %s %s L %s %s Q %s %s %s %s L %s %s Q %s %s %s %s Z" % (x,y,x+w,y,x+w,y+h-15,x+w,y+h,x+w-15,y+h,x+15,y+h,x,y+h,x,y+h-15), fill=p["white"]))
        else:
            x, y, w, h, r = cx-26, 81, 52, 62, 18
            if mode == "thinking":
                if cx == 100: x, y, w, h = cx-26+8, 112-17-10, 52, 34
                else: x, y, w, h = cx-26+8, 81-6, 52, 62
            elif mode == "surprised": x, y, w, h, r = cx-23, 71, 46, 82, 20
            elif mode == "wide": x, y, w, h, r = cx-29, 77, 58, 70, 20
            elif mode == "worried":
                # the neutral eye shape tilted so the inner top corner is higher (a worried brow made by the eye alone); halos grow with it
                theta = -20 if cx == 100 else 20
                cyw = 118
                out += _glow_halo(p["sig"], lambda g: poly(_rr_points(cx, cyw, 56 + 2 * g, 48 + 2 * g, 8 + g, theta), p["sig"], ' opacity="0.25"'))
                out.append(poly(_rr_points(cx, cyw, 56, 48, 8, theta), p["white"]))
                out.append(poly(_rr_points(cx, cyw, 40, 32, 6, theta), p["spark"], ' opacity="0.9"'))
                continue
            out += _glow_rect(p, x, y, w, h, r)
    return out




def glossy_eyes(c, sides=None):
    p, mode = c.p, c.name
    out = []
    for side, cx in ((-1, 96), (1, 224)):
        if sides is not None and side not in sides: continue
        cy = 108
        gx, gy = c.st["gaze"]
        if mode == "happy":
            ixc, iyc, ir, pr = cx, cy - 6, 22, 9
            out += [
                path("M %s %s Q %s %s %s %s Q %s %s %s %s Q %s %s %s %s Q %s %s %s %s Z" % (cx, cy+20, cx-34, cy-2, cx-30, cy-18, cx-15, cy-34, cx, cy-10, cx+15, cy-34, cx+30, cy-18, cx+34, cy-2, cx, cy+20), fill=p["white"]),
                disc(ixc, iyc, ir, p["iris"]),
                ell(ixc, iyc, ir, ir, "none", ' stroke="%s" stroke-width="4"' % p["sig2"]),
                disc(ixc, iyc, pr, p["pupil"]),
                disc(ixc-9, iyc-10, 9, p["spark"]),
                disc(ixc+10, iyc+9, 4, p["spark"]),
                path("M %s %s Q %s %s %s %s" % (f(ixc-15), f(iyc+14), f(ixc), f(iyc+20), f(ixc+15), f(iyc+14)), stroke=p["spark"], sw=3, extra=' opacity="0.5"'),
            ]
            continue
        if mode == "closed":
            out += [
                pline([(cx-30, cy), (cx, cy+14), (cx+30, cy)], p["brow"], 4),
                line(cx-18, cy+9, cx-21, cy+15, p["brow"], 3),
                line(cx, cy+14, cx, cy+20, p["brow"], 3),
                line(cx+18, cy+9, cx+21, cy+15, p["brow"], 3),
            ]
            continue
        if mode == "heart":
            ixc, iyc = cx, cy
            hw, hh = 30, 38
            d = "M %s %s C %s %s %s %s %s %s C %s %s %s %s %s %s Z" % (
                ixc, iyc + hh/2, ixc - hw/2, iyc + hh/5, ixc - hw*.42, iyc - hh*.42, ixc, iyc - hh*.12,
                ixc + hw*.42, iyc - hh*.42, ixc + hw/2, iyc + hh/5, ixc, iyc + hh/2)
            out += [
                path("M %s %s C %s %s %s %s %s %s C %s %s %s %s %s %s Z" % (cx, cy+20, cx-34, cy+1, cx-28, cy-28, cx, cy-9, cx+28, cy-28, cx+34, cy+1, cx, cy+20), fill=p["white"]),
                path(d, fill=p["tongue"]),
                disc(ixc-8, iyc-6, 5, p["spark"]),
            ]
            continue
        rx, ry, ox, oy, ir, pr = 36, 39, gx, gy, 25, 11
        if mode == "thinking":
            ox, oy = 9, -9
        elif mode == "surprised":
            rx, ry, ir, pr = 40, 42, 20, 7
        elif mode == "wide":
            rx, ry, ir, pr = 40, 43, 23, 11
        elif mode == "worried":
            ox, oy = 0, 6
        elif mode == "angry_lid":
            ir, pr = 21, 9
        elif mode == "droop":
            ry = 34
        # Reserve the iris ring inside the sclera so diagonal gazes stay enclosed.
        max_x, max_y = max(0, rx - ir - 4), max(0, ry - ir - 4)
        ox, oy = max(-max_x, min(max_x, ox)), max(-max_y, min(max_y, oy))
        ixc, iyc = cx + ox, cy + oy
        out.append(ell(cx, cy, rx, ry, p["white"]))
        out.append(disc(ixc, iyc, ir, p["iris"]))
        out.append(ell(ixc, iyc, ir, ir, "none", ' stroke="%s" stroke-width="4"' % p["sig2"]))
        out.append(disc(ixc, iyc, pr, p["pupil"]))
        out += [disc(ixc-9, iyc-10, 9, p["spark"]), disc(ixc+10, iyc+9, 4, p["spark"])]
        out.append(path("M %s %s Q %s %s %s %s" % (f(ixc-15), f(iyc+14), f(ixc), f(iyc+20), f(ixc+15), f(iyc+14)), stroke=p["spark"], sw=3, extra=' opacity="0.5"'))
        if mode == "sleepy":
            edge = cy - ry + (2 * ry) * 0.55
            out += [poly([(cx-rx, cy-ry), (cx+rx, cy-ry), (cx+rx, edge), (cx-rx, edge)], p["head"]),
                    pline([(cx-rx, edge), (cx+rx, edge)], p["brow"], 4)]
        elif mode == "half_lid":
            out += [poly([(cx-rx, cy-ry), (cx+rx, cy-ry), (cx+rx, cy), (cx-rx, cy)], p["head"]),
                    pline([(cx-rx, cy), (cx+rx, cy)], p["brow"], 4)]
        elif mode == "angry_lid":
            edge_l = cy - 24 if side < 0 else cy - 4
            edge_r = cy - 4 if side < 0 else cy - 24
            out += [poly([(cx-rx, cy-ry), (cx+rx, cy-ry), (cx+rx, edge_r), (cx, cy-14), (cx-rx, edge_l)], p["head"]),
                    pline([(cx-rx, edge_l), (cx, cy-14), (cx+rx, edge_r)], p["brow"], 4)]
        elif mode == "droop":
            edge_l = cy - 18 if side < 0 else cy - 2
            edge_r = cy - 2 if side < 0 else cy - 18
            out += [poly([(cx-rx, cy-ry), (cx+rx, cy-ry), (cx+rx, edge_r), (cx, cy-12), (cx-rx, edge_l)], p["head"]),
                    pline([(cx-rx, edge_l), (cx, cy-12), (cx+rx, edge_r)], p["brow"], 4)]
        elif mode == "worried":
            if side < 0:
                corner = [(cx-rx, cy-ry), (cx-rx+16, cy-ry), (cx-rx, cy-ry+14)]
            else:
                corner = [(cx+rx, cy-ry), (cx+rx-16, cy-ry), (cx+rx, cy-ry+14)]
            out += [poly(corner, p["head"]), pline([corner[1], corner[2]], p["brow"], 4)]
    return out


def calm_eyes(kind, c, sides=None):
    p, mode = c.p, c.name
    out = []
    if mode == "closed":
        for side, cx in ((-1,90 if kind in ("ring", "bubble") else 102 if kind == "hose" else 96 if kind == "oval" else 100 if kind in ("dot", "pixel") else 0),
                         (1,230 if kind in ("ring", "bubble") else 218 if kind == "hose" else 224 if kind == "oval" else 220 if kind in ("dot", "pixel") else 0)):
            if sides is not None and side not in sides: continue
            if not cx: continue
            out.append(path("M %s 112 Q %s 122 %s 112" % (f(cx-21), f(cx), f(cx+21)), stroke=p["brow"], sw=6))
        return out
    if kind == "ring": centers, rx, ry = (90, 230), 36, 36
    elif kind == "hose": centers, rx, ry = (102, 218), 26, 42
    elif kind == "oval": centers, rx, ry = (96, 224), 28, 36
    elif kind == "dot": centers, rx, ry = (100, 220), 10, 10
    elif kind == "pixel": centers, rx, ry = (94, 226), 32, 32
    else: centers, rx, ry = (90, 230), 38, 40
    centers = tuple(cx for cx, side in zip(centers, (-1, 1)) if sides is None or side in sides)
    if mode == "heart":
        for cx in centers:
            heart_cy = 102 if kind == "ring" else 112
            heart_w, heart_h = {"ring":(30,34),"hose":(24,34),"oval":(24,34),"dot":(10,18),"pixel":(24,32)}[kind]
            d = "M %s %s C %s %s %s %s %s %s C %s %s %s %s %s %s Z" % (cx,heart_cy+heart_h/2,cx-heart_w/2,heart_cy+heart_h/5,cx-heart_w*.42,heart_cy-heart_h*.42,cx,heart_cy-heart_h*.12,cx+heart_w*.42,heart_cy-heart_h*.42,cx+heart_w/2,heart_cy+heart_h/5,cx,heart_cy+heart_h/2)
            if kind == "ring":
                out.append(path(d,fill="none",stroke=p["white"],sw=8))
            elif kind == "hose":
                out += [path(d,fill=p["pupil"]),poly([(cx+3,heart_cy-8),(cx+9,heart_cy-3),(cx+3,heart_cy+1)],p["bg"])]
            elif kind == "pixel":
                rows = ("01100110","11111111","11111111","01111110","00111100","00011000")
                runs = []
                for ri,row in enumerate(rows):
                    ci=0
                    while ci < len(row):
                        if row[ci] != "1": ci += 1; continue
                        start=ci
                        while ci < len(row) and row[ci] == "1": ci += 1
                        runs.append((ri,start,ci-start))
                merged=[]
                for ri,start,width in runs:
                    match=next((item for item in merged if item[1]==start and item[2]==width and item[4]==ri),None)
                    if match: match[4]=ri+1
                    else: merged.append([ri,start,width,p["white"],ri+1])
                for ri,start,width,_color,end in merged:
                    out.append(rect(cx-32+start*8,88+ri*8,width*8,(end-ri)*8,p["white"]))
            else:
                out.append(path(d,fill=p["white"]))
        return out
    if kind == "bubble" and mode == "speaking": rx *= 1.06; ry *= 1.06
    if mode == "happy":
        for cx in centers:
            out.append(path("M %s 116 Q %s 82 %s 116" % (f(cx-rx*.72), f(cx), f(cx+rx*.72)), stroke=p["white"], sw=9 if kind != "pixel" else 8))
        return out
    if mode == "sleepy": ry = max(5, ry * .48)
    if mode == "droop" and kind in ("ring", "hose", "oval"):
        ry *= .68
    if mode == "surprised": rx *= 1.15; ry *= 1.15
    elif mode == "wide":
        grow = 2.0 if kind == "dot" else 1.7 if kind == "pixel" else 1.1   # small dots and pixel eyes need a bigger step to read as listening
        rx *= grow; ry *= grow
    elif mode == "worried": rx *= .95; ry *= .95
    ox, oy = (5, 5) if mode == "thinking" else (0, 6) if mode == "worried" else (0, 2) if mode == "muted" else (0, 0)
    if kind == "pixel":
        cell = 8
        for cx in centers:
            if mode == "closed":
                out.append(rect(cx-20,112+oy,40,6,p["brow"],rx=3)); continue
            x0, y0 = cx-4*cell+ox, 110+oy-4*cell
            rows = []
            if mode == "happy":
                rows = ["00111100", "01111110", "11000011"]
            elif mode == "sleepy":
                rows = ["11111111", "11111111"]
            elif mode == "droop":
                rows = ["00011100", "00111110", "01111111", "11111110", "11111100", "01111000"]
                if cx > 150: rows = [row[::-1] for row in rows]
            else:
                rows = ["11111111"] * 8
                if mode == "neutral": rows[0] = "01111111"
            runs = []
            for ri, row in enumerate(rows):
                start = None
                run_color = None
                for ci in range(len(row)+1):
                    color = None
                    if ci < len(row) and row[ci] == "1":
                        pupil = (ri >= 7 and ci >= 7) if mode == "surprised" else (ri >= 6 and ci >= 6)
                        color = p["spark"] if mode == "neutral" and ri == 0 and ci == 1 else p["pupil"] if mode not in ("happy", "sleepy") and pupil else p["white"]
                    if color != run_color:
                        if run_color is not None:
                            runs.append((ri, start, ci-start, run_color))
                        start = ci if color is not None else None
                        run_color = color
            # Join equal runs across rows so filled cells share one rectangle.
            merged = []
            for ri, start, length, color in runs:
                match = next((item for item in merged if item[1] == start and item[2] == length and item[3] == color and item[4] == ri), None)
                if match:
                    match[4] = ri + 1
                else:
                    merged.append([ri, start, length, color, ri + 1])
            scale = 1.15 if mode == "surprised" else 1.45 if mode == "wide" else 1.0
            for r0, start, length, color, r1 in merged:
                x = x0 + start*cell
                y = y0 + r0*cell
                w = length*cell
                h = (r1-r0)*cell
                if scale != 1.0:
                    x = cx + (x-cx)*scale
                    y = 110 + (y-110)*scale
                    w *= scale
                    h *= scale
                out.append(rect(x+0.1,y+0.1,w-0.2,h-0.2,color))
    elif kind == "hose":
        for cx in centers:
            cy = 116 if mode == "droop" else 108+oy
            out.append(ell(cx+ox,cy,rx,ry,p["pupil"]))
            out.append(poly([(cx+ox,cy),(cx+ox+rx*.72,cy-ry*.7),(cx+ox+rx*.82,cy-ry*.1)],p["bg"]))
            out.append(disc(cx+ox-rx*.35,cy-ry*.45,4.5,p["bg"]))
    elif kind == "oval":
        for cx in centers:
            cyo = 116 if mode == "droop" else 110 + oy
            out += [ell(cx+ox,cyo,rx,ry,p["white"]),disc(cx+ox+2,cyo+3,rx*.52,p["sig2"]),disc(cx+ox-rx*.25,cyo-ry*.3,5,p["spark"])]   # a soft pupil and a highlight
    elif kind == "dot":
        for cx in centers:
            if mode == "sleepy": out.append(ell(cx+ox,112+oy,rx*1.3,max(3,rx*.35),p["white"]))   # a flat sleepy slit
            else: out.append(disc(cx+ox,119 if mode == "droop" else 112+oy,7 if mode == "droop" else rx,p["white"]))
    else:
        for cx in centers:
            cy=102 if kind=="ring" else 120
            if kind=="ring":
                if mode == "heart":
                    d = "M %s %s C %s %s %s %s %s %s C %s %s %s %s %s %s Z" % (cx,135,cx-30,118,cx-25,91,cx,105,cx+25,91,cx+30,118,cx,135)
                    out += [path(d,fill="none",stroke=p["white"],sw=8)]
                else:
                    out += [disc(cx+ox,cy+oy,rx,p["white"]),disc(cx+ox,cy+oy,25,p["iris"]),disc(cx+ox,cy+oy,13,p["pupil"]),disc(cx+ox-10,cy+oy-11,9,p["spark"]),disc(cx+ox+11,cy+oy+9,4,p["spark"])]   # a filled eye: white, a colored iris, a pupil and two highlights
            else:
                out += [ell(cx+ox,cy+oy,rx,ry,p["white"]),disc(cx+ox,cy+oy,18,p["pupil"]),disc(cx+ox-9,cy+oy-10,6,p["spark"])]
    if mode == "sleepy" and kind == "ring":
        for cx in centers:   # the ring eyes ignore the height change: a lid covers the top half so the sleepy and quiet frames read
            out += [rect(cx - 46, 54, 92, 48, p["bg"]), line(cx - 36, 102, cx + 36, 102, p["white"], 6)]
    if mode in ("angry_lid", "droop"):
        for cx, side in zip(centers, (-1, 1)):
            if mode == "droop":
                edge = [(cx-rx,108),(cx,102),(cx+rx,96)] if side < 0 else [(cx-rx,96),(cx,102),(cx+rx,108)]
            else:
                cy = 102 if kind == "ring" else 112
                top = {"ring":62,"hose":60,"oval":70,"dot":100,"pixel":76}[kind]
                high, low = cy-ry*.72, cy+ry*.25
                edge = [(cx-rx,high),(cx, (high+low)/2),(cx+rx,low)] if side < 0 else [(cx-rx,low),(cx,(high+low)/2),(cx+rx,high)]
            top = {"ring":62,"hose":60,"oval":70,"dot":100,"pixel":76}[kind]
            out += [poly([(cx-rx,top),(cx+rx,top),edge[-1],edge[1],edge[0]],p["bg"]),pline(edge,p["pupil"],4)]
    return out


# ---------------------------------------------------------------- Big eyes (the filled-eye face)
# Every number below is the old procedural Big eyes face, in screen coordinates (320 by 240, eye centers 90 and 230, center y 92).
BIG_EW, BIG_EH, BIG_CY = 79.0, 85.0, 92.0
BIG_PROP_MASK = (268, 8, 52, 108)   # the shared props shelf draws marks here (thought dots, sparkles, a drop, a z); Big eyes never had them, so its eye poses paint the screen color over them first
BIG_MOUTH_Y = 162.0


def _big_pupil(p, col, cx, cy, ew, eh, gx=0.0, gy=0.0, blink=0.0):
    """The white eye is a stadium; a black disc of 0.37 times the short side is cut into it (offset 1.3 gaze x, 1.2 gaze y plus 2 percent of the height) with two highlights."""
    short = min(ew, eh)
    pr = 0.37 * short * (1 - 0.2 * blink)
    lim = short / 2 - pr + 16
    ox, oy = 1.3 * gx, 1.2 * gy + 0.02 * eh
    d = math.hypot(ox, oy)
    if d > lim:
        ox, oy = ox * lim / d, oy * lim / d
    px, py = cx + ox, cy + oy
    return [disc(px, py, pr, p["pupil"]), disc(px - 0.34 * pr, py - 0.38 * pr, 0.26 * pr, col), disc(px + 0.38 * pr, py + 0.34 * pr, 0.12 * pr, col)]


def _big_lid(p, cx, cy, ew, eh, lid, slant, side):
    """The lid is a screen-colored quad from above the eye down to lid times the height, its lower edge tilted by the slant (the inner edge drops for a positive slant)."""
    top = -eh / 2 - 6
    base = top + lid * eh
    k = slant * eh * 0.45 * (-side) / (ew / 2)
    hw = ew / 2 + 3
    return [poly([(cx - hw, cy + top), (cx + hw, cy + top), (cx + hw, cy + base + k * hw), (cx - hw, cy + base - k * hw)], p["bg"])]


def _big_cheek(p, cx, cy, ew, eh):
    """The happy arch: a screen-colored ellipse rising from below (center 0.6 eye heights down, 0.85 widths wide), cut to the eye box so it never reaches the mouth."""
    ecy, rx, ry = cy + eh * 0.6, ew * 0.85, eh * 0.55
    half = ew / 2 + 1
    pts = []
    for i in range(9):
        x = -half + i * (2 * half / 8)
        pts.append((cx + x, ecy - ry * math.sqrt(max(0.0, 1 - (x / rx) ** 2))))
    pts += [(cx + half, cy + eh / 2 + 3), (cx - half, cy + eh / 2 + 3)]
    return [poly(pts, p["bg"])]


def _big_heart(p, cx):
    yb, yt = 132.6, 72.9
    d = "M %s %s C %s %s %s %s %s %s C %s %s %s %s %s %s Z" % (f(cx), f(yb), f(cx - 62.2), f(yb - 26.3), f(cx - 63.7), f(yt - 40.7), f(cx), f(yt),
                                                            f(cx + 63.7), f(yt - 40.7), f(cx + 62.2), f(yb - 26.3), f(cx), f(yb))
    return path(d, fill=p["cheek"])


def bigeye_art(c, sides=None):
    p, mode = c.p, c.name
    out = []
    if mode in ("happy", "thinking", "surprised", "sleepy", "closed", "half_lid", "angry_lid", "droop", "heart"):
        out.append(rect(*BIG_PROP_MASK, p["bg"]))
    if mode in ("sleepy", "closed", "droop"):
        out.append(rect(58, 136, 36, 90, p["bg"]))    # the tears and the blush of the props shelf
    if mode == "sleepy":
        out.append(rect(226, 142, 36, 36, p["bg"]))
    for side, cx0 in ((-1, 90.0), (1, 230.0)):
        if sides is not None and side not in sides:
            continue
        col, ew, eh, cy, gx, gy, lid, slant, cheek, blink = p["white"], BIG_EW, BIG_EH, BIG_CY, 0.0, 0.0, 0.0, 0.0, False, 0.0
        cx = cx0
        if mode == "happy":
            cy -= 2; cheek = True
        elif mode == "thinking":
            gx, gy, lid, slant = 12.0, -20.0, 0.18, 0.2
            if side > 0:
                ew, eh, cy = ew * 0.88, eh * 0.88, cy - 12
        elif mode == "surprised":
            ew, eh = BIG_EW * 1.1, BIG_EH * 1.28
        elif mode == "sleepy":
            gy, lid, slant, col = 3.0, 0.55, -0.15, p["nose"]
        elif mode == "worried":
            lid, slant = 0.12, -0.45
        elif mode == "angry_lid":
            lid, slant, col = 0.30, 0.85, p["sig"]
        elif mode == "droop":
            eh, gy, lid, slant, col = BIG_EH * 0.95, 5.0, 0.16, -0.55, p["sig2"]
        elif mode == "half_lid":
            blink = 0.5
        if mode == "heart":
            out.append(_big_heart(p, 89.0 if side < 0 else 229.0))
            continue
        if mode == "closed":
            out.append(path("M %s %s Q %s %s %s %s" % (f(cx - 31.5), f(cy - 2), f(cx), f(cy + 16), f(cx + 31.5), f(cy - 2)), stroke=p["white"], sw=9))
            continue
        cx, cy = cx + gx, cy + gy
        w, h = ew * (1 + 0.06 * blink), max(2.0, eh * (1 - 0.97 * blink))
        out.append(rect(cx - w / 2, cy - h / 2, w, h, col, rx=min(w, h) / 2))
        out += _big_pupil(p, col, cx, cy, w if blink else ew, h if blink else eh, gx, gy, blink)
        if lid:
            out += _big_lid(p, cx, cy, ew, eh, lid, slant, side)
        if cheek:
            out += _big_cheek(p, cx, cy, ew, eh)
    if sides is None:   # the brows and the tinted frowns belong to the eye poses; the brow and mouth poses they share with other states stay clear of them
        if mode in ("thinking", "surprised"):
            out += _big_brow_lines(p, mode)
        elif mode == "angry_lid":
            out += _big_brow_lines(p, "angry") + _big_stroke(p, p["sig"], 25.3, -7, 7.5)
        elif mode == "droop":
            out += _big_brow_lines(p, "sad") + _big_stroke(p, p["sig2"], 23.2, -7, 6.6)
    return out


def _big_brow_lines(p, mode):
    """Round-ended 7 px lines, drawn by the eye poses (the shared brow poses also belong to the listening, muted and error frames, which had none). Every raised brow is clamped to one height by the face zone rule (flat ones at y 36.5, tilted ones from y 35.5 down 22.9 px), tilted 21.8 degrees for angry and sad."""
    y = 36.5
    def bar(cx, length, col):
        return line(cx - length / 2, y, cx + length / 2, y, col, 7)
    if mode == "surprised":
        return [bar(90, 67.8, p["white"]), bar(230, 67.8, p["white"])]
    if mode == "thinking":
        return [bar(97.2, 61.6, p["white"]), bar(237.2, 54.2, p["white"])]
    if mode == "confused":
        return [bar(93.6, 61.6, p["white"]), bar(233.6, 38.2, p["white"])]
    dx, hi, lo = 28.6, 35.5, 58.4
    if mode == "angry":   # the inner ends drop toward the nose
        return [line(90 - dx, hi, 90 + dx, lo, p["sig"], 7), line(230 + dx, hi, 230 - dx, lo, p["sig"], 7)]
    if mode == "sad":     # the inner ends rise
        return [line(90 - dx, lo, 90 + dx, hi, p["sig2"], 7), line(230 + dx, lo, 230 - dx, hi, p["sig2"], 7)]
    return []


def _big_stroke(p, col, w, bend, t, split=False):
    """The old mouth stroke: a chord w wide, bent by `bend` (positive smiles), t thick, round ends; center (160, 162)."""
    y = BIG_MOUTH_Y
    ye, yc = y - bend / 2, y + 1.5 * bend
    if split:
        return [path("M %s %s Q %s %s %s %s Q %s %s %s %s" % (f(160 - w / 2), f(ye), f(160 - w / 4), f(yc), f(160), f(ye), f(160 + w / 4), f(yc), f(160 + w / 2), f(ye)), stroke=col, sw=t)]
    if abs(bend) < 0.01:
        return [rect(160 - (w + t) / 2, y - t / 2, w + t, t, col, rx=t / 2)]
    return [path("M %s %s Q %s %s %s %s" % (f(160 - w / 2), f(ye), f(160), f(yc), f(160 + w / 2), f(ye)), stroke=col, sw=t)]


def cute_mouth(c):
    p, n = c.p, c.name
    white = p["white"]
    if n == "happy":
        return _big_stroke(p, white, 31.7, 11, 7.5, split=True)
    if n == "thinking":
        return [disc(x, BIG_MOUTH_Y, 6.5, white, ' opacity="%s"' % o) for x, o in ((134, 0.5), (160, 0.9), (186, 1))]
    if n in ("surprised", "round"):
        return [disc(160, BIG_MOUTH_Y, 10.3, white)]
    if n == "sleepy":
        return _big_stroke(p, p["nose"], 6.3, 0, 11.2)
    if n == "flat":
        return _big_stroke(p, white, 31.7, 0, 4.7)
    if n == "speaking":
        return _big_stroke(p, white, 17.6, 0, 17.8)
    if n == "wide":
        return _big_stroke(p, white, 13.2, 0, 25.0)
    if n == "frown":
        return []   # the frown mouth pose is shared by angry (red) and sad (blue): each eye pose draws its own frown in its own tint
    return _big_stroke(p, white, 25.3, 8, 7.5)   # neutral, small (the listening mouth) and the unused filler poses


# ---------------------------------------------------------------- brows
def ridge_brows(c):
    """Robo's brow: one heavy chrome slab over each eye, sloping down toward the nose, with a lit top face and a dark lower edge."""
    p, n = c.p, c.name
    lift = [v * 0.5 for v in c.st["brow"]]
    o = []
    for i, (cx, side) in enumerate(((EX, -1), (W - EX, 1))):
        inner = cx - side * 46
        outer = cx + side * 46
        d_out, d_in = lift[i], lift[i]
        if n == "angry":
            d_out, d_in = 2, 8
        elif n == "sad":
            d_out, d_in = 6, -4
        elif n == "confused":
            d_out = d_in = -8 if i == 0 else 3
        elif n == "smug":
            d_out = d_in = 4
        elif n == "half_raise" and i == 0:
            d_out = d_in = -5
        yo, yi = 68 + d_out, 80 + d_in
        body = [(outer, yo), (inner, yi), (inner, yi + 16), (outer, yo + 16)]
        lit = [(outer, yo), (inner, yi), (inner, yi + 5), (outer, yo + 5)]
        o.append(poly(body, p["glass"], ' stroke="%s" stroke-width="2" stroke-linejoin="round"' % p["nose"]))
        o.append(poly(lit, p["brow"]))
        o.append(line(outer, yo + 16, inner, yi + 16, p["nose"], 3))
    return o

def brows(kind, c):
    if kind == "ridge":
        return ridge_brows(c)
    if kind == "none":
        return []
    p, lift, tilt = c.p, c.st["brow"], c.st["tilt"]
    o = []
    if kind == "bow":
        for i, (cx, side) in enumerate(((96, -1), (224, 1))):
            mood = c.name
            base = 54
            if mood == "happy": base -= 6
            if mood == "surprised": base -= 16
            if mood == "sleepy": base += 4
            if mood == "half_raise" and i == 0: base -= 5
            if mood == "thinking": base += -14 if i == 0 else 4
            if mood == "angry":
                d = "M %s %s Q %s %s %s %s Q %s %s %s %s Z" % (cx-28,base-5,cx,base+8,cx+28,base-5,cx,base-1,cx-28,base-5)
            elif mood == "sad":
                d = "M %s %s Q %s %s %s %s Q %s %s %s %s Z" % (cx-28,base+5,cx,base-8,cx+28,base+5,cx,base+1,cx-28,base+5)
            elif mood == "confused":
                base += -12 if i == 0 else 8
                d = "M %s %s Q %s %s %s %s Q %s %s %s %s Z" % (cx-28,base+4,cx,base-7,cx+28,base+4,cx,base+2,cx-28,base+4)
            elif mood == "smug":
                d = "M %s %s L %s %s Q %s %s %s %s L %s %s Z" % (cx-28,base,cx+28,base,cx+18,base+4,cx-18,base+4,cx-28,base)
            else:
                d = "M %s %s Q %s %s %s %s Q %s %s %s %s Z" % (cx-28,base+3,cx,base-7,cx+28,base+3,cx,base+1,cx-28,base+3)
            o.append(path(d, fill=p["brow"]))
        return o
    if c.name in ("angry", "sad", "confused", "smug"):
        widths = {"soft": 8, "angry": 12, "worried": 7, "raised": 8}
        sw = widths.get(kind, 8)
        if c.name == "confused":
            left = path("M 72 41 Q 100 18 128 41", stroke=p["brow"], sw=sw) if kind in ("soft", "raised") else pline([(72, 42), (100, 20), (128, 42)], p["brow"], sw)
            right = pline([(192, 54), (220, 58), (248, 54)], p["brow"], sw)
            return [left, right]
        for i, (cx, side) in enumerate(((EX, -1), (W-EX, 1))):
            h = 25 if kind == "soft" else 28
            if c.name == "angry":
                pts = [(cx-side*h, 68), (cx, 52), (cx+side*h, 39)]
                if kind == "angry": pts = [(cx-side*h, 72), (cx, 51), (cx+side*h, 34)]
            elif c.name == "sad":
                pts = [(cx-side*h, 39), (cx, 52), (cx+side*h, 68)]
                if kind == "angry": pts = [(cx-side*h, 34), (cx, 51), (cx+side*h, 72)]
            else: pts = [(cx-25, 58), (cx, 56 if i == 0 else 61), (cx+25, 58)]
            o.append(pline(pts, p["brow"], sw))
        return o
    for i, (cx, side) in enumerate(((EX, -1), (W - EX, 1))):
        y = EY - 54 + lift[i]
        t = tilt if i == 0 else 0
        h = 28
        if kind == "soft":
            o.append(path("M %s %s Q %s %s %s %s" % (f(cx - h), f(y + 6 + t), f(cx), f(y - 8), f(cx + h), f(y + 6 - t)), stroke=p["brow"], sw=8))
        elif kind == "raised":
            o.append(path("M %s %s Q %s %s %s %s" % (f(cx - h), f(y + 8 + t), f(cx), f(y - 18), f(cx + h), f(y + 8 - t)), stroke=p["brow"], sw=8))
        elif kind == "angry":
            o.append(pline([(cx - side * h, y - 8 + 20), (cx + side * h, y - 8 - 2 + 0)], p["brow"], 11))
            o[-1] = pline([(cx + side * h * 1.0, y - 12), (cx - side * h * 1.0, y + 14)], p["brow"], 11)
        elif kind == "worried":
            o.append(pline([(cx + side * h, y + 14), (cx - side * h, y - 8)], p["brow"], 8))
    return o


# ---------------------------------------------------------------- mouths
def jaw_mouth(c):
    """Robo's mouth: a hard chrome jaw plate around two rows of square metal teeth; the gap between the rows is the pose."""
    p, n = c.p, c.name
    gap = {"neutral": 4, "happy": 6, "thinking": 3, "surprised": 24, "sleepy": 2, "flat": 1, "speaking": 14, "small": 8, "wide": 28, "round": 22, "frown": 2}.get(n, 4)
    dx = 10 if n == "thinking" else 0
    yc, rh = 170, 12
    top_y, bot_y = yc - gap / 2, yc + gap / 2
    bottom = 186 + gap / 2
    o = [poly([(92, 146), (228, 146), (214, bottom), (106, bottom)], p["glass"], ' stroke="%s" stroke-width="3" stroke-linejoin="round"' % p["nose"]),
         poly([(92, 146), (228, 146), (224, 156), (96, 156)], p["brow"]),
         rect(110 + dx, top_y - rh - 2, 100, gap + 2 * rh + 4, p["mouth"], rx=3)]
    for y0 in (top_y - rh, bot_y):
        o.append(rect(113 + dx, y0, 94, rh, p["teeth"], rx=2))
        o += [line(129 + 16 * k + dx, y0, 129 + 16 * k + dx, y0 + rh, p["mouth"], 2) for k in range(5)]
    return o

def jaw2_mouth(c):
    """Robo's compact metal jaw: two rows of square teeth in a dark box; the gap between the rows is the pose."""
    p, n = c.p, c.name
    gap = {"neutral": 4, "happy": 6, "thinking": 3, "surprised": 24, "sleepy": 2, "flat": 1, "speaking": 14, "small": 8, "wide": 28, "round": 22, "frown": 2}.get(n, 4) * 0.6
    dx = 10 if n == "thinking" else 0
    yc, rh = 182, 9
    top_y, bot_y = yc - gap / 2, yc + gap / 2
    o = [rect(113 + dx, top_y - rh - 3, 94, gap + 2 * rh + 6, p["mouth"], rx=4)]
    for y0 in (top_y - rh, bot_y):
        o.append(rect(116 + dx, y0, 88, rh, p["teeth"], rx=2))
        o += [line(131 + 15 * k + dx, y0, 131 + 15 * k + dx, y0 + rh, p["mouth"], 2) for k in range(5)]
    return o


def mouth(kind, c):
    if kind == "jaw":
        return jaw2_mouth(c)
    if kind == "cute":
        return cute_mouth(c)
    p, n = c.p, c.name
    cx, ink = 160, c.p["mouth"]
    if n == "flat" and kind in ("pal", "thin", "tiny", "hose", "pixel", "flat", "hidden"):
        # the flat pose is the muted look: a zipper bar across the mouth, so it reads against the neutral mouth on every face without brows
        hw, hh = {"hose": (56, 12), "flat": (52, 13), "pal": (50, 11), "pixel": (48, 12)}.get(kind, (46, 8))
        bar = [rect(cx - hw, MY - hh, hw * 2, hh * 2, p["cheek"] if kind == "pal" else p["white"] if kind == "pixel" else ink, rx=hh)] + [rect(cx - hw + 10 + i * (hw * 2 - 20) / 4.0 - 2, MY - hh, 4, hh * 2, p["teeth"]) for i in range(5)]
        return [rect(cx - hw, MY - hh, hw * 2, hh * 2, p["white"], rx=hh, extra=' opacity="0.35"')] + bar if kind == "hidden" else bar
    if kind == "pal":
        edge = p["cheek"]
        if n == "thinking":
            return [path("M 146 180 Q 174 184 194 178", stroke=edge, sw=9), path("M 146 180 Q 174 184 194 178", stroke=ink, sw=6)]
        if n == "happy":
            return [path("M 131 168 Q 160 196 189 168 C 184 204 136 204 131 168 Z", fill=ink, stroke=edge, sw=3), ell(160,194,18,9,p["tongue"])]
        if n == "surprised":
            return [ell(cx,MY,14,18,ink, ' stroke="%s" stroke-width="3"' % edge), ell(cx,MY+10,8,5,p["tongue"])]
        if n == "sleepy":
            return [line(cx-8,176,cx+8,176,ink,4)]
        if n == "speaking":
            return [ell(cx,MY,22,14,ink, ' stroke="%s" stroke-width="3"' % edge), ell(cx,MY+8,13,6,p["tongue"])]
        if n == "wide":
            return [ell(cx,MY,24,15,ink, ' stroke="%s" stroke-width="3"' % edge), ell(cx,MY+8,13,6,p["tongue"])]
        if n == "small":
            return [ell(cx,MY,12,7,ink, ' stroke="%s" stroke-width="3"' % edge)]
        if n == "round":
            return [ell(cx,MY+2,32,22,ink, ' stroke="%s" stroke-width="3"' % edge), ell(cx,MY+12,16,6,p["tongue"])]
        if n == "frown":
            return [path("M 143 182 Q 160 166 177 182", stroke=edge, sw=9), path("M 143 182 Q 160 166 177 182", stroke=ink, sw=6)]
        if n == "flat":
            return [line(cx-14,MY,cx+14,MY,ink,5)]
        dx = 12 if n == "thinking" else 0
        if n == "neutral":
            return [path("M 143 176 Q 160 190 177 176", stroke=edge, sw=9), path("M 143 176 Q 160 190 177 176", stroke=ink, sw=6)]
        return [line(cx-14+dx,MY,cx+14+dx,MY,ink,5)]
    if kind == "pulse":
        if n in ("flat",): return [rect(126,102,68,18,c.p["brow"],rx=9,extra=' opacity="0.85"')] + [rect(134+i*14,102,4,18,c.p["white"],extra=' opacity="0.7"') for i in range(4)]
        if n in ("speaking",):
            return [rect(cx-38,112-31-12,76,86,"none",rx=30,extra=' stroke="%s" stroke-width="6" opacity="0.5"' % c.p["sig"]) for cx in (100,220)]
        if n in ("small", "wide", "round"):
            grow, sw, op = {"small":(6,4,25),"wide":(20,8,50),"round":(16,6,50)}[n]
            out=[]
            for x in (100,220):
                out.append(rect(x-26-grow,112-31-grow,52+2*grow,62+2*grow,"none",rx=18+grow,extra=' stroke="%s" stroke-width="%s" opacity="%s"' % (c.p["sig"],sw,op)))
                if n == "wide": out.append(rect(x-26-30,112-31-30,112,122,"none",rx=48,extra=' stroke="%s" stroke-width="4" opacity="0.25"' % c.p["sig"]))
            return out
        return []
    if kind == "hidden":
        # no mouth: speech is a gentle lift above the eyes, one arc per eye that rises a few pixels per level
        step = {"small": 1, "speaking": 2, "wide": 3, "round": 4}.get(n, 0)
        return [path("M %s 62 Q %s %s %s 62" % (x - 30, x, 62 - 4 - 4 * step, x + 30), stroke=p["white"], sw=4, extra=' opacity="0.6"') for x in (100, 220)] if step else []
    if n == "frown":
        if kind == "smile": return [path("M 128 160 Q 160 188 192 160", stroke=ink, sw=8)]
        if kind == "teeth":
            return [path("M 126 160 Q 160 194 194 160 Z", fill=ink, stroke=ink, sw=4), rect(136,174,48,9,p["teeth"],rx=2), line(160,174,160,183,ink,2)]
        if kind == "tongue": return [path("M 128 160 Q 160 190 192 160", stroke=ink, sw=8)]
        if kind == "fangs":
            return [path("M 128 160 Q 160 190 192 160", stroke=ink, sw=8), poly([(145,171),(155,173),(150,185)],p["teeth"]), poly([(165,173),(175,171),(170,185)],p["teeth"])]
        if kind == "flat": return [pline([(140,164),(160,176),(180,164)],ink,6)]
        if kind == "tiny": return [path("M 150 168 Q 160 178 170 168", stroke=ink, sw=5)]
        if kind in ("thin", "hose", "pixel"):
            return [path("M 138 184 Q 160 162 182 184", stroke=ink, sw=7)]
        return [path("M 128 184 Q 160 154 192 184", stroke=ink, sw=7)]
    if kind == "smile" and n in ("small", "speaking", "wide", "round"):
        # five speaking levels grown from the smile (closed, small, mid, wide, round): each opens the previous one a little more, with a tongue from the mid level up
        if n == "small":
            return [path("M %s %s Q %s %s %s %s Q %s %s %s %s Z" % (cx - 18, MY - 3, cx, MY + 10, cx + 18, MY - 3, cx, MY - 4, cx - 18, MY - 3), fill=ink, stroke=ink, sw=4)]
        if n == "speaking":
            return [path("M %s %s Q %s %s %s %s Z" % (cx - 38, MY - 10, cx, MY + 54, cx + 38, MY - 10), fill=ink, stroke=ink, sw=5), ell(cx, MY + 17, 13, 6, p["tongue"])]
        if n == "wide":
            return [path("M %s %s Q %s %s %s %s Z" % (cx - 44, MY - 11, cx, MY + 56, cx + 44, MY - 11), fill=ink, stroke=ink, sw=5), ell(cx, MY + 21, 16, 8, p["tongue"])]
        return [ell(cx, MY + 8, 30, 33, ink), ell(cx, MY + 28, 15, 7, p["tongue"])]
    if n in ("small", "wide", "round") or (n == "speaking" and kind in ("teeth", "tongue", "fangs", "flat", "tiny")):
        # the five levels grow from the closed mouth: small, mid (the speaking frame), wide, then a taller round O
        if kind in ("teeth", "tongue", "fangs", "flat", "tiny", "hose"):
            rx, ry = {"small": (14, 8), "speaking": (26, 14), "wide": (32, 15), "round": (30, 23)}[n]
        else:   # thin and pixel keep their own small boxes (the animation poses must stay inside the base mouth box)
            rx, ry = {"small": (10, 5), "wide": (30, 10), "round": (24, 16)}[n] if kind == "thin" else {"small": (10, 6), "wide": (30, 16), "round": (14, 14)}[n]
        if kind == "thin": return [ell(cx, MY, rx, ry, ink)]
        if kind == "hose": return [ell(cx, MY, rx, ry, ink), ell(cx, MY+ry*.48, rx*.55, ry*.3, p["tongue"])]
        if kind == "pixel":
            cells = ([(i,0) for i in range(2)] if n == "small" else
                     [(i,j) for j in range(3) for i in range(5)] if n == "wide" else
                     [(i,j) for j in range(4) for i in range(7)])
            return [rect(cx-(2 if n == "small" else 5 if n == "wide" else 7)*4+i*8, MY-(1 if n == "small" else 3 if n == "wide" else 5)*4+j*8, 8, 8, ink) for i,j in cells]
        out = [ell(cx, MY, rx, ry, ink)]
        if kind == "teeth": out.append(rect(cx-rx*.7, MY-ry*.72, rx*1.4, max(2,ry*.35), p["teeth"], rx=2))
        if kind == "tongue": out.append(ell(cx, MY+ry*.45, rx*.55, ry*.28, p["tongue"]))
        if kind == "fangs": out += [poly([(cx-rx*.6,MY-ry*.7),(cx-rx*.2,MY-ry*.7),(cx-rx*.4,MY-ry*.1)],p["teeth"]),poly([(cx+rx*.2,MY-ry*.7),(cx+rx*.6,MY-ry*.7),(cx+rx*.4,MY-ry*.1)],p["teeth"])]
        return out
    if kind in ("thin", "hose", "pixel"):
        if kind == "hose" and n == "neutral":
            return [path("M %s %s Q %s %s %s %s" % (cx-40, MY-4, cx, MY+20, cx+40, MY-4), stroke=ink, sw=8)]
        if kind == "hose" and n == "speaking":
            return [ell(cx, MY, 20, 12, ink), ell(cx, MY+7, 10, 5, p["tongue"])]
        if kind == "pixel" and n == "neutral":
            return [rect(cx-28+i*8, MY-12 if i in (0,6) else MY-6, 8, 12, ink) for i in range(7)]
        if n == "sleepy": return [line(cx-8,176,cx+8,176,ink,4)]
        if n == "flat": return [line(cx-14,176,cx+14,176,ink,4)]
        if n == "surprised":
            if kind == "thin": return [disc(cx,176,9,"none",' stroke="%s" stroke-width="4"'%ink)]
            if kind == "hose": return [ell(cx,176,18,24,ink),ell(cx,188,10,6,p["tongue"])]
            return [rect(cx-12,164,8,8,ink),rect(cx-4,156,8,8,ink),rect(cx+4,164,8,8,ink),rect(cx-12,172,8,8,ink),rect(cx+4,172,8,8,ink),rect(cx-12,180,8,8,ink),rect(cx-4,180,8,8,ink),rect(cx+4,180,8,8,ink)]
        dx = 14 if n == "thinking" else 0
        if kind == "pixel":
            cells=[]
            width=56 if n=="happy" else 24
            if n == "speaking": return [rect(cx-12,168,24,16,ink)]
            if n in ("neutral", "happy"):
                half = 28 if n == "neutral" else 32
                return [rect(cx-half,176,half*2,8,ink), rect(cx-half,168,8,8,ink), rect(cx-half+8,160,8,8,ink), rect(cx+half-8,168,8,8,ink), rect(cx+half-16,160,8,8,ink)]
            for i in range(width//8):
                cells.append(rect(cx-width/2+i*8+dx,176,8,8,ink))
            return cells
        if n == "speaking": return [ell(cx,176,22,12,ink)] if kind=="thin" else [path("M 96 164 Q 160 236 224 164 Z",ink,ink,6),ell(cx,209,15,7,p["tongue"])]
        if n == "happy":
            width=48 if kind=="thin" else 64
            return [path("M %s 172 Q %s 196 %s 172"%(cx-width/2,cx,cx+width/2),stroke=ink,sw=5 if kind=="thin" else 7)] if kind=="thin" else [path("M 96 162 Q 160 218 224 162 Z",ink,ink,6),ell(cx,194,18,8,p["tongue"])]
        y=176 if n!="thinking" else 180
        return [line(cx-18+dx,y,cx+18+dx,y-2,ink,4)]
    if n == "flat":
        return [line(cx - 14, MY, cx + 14, MY, ink, 6)]
    if n == "speaking":
        o = [ell(cx, MY, 20, 12, ink)]
        if kind == "teeth": o.append(rect(cx - 14, MY - 9, 28, 6, p["teeth"], rx=2))
        if kind == "tongue": o.append(ell(cx, MY + 7, 10, 5, p["tongue"]))
        if kind == "fangs": o += [poly([(cx-12,MY-9),(cx-6,MY-9),(cx-9,MY-2)],p["teeth"]), poly([(cx+6,MY-9),(cx+12,MY-9),(cx+9,MY-2)],p["teeth"])]
        return o
    if n == "surprised":
        o = [ell(cx, MY, 17, 23, ink)]
        if kind in ("tongue",):
            o.append(ell(cx, MY + 12, 11, 7, p["tongue"]))
        if kind == "fangs":
            o.append(poly([(cx - 12, MY - 18), (cx - 4, MY - 18), (cx - 8, MY - 6)], p["teeth"]))
        if kind == "teeth":
            o.append(rect(cx - 13, MY - 22, 26, 9, p["teeth"], rx=3))
        return o
    if n == "sleepy":
        return [path("M %s %s Q %s %s %s %s" % (f(cx - 14), f(MY), f(cx), f(MY + 8), f(cx + 14), f(MY)), stroke=ink, sw=6)]
    open_ = n == "happy"
    dx = 14 if n == "thinking" else 0
    if n == "thinking":
        return [path("M %s %s Q %s %s %s %s" % (f(cx - 22 + dx), f(MY + 2), f(cx + dx), f(MY + 2), f(cx + 24 + dx), f(MY - 8)), stroke=ink, sw=7)]
    if kind == "flat":
        return [rect(cx - 36, MY - 6, 72, 12, ink, rx=5)] if not open_ else [rect(cx - 44, MY - 14, 88, 32, ink, rx=7), rect(cx - 44, MY - 14, 88, 13, p["teeth"], rx=5)]
    if kind == "tiny":
        return [path("M %s %s Q %s %s %s %s" % (f(cx - 16), f(MY), f(cx), f(MY + 12), f(cx + 16), f(MY)), stroke=ink, sw=6)] if not open_ else [
            path("M %s %s Q %s %s %s %s Z" % (f(cx - 24), f(MY - 4), f(cx), f(MY + 34), f(cx + 24), f(MY - 4)), fill=ink, stroke=ink, sw=5), ell(cx, MY + 12, 11, 5, p["tongue"])]
    if kind == "smile":
        if not open_:
            return [path("M %s %s Q %s %s %s %s" % (f(cx - 32), f(MY - 4), f(cx), f(MY + 24), f(cx + 32), f(MY - 4)), stroke=ink, sw=8)]
        return [path("M %s %s Q %s %s %s %s Z" % (f(cx - 40), f(MY - 8), f(cx), f(MY + 46), f(cx + 40), f(MY - 8)), fill=ink, stroke=ink, sw=6), ell(cx, MY + 20, 15, 7, p["tongue"])]
    if kind == "teeth" and not open_:
        return [rect(cx - 30, MY - 3, 60, 6, ink, rx=3)]   # closed: speech opens from a closed rest; the teeth show only in the happy and laugh frames
    if kind == "teeth":
        w2 = 50 if open_ else 42
        o = [rect(cx - w2, MY - 16, w2 * 2, 40 if open_ else 30, ink, rx=9), rect(cx - w2, MY - 16, w2 * 2, 14, p["teeth"], rx=7)]
        for i in range(1, 5):
            o.append(line(cx - w2 + i * (w2 * 2 / 5.0), MY - 16, cx - w2 + i * (w2 * 2 / 5.0), MY - 3, ink, 3))
        return o
    if kind == "tongue" and not open_:
        return [path("M %s %s Q %s %s %s %s" % (f(cx - 34), f(MY - 4), f(cx), f(MY + 22), f(cx + 34), f(MY - 4)), stroke=ink, sw=8)]   # a closed smile; the open grin is the happy frame
    if kind == "tongue":
        o = [path("M %s %s Q %s %s %s %s Z" % (f(cx - 46), f(MY - 10), f(cx), f(MY + 52), f(cx + 46), f(MY - 10)), fill=ink, stroke=ink, sw=6)]
        o += [rect(cx - 38, MY - 9, 76, 11, p["teeth"], rx=4), ell(cx, MY + 26, 20, 11, p["tongue"]), line(cx, MY + 18, cx, MY + 34, p["mouth"], 2)]
        return o
    if kind == "fangs":
        if not open_:
            o = [path("M %s %s Q %s %s %s %s" % (f(cx - 34), f(MY - 6), f(cx), f(MY + 22), f(cx + 34), f(MY - 6)), stroke=ink, sw=8)]
        else:
            o = [path("M %s %s Q %s %s %s %s Z" % (f(cx - 46), f(MY - 12), f(cx), f(MY + 52), f(cx + 46), f(MY - 12)), fill=ink, stroke=ink, sw=6)]
        o += [poly([(cx - 24, MY - 4), (cx - 12, MY - 2), (cx - 19, MY + 14)], p["teeth"]), poly([(cx + 12, MY - 2), (cx + 24, MY - 4), (cx + 19, MY + 14)], p["teeth"])]
        return o
    return []


# ---------------------------------------------------------------- noses, glasses, cheeks, tops
def nose(kind, c):
    p = c.p
    x, y = 160, 150
    if kind == "none":
        return []
    if kind == "dot":
        return [disc(x, y, 6, p["nose"])]
    if kind == "hole":   # Robo's skull nose hole, between the eyes
        return [poly([(160, 122), (149, 144), (171, 144)], p["white"], ' stroke="%s" stroke-width="2" stroke-linejoin="round"' % p["nose"])]
    if kind == "button":
        return [disc(x, y, 10, p["nose"]), disc(x - 3, y - 3, 3, p["spark"], ' opacity="0.7"')]
    if kind == "round":
        return [disc(x, y, 17, p["nose"]), disc(x - 5, y - 6, 5, p["spark"], ' opacity="0.6"')]
    if kind == "snout":
        return [ell(x, y + 2, 24, 15, p["shade"]), disc(x - 8, y + 2, 4, p["nose"]), disc(x + 8, y + 2, 4, p["nose"])]
    return []


def glasses(kind, c):
    p = c.p
    if kind == "none":
        return []
    if kind == "plate":   # Robo's rivets on the four plate corners
        o = []
        for x, y in ((18, 50), (302, 50), (18, 190), (302, 190)):
            o.append(disc(x, y, 5, p["glass"], ' stroke="%s" stroke-width="2"' % p["nose"]))
        return o
    if kind in ("shades", "monocle"):
        return glasses_extra(kind, c)
    o = []
    col, sw = p["glass"], 6
    if kind == "round":
        for cx in (EX, W - EX):
            o.append(disc(cx, EY, 46, "none", ' stroke="%s" stroke-width="%d"' % (col, sw)))
        o.append(line(EX + 46, EY, W - EX - 46, EY, col, sw))
    elif kind == "square":
        for cx in (EX, W - EX):
            o.append(rect(cx - 44, EY - 40, 88, 80, "none", rx=14, extra=' stroke="%s" stroke-width="%d"' % (col, sw)))
        o.append(line(EX + 44, EY - 8, W - EX - 44, EY - 8, col, sw))
    elif kind == "goggles":
        o.append(line(10, EY - 6, EX - 50, EY - 6, col, 10))
        o.append(line(W - EX + 50, EY - 6, W - 10, EY - 6, col, 10))
        for cx in (EX, W - EX):
            o.append(disc(cx, EY, 48, p["sig2"], ' opacity="0.25"'))
            o.append(disc(cx, EY, 48, "none", ' stroke="%s" stroke-width="10"' % col))
        o.append(rect(EX + 44, EY - 10, W - 2 * EX - 88, 12, col, rx=5))
    return o


def cheeks(kind, c):
    p = c.p
    o = []
    if kind == "none":
        return o
    for sx in (-1, 1):
        bx = 160 + sx * 106
        if kind == "blush":
            o.append(disc(bx, 160, 14, p["cheek"], ' opacity="0.85"'))
        elif kind == "freckles":
            for dx, dy in ((-10, 0), (2, -6), (10, 6)):
                o.append(disc(bx + dx, 156 + dy, 3.4, p["nose"], ' opacity="0.8"'))
        elif kind == "plates":
            lx = lambda x: x if sx < 0 else W - x
            o.append(poly([(lx(46), 118), (lx(88), 132), (lx(104), 158), (lx(70), 162), (lx(48), 140)], p["glass"], ' stroke="%s" stroke-width="2" stroke-linejoin="round"' % p["nose"]))
            o.append(line(lx(46), 118, lx(88), 132, p["brow"], 3))
            o.append(disc(lx(64), 142, 3, p["sig2"]))
        elif kind == "circuit":
            pts = [(160 + sx * 96, 188), (160 + sx * 96, 168), (160 + sx * 112, 168), (160 + sx * 112, 150), (160 + sx * 128, 150)]
            o.append(pline(pts, p["circ"], 4))
            o.append(pline([(160 + sx * 104, 200), (160 + sx * 128, 200), (160 + sx * 128, 176)], p["circ"], 4))
            for x, y in ((160 + sx * 96, 188), (160 + sx * 128, 150), (160 + sx * 128, 176)):
                o.append(disc(x, y, 5, p["sig2"]))
            o.append(rect(160 + sx * 88 - 14, 142, 28, 12, p["sig"], rx=3, extra=' opacity="0.75"'))
        elif kind == "stripes":
            for dy in (-12, 0, 12):
                o.append(line(bx - sx * 10, 160 + dy, bx + sx * 26, 160 + dy * 1.2, p["sig"], 4))
        elif kind == "circuit":
            pts = [(160 + sx * 96, 188), (160 + sx * 96, 168), (160 + sx * 112, 168), (160 + sx * 112, 150), (160 + sx * 128, 150)]
            o.append(pline(pts, p["circ"], 4))
            o.append(pline([(160 + sx * 104, 200), (160 + sx * 128, 200), (160 + sx * 128, 176)], p["circ"], 4))
            for x, y in ((160 + sx * 96, 188), (160 + sx * 128, 150), (160 + sx * 128, 176)):
                o.append(disc(x, y, 5, p["sig2"]))
            o.append(rect(160 + sx * 88 - 14, 142, 28, 12, p["sig"], rx=3, extra=' opacity="0.75"'))
    return o


def top(kind, c):
    p, n = c.p, c.name
    ink = p["brow"]   # a dark outline keeps every signature top readable against the screen color (contrast rule in TOP_OUTLINE_MIN)
    up = {"happy": -4, "surprised": -9, "sleepy": 6, "thinking": 0, "neutral": 0}[n]
    o = []
    if kind == "none":
        return o
    if kind == "seam":   # Robo's skull cues: temple panel seams, a scratch and cheekbone shadows; all below the banner row
        o = [rect(0, 28, W, 56, p["sig2"], extra=' opacity="0.3"'), rect(0, 148, W, 58, p["shade"], extra=' opacity="0.45"')]   # the brushed-steel bands, stepped
        for x in (36, 284):
            o += [line(x, 46, x, 176, p["brow"], 3), line(x + 3, 46, x + 3, 176, p["sig2"], 1.5)]
        o += [line(238, 56, 266, 80, p["brow"], 2.5), line(246, 52, 270, 72, p["sig2"], 1.5)]
        for cx in (EX - 8, W - EX + 8):
            o.append(path("M %s 150 Q %s 166 %s 150" % (cx - 36, cx, cx + 36), stroke=p["brow"], sw=9, extra=' opacity="0.55"'))
        return o
    if kind == "tuft":
        for dx, hy in ((-16, 26), (0, 14), (16, 26)):
            d = "M %s %s Q %s %s %s %s" % (f(160 + dx * 0.5), f(54), f(160 + dx * 1.2), f(40), f(160 + dx * 1.6 + 4), f(hy + up))
            o.append(path(d, stroke=ink, sw=16))
            o.append(path(d, stroke=p["sig"], sw=11))
    elif kind == "spikes":
        for i, dx in enumerate((-60, -30, 0, 30, 60)):
            hh = 36 - abs(dx) * 0.3 + up
            o.append(path("M %s 58 L %s 58 L %s %s Z" % (f(160 + dx - 14), f(160 + dx + 14), f(160 + dx), f(58 - hh)), fill=p["sig"], stroke=ink, sw=4))
    elif kind == "swoop":
        o.append(path("M 100 58 C 116 14 188 4 232 40 C 200 28 150 34 126 62 Z", fill=ink, stroke=ink, sw=5, extra=' transform="translate(0 %s)"' % f(up)))
        o.append(path("M 122 40 C 142 22 178 20 206 34", stroke=p["sig"], sw=5, extra=' opacity="0.85" transform="translate(0 %s)"' % f(up)))   # dark hair with a light sheen
    elif kind == "bob":
        o.append(rect(53, 57, 38, 96, ink, rx=3))
        o.append(rect(229, 57, 38, 96, ink, rx=3))
        o.append(path("M 56 60 Q 160 %s 264 60 L 232 76 Q 160 50 88 76 Z" % f(4 + up), fill=p["sig"], stroke=ink, sw=5))
        o.append(rect(56, 60, 32, 90, p["sig"]))
        o.append(rect(232, 60, 32, 90, p["sig"]))
    elif kind == "ears":
        d = {"surprised": -10, "happy": -4, "sleepy": 12}.get(n, 0)
        for sx in (-1, 1):
            bx = 160 + sx * 84
            o.append(disc(bx, 40 + d, 28, ink))
            o.append(disc(bx, 40 + d, 24, p["sig"]))
            o.append(disc(bx, 42 + d, 12, p["sig2"]))
    elif kind == "antenna":
        o.append(line(160, 54, 160, 28 + up, ink, 11))
        o.append(disc(160, 22 + up, 12, ink))
        o.append(line(160, 54, 160, 28 + up, p["sig"], 6))
        o.append(disc(160, 22 + up, 9, p["sig2"]))
    elif kind == "horns":
        for sx in (-1, 1):
            bx = 160 + sx * 70
            o.append(path("M %s 60 Q %s %s %s %s Q %s 40 %s 60 Z" % (f(bx - sx * 14), f(bx + sx * 6), f(30 + up), f(bx + sx * 26), f(14 + up), f(bx + sx * 14), f(bx + sx * 14)), fill=p["sig"], stroke=ink, sw=4))
    elif kind == "skull":
        sk = {"happy": -1, "surprised": -3, "sleepy": 2}.get(n, 0)
        o.append(path("M 56 74 Q 60 %s 160 %s Q 260 %s 264 74 L 240 78 Q 160 56 80 78 Z" % (f(40 + sk), f(36 + sk), f(40 + sk)), fill=p["glass"], stroke=p["nose"], sw=3))
        o.append(path("M 84 62 Q 160 %s 236 62" % f(44 + sk), stroke=p["brow"], sw=5, extra=' opacity="0.9"'))
        o.append(line(160, 40 + sk, 160, 58 + sk, p["nose"], 3))
        o.append(disc(76, 70, 3, p["sig2"]))
        o.append(disc(244, 70, 3, p["sig2"]))
    elif kind == "cap":
        droop = 20 if n == "sleepy" else (0 if n in ("surprised", "happy") else 8)
        o.append(path("M 90 62 Q 150 %s 218 56 L 236 70 Q 150 54 98 82 Z" % f(10 + droop * 0.2), fill=p["iris"], stroke=ink, sw=5))
        o.append(path("M 218 56 Q 262 %s 270 %s" % (f(30 + droop), f(52 + droop * 1.6)), stroke=ink, sw=24))
        o.append(path("M 218 56 Q 262 %s 270 %s" % (f(30 + droop), f(52 + droop * 1.6)), stroke=p["sig"], sw=18))
        o.append(disc(272, 54 + droop * 1.6, 11, p["sig2"]))
        o.append(rect(88, 58, 150, 10, p["sig2"], rx=5))
        o = ['<g transform="translate(0 -14)">'] + o + ["</g>"]
    return o


def head_shape(kind, c):
    """Silhouette behind the face, on the back color. Positive coordinates only, all inside 320 by 240."""
    p = c.p
    hd = p["head"]
    trim = p["sig2"]
    if kind == "glow2":
        return [rect(0, 0, W, H, p["bg"]), rect(0, 206, W, 34, p["shade"], extra=' opacity="0.55"'),
                rect(3, 3, 314, 234, "none", rx=22, extra=' stroke="%s" stroke-width="10" opacity="0.25"' % p["sig"]),
                rect(11, 11, 298, 218, "none", rx=16, extra=' stroke="%s" stroke-width="6" opacity="0.5"' % p["sig"])]
    if kind == "mug":
        return [disc(282, 128, 38, "none", ' stroke="%s" stroke-width="22"' % hd), rect(52, 34, 216, 188, hd, rx=34),
                ell(160, 42, 108, 14, p["cheek"]), path("M 135 14 Q 125 2 137 0 M 185 14 Q 175 2 187 0", stroke=p["sig"], sw=5)]
    if kind == "lamp":
        return [rect(146, 196, 28, 28, p["shade"]), rect(100, 220, 120, 14, p["shade"], rx=6),
                poly([(84, 22), (236, 22), (302, 198), (18, 198)], hd), rect(84, 16, 152, 10, trim, rx=5)]
    if kind == "teapot":
        return [path("M 264 146 Q 304 128 308 94 L 290 98 Q 286 122 258 126 Z", fill=hd),
                path("M 52 100 Q 4 100 6 142 Q 8 176 52 170 Z", fill="none", stroke=hd, sw=18),
                ell(160, 134, 112, 92, hd), rect(122, 38, 76, 18, p["shade"], rx=8), disc(160, 30, 12, trim)]
    if kind == "moth":
        return [ell(100, 118, 96, 80, hd, ' transform="rotate(-18 100 118)"'), ell(220, 118, 96, 80, hd, ' transform="rotate(18 220 118)"'),
                ell(160, 130, 70, 96, hd), path("M 140 40 Q 120 14 96 18 M 180 40 Q 200 14 224 18", stroke=hd, sw=7),
                disc(96, 18, 6, trim), disc(224, 18, 6, trim)]
    if kind == "kite":
        return [poly([(160, 8), (304, 120), (160, 232), (16, 120)], hd), line(160, 8, 160, 232, p["shade"], 3), line(16, 120, 304, 120, p["shade"], 3)]
    if kind == "acorn":
        return [ell(160, 148, 126, 84, hd), path("M 22 100 Q 24 30 160 26 Q 296 30 298 100 Z", fill=p["shade"]),
                rect(150, 8, 20, 26, p["shade"], rx=6), pline([(60, 80), (100, 56)], p["sig"], 4, ' opacity="0.45"'),
                pline([(220, 56), (258, 80)], p["sig"], 4, ' opacity="0.45"')]
    if kind == "jellyfish":
        o = [path("M 30 130 Q 30 20 160 20 Q 290 20 290 130 L 290 196 L 30 196 Z", fill=hd)]
        for i, x in enumerate((50, 105, 160, 215, 270)):
            o.append(path("M %d 190 Q %d 206 %d 216 Q %d 226 %d 228" % (x, x + 12, x - 6, x - 14, x - 6), stroke=hd, sw=14))
        return o
    if kind == "hex":
        return [poly([(60, 28), (260, 28), (302, 124), (260, 222), (60, 222), (18, 124)], hd), disc(160, 124, 4, "none")]
    return []


# Named anchor points in face space (320 by 240). Every accessory is drawn from these, never from a head,
# so any accessory fits any head.
ANCHORS = {"eye_l": (100, 112), "eye_r": (220, 112), "brow_l": (100, 58), "brow_r": (220, 58), "forehead": (160, 56),
           "nose": (160, 150), "mouth": (160, 180), "chin": (160, 214), "ear_l": (24, 128), "ear_r": (296, 128)}
ACC_LAYER_ORDER = ["ears", "phones-band", "top", "cheeks", "eyes", "glasses", "brows", "nose", "facial", "mouth", "hat", "neck", "phones"]


def hat(kind, c):
    p = c.p
    a, b = p["sig2"], p["brow"]
    if kind == "ballcap":
        return [path("M 88 56 Q 90 18 160 16 Q 230 18 232 56 Z", fill=a), path("M 196 48 Q 302 44 304 58 Q 262 62 192 58 Z", fill=b), disc(160, 18, 6, b), line(160, 18, 160, 54, b, 3)]
    if kind == "beanie":
        return [path("M 92 54 Q 94 24 160 22 Q 226 24 228 54 Z", fill=a), rect(88, 44, 144, 14, b, rx=6), disc(160, 20, 11, b)]
    if kind == "headband":
        return [rect(70, 38, 180, 12, a, rx=6), disc(238, 44, 9, b), disc(238, 44, 4, a)]
    if kind == "bow":
        return [poly([(206, 32), (246, 14), (246, 50)], a), poly([(206, 32), (166, 14), (166, 50)], a), disc(206, 32, 8, b)]
    if kind == "tophat":
        return [rect(100, 44, 120, 10, b, rx=5), rect(118, 8, 84, 40, b, rx=8), rect(118, 34, 84, 8, a)]
    return []


def facial(kind, c):
    p = c.p
    hair = p["nose"]
    if kind == "moustache":
        return [path("M 160 164 Q 140 150 108 160 Q 120 178 160 172 Q 200 178 212 160 Q 180 150 160 164 Z", fill=hair)]
    if kind == "beard":
        return [path("M 64 150 Q 64 238 160 238 Q 256 238 256 150 Q 256 194 212 198 L 108 198 Q 64 194 64 150 Z", fill=hair)]
    if kind == "goatee":
        return [path("M 138 202 Q 160 240 182 202 Z", fill=hair)]
    if kind == "stubble":
        o = []
        for i in range(34):
            x = 84 + (i * 37) % 152
            y = 188 + (i * 23) % 30
            o.append(disc(x, y, 1.8, hair, ' opacity="0.7"'))
        return o
    if kind == "sideburns":
        return [path("M 62 96 L 80 96 L 80 170 Q 62 166 62 150 Z", fill=hair), path("M 258 96 L 240 96 L 240 170 Q 258 166 258 150 Z", fill=hair)]
    return []


def ears(kind, c):
    p = c.p
    hd = p["head"]
    if kind == "studs":
        return [disc(30, 142, 5, p["sig2"]), disc(290, 142, 5, p["sig2"])]
    if kind == "hoops":
        return [disc(28, 152, 11, "none", ' stroke="%s" stroke-width="4"' % p["sig2"]), disc(292, 152, 11, "none", ' stroke="%s" stroke-width="4"' % p["sig2"])]
    if kind == "pointed":
        return [poly([(46, 104), (4, 66), (40, 140)], p["shade"]), poly([(274, 104), (316, 66), (280, 140)], p["shade"])]
    if kind == "round":
        return [disc(20, 128, 22, p["shade"]), disc(300, 128, 22, p["shade"]), disc(20, 128, 11, p["cheek"]), disc(300, 128, 11, p["cheek"])]
    return []


def neck(kind, c):
    p = c.p
    a, b = p["sig2"], p["brow"]
    if kind == "scarf":
        return [path("M 50 214 Q 160 232 270 214 L 270 234 Q 160 250 50 234 Z", fill=a), rect(210, 220, 22, 20, a, rx=4), line(60, 224, 260, 224, b, 3)]
    if kind == "bowtie":
        return [poly([(160, 224), (116, 214), (116, 240)], a), poly([(160, 224), (204, 214), (204, 240)], a), disc(160, 224, 9, b)]
    if kind == "collar":
        return [poly([(96, 214), (160, 218), (126, 240)], p["white"]), poly([(224, 214), (160, 218), (194, 240)], p["white"]), line(126, 240, 160, 218, b, 2)]
    return []


def phones(kind, c, back=False):
    p = c.p
    a, b = p["sig2"], p["brow"]
    if kind == "over":
        if back:
            return [path("M 40 130 Q 40 12 160 12 Q 280 12 280 130", stroke=b, sw=10)]
        return [rect(14, 96, 34, 62, a, rx=14), rect(272, 96, 34, 62, a, rx=14), rect(22, 106, 18, 42, b, rx=8), rect(280, 106, 18, 42, b, rx=8)]
    if kind == "buds" and not back:
        return [disc(30, 142, 8, p["white"]), disc(290, 142, 8, p["white"]), path("M 30 150 Q 20 200 60 232", stroke=p["white"], sw=3)]
    return []


def glasses_extra(kind, c):
    p = c.p
    if kind == "shades":
        o = []
        for cx in (EX, W - EX):
            o.append(rect(cx - 48, EY - 28, 96, 56, p["pupil"], rx=18, extra=' opacity="0.92"'))
            o.append(rect(cx - 36, EY - 22, 20, 7, p["spark"], rx=3, extra=' opacity="0.5"'))
        o.append(line(EX + 48, EY - 8, W - EX - 48, EY - 8, p["pupil"], 7))
        o.append(line(EX - 48, EY - 8, 20, EY - 14, p["pupil"], 6))
        o.append(line(W - EX + 48, EY - 8, 300, EY - 14, p["pupil"], 6))
        return o
    if kind == "monocle":
        cx = W - EX
        return [disc(cx, EY, 46, "none", ' stroke="%s" stroke-width="5"' % p["glass"]), path("M %d %d Q 262 190 252 232" % (cx + 24, EY + 40), stroke=p["glass"], sw=3)]
    return []


def props(c):
    p, n, o = c.p, c.name, []
    if n == "quiet_bars":
        return [rect(136, 42, 8, 6, p["white"], rx=3, extra=' opacity="0.9"'), rect(176, 42, 8, 6, p["white"], rx=3, extra=' opacity="0.9"')]
    if n == "error_mark":
        return [poly([(278,52),(294,18),(310,52)], p["tongue"]), line(294,30,294,40,p["brow"],4), disc(294,46,2.5,p["brow"])]
    if n == "anger_mark":
        return [line(280,22,300,42,p["tongue"],5), line(300,22,280,42,p["tongue"],5), line(290,18,306,34,p["tongue"],4), line(306,18,290,34,p["tongue"],4)]
    if n == "tear":
        return [poly([(78,139),(72,151),(72,157),(75,161),(81,161),(84,157),(84,151)], p["white"], ' opacity="0.9"')]
    if n in ("tear_1", "tear_2", "tear_3"):
        y, opacity = {"tear_1": (168, 90), "tear_2": (186, 50), "tear_3": (204, 25)}[n]
        dy = y - 150
        return [poly([(78,139+dy),(72,151+dy),(72,157+dy),(75,161+dy),(81,161+dy),(84,157+dy),(84,151+dy)], p["white"], ' opacity="%s"' % (opacity / 100))]
    if n == "hearts":
        for x,y in ((282,25),(298,41)):
            o.append(path("M %s %s C %s %s %s %s %s %s C %s %s %s %s %s %s Z" % (x,y+11,x-12,y,x-11,y-8,x,y-2,x+11,y-8,x+12,y,x,y+11), fill=p["tongue"]))
        return o
    if n == "question":
        return [path("M 282 30 Q 282 17 294 17 Q 307 17 307 29 Q 307 36 297 42 L 297 47", stroke=p["tongue"], sw=5), disc(297,53,3,p["tongue"])]
    if n == "sparkle":
        return [star(284,28,12,p["white"]),star(300,43,7,p["white"])]
    if n == "blush":
        return [disc(76,160,16,p["cheek"], ' opacity="0.5"'),disc(244,160,16,p["cheek"], ' opacity="0.5"')]
    if n == "thinking":
        for i, r in enumerate((4, 6, 8)):
            o.append(disc(278 + i * 11, 62 - i * 11, r, p["white"], ' opacity="0.9"'))
    if n == "surprised":
        o.append(path("M 288 78 Q 298 98 288 106 Q 278 98 288 78 Z", fill=p["white"], extra=' opacity="0.85"'))
    if n == "sleepy":
        o.append(path("M 280 78 L 298 78 L 280 98 L 300 98", stroke=p["white"], sw=5, extra=' opacity="0.9"'))
    return o


# ---------------------------------------------------------------- recipes
def R(pal_name, eyes_, brows_, mouth_, nose_, top_, glasses_, cheeks_, head="none", **kw):
    d = dict(head=head, hat="none", facial="none", ears="none", neck="none", phones="none", palette=pal_name, eyes=eyes_, brows=brows_, mouth=mouth_, nose=nose_, top=top_, glasses=glasses_, cheeks=cheeks_)
    d.update(kw)
    return d


CALM = {"glow": (R("glow", "glow", "none", "pulse", "none", "none", "none", "none"), "Glow", "A calm face made only of glowing eye shapes.")}
for _id, _title, _eyes, _mouth in (("bigeyes", "Big eyes", "bigeye", "cute"), ("hose", "Rubber hose", "hose", "hose"),
                                  ("oval", "Oval", "oval", "thin"), ("simple", "Simple", "dot", "thin"),
                                  ("pixelbot", "Pixel bot", "pixel", "pixel"), ("eyesonly", "Round eyes", "bubble", "hidden")):
    CALM[_id] = (R(_id, _eyes, "none", _mouth, "none", "none", "none", "none"), _title, "A calm face built from simple kit shapes.")


CHARACTERS = {
    "atlas": (R("teal", "shiny", "soft", "smile", "none", "swoop", "square", "none"), "Calm explainer: shiny eyes behind square glasses, a steady smile, a swept fin on top."),
    "bruno": (R("copper", "visor", "none", "flat", "dot", "antenna", "none", "circuit"), "Steady helper: a glowing visor, a flat mouth that opens to teeth, an antenna, circuit cheeks."),
    "clover": (R("mint", "slit", "raised", "fangs", "button", "ears", "none", "stripes"), "Playful: slit eyes, raised brows, little fangs, round ears and cheek stripes."),
    "cosmo": (R("coral", "round", "raised", "tongue", "none", "tuft", "none", "blush"), "Cartoon cheerleader: round eyes, raised brows, tongue out, a three-hair tuft."),
    "daisy": (R("lilac", "sleepy", "soft", "tiny", "dot", "cap", "none", "freckles"), "Gentle and sleepy: heavy lids, a tiny mouth, a nightcap and freckles."),
    "ember": (R("rose", "sparkle", "angry", "teeth", "none", "spikes", "none", "blush"), "Bold and bright: sparkle eyes, sharp brows, a wide toothy grin, a crown of spikes."),
    "robo": (R("chrome", "scanner", "ridge", "jaw", "hole", "seam", "plate", "none", robo=True),
             "Friendly endoskeleton: a full-screen brushed-steel skull plate, big red eyes in deep dark sockets under a heavy brow ridge, a nose hole, temple seams, rivets and a jaw of square metal teeth."),
}
FRIENDS = {
    "iris": (R("iris", "glossy", "bow", "pal", "none", "none", "none", "none", head="glow2"),
             "Iris", "Warm, curious and gently excited, with glossy eyes and a soft mint screen glow.")
}
SIGNATURE = {
    "atlas": ("glasses", "square"), "bruno": ("top", "antenna"),
    "clover": ("top", "ears"), "cosmo": ("top", "tuft"),
    "daisy": ("top", "cap"), "ember": ("top", "spikes"),
    "robo": ("top", "seam"),
}
LADDER_EXTRAS = {
    "atlas": ("glasses", "square", "top", "swoop", "neck", "collar"),
    "bruno": ("top", "antenna", "nose", "dot", "neck", "scarf"),
    "clover": ("top", "ears", "cheeks", "stripes", "neck", "scarf"),
    "cosmo": ("top", "tuft", "cheeks", "blush", "neck", "bowtie"),
    "daisy": ("top", "cap", "cheeks", "freckles", "neck", "scarf"),
    "ember": ("top", "spikes", "glasses", "goggles", "cheeks", "blush"),
    "robo": ("top", "seam", "glasses", "plate", "nose", "hole"),
}
LADDER_EXTRAS["atlas"] = ("glasses", "square", "top", "swoop", "neck", "collar")
LADDER = {}
for _character, (_character_recipe, _about) in CHARACTERS.items():
    _base = dict(_character_recipe)
    _base.update(head="none", nose="none", top="none", glasses="none", cheeks="none", hat="none", facial="none", ears="none", neck="none", phones="none")
    for _level in range(4):
        _recipe = dict(_base)
        for _i in range(_level):
            _shelf, _part = LADDER_EXTRAS[_character][_i * 2:_i * 2 + 2]
            _recipe[_shelf] = _part
        LADDER[(_character, _level)] = _recipe


CHAR_NAMES = {"atlas": "Atlas", "bruno": "Bruno", "clover": "Clover", "cosmo": "Cosmo", "daisy": "Daisy", "ember": "Ember", "robo": "Robo"}

OBJECTS = {
    "marlow": (R("steel", "round", "soft", "smile", "none", "none", "none", "freckles", head="mug"), "A coffee mug with a handle: round eyes, a steady smile, freckles."),
    "nadia": (R("cream", "shiny", "raised", "tiny", "dot", "none", "none", "blush", head="lamp"), "A table lamp: the face is on the shade; shiny eyes, a tiny mouth, blush."),
    "vincent": (R("forest", "sleepy", "soft", "smile", "none", "none", "none", "none", head="teapot"), "A teapot with a spout and a handle: sleepy eyes and a warm smile."),
    "velvet": (R("dusk", "sparkle", "worried", "tiny", "none", "none", "none", "stripes", head="moth"), "A moth: the wings are the head; sparkle eyes, a tiny mouth, cheek stripes."),
    "tempo": (R("sunset", "round", "raised", "teeth", "none", "none", "goggles", "none", head="kite"), "A diamond kite: round eyes behind goggles, a wide grin."),
    "juniper": (R("bark", "shiny", "soft", "tongue", "button", "none", "none", "none", head="acorn"), "An acorn with a cap: shiny eyes, tongue out, a button nose."),
    "serena": (R("orchid", "sleepy", "none", "smile", "none", "none", "none", "blush", head="jellyfish"), "A jellyfish with trailing tentacles: sleepy eyes, a gentle smile."),
    "rivet": (R("slate", "visor", "none", "flat", "none", "antenna", "none", "circuit", head="hex"), "A hex nut with a visor: a flat mouth, an antenna, circuit cheeks."),
}
ORIGINALITY = {
    "iris": ("the glossy-eyed screen mascot the owner sent", ["Dark plum-brown iris with an amber ring, a rim light and three highlight pieces on warm cream sclera, where the glossy-eyed screen mascot the owner sent has a plain brown iris with one big highlight.", "Rounder, wider-set eyes (rx 36, ry 39 at x 96 and 224) with thin tapered bow brows, where its eyes are taller and closer with thick brows.", "Mint two-step edge glow on ink-blue and a smaller, rounder mouth with a coral tongue and rose edge, where it has a bluish glow and a wide mouth with a pink-red tongue."]),
    "glow": ("a desk-robot face made only of two glowing eyes", ["our own palette: mint eyes and mint two-step halo on an ink-blue screen", "our own shapes: rounded rectangles 52 by 62 with 18 px corners and a halo grown 8 and 16 px, with polygon tilt for worried and arcs for happy", "our own vocabulary: a halo ring pulse instead of a mouth for speaking and a small bar mark between the eyes for muted and error"]),
    "atlas": ("the blue glasses-and-bob face", ["teal face, not blue", "square glasses and a swept fin on top, no hair at the sides", "shiny eyes with a highlight arc and a plain smile"]),
    "bruno": ("the one-eyed robot", ["two glowing dots in a long visor, not one eye", "copper body color, flat mouth that opens to block teeth", "antenna ball and circuit cheeks"]),
    "clover": ("the green emotion-named character", ["mint with round ears on top, no leaf or tuft", "tall slit pupils and two small fangs", "cheek stripes, no other marks"]),
    "cosmo": ("the yellow hair-spike face", ["coral face, not yellow", "three thin hair strokes, not a spike", "round eyes, raised brows, tongue out"]),
    "daisy": ("the purple emotion-named character", ["lilac with a nightcap and pom-pom", "heavy lids, tiny mouth, freckles", "no spike or tuft on top"]),
    "ember": ("the flame head", ["rose face with a row of five spikes, not a flame", "sparkle-star eyes, sharp brows", "toothy grin, no fire colors on top"]),
    "robo": ("the one-eyed robot", ["chrome plate face with two big red eyes, not one eye", "pink-glow eyes, a small smile and blush cheeks", "a heart bolt and a forehead seam, no round body"]),
    "marlow": ("the toast slice", ["handle ring, rim and steam, not a bread shape", "steel blue-gray, not tan", "round eyes with freckles"]),
    "nadia": ("the cube", ["trapezoid shade with a stem and foot, not a box", "cream palette with a gold trim line", "shiny eyes, tiny mouth, blush"]),
    "vincent": ("the potato", ["spout, handle and lid knob", "forest green, not brown", "sleepy eyes, warm smile"]),
    "velvet": ("the flower", ["two tilted wings and antennae, not round petals", "dusk gray-violet, not a bright petal color", "sparkle eyes, tiny mouth, cheek stripes"]),
    "tempo": ("the crescent face", ["a straight-sided diamond with spars, not a curve", "orange kite with goggles", "wide toothy grin"]),
    "juniper": ("the cactus", ["a textured cap and a stem on a nut body", "bark brown, no green or spines", "shiny eyes, button nose, tongue out"]),
    "serena": ("the ghost", ["a dome with five trailing tentacles, not a wavy sheet", "orchid pink with sleepy eyes", "no raised arms, no round mouth"]),
    "rivet": ("the cube", ["six-sided flat nut, not a box", "slate palette, glowing visor", "antenna and circuit cheeks"]),
}
OBJ_NAMES = {k: k.capitalize() for k in OBJECTS}

SAMPLES = [
    ("mix-01", R("ocean", "shiny", "soft", "smile", "button", "tuft", "none", "freckles")),
    ("mix-02", R("sunset", "sparkle", "raised", "tongue", "none", "ears", "goggles", "none")),
    ("mix-03", R("plum", "slit", "angry", "fangs", "dot", "horns", "none", "stripes")),
    ("mix-04", R("forest", "round", "worried", "tiny", "snout", "cap", "round", "blush")),
    ("mix-05", R("slate", "visor", "none", "teeth", "none", "antenna", "none", "circuit")),
    ("mix-06", R("sand", "sleepy", "soft", "smile", "round", "tuft", "square", "freckles")),
    ("mix-07", R("steel", "spiral", "raised", "tongue", "none", "none", "none", "none", head="mug")),
    ("mix-08", R("coral", "shiny", "soft", "smile", "button", "none", "square", "none", head="lamp")),
    ("mix-09", R("mint", "sparkle", "worried", "tiny", "none", "none", "none", "freckles", head="moth")),
    ("mix-10", R("slate", "glowing", "soft", "teeth", "none", "antenna", "none", "none", head="hex")),
    ("mix-11", R("teal", "round", "raised", "fangs", "dot", "none", "none", "stripes", head="kite")),
    ("mix-12", R("plum", "sleepy", "soft", "smile", "none", "none", "none", "blush", head="jellyfish")),
]


FORBIDDEN_HEADS = {"balloon", "banana", "toast", "cactus", "ghost", "potato", "cloud", "flower", "cube", "dinosaur", "cyclops", "blob", "oval", "drop"}


ACC_SHELVES = ("hat", "facial", "ears", "neck", "phones", "glasses")


def eyes_clash(kind):
    # Eye white/socket bounds are capped to fit the 82 by 74 px lens opening.
    # Slit eyes retain their tall legacy shape and do not fit; sleepy lids can
    # also extend beyond the opening when a state lowers them.
    return kind in ("slit", "glowing")


def clash(r):
    """Accessory rules: two things that cannot sit in the same place, or too many at once."""
    g = lambda k: r.get(k, "none")
    if g("head") in ("mug", "teapot") and (g("hat") != "none" or g("top") != "none"):
        return "a cup or pot has its own rim; take the hat or top piece off"
    if g("hat") != "none" and g("top") != "none":
        return "a hat on top of a top piece"
    if g("hat") != "none" and g("phones") == "over":
        return "a hat with over-ear headphones"
    if g("glasses") != "none" and r["eyes"] == "visor":
        return "glasses over a visor"
    if g("glasses") != "none" and eyes_clash(r["eyes"]):
        return "These eyes do not fit inside glasses. Take the glasses off or pick other eyes."
    if g("glasses") == "shades" and r["eyes"] in ("glowing", "sparkle", "spiral"):
        return "shades hide the eye design"
    if g("facial") == "moustache" and r["nose"] in ("round", "snout"):
        return "a moustache on a big nose"
    if g("facial") in ("beard", "goatee") and g("neck") == "bowtie":
        return "a beard over a bow tie"
    if g("ears") in ("pointed", "round") and g("head") != "none":
        return "ear shapes only on the plain head"
    if g("ears") != "none" and g("phones") != "none":
        return "earrings and headphones on the same ear"
    if g("hat") == "tophat" and g("head") in ("lamp", "kite", "moth"):
        return "a top hat on a head with no flat top"
    if sum(1 for k in ACC_SHELVES if g(k) != "none") > 3:
        return "more than three accessories"
    return None



def features(r):
    return 2 + sum(1 for shelf in ("head", "nose", "top", "glasses", "cheeks", "hat", "facial", "ears", "neck", "phones") if r.get(shelf, "none") != "none")


def complexity(r):
    if features(r) > 5:
        return "This face has more than five features. Take one off."
    extras = ("nose", "top", "glasses", "cheeks", "hat", "facial", "ears", "neck", "phones")
    if sum(1 for shelf in extras if r.get(shelf, "none") != "none") > 3:
        return "This face has too many extras. Keep three at most."
    if sum(1 for shelf in ("top", "hat", "ears", "phones") if r.get(shelf, "none") != "none") > 1:
        return "Two head wear on one face is too busy. Keep one."
    if sum(1 for shelf in ("nose", "cheeks", "facial") if r.get(shelf, "none") != "none") > 1:
        return "Two face marks on one face is too busy. Keep one."
    return None

def banned(r):
    """Return the rule a recipe breaks, or None. Each rule keeps a combination from echoing a specific character."""
    hue = PAL[r["palette"]]["hue"]
    if r["glasses"] == "round" and r["top"] == "bob" and hue == "blue":
        return "round glasses with a bob on a blue face"
    if r["glasses"] == "round" and r["top"] == "bob":
        return "round glasses with a bob (generic is fine; blue is the banned color, kept off here too)"
    if r["nose"] == "round" and hue == "pink":
        return "round nose on a pink face"
    if r["top"] == "spikes" and hue == "yellow":
        return "hair spikes on a yellow face"
    if r["top"] == "spikes" and r["eyes"] == "glowing" and hue in ("orange", "red"):
        return "flame-like top with glowing eyes on a warm face"
    if r.get("scary") and not (r["eyes"] in ("glowing", "scanner") and hue == "black"):
        return "scary look only on the black chrome palette with glowing eyes"
    if not r.get("scary") and not r.get("robo") and (r["eyes"] == "scanner" or r["brows"] == "ridge" or r["mouth"] == "jaw" or r["top"] == "skull" or r["cheeks"] == "plates"):
        return "the robot's skull parts outside Robo"
    if not r.get("scary") and r["eyes"] == "glowing" and r["brows"] == "angry" and r["cheeks"] == "circuit":
        return "the scary-robot combination outside the robot character"
    hd = r.get("head", "none")
    if hd in FORBIDDEN_HEADS:
        return "a head shape taken from the reference posters"
    if hd == "acorn" and r["top"] != "none":
        return "a leaf or tuft on a nut-shaped body"
    if hd in ("jellyfish", "moth") and r["top"] in ("tuft", "spikes"):
        return "a hair piece on a creature head"
    if hd == "hex" and r["eyes"] == "glowing" and r["brows"] == "angry":
        return "the scary-robot look outside Robo"
    why = clash(r)
    if why:
        return why
    for shelf, part in (("hat", r.get("hat", "none")), ("facial", r.get("facial", "none")), ("ears", r.get("ears", "none")), ("neck", r.get("neck", "none")),
                        ("phones", r.get("phones", "none")), ("head", hd), ("eyes", r["eyes"]), ("brows", r["brows"]), ("mouth", r["mouth"]), ("nose", r["nose"]),
                        ("top", r["top"]), ("glasses", r["glasses"]), ("cheeks", r["cheeks"])):
        if part not in SHELVES[shelf]:
            return "unknown part %s on shelf %s" % (part, shelf)
    return None


OPACITY_LEVELS = (1.0, 0.9, 0.5, 0.25)


def quant(el):
    """Opacity comes in four levels only (100, 90, 50, 25 percent) so the bot's shape format can hold it."""
    import re

    def one(m):
        v = float(m.group(2))
        lvl = min(OPACITY_LEVELS, key=lambda x: abs(x - v))
        return ' %s="%s"' % (m.group(1), {1.0: "1", 0.9: "0.9", 0.5: "0.5", 0.25: "0.25"}[lvl])
    return re.sub(r' (opacity|stroke-opacity)="([0-9.]+)"', one, el)


def backdrop_els(p):
    """The screen color and the floor band."""
    els = [rect(0, 0, W, H, p["bg"]), rect(0, 206, W, 34, p["shade"], extra=' opacity="0.55"')]
    return els


def layers(recipe, name):
    """The face as ordered layers: a list of (layer name, scaled inside the head, elements)."""
    c = Ctx(PAL[recipe["palette"]], name)
    p = c.p
    hk = recipe.get("head", "none")
    out = []
    if hk == "none":
        out.append(("backdrop", False, backdrop_els(p)))
    else:
        out.append(("backdrop", False, [rect(0, 0, W, H, p["back"])]))
        out.append(("head", False, head_shape(hk, c)))
    sc = hk not in ("none", "glow2")
    out.append(("ears", sc, ears(recipe.get("ears", "none"), c)))
    out.append(("phones_band", sc, phones(recipe.get("phones", "none"), c, back=True)))
    out.append(("top", sc, top(recipe["top"], c)))
    out.append(("props", sc, props(c)))
    out.append(("cheeks", sc, cheeks(recipe["cheeks"], c)))
    out.append(("eyes", sc, eyes(recipe["eyes"], c)))
    out.append(("glasses", sc, glasses(recipe["glasses"], c)))
    out.append(("brows", sc, brows(recipe["brows"], c)))
    out.append(("nose", sc, nose(recipe["nose"], c)))
    out.append(("facial", sc, facial(recipe.get("facial", "none"), c)))
    out.append(("mouth", sc, mouth(recipe["mouth"], c)))
    out.append(("hat", sc, hat(recipe.get("hat", "none"), c)))
    out.append(("neck", sc, neck(recipe.get("neck", "none"), c)))
    out.append(("phones", sc, phones(recipe.get("phones", "none"), c)))
    return [(n, s_, _fit_banner(n, s_, [quant(e) for e in els])) for n, s_, els in out]


def layers_frame(recipe, frame):
    if isinstance(frame, int):
        frame = FRAMES[frame]
    if frame not in FRAME_POSES:
        raise ValueError("Unknown frame %r. Choose one of the twelve frame names." % frame)
    poses = FRAME_POSES[frame]
    def mode(shelf):
        if shelf == "eyes" and recipe.get("eyes") == "bubble" and frame == "speaking":
            return "speaking"
        if shelf == "eyes" and recipe.get("mouth") == "hidden" and frame == "muted":
            return "muted"
        n = poses.get(shelf, poses["other"])
        return POSE_MODES.get(shelf, STATES)[n]
    hk = recipe.get("head", "none")
    p = PAL[recipe["palette"]]
    out = []
    if hk == "none": out.append(("backdrop", False, backdrop_els(p)))
    else:
        out.append(("backdrop", False, [rect(0,0,W,H,p["back"])]))
        out.append(("head", False, head_shape(hk, Ctx(p, mode("head")))))
    sc = hk not in ("none", "glow2")
    calls = [("ears", "ears", lambda c: ears(recipe.get("ears","none"),c)),
             ("phones_band", "phones", lambda c: phones(recipe.get("phones","none"),c,back=True)),
             ("top", "top", lambda c: top(recipe["top"],c)), ("props", "props", lambda c: props(c)),
             ("cheeks", "cheeks", lambda c: cheeks(recipe["cheeks"],c)), ("eyes", "eyes", lambda c: eyes(recipe["eyes"],c)),
             ("glasses", "glasses", lambda c: glasses(recipe["glasses"],c)), ("brows", "brows", lambda c: brows(recipe["brows"],c)),
             ("nose", "nose", lambda c: nose(recipe["nose"],c)), ("facial", "facial", lambda c: facial(recipe.get("facial","none"),c)),
             ("mouth", "mouth", lambda c: mouth(recipe["mouth"],c)), ("hat", "hat", lambda c: hat(recipe.get("hat","none"),c)),
             ("neck", "neck", lambda c: neck(recipe.get("neck","none"),c)), ("phones", "phones", lambda c: phones(recipe.get("phones","none"),c))]
    for layer, shelf, draw in calls:
        out.append((layer, sc, draw(Ctx(p, mode(shelf)))))
    return [(n, scaled, _fit_banner(n, scaled, [quant(e) for e in els])) for n, scaled, els in out]


def face_frame(recipe, frame, w=W, h=H, label=""):
    if isinstance(frame, int): frame = FRAMES[frame]
    body, opened = [], False
    for _name, scaled, els in layers_frame(recipe, frame):
        if scaled and not opened:
            body.append('<g transform="translate(12.8 9.6) scale(0.92)">'); opened = True
        body += els
    if opened: body.append("</g>")
    return ('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 %d %d" width="%d" height="%d" role="img" aria-label="%s, %s">%s</svg>\n'
            % (W,H,w,h,label or "face",frame,"".join(body)))


def layers_poses(recipe, poses, gaze=None, wink=False, palette_variant=None):
    """Draw explicit pose numbers by shelf; shelves absent from poses use pose 0."""
    hk = recipe.get("head", "none")
    p = dict(PAL[recipe["palette"]])
    if palette_variant == "angry" and recipe["palette"] == "glow":
        p.update(sig="#ff7043", white="#ffb199")
    def mode(shelf):
        n = poses.get(shelf, 0)
        modes = POSE_MODES.get(shelf, STATES)
        return modes[n] if 0 <= n < len(modes) else "neutral"
    out = []
    if hk == "none": out.append(("backdrop", False, backdrop_els(p)))
    else: out.extend([("backdrop", False, [rect(0,0,W,H,p["back"])]), ("head", False, head_shape(hk, Ctx(p, mode("head"))))])
    sc = hk not in ("none", "glow2")
    calls = [("ears", "ears", lambda c: ears(recipe.get("ears","none"),c)),
             ("phones_band", "phones", lambda c: phones(recipe.get("phones","none"),c,back=True)),
             ("top", "top", lambda c: top(recipe["top"],c)), ("props", "props", lambda c: props(c)),
             ("cheeks", "cheeks", lambda c: cheeks(recipe["cheeks"],c)),
             ("eyes", "eyes", lambda c: (eyes(recipe["eyes"], Ctx(p, "happy"), (-1,)) + eyes(recipe["eyes"], Ctx(p, "neutral"), (1,))) if wink else eyes(recipe["eyes"], Ctx(p, mode("eyes"), gaze))),
             ("glasses", "glasses", lambda c: glasses(recipe["glasses"],c)), ("brows", "brows", lambda c: brows(recipe["brows"],c)),
             ("nose", "nose", lambda c: nose(recipe["nose"],c)), ("facial", "facial", lambda c: facial(recipe.get("facial","none"),c)),
             ("mouth", "mouth", lambda c: mouth(recipe["mouth"],c)), ("hat", "hat", lambda c: hat(recipe.get("hat","none"),c)),
             ("neck", "neck", lambda c: neck(recipe.get("neck","none"),c)), ("phones", "phones", lambda c: phones(recipe.get("phones","none"),c))]
    for layer, shelf, draw in calls: out.append((layer, sc, draw(Ctx(p, mode(shelf)))))
    return [(n, scaled, _fit_banner(n, scaled, [quant(e) for e in els])) for n, scaled, els in out]


def face_emotion(recipe, emotion, w=W, h=H, label=""):
    if emotion not in EMOTIONS:
        emotion = "neutral"
    entry = EMOTIONS[emotion]
    poses = {"eyes": entry["eyes"], "brows": entry["brows"], "mouth": entry["mouth"], "props": entry["props"]}
    layers = layers_poses(recipe, poses, gaze=entry["gaze"], wink=emotion == "winking", palette_variant=entry["palette_variant"])
    body, opened = [], False
    for _name, scaled, els in layers:
        if scaled and not opened: body.append('<g transform="translate(12.8 9.6) scale(0.92)">'); opened = True
        body += els
    if opened: body.append("</g>")
    return '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 320 240" width="%d" height="%d" role="img" aria-label="%s">%s</svg>\n' % (w, h, label or emotion, "".join(body))


def face_poses(recipe, poses, w=W, h=H, label=""):
    body, opened = [], False
    for _name, scaled, els in layers_poses(recipe, poses):
        if scaled and not opened: body.append('<g transform="translate(12.8 9.6) scale(0.92)">'); opened = True
        body += els
    if opened: body.append("</g>")
    name = label or "face animation pose"
    return '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 %d %d" width="%d" height="%d" role="img" aria-label="%s">%s</svg>\n' % (W,H,w,h,name,"".join(body))


def face(recipe, name, w=W, h=H, label=""):
    body = []
    open_g = False
    for lname, scaled, els in layers(recipe, name):
        if scaled and not open_g:
            body.append('<g transform="translate(12.8 9.6) scale(0.92)">')
            open_g = True
        body += els
    if open_g:
        body.append("</g>")
    return ('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 %d %d" width="%d" height="%d" role="img" aria-label="%s, %s">%s</svg>\n'
            % (W, H, w, h, label or "face", name, "".join(body)))


# ---------------------------------------------------------------- contrast, packing, cost, shuffle
def _lum(c):
    out = []
    for v in _rgb(c):
        v /= 255.0
        out.append(v / 12.92 if v <= 0.03928 else ((v + 0.055) / 1.055) ** 2.4)
    return 0.2126 * out[0] + 0.7152 * out[1] + 0.0722 * out[2]


def contrast(a, b):
    hi, lo = sorted([_lum(a), _lum(b)], reverse=True)
    return (hi + 0.05) / (lo + 0.05)


# (pair, minimum ratio): what must stay readable on every shuffle palette
CONTRAST_RULES = [("brow", "head", 2.2), ("mouth", "head", 2.2), ("pupil", "white", 7.0), ("iris", "white", 1.15), ("pupil", "iris", 1.3),
                  ("teeth", "mouth", 4.0), ("sig2", "head", 1.4), ("white", "head", 1.15), ("back", "head", 2.0)]


def contrast_problems(name):
    p = PAL[name]
    return ["%s: %s on %s is %.1f, needs %.1f" % (name, a, b, contrast(p[a], p[b]), m) for a, b, m in CONTRAST_RULES if contrast(p[a], p[b]) < m]


SHUFFLE_PALETTES = [k for k in PAL if k not in ("chrome", "iris") and k not in CALM]  # calm, scary and review-only palettes are never shuffled in
BIT_WIDTHS = {sh: max(1, (len(parts) - 1).bit_length()) for sh, parts in SHELVES.items()}


def record_bits():
    return sum(BIT_WIDTHS.values())


def pack(recipe):
    """Part ids to bytes: the record is parts plus a palette name, nothing else."""
    n = 0
    for sh, parts in SHELVES.items():
        n = (n << BIT_WIDTHS[sh]) | parts.index(recipe.get(sh, "none"))
    nbytes = (record_bits() + 7) // 8
    return n.to_bytes(nbytes, "big") + bytes([sorted(PAL).index(recipe["palette"])])


def unpack(raw):
    n = int.from_bytes(raw[:-1], "big")
    out = {}
    for sh in reversed(list(SHELVES)):
        w = BIT_WIDTHS[sh]
        out[sh] = SHELVES[sh][n & ((1 << w) - 1)]
        n >>= w
    out["palette"] = sorted(PAL)[raw[-1]]
    return out


def _bbox(frag):
    import re
    xs, ys = [], []

    def num(el, key, default=0.0):
        m = re.search(r' %s="(-?[0-9.]+)"' % key, el)
        return float(m.group(1)) if m else default

    for el in frag:
        if el.startswith("<rect"):
            x, y = num(el, "x"), num(el, "y")
            xs += [x, x + num(el, "width")]
            ys += [y, y + num(el, "height")]
        elif el.startswith("<circle"):
            cx, cy, r = num(el, "cx"), num(el, "cy"), num(el, "r")
            xs += [cx - r, cx + r]
            ys += [cy - r, cy + r]
        elif el.startswith("<ellipse"):
            cx, cy, rx, ry = num(el, "cx"), num(el, "cy"), num(el, "rx"), num(el, "ry")
            xs += [cx - rx, cx + rx]
            ys += [cy - ry, cy + ry]
        elif el.startswith("<line"):
            xs += [num(el, "x1"), num(el, "x2")]
            ys += [num(el, "y1"), num(el, "y2")]
        elif el.startswith("<polygon"):
            for pt in re.search(r'points="([^"]+)"', el).group(1).split():
                a, b = pt.split(",")
                xs.append(float(a))
                ys.append(float(b))
        elif el.startswith("<path"):
            nums = [float(v) for v in re.findall(r"-?[0-9.]+", re.search(r' d="([^"]+)"', el).group(1))]
            xs += nums[0::2]
            ys += nums[1::2]
    if not xs or not ys:
        return 0
    w = max(0, min(max(xs), W) - max(min(xs), 0))
    h = max(0, min(max(ys), H) - max(min(ys), 0))
    return int(w * h)


def accessory_cost():
    """Rows (shelf, part, primitives, bbox pixels, estimated flash bytes, estimated draw ms) for every accessory."""
    rows = []
    c = Ctx(PAL["teal"], "neutral")
    fns = {"hat": hat, "facial": facial, "ears": ears, "neck": neck, "phones": phones, "glasses": glasses}
    for sh, fn in fns.items():
        for part in SHELVES[sh]:
            if part == "none":
                continue
            frag = fn(part, c)
            if sh == "phones":
                frag = frag + phones(part, c, back=True)
            n = sum(1 for e in frag if e.startswith("<") and not e.startswith("</") and not e.startswith("<g"))
            px = _bbox(frag)
            rows.append((sh, part, n, px, n * 12, round(px * 0.733 / 1000.0, 1)))
    return rows


B32 = "0123456789ABCDEFGHJKMNPQRSTVWXYZ"


def seed_to_int(seed):
    n = 0
    for ch in seed.upper().replace("O", "0").replace("I", "1").replace("L", "1"):
        n = n * 32 + B32.index(ch)
    return n & 0x3FFFFFFF


def int_to_seed(n):
    n &= 0x3FFFFFFF
    return "".join(B32[(n >> sh) & 31] for sh in (25, 20, 15, 10, 5, 0))


def _mulberry32(a):
    state = [a & 0xFFFFFFFF]

    def nxt():
        state[0] = (state[0] + 0x6D2B79F5) & 0xFFFFFFFF
        t = state[0]
        t = ((t ^ (t >> 15)) * (t | 1)) & 0xFFFFFFFF
        t ^= (t + (((t ^ (t >> 7)) * (t | 61)) & 0xFFFFFFFF)) & 0xFFFFFFFF
        return ((t ^ (t >> 14)) & 0xFFFFFFFF) / 4294967296.0
    return nxt


SHUFFLE_WEIGHTS = {"none": 1}


def _pick(rng, shelf, parts):
    # accessories and heads are mostly none, so a shuffle is a face first and an outfit second
    w = []
    for part in parts:
        if part == "none":
            w.append({"hat": 5, "facial": 5, "ears": 6, "neck": 5, "phones": 6, "glasses": 3, "head": 4, "top": 2, "nose": 2, "cheeks": 1, "brows": 1}.get(shelf, 1))
        else:
            w.append(1)
    t = rng() * sum(w)
    for part, x in zip(parts, w):
        t -= x
        if t < 0:
            return part
    return parts[-1]


def shuffle(seed, locks=None, tries=60):
    """Build a valid recipe from a seed. locks maps a shelf name (or "palette") to a part kept as it is.
    Deterministic: the same seed and locks give the same face. Returns (recipe, attempts)."""
    locks = locks or {}
    base = seed_to_int(seed)
    for attempt in range(tries):
        rng = _mulberry32((base + attempt * 0x9E3779B1) & 0xFFFFFFFF)
        r = {"palette": locks.get("palette") or SHUFFLE_PALETTES[int(rng() * len(SHUFFLE_PALETTES))]}
        for sh, parts in SHELVES.items():
            r[sh] = locks[sh] if sh in locks else _pick(rng, sh, parts)
        if r["palette"] != "chrome" and banned(r) is None and not contrast_problems(r["palette"]):
            return r, attempt + 1
    raise ValueError("no valid shuffle for seed %s with these locks. Unlock a part and shuffle again." % seed)


# ---------------------------------------------------------------- sheet
CSS = """
:root{--bg:#fff;--fg:#1a1a1f;--mut:#555a66;--card:#f1f2f5;--line:#d4d6dd}
@media (prefers-color-scheme:dark){:root:not([data-theme=light]){--bg:#16161a;--fg:#ececf0;--mut:#a0a4b0;--card:#202026;--line:#34343c}}
body{margin:0;padding:24px 16px;background:var(--bg);color:var(--fg);font:15px/1.5 system-ui,sans-serif}
main{max-width:1140px;margin:0 auto}
h1{font-size:24px;margin:0 0 8px}h2{font-size:18px;margin:34px 0 8px}h3{font-size:15px;margin:18px 0 4px}
p{color:var(--mut);max-width:72ch;margin:0 0 6px}
.grid{display:grid;gap:10px}.g5{grid-template-columns:repeat(5,minmax(0,320px))}.g6{grid-template-columns:repeat(6,minmax(0,160px))}
.g7{grid-template-columns:repeat(7,minmax(0,150px))}.g4{grid-template-columns:repeat(4,minmax(0,240px))}
.cell{background:var(--card);border:1px solid var(--line);border-radius:8px;padding:6px;overflow:hidden}
.cell svg{display:block;width:100%;height:auto;border-radius:4px}
.cell b{display:block;font-size:13px;margin:4px 2px 0}.cell span{font-size:12px;color:var(--mut);margin:0 2px}
.row{overflow-x:auto;padding-bottom:6px}
table{border-collapse:collapse;font-size:13px}td,th{border:1px solid var(--line);padding:4px 8px;text-align:left}
code{font-size:12px}.sw{display:inline-block;width:14px;height:14px;border-radius:3px;border:1px solid var(--line);vertical-align:-2px;margin-right:4px}
"""


SHUFFLE_SEEDS = ["K7M2QD", "A1B2C3", "R5T8VX", "0PQ9ZZ", "H4J6KM", "N3S7WY", "D9F2GH", "E8E8E8", "M1N2P3", "T7V8W9", "X0Y1Z2", "B4C5D6"]


def anchor_svg():
    r = R("slate", "round", "soft", "smile", "none", "none", "none", "none")
    base = face(r, "neutral", 320, 240, label="anchors")
    marks = []
    for k, (x, y) in ANCHORS.items():
        marks.append(disc(x, y, 5, "#ffd400", ' stroke="#000" stroke-width="1.5"'))
        marks.append('<text x="%s" y="%s" font-size="11" font-family="system-ui,sans-serif" fill="#ffd400" stroke="#000" stroke-width="0.6" paint-order="stroke">%s</text>' % (f(x + 7), f(y - 6), k))
    return base.replace("</svg>", "".join(marks) + "</svg>")


def inline(recipe, name, scale):
    return face(recipe, name, int(W * scale), int(H * scale), label="face")


def part_tile(shelf, part):
    base = R("slate", "round", "soft", "smile", "none", "none", "none", "none")
    base = dict(base)
    if shelf == "head" and part == "none":
        return None
    if shelf == "eyes":
        base["eyes"] = part
    else:
        base[shelf] = part
        if shelf in ("brows", "mouth", "nose", "glasses", "cheeks", "top"):
            base["eyes"] = "round"
    if part == "none":
        return None
    base["palette"] = "chrome" if (part == "glowing" and False) else "slate"
    return base


def sheet():
    h = ["<!doctype html><html lang=\"en\"><head><meta charset=\"utf-8\"><meta name=\"viewport\" content=\"width=device-width,initial-scale=1\">",
         "<title>Face kit review</title><style>%s</style></head><body><main>" % CSS,
         "<h1>Face kit: shared parts, seven characters, eight object heads</h1>",
         "<p>Original flat vector faces built from one parts kit: eyes, brows, mouth, nose, top piece, glasses and cheek marks, plus a named palette. "
         "Drawn on the host only: nothing here has run on a unit.</p>",
         "<h2>Six default characters and the scary robot (wizard size, neutral)</h2><div class=\"row\"><div class=\"grid g7\">"]
    for k, (r, about) in CHARACTERS.items():
        h.append("<div class=\"cell\">%s<b>%s</b><span>%s</span></div>" % (inline(r, "neutral", 0.46), CHAR_NAMES[k], r["eyes"] + ", " + r["top"]))
    h.append("</div></div><h2>Every state at robot size (320 by 240)</h2>")
    for k, (r, about) in CHARACTERS.items():
        h.append("<h3>%s</h3><p>%s</p><div class=\"row\"><div class=\"grid g5\">" % (CHAR_NAMES[k], about))
        for s in STATES:
            h.append("<div class=\"cell\">%s<b>%s</b></div>" % (inline(r, s, 1.0), s))
        h.append("</div></div>")
    for k, (r, title, about) in FRIENDS.items():
        h.append("<h2>%s</h2><p>%s</p><div class=\"row\"><div class=\"grid g5\">" % (title, about))
        for s in STATES:
            h.append("<div class=\"cell\">%s<b>%s</b></div>" % (inline(r, s, 1.0), s))
        h.append("</div></div>")
    h.append("<h2>Object and creature heads (the head shelf in use)</h2><p>Eight original characters whose silhouette is the head: the face sits inside a mug, lamp, teapot, moth, kite, acorn, jellyfish or hex nut. None of these heads is on either reference poster.</p>")
    for k, (r, about) in OBJECTS.items():
        h.append("<h3>%s</h3><p>%s</p><div class=\"row\"><div class=\"grid g5\">" % (OBJ_NAMES[k], about))
        for st in STATES:
            h.append("<div class=\"cell\">%s<b>%s</b></div>" % (inline(r, st, 1.0), st))
        h.append("</div></div>")
    h.append("<h2>Kit parts</h2><p>Each part on a plain slate base, neutral, wizard size. The slate base is only for judging parts.</p>")
    for shelf, parts in SHELVES.items():
        if shelf in ACC_SHELVES:
            continue
        h.append("<h3>%s</h3><div class=\"row\"><div class=\"grid g6\">" % shelf)
        for part in parts:
            r = part_tile(shelf, part)
            if r is None:
                h.append("<div class=\"cell\"><b>none</b><span>nothing drawn</span></div>")
            else:
                h.append("<div class=\"cell\">%s<b>%s</b></div>" % (inline(r, "neutral", 0.46), part))
        h.append("</div></div>")
    h.append("<h2>Accessories shelf</h2><p>Six shelves drawn as separate overlay layers: hats, glasses, facial hair, ears and earrings, neck pieces, headphones. "
             "Each part is drawn from named anchor points, never from a head, so any accessory fits any head.</p>")
    h.append("<h3>Anchor points (320 by 240 face space)</h3><div class=\"row\"><div class=\"grid g4\"><div class=\"cell\">%s<b>anchors</b><span>%s</span></div></div></div>" % (anchor_svg(), ", ".join("%s (%d, %d)" % (k, v[0], v[1]) for k, v in ANCHORS.items())))
    for shelf in ACC_SHELVES:
        h.append("<h3>%s</h3><div class=\"row\"><div class=\"grid g6\">" % shelf)
        for part in SHELVES[shelf]:
            r = part_tile(shelf, part)
            if r is None:
                h.append("<div class=\"cell\"><b>none</b><span>nothing drawn</span></div>")
            else:
                h.append("<div class=\"cell\">%s<b>%s</b></div>" % (inline(r, "neutral", 0.46), part))
        h.append("</div></div>")
    h.append("<h3>Same accessories on nine heads</h3><p>A beanie, square glasses and a scarf, unchanged, on every head.</p><div class=\"row\"><div class=\"grid g6\">")
    for hd in SHELVES["head"]:
        r = R("steel", "round", "soft", "smile", "none", "none", "square", "none", head=hd, hat="beanie", neck="scarf")
        h.append("<div class=\"cell\">%s<b>%s</b><span>%s</span></div>" % (inline(r, "neutral", 0.46), hd, banned(r) or "valid"))
    h.append("</div></div><h3>Layer cost</h3><p>Primitives are rectangles, discs, polygons and paths. Flash is an estimate at 12 bytes per primitive; draw time uses the box the part covers (an upper bound) at the bench constant of 0.733 ms per 1,000 pixels. Nothing was run on a unit.</p>"
             "<div class=\"row\"><table><tr><th>Shelf</th><th>Part</th><th>Primitives</th><th>Box pixels</th><th>Flash bytes</th><th>Draw ms</th></tr>")
    for sh, part, n, px, by, ms in accessory_cost():
        h.append("<tr><td>%s</td><td>%s</td><td>%d</td><td>%s</td><td>%d</td><td>%s</td></tr>" % (sh, part, n, format(px, ","), by, ms))
    h.append("</table></div><h2>Originality</h2><div class=\"row\"><table><tr><th>Face</th><th>Differences</th></tr>")
    for key, (description, differences) in ORIGINALITY.items():
        if key == "glow": h.append("<tr><td>%s</td><td><ol>%s</ol></td></tr>" % (description, "".join("<li>%s</li>" % item for item in differences)))
    h.append("</table></div><h2>Shuffle samples</h2><p>Each face is built by <code>shuffle(seed)</code> with the rules of docs/design/character-shuffle.md: valid combinations only, contrast checked, the originality rules applied. The seed recalls the face.</p><div class=\"row\"><div class=\"grid g4\">")
    for sd in SHUFFLE_SEEDS:
        r, tries = shuffle(sd)
        h.append("<div class=\"cell\">%s<b>%s</b><span>%s, %s</span></div>" % (inline(r, "neutral", 0.73), sd, r["palette"], ", ".join("%s %s" % (k, r[k]) for k in ("head", "eyes", "mouth", "hat", "facial", "glasses", "neck", "phones", "ears") if r[k] != "none")))
    h.append("</div></div><h3>Locks: keep the eyes and brows, shuffle the rest</h3><div class=\"row\"><div class=\"grid g6\">")
    for sd in SHUFFLE_SEEDS[:6]:
        r, tries = shuffle(sd, {"eyes": "sparkle", "brows": "soft"})
        h.append("<div class=\"cell\">%s<b>%s</b><span>eyes and brows locked</span></div>" % (inline(r, "neutral", 0.46), sd))
    h.append("</div></div><h2>Twelve sample mixes</h2><div class=\"row\"><div class=\"grid g4\">")
    for nm, r in SAMPLES:
        h.append("<div class=\"cell\">%s<b>%s</b><span>%s</span></div>" % (inline(r, "neutral", 0.73), nm,
                 ", ".join(r[s] for s in ("eyes", "brows", "mouth", "nose", "top", "glasses", "cheeks"))))
    h.append("</div></div><h2>Resemblance check</h2><p>Every recipe above passes the rules in <code>banned()</code>. Result per recipe:</p><div class=\"row\"><table><tr><th>Recipe</th><th>Rule check</th></tr>")
    for k, (r, _a) in CHARACTERS.items():
        h.append("<tr><td>%s</td><td>%s</td></tr>" % (CHAR_NAMES[k], banned(r) or "passes"))
    for k, (r, _title, _about) in FRIENDS.items():
        h.append("<tr><td>%s</td><td>%s</td></tr>" % (_title, banned(r) or "passes"))
    for k, (r, _a) in OBJECTS.items():
        h.append("<tr><td>%s</td><td>%s</td></tr>" % (OBJ_NAMES[k], banned(r) or "passes"))
    for nm, r in SAMPLES:
        h.append("<tr><td>%s</td><td>%s</td></tr>" % (nm, banned(r) or "passes"))
    h.append("</table></div><h2>Palettes</h2><div class=\"row\"><table><tr><th>Part</th>" + "".join("<th>%s</th>" % k for k in PAL) + "</tr>")
    for part in ("bg", "shade", "white", "iris", "pupil", "brow", "mouth", "tongue", "teeth", "cheek", "sig", "sig2", "nose", "glass", "circ"):
        h.append("<tr><td><code>%s</code></td>" % part + "".join("<td><span class=\"sw\" style=\"background:%s\"></span><code>%s</code></td>" % (PAL[k][part], PAL[k][part]) for k in PAL) + "</tr>")
    h.append("</table></div></main></body></html>\n")
    return "".join(h)


# ---------------------------------------------------------------- banner row rule
BANNER_H = 28          # rows 0 to 27 belong to the banner (docs/design/banner-row-2026-11-16.md)
SWAY_UP = 8            # the whole-face sway clamp up (kit-animation-spec.md): the moving layers may rise this far
MOVING_LAYERS = ("props", "cheeks", "eyes", "glasses", "brows", "nose", "facial", "mouth")


def _path_top(d):
    """Smallest y of a path made of M, L, Q, C, A and Z: Bezier curves are sampled, so a control point that is not on the curve does not count."""
    import re
    toks = re.findall(r"[MLQCAZ]|-?[0-9.]+", d)
    ys, cur, i, cmd = [], (0.0, 0.0), 0, None
    while i < len(toks):
        if toks[i].isalpha():
            cmd = toks[i]
            i += 1
            if cmd == "Z":
                continue
        n = {"M": 2, "L": 2, "Q": 4, "C": 6, "A": 7}[cmd]
        v = [float(t) for t in toks[i:i + n]]
        i += n
        if cmd in "ML":
            cur = (v[0], v[1])
            ys.append(cur[1])
        elif cmd == "Q":
            for k in range(1, 17):
                t = k / 16
                ys.append((1 - t) ** 2 * cur[1] + 2 * (1 - t) * t * v[1] + t * t * v[3])
            cur = (v[2], v[3])
        elif cmd == "C":
            for k in range(1, 17):
                t = k / 16
                ys.append((1 - t) ** 3 * cur[1] + 3 * (1 - t) ** 2 * t * v[1] + 3 * (1 - t) * t * t * v[3] + t ** 3 * v[5])
            cur = (v[4], v[5])
        elif cmd == "A":
            ys.append(min(cur[1], v[6]))   # a short arc: its end points bound it closely enough
            cur = (v[5], v[6])
    return min(ys)


def _top_edge(els, scaled):
    """Smallest y any drawn pixel of these elements can reach, on the 320 by 240 screen (stroke widths, rotations and the head scale counted)."""
    import re
    ys, stack = [], [0.0]

    def num(el, key, default=0.0):
        m = re.search(r' %s="(-?[0-9.]+)"' % key, el)
        return float(m.group(1)) if m else default

    for el in els:
        if el.startswith("<g"):
            m = re.search(r'translate\((-?[0-9.]+) (-?[0-9.]+)\)', el)
            stack.append(stack[-1] + (float(m.group(2)) if m else 0))
            continue
        if el.startswith("</g"):
            stack.pop()
            continue
        dy = stack[-1]
        m = re.search(r'transform="translate\((-?[0-9.]+) (-?[0-9.]+)\)"', el)
        if m:
            dy += float(m.group(2))
        pad = num(el, "stroke-width") / 2 if ' stroke="' in el and 'stroke="none"' not in el else 0.0
        low = None
        if el.startswith("<rect"):
            low = num(el, "y")
        elif el.startswith("<circle"):
            low = num(el, "cy") - num(el, "r")
        elif el.startswith("<ellipse"):
            r = num(el, "ry")
            m = re.search(r'rotate\((-?[0-9.]+)', el)
            if m:
                a = math.radians(float(m.group(1)))
                r = math.hypot(num(el, "rx") * math.sin(a), num(el, "ry") * math.cos(a))
            low = num(el, "cy") - r
        elif el.startswith("<line"):
            low = min(num(el, "y1"), num(el, "y2"))
        elif el.startswith("<polygon"):
            low = min(float(pt.split(",")[1]) for pt in re.search(r'points="([^"]+)"', el).group(1).split())
        elif el.startswith("<path"):
            low = _path_top(re.search(r' d="([^"]+)"', el).group(1))
        if low is None:
            continue
        if el.startswith("<rect") and num(el, "width") >= W and num(el, "height") >= H:
            continue   # the full-screen backdrop is not a part
        ys.append(low - pad + dy)
    if not ys:
        return None
    y = min(ys)
    return 9.6 + 0.92 * y if scaled else y


def _fit_banner(layer, scaled, elements):
    """Move a part down only when its top edge enters the banner or its sway room."""
    if layer == "backdrop" or not elements:
        return elements
    y = _top_edge(elements, scaled)
    if y is None:
        return elements
    target = BANNER_H + 1 + (SWAY_UP + 5 if layer in MOVING_LAYERS else 0)
    if y >= target:
        return elements
    delta = (target - y) / (0.92 if scaled else 1.0)
    return ['<g transform="translate(0 %s)">' % f(delta)] + elements + ['</g>']


def banner_problems():
    """Every part, in every pose, with every runtime offset: nothing may draw into the banner row. Returns messages."""
    out, seen = [], set()
    recipes = [(k, r) for k, (r, _a) in list(CHARACTERS.items()) + list(OBJECTS.items())] + [(k, r) for k, (r, _t, _a) in FRIENDS.items()] + list(SAMPLES) + [(k, r) for k, (r, _t, _a) in CALM.items()]
    for name, r in recipes:
        for frame in FRAMES:
            for lname, scaled, els in layers_frame(r, frame):
                if lname == "backdrop":
                    continue
                y = _top_edge(els, scaled)
                if y is None:
                    continue
                need = BANNER_H + (SWAY_UP if lname in MOVING_LAYERS else 0)
                if y < need - 1e-6 and (lname, name, y) not in seen:
                    seen.add((lname, name, y))
                    out.append("%s, %s layer, frame %s: reaches y %.1f, must stay at or below %d" % (name, lname, frame, y, need))
        for emo, entry in EMOTIONS.items():
            poses = {"eyes": entry["eyes"], "brows": entry["brows"], "mouth": entry["mouth"], "props": entry["props"]}
            for lname, scaled, els in layers_poses(r, poses, gaze=entry["gaze"], wink=emo == "winking", palette_variant=entry["palette_variant"]):
                if lname == "backdrop":
                    continue
                y = _top_edge(els, scaled)
                if y is None:
                    continue
                dy = min([0] + list((entry["anim"] or {}).get("dy", [])))
                need = BANNER_H + ((SWAY_UP - dy) if lname in MOVING_LAYERS else 0)
                if y < need - 1e-6 and (lname, name, y) not in seen:
                    seen.add((lname, name, y))
                    out.append("%s, %s layer, emotion %s: reaches y %.1f, must stay at or below %d" % (name, lname, emo, y, need))
    draw = {"eyes": eyes, "brows": brows, "mouth": mouth, "nose": nose, "top": top, "glasses": glasses, "cheeks": cheeks, "hat": hat, "facial": facial,
            "ears": ears, "neck": neck, "phones": phones, "head": head_shape}
    for shelf, parts in SHELVES.items():
        for part in parts:
            for mode in dict.fromkeys(POSE_MODES[shelf]):
                for back in ((False, True) if shelf == "phones" else (False,)):
                    els = phones(part, Ctx(PAL["teal"], mode), back=True) if back else draw[shelf](part, Ctx(PAL["teal"], mode))
                    y = _top_edge(_fit_banner(shelf, False, [quant(e) for e in els]), False)
                    need = BANNER_H + (SWAY_UP if shelf in MOVING_LAYERS else 0)
                    if y is not None and y < need - 1e-6 and (shelf, part, round(y, 1)) not in seen:
                        seen.add((shelf, part, round(y, 1)))
                        out.append("part %s %s, pose %s: reaches y %.1f, must stay at or below %d" % (shelf, part, mode, y, need))
    for mode in dict.fromkeys(POSE_MODES["props"]):
        y = _top_edge(_fit_banner("props", False, [quant(e) for e in props(Ctx(PAL["teal"], mode))]), False)
        if y is not None and y < BANNER_H + SWAY_UP - 1e-6:
            out.append("part props %s: reaches y %.1f, must stay at or below %d" % (mode, y, BANNER_H + SWAY_UP))
    return out



def main():
    check = "--check" in sys.argv
    problems = [(k, banned(r)) for k, (r, _a) in list(CHARACTERS.items()) + list(OBJECTS.items()) if banned(r)] + [(k, banned(r)) for k, (r, _t, _a) in FRIENDS.items() if banned(r)] + [(n, banned(r)) for n, r in SAMPLES if banned(r)]
    for pn in PAL:
        if pn == "iris":
            if contrast(PAL[pn]["white"], PAL[pn]["bg"]) < 4.5 or contrast(PAL[pn]["brow"], PAL[pn]["bg"]) < 4.5:
                problems.append((pn, "sclera or brow contrast is below 4.5"))
            continue
        if pn != "chrome" and pn not in CALM:
            for msg in contrast_problems(pn):
                problems.append((pn, msg))
    for i in range(300):
        sd = int_to_seed(i * 104729 + 7)
        try:
            r, _t = shuffle(sd)
            if unpack(pack(r)) != r:
                problems.append((sd, "pack and unpack differ"))
        except ValueError as e:
            problems.append((sd, str(e)))
    for msg in banner_problems():
        problems.append(("banner", msg))
    if record_bits() > 42:
        problems.append(("record", "parts need %d bits, over the 42-bit budget" % record_bits()))
    for k, why in problems:
        print("recipe %s breaks a rule: %s. Pick another part or palette." % (k, why))
    files = {}
    for k, (r, _a) in CHARACTERS.items():
        for s in STATES:
            files[OUT_SVG / ("%s-%s.svg" % (k, s))] = face(r, s, label=CHAR_NAMES[k])
    for k, (r, title, _about) in FRIENDS.items():
        for s in STATES:
            files[OUT_SVG / ("%s-%s.svg" % (k, s))] = face(r, s, label=title)
    for k, (r, _a) in OBJECTS.items():
        for st in STATES:
            files[OUT_SVG / ("%s-%s.svg" % (k, st))] = face(r, st, label=OBJ_NAMES[k])
    for nm, r in SAMPLES:
        files[OUT_SVG / ("%s-neutral.svg" % nm)] = face(r, "neutral", label=nm)
    files[OUT_SHEET] = sheet()
    bad = len(problems)
    for pth, text in files.items():
        if check:
            if not pth.exists() or pth.read_text() != text:
                print("out of date:", pth.relative_to(ROOT))
                bad += 1
        else:
            pth.parent.mkdir(parents=True, exist_ok=True)
            pth.write_text(text)
    if check:
        sys.exit(1 if bad else 0)
    print("wrote %d files" % len(files))
    sys.exit(1 if problems else 0)


if __name__ == "__main__":
    main()
