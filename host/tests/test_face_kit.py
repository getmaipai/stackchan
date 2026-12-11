"""The face kit: recipes, rules, shuffle, packing. Drawn by scripts/face-kit-art.py."""
import importlib.util
import pathlib
import subprocess
import sys

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[2]
SPEC = importlib.util.spec_from_file_location("face_kit", ROOT / "scripts" / "face-kit-art.py")
K = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(K)


def test_every_character_and_sample_passes_the_rules():
    for name, (r, _about) in list(K.CHARACTERS.items()) + list(K.OBJECTS.items()):
        assert K.banned(r) is None, name
    for name, r in K.SAMPLES:
        assert K.banned(r) is None, name
    for (character, level), r in K.LADDER.items():
        assert K.banned(r) is None, (character, level)
        assert K.complexity(r) is None, (character, level)
        assert K.features(r) == level + 2, (character, level)


def test_ladder_plain_faces_are_distinct():
    bases = [K.LADDER[(name, 0)] for name in K.CHARACTERS]
    assert len({(r["palette"], r["eyes"], r["mouth"]) for r in bases}) == 7


def test_ladder_signatures_are_unique_at_levels_one_and_two():
    for character, signature in K.SIGNATURE.items():
        recipe = K.LADDER[(character, 1)]
        assert (signature[0], recipe[signature[0]]) == signature
    for level in (1, 2):
        extras = [tuple((shelf, r[shelf]) for shelf in ("top", "glasses", "cheeks", "nose", "neck") if r[shelf] != "none")
                  for (character, n), r in K.LADDER.items() if n == level]
        parts = [part for row in extras for part in row]
        assert len(parts) == len(set(parts))
    import json
    packed = json.loads((ROOT / "host/tests/golden/face-kit/recipes.json").read_text())
    atlas = next(r for r in packed["recipes"] if r["name"] == "atlas")   # the full look is the one default
    assert packed["demo"]["ids"] == atlas["ids"]


def test_mug_and_teapot_clashes():
    mug_hat = K.R("steel", "round", "soft", "smile", "none", "none", "none", "none", head="mug", hat="beanie")
    teapot_top = K.R("forest", "round", "soft", "smile", "none", "tuft", "none", "none", head="teapot")
    mug_glasses = K.R("steel", "round", "soft", "smile", "none", "none", "square", "none", head="mug")
    assert K.banned(mug_hat) == "a cup or pot has its own rim; take the hat or top piece off"
    assert K.banned(teapot_top) == "a cup or pot has its own rim; take the hat or top piece off"
    assert K.banned(mug_glasses) is None


def test_all_defined_recipes_pass_banned():
    for name, (recipe, _about) in list(K.CHARACTERS.items()) + list(K.OBJECTS.items()):
        assert K.banned(recipe) is None, name
    for name, recipe in K.SAMPLES:
        assert K.banned(recipe) is None, name
    for name, (recipe, _title, _about) in K.FRIENDS.items():
        assert K.banned(recipe) is None, name


def test_poster_heads_are_not_in_the_kit():
    assert not (set(K.SHELVES["head"]) & K.FORBIDDEN_HEADS)


def test_palettes_have_readable_contrast():
    for name in K.SHUFFLE_PALETTES:
        assert K.contrast_problems(name) == [], name


@pytest.mark.parametrize("recipe,words", [
    (K.R("ocean", "round", "soft", "smile", "none", "bob", "round", "none"), "bob"),
    (K.R("teal", "round", "soft", "smile", "none", "tuft", "none", "none", hat="beanie"), "hat"),
    (K.R("teal", "glowing", "angry", "teeth", "none", "none", "none", "circuit"), "scary"),
    (K.R("teal", "round", "soft", "smile", "none", "none", "none", "none", head="balloon"), "poster"),
    (K.R("teal", "visor", "soft", "smile", "none", "none", "round", "none"), "visor"),
])
def test_bad_recipes_are_refused(recipe, words):
    assert words in (K.banned(recipe) or "")


def test_shuffle_is_deterministic_and_valid():
    for i in range(500):
        seed = K.int_to_seed(i * 7919 + 13)
        a, _ = K.shuffle(seed)
        b, _ = K.shuffle(seed)
        assert a == b
        assert K.banned(a) is None
        assert a["palette"] != "chrome"
        assert not K.contrast_problems(a["palette"])
        assert K.unpack(K.pack(a)) == a


def test_shuffle_keeps_locked_parts():
    for i in range(100):
        r, _ = K.shuffle(K.int_to_seed(i * 31 + 5), {"eyes": "sparkle", "brows": "soft", "palette": "teal"})
        assert (r["eyes"], r["brows"], r["palette"]) == ("sparkle", "soft", "teal")


def test_shuffle_says_what_to_do_when_locks_cannot_work():
    with pytest.raises(ValueError, match="Unlock a part"):
        K.shuffle("AAAAAA", {"hat": "beanie", "top": "tuft"})


def test_seed_round_trip_and_look_alike_letters():
    assert K.int_to_seed(K.seed_to_int("K7M2QD")) == "K7M2QD"
    assert K.seed_to_int("k7m2qd") == K.seed_to_int("K7M2QD")
    assert K.seed_to_int("OIL000") == K.seed_to_int("011000")


def test_record_is_small():
    assert K.record_bits() <= 42
    assert len(K.pack(K.CHARACTERS["atlas"][0])) <= 7


def test_files_on_disk_match_the_script():
    out = subprocess.run([sys.executable, str(ROOT / "scripts" / "face-kit-art.py"), "--check"], capture_output=True, text=True)
    assert out.returncode == 0, out.stdout + out.stderr


EXPORT = importlib.util.spec_from_file_location("face_kit_export", ROOT / "scripts" / "face-kit-export.py")
X = importlib.util.module_from_spec(EXPORT)
EXPORT.loader.exec_module(X)


def _all_shapes(kit):
    for shelf, parts in kit["parts"].items():
        for part, per in parts.items():
            for state, v in per.items():
                if v is None:
                    continue
                for group in ([v["band"], v["cups"]] if isinstance(v, dict) else [v]):
                    for s in group:
                        yield shelf, part, s


