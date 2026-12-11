#!/usr/bin/env python3
"""Intent: write the Rubber hose design cards and refresh the data block of the preview page from one file,
docs/design/faces/rubber-hose/rubber-hose.json, so the cards, the preview and the numbers cannot drift apart.
Usage: python3 scripts/gen-rubber-hose-cards.py          write the cards, the index table in README.md and the preview data
       python3 scripts/gen-rubber-hose-cards.py --check  exit 1 when a written file differs from a fresh run
Placement: repo tooling (docs). Upstream: none."""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DIR = ROOT / "docs/design/faces/rubber-hose"
DATA = DIR / "rubber-hose.json"

# Cost model. Base 26 ms is the Board's number for the Rubber hose skin with the eyes moving; each tag adds its own
# estimate. Everything is an estimate from the Board's cost note, none of it measured on the unit.
BASE_MS = 26.0
SPREAD_MS = 6.0  # the Board's range is 26 to 32 ms
TAG_MS = {"lids": 0.8, "freckles": 0.3, "mouth_line": 0.0, "mouth_open": 1.2, "teeth": 0.4, "tongue": 0.4, "creases": 0.3,
          "chin": 0.2, "squint": -1.5, "pupil_heart": 1.0, "spiral": 3.0, "tear": 1.0, "stream": 1.5, "sweat": 0.8, "zzz": 0.8,
          "vein": 0.8, "sparkle": 1.0, "hearts": 1.2, "icon": 0.8, "waves": 1.2, "dim": 0.6, "dots": 0.8, "jt": 1.0,
          "bags": 0.4, "frames": 0.5, "hand": 1.5}
TAG_PSRAM_KB = {"spiral": 50, "pupil_heart": 6, "icon": 3, "hand": 6}
TAG_WHAT = {"lids": "2 lid wedges", "freckles": "2 freckle sets", "mouth_line": "a closed mouth line",
            "mouth_open": "an open mouth fill", "teeth": "a teeth strip", "tongue": "a tongue", "creases": "2 mouth creases",
            "chin": "a chin curve", "squint": "2 squint arcs (replace the eye whites)", "pupil_heart": "2 heart pupils",
            "spiral": "2 spiral eyes", "tear": "1 tear drop", "stream": "2 tear streams", "sweat": "1 sweat drop", "zzz": "3 Z marks",
            "vein": "an anger mark", "sparkle": "3 sparkles", "hearts": "3 floating hearts", "icon": "1 status icon", "waves": "6 wave arcs",
            "dim": "a screen dim", "dots": "3 thought dots", "jt": "4 joy drops", "bags": "2 eye bags", "frames": "mouth frame swaps",
            "hand": "a pointing hand sprite"}

