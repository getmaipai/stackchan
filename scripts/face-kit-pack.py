#!/usr/bin/env python3
"""Build the first real face kit pack (MPK2, firmware patch SF168) and the recipes to show it.

Reads the shape lists of scripts/face-kit-export.py (drawn by scripts/face-kit-art.py) and writes, under
host/tests/golden/face-kit/:

  kit.mpk2       the pack: every part of the 13 shelves plus the mood props, in the firmware's format
  recipes.json   the 7 characters, 8 objects, 6 sample recipes: part names, part ids per shelf, palette name,
                 and the palettes as 17 RGB565 values (the caller's palette of the bot)

Every part is stored with the anchor "center" and a 320 by 240 box, so its shapes are in absolute face
coordinates. The five poses of a part are the five states (neutral, happy, thinking, surprised, sleepy),
so a state is just a pose number; headphones are two poses, 0 the band and 1 the cups (the compose order
picks the pose per layer). The head shelf's part 1 is the plain full-screen head ("none"), which the caller's
backdrop clear sits under. Part ids are the index in the shelf's list, plus one on the eyes and head shelves, which have no
"none" (0 is no part). Coordinates are eighths of a pixel.

  python3 scripts/face-kit-pack.py          write the files
  python3 scripts/face-kit-pack.py --check  fail when the files differ
  python3 scripts/face-kit-pack.py --pack icons [--check]   the Icons pack (host/maipai_body/face_packs/icons.mpk2), its recipes and its tab list

The firmware format is documented in firmware/main/hal/maipai_parts_core.h (patch SF168 on fw/faces). Nothing
here has run on a unit.
"""
import importlib.util
import json
import pathlib
import struct
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
OUT = ROOT / "host" / "tests" / "golden" / "face-kit"
_spec = importlib.util.spec_from_file_location("face_kit_export", ROOT / "scripts" / "face-kit-export.py")
X = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(X)
K = X.K

SHELF_NUM = {s: i for i, s in enumerate(["eyes", "brows", "mouth", "nose", "top", "glasses", "cheeks", "hat", "facial", "ears", "neck", "phones", "head"])}
PROPS_SHELF = 13
STATE_POSE = {s: i for i, s in enumerate(K.STATES)}
ANCHOR_CENTER = 10
KIT_VERSION = 15   # bump on EVERY change of the pack bytes: the host skips an install when the robot already has this version (see docs/design/kit-pack-versions.json and host/tests/test_kit_pack_versions.py)

# six hand-picked sample recipes: head, eyes, mouth, hat and glasses together
SAMPLE_RECIPES = [
    ("sample-cap-kite", K.R("sunset", "round", "raised", "teeth", "none", "none", "round", "none", head="kite", hat="ballcap")),
    ("sample-mug-glasses", K.R("steel", "round", "soft", "smile", "none", "none", "square", "none", head="mug")),
    ("sample-acorn-band", K.R("bark", "sparkle", "raised", "tongue", "button", "none", "none", "blush", head="acorn", hat="headband")),
    ("sample-hex-phones", K.R("slate", "round", "soft", "smile", "none", "none", "shades", "none", head="hex", phones="over")),
    ("sample-jelly-goggles", K.R("orchid", "sleepy", "soft", "tongue", "none", "none", "goggles", "blush", head="jellyfish", hat="bow")),
    ("sample-gentleman", K.R("cream", "round", "raised", "smile", "none", "none", "monocle", "none", facial="moustache", hat="tophat")),
]


def part_id(shelf, name, shelves=None):
    parts = (shelves or K.SHELVES)[shelf]
    i = parts.index(name)
    # a shelf with "none" in its list keeps 0 for none; the eyes and head shelves have no none, so their ids start at 1
    return i if "none" in parts and shelf != "head" else i + 1


def eighths(v):
    return int(round(v * 8))