def test_export_fits_the_bot_shape_limits():
    kit = X.build_kit()
    n = 0
    for shelf, part, s in _all_shapes(kit):
        n += 1
        if s["k"] == "polygon":
            assert 3 <= len(s["pts"]) <= 12, (shelf, part)
        if s["k"] == "qpath":
            assert len(s["segs"]) <= 5, (shelf, part)
        for key in ("fill", "sc", "c"):
            if s.get(key) is not None:
                assert 0 <= s[key] < 17, (shelf, part, key)
        assert s.get("op", 100) in (100, 90, 50, 25), (shelf, part)
    assert n > 500


def test_export_has_every_part_and_the_golden_faces():
    kit = X.build_kit()
    for shelf, parts in K.SHELVES.items():
        for part in parts:
            if part != "none":
                assert part in kit["parts"][shelf], (shelf, part)
    gold = X.build_golden()
    assert len(gold["faces"]) == 12 * (len(K.CHARACTERS) + len(K.CALM) + len(K.FRIENDS)) + len(K.OBJECTS) + len(K.SAMPLES) + 5 * (len(K.CHARACTERS) + len(K.CALM) + len(K.FRIENDS))
    assert list(gold["pose_samples"]["eyes"]) == ["angry_lid", "droop", "heart"]
    assert list(gold["pose_samples"]["brows"]) == ["angry", "sad", "confused", "smug"]
    assert list(gold["pose_samples"]["mouth"]) == ["frown"]
    assert list(gold["pose_samples"]["props"]) == ["anger_mark", "tear", "hearts", "question", "sparkle", "blush", "tear_1", "tear_2", "tear_3"]


def test_export_files_match_the_script():
    out = subprocess.run([sys.executable, str(ROOT / "scripts" / "face-kit-export.py"), "--check"], capture_output=True, text=True)
    assert out.returncode == 0, out.stdout + out.stderr


def test_pack_is_well_formed_and_up_to_date():
    import struct
    raw = (ROOT / "host/tests/golden/face-kit/kit.mpk2").read_bytes()
    assert raw[:4] == b"MPK2" and raw[4] == 2
    assert raw[6] == 15
    n = raw[5]
    assert struct.unpack("<I", raw[8:12])[0] == len(raw) < 65535
    seen = set()
    for i in range(n):
        shelf, pid, off, ln = struct.unpack("<BBHH", raw[12 + 8 * i:12 + 8 * i + 6])
        assert shelf < 14 and pid >= 1 and (shelf, pid) not in seen and off + ln <= len(raw)
        seen.add((shelf, pid))
    assert n == 94   # the Big eyes additions, Robo scanner, ridge, jaw, skull and plates, then the seam top and plate glasses
    out = subprocess.run([sys.executable, str(ROOT / "scripts" / "face-kit-pack.py"), "--check"], capture_output=True, text=True)
    assert out.returncode == 0, out.stdout + out.stderr


def test_mood_props_stay_clear_of_glasses():
    kit = X.build_kit()
    left, right, top, bottom = 170, 272, 70, 154

    def outside(points, label):
        for x, y in points:
            assert not (left <= x <= right and top <= y <= bottom), (label, (x, y))

    for state, shapes in kit["props"].items():
        if state == "blush":
            continue
        for shape in shapes:
            kind = shape["k"]
            if kind == "ellipse":
                cx, cy, rx, ry = shape["cx"], shape["cy"], shape["rx"], shape["ry"]
                outside(((cx - rx, cy), (cx + rx, cy), (cx, cy - ry), (cx, cy + ry)), (state, shape))
            elif kind == "qpath":
                points = [(shape["x0"], shape["y0"])]
                for segment in shape["segs"]:
                    points.extend(((segment[0], segment[1]), (segment[2], segment[3])))
                outside(points, (state, shape))
            elif kind == "line":
                outside(((shape["x1"], shape["y1"]), (shape["x2"], shape["y2"])), (state, shape))
            elif kind == "polygon":
                outside(shape["pts"], (state, shape))


# Part ids are the position in the shelf list (plus one on eyes and head). They are stable and never reused: new parts are only appended.
FROZEN_SHELVES = {'eyes': ['round', 'shiny', 'sleepy', 'glowing', 'spiral', 'sparkle', 'slit', 'visor'],
    'brows': ['none', 'soft', 'angry', 'worried', 'raised'],
    'mouth': ['smile', 'teeth', 'tongue', 'fangs', 'flat', 'tiny'],
    'nose': ['none', 'dot', 'button', 'round', 'snout'],
    'top': ['none', 'tuft', 'spikes', 'swoop', 'bob', 'ears', 'antenna', 'horns', 'cap'],
    'glasses': ['none', 'round', 'square', 'goggles', 'shades', 'monocle'],
    'cheeks': ['none', 'blush', 'freckles', 'circuit', 'stripes'],
    'hat': ['none', 'ballcap', 'beanie', 'headband', 'bow', 'tophat'],
    'facial': ['none', 'moustache', 'beard', 'goatee', 'stubble', 'sideburns'],
    'ears': ['none', 'studs', 'hoops', 'pointed', 'round'],
    'neck': ['none', 'scarf', 'bowtie', 'collar'],
    'phones': ['none', 'over', 'buds'],
    'head': ['none', 'mug', 'lamp', 'teapot', 'moth', 'kite', 'acorn', 'jellyfish', 'hex']}


def test_part_ids_are_stable_append_only():
    for shelf, frozen in FROZEN_SHELVES.items():
        assert K.SHELVES[shelf][:len(frozen)] == frozen, "%s: a part moved or was removed; ids must stay stable, append new parts at the end" % shelf


def test_frames_and_pose_modes_match_the_firmware_table():
    expected = {
        "neutral": (0,0,0,0,0), "happy": (1,1,1,1,1), "thinking": (2,2,2,2,2),
        "surprised": (3,3,3,3,3), "sleepy": (4,4,4,4,4), "speaking": (0,0,6,0,0),
        "listening": (6,3,12,0,0), "muted": (0,7,5,0,0), "camera_off": (5,0,0,0,0),
        "quiet": (4,4,4,5,0), "error": (7,2,5,6,0), "blink": (5,0,0,0,0)}
    assert K.FRAMES == list(expected)
    assert {n: tuple(row[s] for s in ("eyes","brows","mouth","props","other")) for n,row in K.FRAME_POSES.items()} == expected
    for name in K.CHARACTERS:
        recipe = K.LADDER[(name, 1)]
        faces = {frame: K.layers_frame(recipe, frame) for frame in K.FRAMES}
        assert all(faces.values())
        signatures = {frame: str(faces[frame]) for frame in K.FRAMES}
        assert all(signatures[f] != signatures["neutral"] for f in K.FRAMES[1:])
        assert signatures["camera_off"] == signatures["blink"]