# part id, shelf, status, rule over (pose dict, tags)
PARTS = [
    ("eye.oval", "eyes", "new", lambda p, t: True, "Big white egg-oval eye, 78 by 104 px, a 6.5 px black line. Squashes for a blink, the pupil stays clipped inside."),
    ("pupil.lens", "eyes", "new", lambda p, t: p["sq"] < 1 and p["hs"] < 1 and p["ss"] < 1 or "squint" in t,
     "Large black pupil with our own highlight: a slanted lens-shaped cut-out up and left, plus one tiny dot."),
    ("lid.upper", "eyes (sub-layer)", "reuse", lambda p, t: "lids" in t, "Upper lid cut, filled with the `shade` token and edged with a 5 px line."),
    ("lid.lower", "eyes (sub-layer)", "reuse", lambda p, t: p["lo"] > 0, "Lower lid lift for the cheek squeeze."),
    ("brow.leaf", "brows", "reuse + taper", lambda p, t: p["bo"] > 0, "The shared `brow.arc` with a thin leaf taper: fine ends, a thicker belly, 7 px at most."),
    ("nose.hook", "face (new shelf entry)", "new", lambda p, t: p["n"] > 0, "A small hook stroke with a dot at its tip."),
    ("cheek.freckles", "cheeks", "new", lambda p, t: p["frk"] > 0, "A kite of four brown dots under each outer eye. Replaces `cheek.blush` on this face."),
    ("eye.squint_arc", "eyes", "new", lambda p, t: "squint" in t, "A 7 px arch (or bow) with small ticks, swapped in for the eye white."),
    ("eye.bag", "eyes", "new", lambda p, t: "bags" in t, "Two short curves under the eye."),
    ("mouth.curve", "mouth", "reuse + cubic", lambda p, t: True, "The shared `mouth.curve` with a cubic outline (5 px line), a dark inside, a roundness channel and a corner skew."),
    ("mouth.chin", "mouth", "new", lambda p, t: "chin" in t, "A short curve under an open mouth."),
    ("mouth.crease", "mouth", "new", lambda p, t: "creases" in t, "A small bracket beside each mouth corner."),
    ("mouth.teeth", "mouth (sprite layer)", "new", lambda p, t: "teeth" in t or p["mt"] > 0, "A white strip with thin dividers along the top inside of the mouth."),
    ("mouth.tongue", "mouth (sprite layer)", "new", lambda p, t: "tongue" in t or p["mg"] > 0, "A small red-orange tongue at the bottom inside of the mouth. The only red on the face."),
    ("mouth.frames", "mouth (sprite set)", "new", lambda p, t: "frames" in t, "10 pre-drawn mouth pictures (104 by 60 px) swapped while talking."),
    ("hand.point", "props", "new", lambda p, t: "hand" in t, "A white mitten with a pointing finger and a thumb, slides in from below to the chin."),
    ("fxin.heart", "eyes (sub-layer)", "reuse", lambda p, t: "pupil_heart" in t, "A pink heart in the `flare` token replaces the pupil."),
    ("fxin.swirl", "eyes (sub-layer)", "reuse", lambda p, t: "spiral" in t, "A spiral stroke that spins, one way per eye."),
    ("fxout.tear", "props", "reuse", lambda p, t: "tear" in t or "jt" in t, "Light blue `drop` token with a thin line outline."),
    ("fxout.stream", "props", "new", lambda p, t: "stream" in t, "A tapered blue ribbon from the eye down the cheek."),
    ("fxout.sweat", "props", "reuse", lambda p, t: "sweat" in t, "One drop at the temple, sliding."),
    ("fxout.z", "props", "reuse", lambda p, t: "zzz" in t, "Z strokes floating up."),
    ("fxout.dots", "props", "new", lambda p, t: "dots" in t, "Three rising dots."),
    ("fxout.vein", "props", "new", lambda p, t: "vein" in t, "Four pink arcs that pulse."),
    ("fxout.sparkle", "props", "reuse", lambda p, t: "sparkle" in t, "White four-point stars with a line outline."),
    ("fxout.heart", "props", "new", lambda p, t: "hearts" in t, "Small pink hearts that rise and fade."),
    ("fxout.icon", "props", "new", lambda p, t: "icon" in t, "Battery or crossed-out wifi icon, drawn from strokes."),
    ("fxout.waves", "props", "new", lambda p, t: "waves" in t, "Three sound arcs on each side of the head."),
]

CHANGE_ORDER = ["sq", "sqb", "sqf", "lid", "tilt", "lo", "ew", "eh", "ey", "pr", "px", "py", "hs", "ss", "wd", "bag", "bl", "bt", "ba", "bw", "bo",
                "n", "frk", "mw", "mu", "ml", "cl", "sk", "mr", "mt", "mg", "mx", "wob", "wrk", "tear", "cry", "jt", "swt", "zzz", "dots", "ang",
                "spk", "hrt", "hand", "bat", "wifi", "wav", "shk", "swy", "dim", "sick", "fy", "dr"]


def fmt(v) -> str:
    if isinstance(v, float) and v.is_integer():
        v = int(v)
    return str(v)


def keyname(k: str) -> str:
    return k


def pose_of(data, state):
    p = dict(data["defaults"])
    for kf in state["keys"][:1]:
        p.update(kf["set"])
    return p


def changes(d: dict) -> str:
    keys = sorted(d, key=lambda k: (CHANGE_ORDER.index(k.rstrip("LR")) if k.rstrip("LR") in CHANGE_ORDER else 99, k))
    return ", ".join(f"`{k}` {fmt(d[k])}" for k in keys)


def cost(state):
    tags = state["tags"]
    ms = BASE_MS + sum(TAG_MS.get(t, 0) for t in tags)
    psram = sum(TAG_PSRAM_KB.get(t, 0) for t in tags)
    return round(ms, 1), round(ms + SPREAD_MS, 1), psram