def encode_shape(s):
    """One kit shape to one or two firmware shape records (a fill and an outline are two shapes)."""
    out = []
    op = int(s.get("op", 100))

    def rec(kind, color, flags, stroke, opacity, pts):
        b = bytes([kind, color, flags, stroke, max(1, min(100, opacity)), len(pts)])
        for x, y in pts:
            b += struct.pack("<hh", eighths(x), eighths(y))
        return b

    k = s["k"]
    if k == "line":
        out.append(rec(3, s["c"], 0, max(1, int(round(s["w"]))), int(s.get("sop", op)), [(s["x1"], s["y1"]), (s["x2"], s["y2"])]))
        return out
    fill, sc, sw = s.get("fill"), s.get("sc"), s.get("sw")
    if k == "ellipse":
        pts = [(s["cx"], s["cy"]), (s["rx"], s["ry"])]
        kind = 1
    elif k == "rbox":
        pts = [(s["x"], s["y"]), (s["w"], s["h"]), (s["r"], 0)]
        kind = 2
    elif k == "polygon":
        pts = [tuple(p) for p in s["pts"]]
        kind = 4
    elif k == "qpath":
        pts = [(s["x0"], s["y0"])]
        for sg in s["segs"]:
            pts += [(sg[0], sg[1]), (sg[2], sg[3])]
        kind = 5
    else:
        raise ValueError("shape kind %s" % k)
    if fill is not None:
        out.append(rec(kind, fill, 0, 0, op, pts))
    if sc is not None:
        flags = 16 if (kind == 5 and s.get("closed")) else 0
        out.append(rec(kind, sc, flags, max(1, int(round(sw))), int(s.get("sop", op)), pts))
    return out


def encode_part(shelf, poses):
    """poses: list of shape lists (one per pose). Shapes shared by identical lists are stored once."""
    shapes = []
    pose_runs = []
    seen = {}
    for lst in poses:
        key = json.dumps(lst, sort_keys=True)
        if key in seen:
            pose_runs.append(seen[key])
            continue
        first = len(shapes)
        for s in lst:
            shapes += encode_shape(s)
        run = (first, len(shapes) - first)
        seen[key] = run
        pose_runs.append(run)
    if len(shapes) > 200:
        raise ValueError("part on shelf %s has %d shapes, the format allows 200" % (shelf, len(shapes)))
    head = struct.pack("<BBBBHHhh", len(shapes), len(pose_runs), ANCHOR_CENTER, 0, 320, 240, 0, 0)
    ptab = b"".join(struct.pack("<BBBB", a, b, 0, 0) for a, b in pose_runs)
    return head + ptab + b"".join(shapes)


def build_parts(kit, shelves=None):
    """List of (shelf number, id, bytes) for every part, in a fixed order. `shelves` is the pack's own part lists (a themed pack); the default is the Classic kit."""
    parts = []
    for shelf, names in (shelves or K.SHELVES).items():
        for name in names:
            if name == "none" and shelf != "head":
                continue
            if shelf == "head" and name == "none":
                shapes = [{"k": "rbox", "x": 0, "y": 0, "w": 320, "h": 240, "r": 0, "fill": 0},
                          {"k": "rbox", "x": 0, "y": 206, "w": 320, "h": 34, "r": 0, "fill": 2, "op": 50}]
                poses = [shapes] * 5
            elif shelf == "phones":
                v = kit["parts"]["phones"][name]["neutral"]
                poses = [v["band"], v["cups"]]
            else:
                per = kit["parts"][shelf][name]
                modes = K.POSE_MODES.get(shelf, K.STATES)
                poses = [per[st] if per[st] is not None else per["neutral"] for st in modes]
            parts.append((SHELF_NUM[shelf], part_id(shelf, name, shelves), encode_part(shelf, poses)))
    props = [kit["props"][st] for st in K.POSE_MODES["props"]]
    parts.append((PROPS_SHELF, 1, encode_part("props", props)))
    return parts


def build_pack(kit, shelves=None, version=None):
    parts = build_parts(kit, shelves)
    n = len(parts)
    if n > 255:
        raise ValueError("%d parts, the format allows 255" % n)
    data_start = 12 + 8 * n
    index, body = b"", b""
    for shelf, pid, blob in parts:
        index += struct.pack("<BBHHBB", shelf, pid, data_start + len(body), len(blob), 0, 0)
        body += blob
    total = data_start + len(body)
    if total > 65535:
        raise ValueError("the pack is %d bytes, the asset kind holds 65,535" % total)
    return b"MPK2" + bytes([2, n, version or KIT_VERSION, 0]) + struct.pack("<I", total) + index + body


def rgb565(hexcolor):
    r, g, b = (int(hexcolor[i:i + 2], 16) for i in (1, 3, 5))
    return ((r >> 3) << 11) | ((g >> 2) << 5) | (b >> 3)