def test_pack_pose_counts_ui_slots_and_size():
    import struct, json
    raw = (ROOT / "host/tests/golden/face-kit/kit.mpk2").read_bytes()
    assert raw[4] == 2 and raw[6] == 15 and len(raw) < 65535
    data = json.loads((ROOT / "host/tests/golden/face-kit/recipes.json").read_text())
    assert data["poses_per_shelf"] == {"eyes":16,"brows":10,"mouth":16,"nose":5,"top":5,"glasses":5,"cheeks":5,"hat":5,"facial":5,"ears":5,"neck":5,"phones":2,"head":5,"props":16}
    assert all(r["ui_slot"] in (13,12,3) for r in data["recipes"])
    print("face kit pack: %d bytes" % len(raw))
    assert len(raw) < 65535
    assert data["poses_per_shelf"]["eyes"] == 16 and data["poses_per_shelf"]["mouth"] == 16
    assert data["recommended_default"] == "bigeyes"
    assert len(data["calm"]) == 7 and data["calm"][0]["name"] == "glow"
    kit = X.build_kit()
    assert all(len(kit["parts"]["eyes"][kind]) == len(set(K.POSE_MODES["eyes"])) for kind in ("ring", "hose", "oval", "dot", "pixel", "bubble"))
    assert all(len(kit["parts"]["mouth"][kind]) == len(set(K.POSE_MODES["mouth"])) for kind in ("thin", "hose", "pixel", "hidden"))


def test_glow_recipe_shapes_frames_and_metadata():
    import json
    export_spec = importlib.util.spec_from_file_location("face_kit_export", ROOT / "scripts" / "face-kit-export.py")
    X = importlib.util.module_from_spec(export_spec); export_spec.loader.exec_module(X)
    recipe, title, _ = K.CALM["glow"]
    assert title == "Glow" and K.CALM["eyesonly"][1] == "Round eyes"
    assert K.banned(recipe) is None and K.features(recipe) == 2
    assert list(K.CALM)[0] == "glow"
    assert K.contrast(K.PAL["glow"]["bg"], K.PAL["glow"]["white"]) >= 7.0
    assert "glow" in K.SHELVES["eyes"] and "pulse" in K.SHELVES["mouth"]
    kit = X.build_kit()
    eyes = kit["parts"]["eyes"]["glow"]
    mouths = kit["parts"]["mouth"]["pulse"]
    assert len(K.POSE_MODES["eyes"]) == 16 and len(K.POSE_MODES["mouth"]) == 16
    assert len(eyes) == len(set(K.POSE_MODES["eyes"])) and len(mouths) == len(set(K.POSE_MODES["mouth"]))
    assert all(eyes[p] is not None for p in ("happy","thinking","surprised","sleepy","closed","wide","worried","half_lid"))
    for p in K.POSE_MODES["mouth"]:
        if p in ("flat", "speaking", "small", "wide", "round"): assert mouths[p]
    gold = X.build_golden()
    rows = {(row["name"], row["state"]): row for row in gold["faces"]}
    frames = {state: str(rows["glow", state]["layers"]) for state in K.FRAMES}
    assert all(frames[s] != frames["neutral"] for s in K.FRAMES if s not in ("neutral", "camera_off", "blink"))
    assert frames["camera_off"] == frames["blink"]
    assert all(("glow", label) in rows for label in ("anim-half-lid", "anim-mouth-small", "anim-mouth-wide", "anim-mouth-round"))
    def box(sh):
        if sh["k"] == "rbox": return sh["x"], sh["y"], sh["x"]+sh["w"], sh["y"]+sh["h"]
        if sh["k"] == "polygon": pts=sh["pts"]
        elif sh["k"] == "qpath": pts=[(sh["x0"],sh["y0"])]+[(p[0],p[1]) for seg in sh["segs"] for p in (seg[:2],seg[2:])]
        else: return 30,50,290,190
        xs,ys=zip(*pts); return min(xs),min(ys),max(xs),max(ys)
    for mode in K.POSE_MODES["eyes"]:
        for sh in X.part_shapes("eyes","glow",mode):
            b=box(sh); assert b[0]>=30 and b[1]>=50 and b[2]<=290 and b[3]<=190, (mode,b)
    for mode in K.POSE_MODES["mouth"]:
        for sh in X.part_shapes("mouth","pulse",mode):
            b=box(sh); assert b[0]>=20 and b[1]>=40 and b[2]<=300 and b[3]<=200, (mode,b)
    data=json.loads((ROOT/"host/tests/golden/face-kit/recipes.json").read_text())
    assert data["calm"][0]["name"] == "glow" and data["recommended_default"] == "bigeyes"


def test_calm_faces_cover_all_frames_with_clear_spacing_and_contrast():
    import json
    gold = X.build_golden()
    rows = {(row["name"], row["state"]): row for row in gold["faces"]}

    def bbox(shape):
        k = shape["k"]
        if k == "ellipse": return (shape["cx"]-shape["rx"], shape["cy"]-shape["ry"], shape["cx"]+shape["rx"], shape["cy"]+shape["ry"])
        if k == "rbox": return (shape["x"], shape["y"], shape["x"]+shape["w"], shape["y"]+shape["h"])
        if k == "line": return (min(shape["x1"],shape["x2"]), min(shape["y1"],shape["y2"]), max(shape["x1"],shape["x2"]), max(shape["y1"],shape["y2"]))
        points = shape["pts"] if k == "polygon" else [(shape["x0"],shape["y0"])] + [(p[0],p[1]) for seg in shape["segs"] for p in (seg[:2],seg[2:])]
        xs, ys = zip(*points); return min(xs), min(ys), max(xs), max(ys)

    def overlaps(a,b): return a[0] <= b[2] and b[0] <= a[2] and a[1] <= b[3] and b[1] <= a[3]

    for name, (recipe, _title, _about) in K.CALM.items():
        assert K.banned(recipe) is None
        assert K.features(recipe) == 2
        frames = {}
        for frame in K.FRAMES:
            layers = K.layers_frame(recipe, frame)
            assert layers and all(isinstance(shapes, list) for _,_,shapes in layers)
            row = rows[name, frame]
            frame_layers = {layer["layer"]: layer["shapes"] for layer in row["layers"]}
            eyes = [bbox(s) for s in frame_layers.get("eyes", [])]
            mouths = [bbox(s) for s in frame_layers.get("mouth", [])]
            props = [bbox(s) for s in frame_layers.get("props", [])]
            if name != "glow": assert not any(overlaps(e,m) for e in eyes for m in mouths), (name,frame,"mouth")
            if name not in ("bigeyes", "glow"): assert not any(overlaps(e,p) for e in eyes for p in props), (name,frame,"props")   # Glow's soft outer halo ring may touch a thought dot (checked by eye); Big eyes paints the screen color over the shared marks (thought dots, drop, z) its old face never had
            frames[frame] = str(row["layers"])
        assert frames["camera_off"] == frames["blink"]
        same_as_neutral = ("neutral","camera_off","blink") + (("listening",) if name == "bigeyes" else ())   # the old Big eyes face showed nothing different while listening
        assert all(frames[frame] != frames["neutral"] for frame in K.FRAMES if frame not in same_as_neutral), name
        pal = K.PAL[recipe["palette"]]
        assert K.contrast(pal["bg"],pal["white"]) >= 4.5
        if name not in ("eyesonly", "glow"): assert K.contrast(pal["bg"],pal["mouth"]) >= 4.5
    packed = json.loads((ROOT / "host/tests/golden/face-kit/recipes.json").read_text())
    assert packed["recommended_default"] == "bigeyes"
    assert [r["name"] for r in packed["calm"]] == list(K.CALM)