def card(data, s) -> str:
    p = pose_of(data, s)
    lo, hi, psram = cost(s)
    parts = [x for x in PARTS if x[3](p, s["tags"])]
    reuse = [x[0] for x in parts if x[2].startswith("reuse")]
    new = [x[0] for x in parts if x[2] == "new"]
    base = data["defaults"]
    pose = {k: v for k, v in s["keys"][0]["set"].items() if v != base.get(k.rstrip("LR") if k not in base else k)}
    out = [f"# Rubber hose: {s['title']}", "",
           f"Card `{s['id']}`. Face: Rubber hose (design). Part of [the Rubber hose set](README.md).", "",
           "## Purpose and trigger", "", s["purpose"], "",
           f"- Trigger: {s['trigger']}.", f"- Type: {s['type']} (loop of {s['loop_ms']} ms).",
           "- Overlays that run on top: `drift` (gaze, every 0.7 to 2.2 s), `breathe` (4 s), `blink` "
           + {"140": "(140 ms: 55 close, 85 open, 15 percent doubles).", "320": "(slow, 320 ms).", "L": "(left eye only, 140 ms).",
              "none": "(off in this state)."}[s["blink"]], "",
           "## Parts", "", "| Part | Shelf | Status | What it draws here |", "|---|---|---|---|"]
    for pid, shelf, status, _, what in parts:
        out.append(f"| `{pid}` | {shelf} | {status} | {what} |")
    out += ["", "Palette tokens used: `bg`, `frame`, `line`, `ink`, `milk`"
            + (", `shade`" if "lids" in s["tags"] else "")
            + (", `mouth_in`, `tongue`" if p["mg"] > 0 or "tongue" in s["tags"] else ", `mouth_in`" if "mouth_open" in s["tags"] else "")
            + (", `freckle`" if p["frk"] > 0 else "")
            + (", `drop`" if any(t in s["tags"] for t in ("tear", "stream", "sweat", "jt")) else "")
            + (", `flare`" if any(t in s["tags"] for t in ("pupil_heart", "vein", "hearts", "icon")) else "")
            + (", `spark`" if "sparkle" in s["tags"] else "")
            + (", `sick_bg`, `sick_eye`" if p["sick"] > 0 else "") + ". Names and values: [parts-and-presets.md](parts-and-presets.md).", "",
            "## Parameters (pose at the start; unlisted channels keep their defaults)", ""]
    out.append(changes(pose) + "." if pose else "Defaults only.")
    out += ["", "Channels are defined once in [parts-and-presets.md](parts-and-presets.md). A key that leaves a channel out keeps its value (sticky). "
            "`L` or `R` after a name sets one eye only.", "", "## Timeline", "",
            "| t (ms) | ease in | what changes |", "|---|---|---|"]
    for kf in s["keys"]:
        out.append(f"| {kf['t']} | {kf['ease']} | {changes(kf['set']) if kf['t'] else 'pose above'} |")
    if s["id"] == "speaking":
        out += ["", "While the voice is on, a frame is picked every 85 to 150 ms and the mouth channels jump to it with `pop`; "
                "in silence the `rest` frame is held. The 10 frames are in the table on the [README](README.md#mouth-frames)."]
    out += ["", "Easing names: `boing` spring with damping 0.62 (about 8 percent overshoot, settles in about 350 ms), `sway` slow in and out, "
            "`pop` fast with a small overshoot, `snap` near instant, `cut` instant. A new card starts from the values on screen, never from rest.", "",
            "## Cost on the unit (estimate, not measured)", "",
            f"- Draw time: about {lo} to {hi} ms a frame (base 26 to 32 ms for the skin with the eyes moving, from the Board; "
            f"this card adds: {', '.join(TAG_WHAT[t] for t in s['tags'] if TAG_MS.get(t, 0) and t in TAG_WHAT) or 'nothing'}).",
            f"- Memory: {psram} KB PSRAM for this card's own sprites; the 10 mouth frames (125 KB PSRAM, 104 by 60 px at 2 bytes a pixel) are shared by every card. "
            "Internal RAM: nothing beyond the existing line buffer (24.6 KB line against a 30 KB largest free block); no sprite lives in internal RAM.",
            f"- Shapes in the worst frame: outline eyes, lids, brows and mouth are opaque fills; effects add the items named above.",
            "", "## Shared shelf", "",
            f"Reuses from the tall-eyes engine: {', '.join(f'`{x}`' for x in reuse) or 'none'}. New for this face: {', '.join(f'`{x}`' for x in new) or 'none'}.", ""]
    return "\n".join(out)