def build_recipes():
    items = []

    def add(name, kind, r):
        if K.banned(r):
            raise ValueError("recipe %s breaks a rule: %s" % (name, K.banned(r)))
        ids = [0] * 14
        for shelf, num in SHELF_NUM.items():
            ids[num] = part_id(shelf, r.get(shelf, "none"))
        ids[PROPS_SHELF] = 1
        p = K.PAL[r["palette"]]
        candidates = [13, 12, 3]
        good = [i for i in candidates if K.contrast(p[X.SLOTS[i]], p["bg"]) >= 3.0]
        ui_slot = (good or sorted(candidates, key=lambda i: K.contrast(p[X.SLOTS[i]], p["bg"]), reverse=True))[0]
        items.append({"name": name, "kind": kind, "palette": r["palette"], "parts": {s: r.get(s, "none") for s in SHELF_NUM}, "ids": ids,
                      "ui_slot": ui_slot, "ui565": rgb565(p[X.SLOTS[ui_slot]]),
                      "group_pct": 92 if r.get("head", "none") not in ("none", "glow2") else 100, "scary": bool(r.get("scary"))})
    for k, (r, _a) in K.CHARACTERS.items():
        add(k, "character", r)
    friends = []
    for k, (r, title, _about) in K.FRIENDS.items():
        add(k, "character", r)
        item = items.pop()
        item.update(title=title, group_pct=100)
        friends.append(item)
    for k, (r, _a) in K.OBJECTS.items():
        add(k, "object", r)
    for k, r in SAMPLE_RECIPES:
        add(k, "sample", r)
    calm = []
    for k, (r, title, _about) in K.CALM.items():
        add(k, "calm", r)
        item = items.pop()
        item.update(title=title, group_pct=100)
        calm.append(item)
    ladder = []
    for (character, level), r in K.LADDER.items():
        add_name = "%s-L%d" % (character, level)
        add(add_name, "ladder", r)
        item = items[-1]
        item.update(character=character, level=level)
        ladder.append(item.copy())
    slots = X.SLOTS
    pals = {}
    for name, p in K.PAL.items():
        if name == "__slots__":
            continue
        pals[name] = [rgb565(p[s]) for s in slots]
    variants = {name: {"angry": ({"sig": "#ff7043", "white": "#ffb199"} if name == "glow" else None)}
                for name in (r[0]["palette"] for r in K.CALM.values())}
    for item in ladder:
        item["palette565"] = pals[item["palette"]]
    for item in calm:
        item["palette565"] = pals[item["palette"]]
    for item in friends:
        item["palette565"] = pals[item["palette"]]
    demo_item = next(x for x in items if x["name"] == "atlas")   # the full look: one default per character, the recipe the character is named by
    kit = X.build_kit()
    counts = {s: (2 if s == "phones" else len(K.POSE_MODES.get(s, K.STATES))) for s in list(SHELF_NUM) + ["props"]}
    return {"slots": slots, "shelves": list(SHELF_NUM), "states": K.STATES, "frames": kit["frames"], "anim": K.ANIM, "poses_per_shelf": counts, "clear_color_slot": 1,
            "palettes": pals, "variants": variants, "emotions": K.EMOTIONS, "emotion_aliases": K.EMOTION_ALIASES,
            "emotion_notes": K.EMOTION_NOTES, "animated": K.ANIMATED_EMOTIONS, "runtime_motion": K.RUNTIME_MOTION, "emotion_fallbacks": K.FALLBACK_EMOTIONS,
            "emotion_unknown": K.EMOTION_UNKNOWN, "host_names": K.HOST_NAMES, "frame_count": 39,
            "recipes": items, "friends": friends, "calm": calm, "recommended_default": "bigeyes", "ladder": ladder, "demo": {"name": demo_item["name"], "character": "atlas", "level": "full", "ids": demo_item["ids"], "palette": demo_item["palette"], "palette565": pals[demo_item["palette"]]}}


# ---------------------------------------------------------------- themed packs (one small pack per tab on the Face page)
ICONS_VERSION = 14   # the robot reader's newest accepted kit version (MPP_KIT_MAX_VERSION is 14); the pack's row is in docs/design/kit-pack-versions.json under "packs"
PACK_DIR = ROOT / "host" / "maipai_body" / "face_packs"
ICONS_RECIPES = ROOT / "host" / "maipai_body" / "face_kit_recipes_icons.json"
FACE_TABS = ROOT / "host" / "maipai_body" / "face_tabs.json"