def test_calm_hose_pixel_mouths_and_merged_pixel_eyes():
    export_spec = importlib.util.spec_from_file_location("face_kit_export", ROOT / "scripts" / "face-kit-export.py")
    X = importlib.util.module_from_spec(export_spec)
    export_spec.loader.exec_module(X)

    hose = X.part_shapes("mouth", "hose", "neutral")
    assert any(shape["k"] == "qpath" and
               max(point[0] for point in [(shape["x0"], shape["y0"])] + [(seg[0], seg[1]) for seg in shape["segs"]] + [(seg[2], seg[3]) for seg in shape["segs"]]) -
               min(point[0] for point in [(shape["x0"], shape["y0"])] + [(seg[0], seg[1]) for seg in shape["segs"]] + [(seg[2], seg[3]) for seg in shape["segs"]]) > 60
               for shape in hose)
    pixel_mouth = X.part_shapes("mouth", "pixel", "neutral")
    boxes = [(s["x"], s["x"] + s["w"]) for s in pixel_mouth if s["k"] == "rbox"]
    assert max(x2 for _, x2 in boxes) - min(x1 for x1, _ in boxes) == 56

    for pose in K.POSE_MODES["eyes"]:
        shapes = X.part_shapes("eyes", "pixel", pose)
        rects = [s for s in shapes if s["k"] == "rbox"]
        for i, a in enumerate(rects):
            for b in rects[i + 1:]:
                same_row = a["y"] < b["y"] + b["h"] and b["y"] < a["y"] + a["h"]
                if same_row and a.get("fill") == b.get("fill"):
                    assert a["x"] + a["w"] != b["x"] and b["x"] + b["w"] != a["x"], (pose, a, b)


def test_glasses_clash_for_eyes_that_do_not_fit():
    slit = K.R("teal", "slit", "soft", "smile", "none", "none", "round", "none")
    assert K.banned(slit) == "These eyes do not fit inside glasses. Take the glasses off or pick other eyes."


def test_eye_art_stays_within_glass_lenses_for_supported_parts():
    for kind in K.SHELVES["eyes"]:
        if kind in ("slit", "visor", "ring", "hose", "oval", "dot", "pixel", "bubble", "glow", "glossy", "bigeye", "scanner"):
            continue
        for pose in K.POSE_MODES["eyes"]:
            for shape in X.part_shapes("eyes", kind, pose):
                if shape["k"] == "ellipse":
                    box = (shape["cx"]-shape["rx"],shape["cy"]-shape["ry"],shape["cx"]+shape["rx"],shape["cy"]+shape["ry"])
                elif shape["k"] == "rbox":
                    box = (shape["x"],shape["y"],shape["x"]+shape["w"],shape["y"]+shape["h"])
                elif shape["k"] == "line":
                    box = (min(shape["x1"],shape["x2"]),min(shape["y1"],shape["y2"]),max(shape["x1"],shape["x2"]),max(shape["y1"],shape["y2"]))
                elif shape["k"] == "polygon":
                    xs, ys = zip(*shape["pts"]); box=(min(xs),min(ys),max(xs),max(ys))
                elif shape["k"] == "qpath":
                    points=[(shape["x0"],shape["y0"])]+[(s[0],s[1]) for s in shape["segs"]]+[(s[2],s[3]) for s in shape["segs"]]
                    xs, ys = zip(*points); box=(min(xs),min(ys),max(xs),max(ys))
                else:
                    continue
                assert box[1] >= 75 and box[3] <= 149
                assert (box[0] >= 59 and box[2] <= 141) or (box[0] >= 179 and box[2] <= 261), (kind,pose,box)


def _shape_box(s):
    k=s["k"]
    if k=="ellipse": return s["cx"]-s["rx"],s["cy"]-s["ry"],s["cx"]+s["rx"],s["cy"]+s["ry"]
    if k=="rbox": return s["x"],s["y"],s["x"]+s["w"],s["y"]+s["h"]
    if k=="line":
        d=s.get("w",0)/2
        return min(s["x1"],s["x2"])-d,min(s["y1"],s["y2"])-d,max(s["x1"],s["x2"])+d,max(s["y1"],s["y2"])+d
    pts=s["pts"] if k=="polygon" else [(s["x0"],s["y0"])]+[(v[0],v[1]) for seg in s["segs"] for v in (seg[:2],seg[2:])]
    return min(p[0] for p in pts),min(p[1] for p in pts),max(p[0] for p in pts),max(p[1] for p in pts)