def index_table(data) -> str:
    rows = ["| Card | Trigger | Type | Draw ms (est.) | Own PSRAM KB |", "|---|---|---|---|---|"]
    for s in data["states"]:
        lo, hi, ps = cost(s)
        rows.append(f"| [{s['title']}]({s['id']}.md) | {s['trigger']} | {s['type']} | {lo} to {hi} | {ps} |")
    return "\n".join(rows)


def frames_table(data) -> str:
    rows = ["| Frame | Mouth width | Upper depth | Lower depth | Roundness | Teeth | Tongue |", "|---|---|---|---|---|---|---|"]
    for f in data["frames"]:
        rows.append(f"| `{f['id']}` ({f['label']}) | {f['mw']} | {f['mu']} | {f['ml']} | {fmt(f['mr'])} | {fmt(f['mt'])} | {fmt(f['mg'])} |")
    return "\n".join(rows)


def splice(text: str, tag: str, body: str) -> str:
    pat = re.compile(rf"(<!--{tag}-->\n)(.*?)(\n<!--/{tag}-->)", re.S)
    if not pat.search(text):
        raise SystemExit(f"missing <!--{tag}--> markers; add them first")
    return pat.sub(lambda m: m.group(1) + body + m.group(3), text)


def lum(h: str) -> float:
    r, g, b = (int(h[i:i + 2], 16) / 255 for i in (1, 3, 5))
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def safety(data) -> list[str]:
    """Hard rule (owner, 2026-11-26): no dark face color with white or red lips, no oversized or thick-lipped mouth."""
    bad = []
    for name, pal in data["palette"].items():
        for tok in ("bg", "shade", "sick_bg"):
            if lum(pal[tok]) < 0.6:
                bad.append(f"palette {name}: {tok} {pal[tok]} is too dark for a face color (rule: never a dark face field)")
        if pal["milk"].lower() == pal["tongue"].lower():
            bad.append(f"palette {name}: milk equals tongue")
    mouths = [("frame " + f["id"], f) for f in data["frames"]]
    for s in data["states"]:
        for kf in s["keys"]:
            mouths.append((f"card {s['id']} at {kf['t']} ms", kf["set"]))
    for who, m in mouths:
        for k, lim in (("mw", 96), ("ml", 52)):
            if k in m and m[k] > lim:
                bad.append(f"{who}: {k} {m[k]} is over {lim} (rule: small thin-outlined mouths, no big lips)")
    if data["defaults"].get("mw", 0) > 60:
        bad.append("default mouth width over 60")
    return bad


def main() -> int:
    check = "--check" in sys.argv
    data = json.loads(DATA.read_text())
    problems = safety(data)
    if problems:
        for line in problems:
            print(line)
        return 1
    want: dict[Path, str] = {}
    for s in data["states"]:
        want[DIR / f"{s['id']}.md"] = card(data, s)
    readme = (DIR / "README.md").read_text()
    readme = splice(readme, "CARDS", index_table(data))
    readme = splice(readme, "FRAMES", frames_table(data))
    want[DIR / "README.md"] = readme
    prev = (DIR / "preview.html").read_text()
    blob = '<script type="application/json" id="states">' + json.dumps(data, separators=(",", ":")) + "</script>"
    want[DIR / "preview.html"] = splice(prev, "STATES", blob)
    bad = 0
    for path, text in want.items():
        old = path.read_text() if path.exists() else None
        if old != text:
            bad += 1
            if check:
                print(f"{path.relative_to(ROOT)} differs from a fresh run: run python3 scripts/gen-rubber-hose-cards.py")
            else:
                path.write_text(text)
    if check:
        return 1 if bad else 0
    print(f"wrote {len(data['states'])} cards, {bad} files changed")
    return 0


if __name__ == "__main__":
    sys.exit(main())