def load_icons():
    spec = importlib.util.spec_from_file_location("face_kit_icons_art", ROOT / "scripts" / "face-kit-icons-art.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def icons_ids(IA, look):
    ids = [0] * 14
    for shelf, num in SHELF_NUM.items():
        ids[num] = IA.part_id(shelf, look[shelf]) if shelf in look else (1 if shelf == "head" else 0)
    ids[SHELF_NUM["head"]] = 1
    ids[PROPS_SHELF] = 1
    return ids


def build_icons():
    """The Icons pack bytes and its recipes file text."""
    IA = load_icons()
    problems = IA.check_palettes()
    if problems:
        raise ValueError("Icons palettes break the contrast rules: " + "; ".join(problems))
    pack = build_pack(IA.build_kit(), IA.SHELVES, ICONS_VERSION)
    recipes, ladder, pals = [], [], {}
    for face in IA.FACES:
        pals[face] = [rgb565(IA.PALETTES[face][s]) for s in X.SLOTS]
        recipes.append({"name": face, "kind": "character", "ids": icons_ids(IA, IA.LOOKS[face]), "palette": face})
        for level in range(4):
            ladder.append({"name": "%s-L%d" % (face, level), "kind": "ladder", "character": face, "level": level,
                           "ids": icons_ids(IA, IA.level_look(face, level)), "palette": face, "palette565": pals[face]})
    text = json.dumps({"palettes": pals, "recipes": recipes, "calm": [], "ladder": ladder}, indent=1, sort_keys=True) + "\n"
    return pack, text


def tabs_text(IA):
    data = json.loads(FACE_TABS.read_text())
    for tab in data["tabs"]:
        if tab["id"] == "icons":
            tab["faces"] = list(IA.FACES)
    return json.dumps(data, indent=2) + "\n"


def main_icons():
    IA = load_icons()
    pack, recipes = build_icons()
    print("Icons pack: %d of 65535 bytes, version %d" % (len(pack), ICONS_VERSION))
    bad = 0
    for pth, data in ((PACK_DIR / "icons.mpk2", pack), (ICONS_RECIPES, recipes.encode()), (FACE_TABS, tabs_text(IA).encode())):
        if "--check" in sys.argv:
            if not pth.exists() or pth.read_bytes() != data:
                print("out of date:", pth.relative_to(ROOT))
                bad += 1
        else:
            pth.parent.mkdir(parents=True, exist_ok=True)
            pth.write_bytes(data)
            print("wrote %s (%d bytes)" % (pth.relative_to(ROOT), len(data)))
    sys.exit(1 if bad else 0)


def main():
    if "--pack" in sys.argv:
        name = sys.argv[sys.argv.index("--pack") + 1]
        if name == "icons":
            return main_icons()
        spec = importlib.util.spec_from_file_location("face_kit_svg", ROOT / "scripts" / "face-kit-svg.py")   # every other tab: drawn from its contact-sheet faces
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        flags = {"--check", "--dry-run", "--out-dir", "--as"}
        rest = [a for a in sys.argv[1:] if a not in ("--pack", name)]
        sys.exit(mod.main([name] + [a for a in rest if a in flags or not a.startswith("--")]))
    kit = X.build_kit()
    pack = build_pack(kit)
    before = (OUT / "kit.mpk2").stat().st_size if (OUT / "kit.mpk2").exists() else 0
    print("pack size: %d bytes before, %d bytes after" % (before, len(pack)))
    recipes = json.dumps(build_recipes(), separators=(",", ":")) + "\n"
    bad = 0
    for pth, data, mode in ((OUT / "kit.mpk2", pack, "wb"), (OUT / "recipes.json", recipes, "w")):
        if "--check" in sys.argv:
            cur = pth.read_bytes() if pth.exists() else None
            want = data if mode == "wb" else data.encode()
            if cur != want:
                print("out of date:", pth.relative_to(ROOT))
                bad += 1
        else:
            pth.parent.mkdir(parents=True, exist_ok=True)
            pth.write_bytes(data if mode == "wb" else data.encode())
            print("wrote %s (%d bytes)" % (pth.relative_to(ROOT), len(data)))
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