def test_animation_pose_counts_box_locality_and_mouth_levels():
    assert [len(K.POSE_MODES[s]) for s in ("eyes","mouth","brows")] == [16,16,10]
    for kind in K.SHELVES["eyes"]:
        boxes=[_shape_box(s) for n in range(8) for s in X.part_shapes("eyes",kind,K.POSE_MODES["eyes"][n])]
        pose=[_shape_box(s) for s in X.part_shapes("eyes",kind,"half_lid")]
        union=(min(b[0] for b in boxes),min(b[1] for b in boxes),max(b[2] for b in boxes),max(b[3] for b in boxes))
        assert all(b[0]>=union[0]-4 and b[1]>=union[1]-4 and b[2]<=union[2]+4 and b[3]<=union[3]+4 for b in pose),kind
        assert X.part_shapes("eyes",kind,"half_lid") != X.part_shapes("eyes",kind,"neutral")
        assert X.part_shapes("eyes",kind,"half_lid") != X.part_shapes("eyes",kind,"closed")
    for kind in K.SHELVES["mouth"]:
        if kind=="hidden":
            # no mouth: speech is a lift above the eyes (arcs in the top band), never anything in the mouth band
            assert all(_shape_box(s)[3] <= 70 for p in K.POSE_MODES["mouth"] if p != "flat" for s in X.part_shapes("mouth",kind,p))   # the flat pose is the muted zipper bar
            continue
        base=[_shape_box(s) for n in range(7) for s in X.part_shapes("mouth",kind,K.POSE_MODES["mouth"][n])]
        union=(min(b[0] for b in base),min(b[1] for b in base),max(b[2] for b in base),max(b[3] for b in base))
        areas={}
        for mode,extra in (("small",6),("wide",12),("round",6)):
            boxes=[_shape_box(s) for s in X.part_shapes("mouth",kind,mode)]
            assert boxes,(kind,mode)
            if kind == "pulse":
                assert all(b[0]>=20 and b[1]>=40 and b[2]<=300 and b[3]<=200 for b in boxes),(kind,mode,boxes)
            else:
                assert all(b[0]>=union[0]-extra and b[1]>=union[1]-extra and b[2]<=union[2]+extra and b[3]<=union[3]+extra for b in boxes),(kind,mode,union,boxes)
            box=(min(b[0] for b in boxes),min(b[1] for b in boxes),max(b[2] for b in boxes),max(b[3] for b in boxes))
            areas[mode]=(box[2]-box[0])*(box[3]-box[1])
        boxes=[_shape_box(s) for s in X.part_shapes("mouth",kind,"speaking")]
        box=(min(b[0] for b in boxes),min(b[1] for b in boxes),max(b[2] for b in boxes),max(b[3] for b in boxes))
        areas["mid"]=(box[2]-box[0])*(box[3]-box[1])
        assert areas["small"]<areas["mid"]<areas["wide"],(kind,areas)
    for kind in K.SHELVES["brows"]:
        if kind=="none":continue
        def ybox(mode):
            boxes=[_shape_box(s) for s in X.part_shapes("brows",kind,mode)]
            return min(b[1] for b in boxes),max(b[3] for b in boxes)
        neutral,half,surprised=(ybox(x) for x in ("neutral","half_raise","surprised"))
        assert surprised[0]<=half[0]<=neutral[0],(kind,neutral,half,surprised)


def test_animation_pack_layout_and_metadata():
    import json
    raw=(ROOT/"host/tests/golden/face-kit/kit.mpk2").read_bytes()
    data=json.loads((ROOT/"host/tests/golden/face-kit/recipes.json").read_text())
    assert raw[4]==2 and raw[6]==15 and len(raw)<65535
    assert data["poses_per_shelf"]=={"eyes":16,"brows":10,"mouth":16,"nose":5,"top":5,"glasses":5,"cheeks":5,"hat":5,"facial":5,"ears":5,"neck":5,"phones":2,"head":5,"props":16}
    assert data["anim"]==K.ANIM


def test_emotion_recipes_render_for_all_review_faces():
    import json
    expected = ["neutral", "happy", "laughing", "funny", "sad", "angry", "crying", "loving", "embarrassed",
                "surprised", "shocked", "thinking", "winking", "cool", "relaxed", "delicious", "kissy",
                "confident", "sleepy", "silly", "confused", "tired", "sleeping", "content", "joy", "excited", "curious", "worried", "dizzy"]
    helpers = ["crying_tear1", "crying_tear2", "crying_tear3"]
    assert [n for n, row in K.EMOTIONS.items() if not row.get("helper")] == expected
    assert len(expected) == 29 and sum(not row.get("base") and not row.get("helper") for row in K.EMOTIONS.values()) == 24
    assert {n for n, row in K.EMOTIONS.items() if row.get("base")} == {"neutral", "happy", "thinking", "surprised", "sleepy"}
    assert [n for n, row in K.EMOTIONS.items() if row.get("helper")] == helpers
    assert K.EMOTION_ALIASES == {"love":"loving", "wink":"winking", "doubt":"confused", "doubtful":"confused", "serene":"relaxed", "closing":"sleepy", "listening":{"target":"listening","pose":True}}
    assert all((value.get("target") if isinstance(value,dict) else value) in K.EMOTIONS or (value.get("target") if isinstance(value,dict) else value) in K.FRAME_POSES for value in K.EMOTION_ALIASES.values())
    assert K.HOST_NAMES["closing"] == "sleepy" and K.HOST_NAMES["listening"] == "listening"
    assert K.EMOTIONS["dizzy"] == {"eyes":2,"brows":8,"mouth":5,"props":11,"cheeks":0,"gaze":[8,-8],"anim":{"kind":"shake","dx":[-3,3,-3,3,0],"ms":70},"palette_variant":None,"needs":[]}
    exact = {"tired": (14,4,4,0,None), "sleeping": (5,0,4,4,None), "content": (1,0,0,0,None),
             "joy": (1,1,13,11,{"kind":"bounce","dy":[0,-3,0,-3,0],"ms":120}),
             "excited": (3,3,13,11,{"kind":"bounce","dy":[0,-5,0,-5,0],"ms":100}),
             "curious": (6,5,12,0,None), "worried": (7,7,5,0,None)}
    for name, (eyes, brows, mouth, props, anim) in exact.items():
        row = K.EMOTIONS[name]
        assert (row["eyes"],row["brows"],row["mouth"],row["props"],row["anim"]) == (eyes,brows,mouth,props,anim)
    assert K.EMOTIONS["curious"]["gaze"] == [10,-6]
    assert K.EMOTIONS["crying"]["anim"] == {"kind":"tear","frames":["crying","crying_tear1","crying_tear2","crying_tear3"],"ms":250}
    assert [K.EMOTIONS[n]["props"] for n in helpers] == [13,14,15]
    recipes = [K.LADDER[("atlas", 1)], K.CALM["glow"][0], K.CALM["eyesonly"][0],
               K.CHARACTERS["bruno"][0], K.CHARACTERS["clover"][0], K.CHARACTERS["cosmo"][0],
               K.CHARACTERS["daisy"][0], K.CHARACTERS["ember"][0], K.CHARACTERS["robo"][0],
               K.CALM["bigeyes"][0], K.CALM["hose"][0], K.CALM["oval"][0], K.CALM["simple"][0], K.CALM["pixelbot"][0]]
    assert [K.CALM["eyesonly"][1], K.CALM["glow"][1]] == ["Round eyes", "Glow"]
    for recipe in recipes:
        for name, entry in K.EMOTIONS.items():
            assert entry["eyes"] < len(K.POSE_MODES["eyes"])
            assert entry["brows"] < len(K.POSE_MODES["brows"])
            assert entry["mouth"] < len(K.POSE_MODES["mouth"])
            assert entry["props"] < len(K.POSE_MODES["props"])
            frame = K.face_emotion(recipe, name)
            assert "<svg" in frame and frame.endswith("</svg>\n"), (name, recipe["palette"])
            if name != "neutral": assert frame != K.face_emotion(recipe, "neutral"), (name, recipe["palette"])
    glow = K.CALM["glow"][0]
    angry = K.EMOTIONS["angry"]
    pose_map = {"eyes": angry["eyes"], "brows": angry["brows"], "mouth": angry["mouth"], "props": angry["props"]}
    assert K.layers_poses(glow, pose_map, palette_variant="angry") != K.layers_poses(glow, pose_map)
    data = json.loads((ROOT / "host/tests/golden/face-kit/recipes.json").read_text())
    assert data["emotions"] == K.EMOTIONS and data["emotion_fallbacks"] == []
    assert data["emotion_aliases"] == K.EMOTION_ALIASES and data["emotion_notes"] == K.EMOTION_NOTES
    assert data["emotion_unknown"] == {"fallback":"neutral","log":True}
    assert data["host_names"] == K.HOST_NAMES and data["frame_count"] == 39
    assert len([n for n,row in K.EMOTIONS.items() if not row.get("helper")]) == 29
    assert len([n for n,row in K.EMOTIONS.items() if not row.get("base") and not row.get("helper")]) == 24
    for host_name,target in K.HOST_NAMES.items():
        assert target in K.EMOTIONS or target in K.FRAME_POSES, host_name
    assert K.face_emotion(recipes[0],"not-a-host-name") == K.face_emotion(recipes[0],"neutral")
    assert data["animated"] == ["angry", "laughing", "crying"]
    assert data["runtime_motion"] == K.RUNTIME_MOTION


def test_batch_one_emotion_shapes_are_distinct_and_box_local():
    import json
    eye_modes = ("angry_lid", "droop", "heart")
    for kind in ("visor", "slit", "round"):
        poses = [X.part_shapes("eyes", kind, mode) for mode in eye_modes]
        assert all(poses) and len({json.dumps(p, sort_keys=True) for p in poses + [X.part_shapes("eyes", kind, "neutral")]}) == 4
        base = [_shape_box(s) for n in range(8) for s in X.part_shapes("eyes", kind, K.POSE_MODES["eyes"][n])]
        union = (min(b[0] for b in base), min(b[1] for b in base), max(b[2] for b in base), max(b[3] for b in base))
        for pose in poses:
            for b in map(_shape_box, pose):
                assert b[0] >= union[0]-6 and b[1] >= union[1]-6 and b[2] <= union[2]+6 and b[3] <= union[3]+6, (kind,b,union)
    for kind in ("soft", "angry", "worried", "raised"):
        poses = [X.part_shapes("brows", kind, K.POSE_MODES["brows"][i]) for i in range(6,10)]
        neutral = X.part_shapes("brows", kind, "neutral")
        assert all(poses) and len({json.dumps(p, sort_keys=True) for p in poses + [neutral]}) == 5, kind


def test_batch_two_eye_shapes_are_distinct_and_box_local():
    import json
    modes = ("angry_lid", "droop", "heart")
    kinds = ("sleepy", "glowing", "spiral", "sparkle", "ring", "hose", "oval", "dot", "pixel")
    for kind in kinds:
        poses = [X.part_shapes("eyes",kind,mode) for mode in modes]
        neutral = X.part_shapes("eyes",kind,"neutral")
        assert all(poses) and len({json.dumps(p,sort_keys=True) for p in poses+[neutral]}) == 4, kind
        base = [_shape_box(s) for n in range(8) for s in X.part_shapes("eyes",kind,K.POSE_MODES["eyes"][n])]
        union = (min(b[0] for b in base),min(b[1] for b in base),max(b[2] for b in base),max(b[3] for b in base))
        for mode,shapes in zip(modes,poses):
            for shape in shapes:
                box = _shape_box(shape)
                assert box[0] >= union[0]-6 and box[1] >= union[1]-6 and box[2] <= union[2]+6 and box[3] <= union[3]+6, (kind,mode,box,union)
    for kind in K.SHELVES["mouth"]:
        if kind in ("hidden", "pulse", "cute"):   # the cute mouth draws its frowns with the angry brows and the droop eyes, each in its own tint
            continue
        frown = X.part_shapes("mouth", kind, "frown")
        neutral = X.part_shapes("mouth", kind, "neutral")
        assert frown and frown != neutral, kind
        base = [_shape_box(s) for n in range(7) for s in X.part_shapes("mouth", kind, K.POSE_MODES["mouth"][n])]
        union = (min(b[0] for b in base), min(b[1] for b in base), max(b[2] for b in base), max(b[3] for b in base))
        for b in map(_shape_box, frown):
            assert b[0] >= union[0]-6 and b[1] >= union[1]-6 and b[2] <= union[2]+6 and b[3] <= union[3]+6, (kind,b,union)


def test_emotion_pose_counts_are_shared_and_props_avoid_lens_area():
    import importlib.util
    pack_spec = importlib.util.spec_from_file_location("face_kit_pack", ROOT / "scripts" / "face-kit-pack.py")
    P = importlib.util.module_from_spec(pack_spec); pack_spec.loader.exec_module(P)
    kit = X.build_kit()
    raw_parts = P.build_parts(kit)
    counts = {"eyes": 16, "mouth": 16, "brows": 10, "props": 16}
    for shelf, expected in counts.items():
        shelf_num = P.PROPS_SHELF if shelf == "props" else P.SHELF_NUM[shelf]
        rows = [blob for sn, _pid, blob in raw_parts if sn == shelf_num]
        assert rows
        assert all(blob[1] == expected for blob in rows), shelf
    for mode in K.POSE_MODES["props"][7:]:
        if mode == "blush":
            continue
        shapes = P.X.K.props(P.X.K.Ctx(P.X.SENT_PAL, mode))
        for shape in X.shapes_of(shapes):
            x1, y1, x2, y2 = _shape_box(shape)
            assert x2 <= 170 or x1 >= 272 or y2 <= 70 or y1 >= 154, (mode, (x1,y1,x2,y2))
    assert "none" not in K.POSE_MODES["eyes"] and "none" not in K.POSE_MODES["mouth"] and "none" not in K.POSE_MODES["brows"]


def test_pose_numbers_are_frozen_and_only_appended():
    frozen = {
        "eyes": ["neutral", "happy", "thinking", "surprised", "sleepy", "closed", "wide", "worried", "neutral", "neutral", "neutral", "neutral", "half_lid", "angry_lid", "droop", "heart"],
        "mouth": ["neutral", "happy", "thinking", "surprised", "sleepy", "flat", "speaking", "neutral", "neutral", "neutral", "neutral", "neutral", "small", "wide", "round", "frown"],
        "brows": ["neutral", "happy", "thinking", "surprised", "sleepy", "half_raise", "angry", "sad", "confused", "smug"],
        "props": ["neutral", "happy", "thinking", "surprised", "sleepy", "quiet_bars", "error_mark", "anger_mark", "tear", "hearts", "question", "sparkle", "blush"]}
    for shelf, old_modes in frozen.items():
        assert K.POSE_MODES[shelf][:len(old_modes)] == old_modes


def test_tear_helpers_and_props_pose_count():
    assert K.POSE_MODES["props"][-3:] == ["tear_1", "tear_2", "tear_3"]
    for mode in ("tear_1", "tear_2", "tear_3"):
        shapes = X.K.props(X.K.Ctx(X.SENT_PAL, mode))
        for shape in X.shapes_of(shapes):
            x1, y1, x2, y2 = _shape_box(shape)
            assert x2 <= 170 or x1 >= 272 or y2 <= 70 or y1 >= 154, (mode, (x1,y1,x2,y2))


def test_iris_frames_emotions_contrast_and_pack_metadata():
    import json
    recipe = K.FRIENDS["iris"][0]
    assert K.banned(recipe) is None
    rendered = {frame: str(K.layers_frame(recipe, frame)) for frame in K.FRAMES}
    assert all(rendered.values())
    assert all(rendered[frame] != rendered["neutral"] for frame in K.FRAMES if frame != "neutral")
    assert rendered["camera_off"] == rendered["blink"]
    neutral = K.face_emotion(recipe, "neutral")
    for emotion, entry in K.EMOTIONS.items():
        if entry.get("helper") or emotion == "neutral":
            continue
        drawing = K.face_emotion(recipe, emotion)
        assert drawing and drawing != neutral, emotion
    assert K.contrast(K.PAL["iris"]["white"], K.PAL["iris"]["bg"]) >= 4.5
    assert K.contrast(K.PAL["iris"]["brow"], K.PAL["iris"]["bg"]) >= 4.5
    assert K.SHELVES["eyes"][15] == "glossy" and K.SHELVES["eyes"][-1] == "scanner"
    assert K.SHELVES["brows"][-1] == "ridge"
    assert K.SHELVES["mouth"][11] == "pal" and K.SHELVES["mouth"][-1] == "jaw"
    assert K.SHELVES["top"][-1] == "seam" and K.SHELVES["cheeks"][-1] == "plates" and K.SHELVES["head"][-1] == "glow2"
    assert all(not scaled for name, scaled, _els in K.layers_frame(recipe, "neutral") if name == "head")
    kit = X.build_kit()
    assert len(K.POSE_MODES["eyes"]) == 16 and len(K.POSE_MODES["brows"]) == 10
    assert len(K.POSE_MODES["mouth"]) == 16 and len(K.POSE_MODES["head"]) == 5
    data = json.loads((ROOT / "host/tests/golden/face-kit/recipes.json").read_text())
    iris = data["friends"][0]
    assert iris["name"] == "iris" and iris["title"] == "Iris" and iris["kind"] == "character"
    assert iris["group_pct"] == 100 and iris["scary"] is False
    pack_spec = importlib.util.spec_from_file_location("face_kit_pack_iris", ROOT / "scripts/face-kit-pack.py")
    pack_module = importlib.util.module_from_spec(pack_spec); pack_spec.loader.exec_module(pack_module)
    blobs = {(shelf, pid): blob for shelf, pid, blob in pack_module.build_parts(kit)}
    for shelf, part, expected in (("eyes", "glossy", 16), ("brows", "bow", 10), ("mouth", "pal", 16), ("head", "glow2", 5)):
        blob = blobs[(pack_module.SHELF_NUM[shelf], pack_module.part_id(shelf, part))]
        assert blob[1] == expected, (shelf, part, blob[1])
    assert data["poses_per_shelf"]["eyes"] == 16 and data["poses_per_shelf"]["brows"] == 10
    assert data["poses_per_shelf"]["mouth"] == 16 and data["poses_per_shelf"]["head"] == 5
    raw = (ROOT / "host/tests/golden/face-kit/kit.mpk2").read_bytes()
    print("face kit pack: %d bytes" % len(raw))
    assert raw[6] == 15 and len(raw) < 65535


def test_iris_animation_parts_stay_box_local_and_eye_gaze_is_clamped():
    import json
    for shelf, part, poses in (("eyes", "glossy", ("half_lid", "angry_lid", "droop", "heart")),
                               ("brows", "bow", ("half_raise", "angry", "sad", "confused", "smug")),
                               ("mouth", "pal", ("small", "wide", "round", "frown"))):
        base = [_shape_box(s) for pose in K.POSE_MODES[shelf][:8] for s in X.part_shapes(shelf, part, pose)]
        assert base
        union = (min(b[0] for b in base), min(b[1] for b in base), max(b[2] for b in base), max(b[3] for b in base))
        for pose in poses:
            shapes = X.part_shapes(shelf, part, pose)
            assert shapes, (shelf, pose)
            for shape in shapes:
                b = _shape_box(shape)
                assert b[0] >= union[0]-4 and b[1] >= union[1]-4 and b[2] <= union[2]+4 and b[3] <= union[3]+4, (shelf, pose, b, union)
    thinking = X.part_shapes("eyes", "glossy", "thinking")
    rings = [s for s in thinking if s["k"] == "ellipse" and s.get("sc") == 13]
    assert len(rings) == 2
    for ring in rings:
        cx, cy, rx, ry = ring["cx"], ring["cy"], ring["rx"]+2, ring["ry"]+2
        assert cx-rx >= (96-36) and cx+rx <= (96+36) or cx-rx >= (224-36) and cx+rx <= (224+36)
        assert cy-ry >= 108-39 and cy+ry <= 108+39


def test_iris_semantic_layers_do_not_overlap():
    recipe = K.FRIENDS["iris"][0]
    original = K.PAL["iris"]
    K.PAL["iris"] = dict(original, head=X.SENT["bg"], **{slot: X.SENT[slot] for slot in X.SLOTS})
    def box(layer):
        shapes = [s for name, _scaled, els in K.layers_frame(recipe, frame) if name == layer for s in X.shapes_of(els)]
        if not shapes:
            return None
        boxes = [_shape_box(s) for s in shapes]
        return min(b[0] for b in boxes), min(b[1] for b in boxes), max(b[2] for b in boxes), max(b[3] for b in boxes)
    for frame in K.FRAMES:
        boxes = {name: box(name) for name in ("eyes", "mouth", "props", "brows")}
        for a, b in (("eyes", "mouth"), ("eyes", "props"), ("mouth", "props"), ("brows", "mouth"), ("brows", "props")):
            if boxes[a] is None or boxes[b] is None:
                continue
            overlap_x = min(boxes[a][2], boxes[b][2]) - max(boxes[a][0], boxes[b][0])
            overlap_y = min(boxes[a][3], boxes[b][3]) - max(boxes[a][1], boxes[b][1])
            assert overlap_x <= 0 or overlap_y <= 0, (frame, a, b, boxes)
    K.PAL["iris"] = original


def test_every_signature_top_has_a_dark_outline_that_reads_against_the_screen():
    """The owner saw no hair on Atlas: a pale top on a mid-tone screen needs a dark outline of at least 3 to 1 against the screen color."""
    import importlib.util
    spec = importlib.util.spec_from_file_location("face_kit_art_top", ROOT / "scripts/face-kit-art.py")
    art = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(art)
    for name, entry in art.CHARACTERS.items():
        recipe = entry[0]
        if recipe.get("top", "none") == "none":
            continue
        pal = art.PAL[recipe["palette"]]
        assert art.contrast(pal["brow"], pal["bg"]) >= 3.0, "%s: the outline of the %s needs 3 to 1 against the screen" % (name, recipe["top"])
        svg = "".join(art.face_frame(recipe, "neutral"))
        assert 'stroke="%s"' % pal["brow"] in svg, "%s draws its %s with the dark outline" % (name, recipe["top"])


def test_bigeyes_is_the_default_and_draws_all_twelve_frames():
    import json
    recipe, title, _about = K.CALM["bigeyes"]
    assert title == "Big eyes" and (recipe["eyes"], recipe["brows"], recipe["mouth"]) == ("bigeye", "none", "cute")
    pal = K.PAL["bigeyes"]
    # the screen is pure black and the eyes pure white; the tints the old face used are palette slots (a pose picks its own colors)
    assert pal["bg"] == pal["back"] == pal["shade"] == pal["pupil"] == "#000000" and pal["white"] == "#ffffff"
    assert (pal["sig"], pal["sig2"], pal["cheek"], pal["nose"]) == ("#ffada1", "#b2ccff", "#ffc0db", "#c5c5c5")
    golden = json.loads((ROOT / "host/tests/golden/face-kit/recipes.json").read_text())
    base = json.loads((ROOT / "docs/design/base-kit-recipes.json").read_text())
    snapshot = json.loads((ROOT / "host/maipai_body/face_kit_recipes.json").read_text())
    assert golden["recommended_default"] == base["recommended_default"] == snapshot["recommended_default"] == "bigeyes"
    assert (ROOT / "docs/design/base-kit.mpk2").read_bytes() == (ROOT / "host/tests/golden/face-kit/kit.mpk2").read_bytes()
    gold = X.build_golden()
    rows = {row["state"]: row for row in gold["faces"] if row["name"] == "bigeyes"}
    signatures = {}
    for frame in K.FRAMES:
        layers = {layer["layer"]: layer["shapes"] for layer in rows[frame]["layers"]}
        assert layers["backdrop"][0]["fill"] == 0 and layers["eyes"], frame   # the first palette slot is the black screen, and every frame has eyes
        signatures[frame] = str(rows[frame]["layers"])
    assert all(signatures[f] != signatures["neutral"] for f in K.FRAMES if f not in ("neutral", "camera_off", "blink", "listening"))
    assert signatures["listening"] == signatures["neutral"]   # the old face showed nothing different while listening
    assert signatures["camera_off"] == signatures["blink"]
    # the old face geometry: two 79 by 85 stadium eyes at 90 and 230, a 29.2 radius black pupil cut into each
    neutral = {layer["layer"]: layer["shapes"] for layer in rows["neutral"]["layers"]}["eyes"]
    stadiums = [s for s in neutral if s["k"] == "rbox"]
    assert [(s["x"] + s["w"] / 2, s["y"] + s["h"] / 2, s["w"], s["h"]) for s in stadiums] == [(90, 92, 79, 85), (230, 92, 79, 85)]
    assert sorted(s["rx"] for s in neutral if s["k"] == "ellipse")[-2:] == [29.2, 29.2]


def test_robo_parts_and_glow_halo_are_scoped_and_fixed():
    robo = K.CHARACTERS["robo"][0]
    assert (robo["eyes"], robo["brows"], robo["mouth"], robo["top"], robo["cheeks"]) == ("scanner", "ridge", "jaw", "seam", "none")
    assert robo["palette"] == "chrome" and not robo.get("scary")
    assert K.GLOW_RINGS == (21, 16, 11, 7, 3)
    for part, field in (("scanner", "eyes"), ("ridge", "brows"), ("jaw", "mouth"), ("skull", "top"), ("plates", "cheeks")):
        recipe = K.R("chrome", "round", "soft", "smile", "none", "none", "none", "none")
        recipe[field] = part
        assert K.banned(recipe) == "the robot's skull parts outside Robo"
