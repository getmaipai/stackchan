#!/usr/bin/env python3
"""Measure animation and emotion differences in face kit recipes."""
from __future__ import annotations

import argparse
import base64
import importlib.util
import json
import os
import pathlib
import sys
from itertools import combinations

ROOT = pathlib.Path(__file__).resolve().parents[2]
_venv_python = ROOT / "host/.venv/bin/python"
if sys.version_info < (3, 13) and _venv_python.exists() and not os.environ.get("ANIM_AUDIT_REEXEC"):
    import subprocess
    probe = subprocess.run([str(_venv_python), "-c", "import numpy"], capture_output=True)
    if probe.returncode == 0:
        os.environ["ANIM_AUDIT_REEXEC"] = "1"
        os.execv(str(_venv_python), [str(_venv_python), str(pathlib.Path(__file__)), *sys.argv[1:]])
try:
    import numpy as np
except ImportError:
    np = None

KIT = ROOT / "host/tests/golden/face-kit"
JSON_OUT = ROOT / "docs/dev/anim-audit.json"
HTML_OUT = ROOT / "docs/dev/anim-audit.html"
RENDER_OUT = ROOT / ".runs/anim-audit-render"
RENDER_SPEC = importlib.util.spec_from_file_location("face_kit_render", ROOT / "scripts/virtual-unit/face_kit_render.py")
R = importlib.util.module_from_spec(RENDER_SPEC)
assert RENDER_SPEC.loader is not None
RENDER_SPEC.loader.exec_module(R)

# Verdict thresholds. Keep these named so the audit rules can be reviewed.
FLAG_SAME = 0.6
FLAG_FRAME_SAME = 1.5
FLAG_MOUTH_LEVELS = 1.0
NO_MOUTH_EQUAL = 0.3
MOUTH_OPEN_THRESHOLD = 24
SIGNATURE_PARTS = ("top", "hat", "ears", "facial")
PAIRWISE_FRAMES = ("listening", "thinking", "quiet", "muted")
MOUTH_POSES = (0, 12, 6, 13, 14)
MOUTH_LABELS = ("closed", "small", "mid", "wide", "round")
CONTACT_STATES = ("neutral", "listening", "thinking", "speaking_0", "speaking_1", "speaking_2",
                  "speaking_3", "speaking_4", "happy", "angry", "sad", "surprised")
EMOTION_EXCLUSIONS = {"crying_tear1", "crying_tear2", "crying_tear3"}


def _ppm(ppm: bytes):
    chunks = ppm.split(b"\n", 3)
    if len(chunks) != 4 or chunks[0] != b"P6" or chunks[2] != b"255":
        raise ValueError("Renderer returned an invalid P6 image.")
    width, height = (int(v) for v in chunks[1].split())
    return width, height, chunks[3]


def image_delta(image: bytes, reference: bytes, y0=0, y1=None):
    w, h, a = _ppm(image)
    rw, rh, b = _ppm(reference)
    if (w, h) != (rw, rh):
        raise ValueError("Renderer images have different dimensions.")
    y1 = h if y1 is None else min(y1, h)
    y0 = min(y0, h)
    pixels = max(1, (y1 - y0) * w)
    start, end = y0 * w * 3, y1 * w * 3
    if np is not None:
        delta = np.abs(np.frombuffer(a, dtype=np.uint8, count=end - start, offset=start).astype(np.int16) -
                       np.frombuffer(b, dtype=np.uint8, count=end - start, offset=start).astype(np.int16)).reshape(-1, 3)
        changed = int(np.count_nonzero(np.any(delta > 24, axis=1)))
        return {"mean_abs_rgb": round(float(delta.mean()), 5),
                "changed_px_pct": round(changed * 100 / pixels, 5), "changed_px": changed, "pixels": pixels}
    sum_diff = changed = 0
    for i in range(start, end, 3):
        diffs = (abs(a[i + c] - b[i + c]) for c in range(3))
        vals = tuple(diffs)
        sum_diff += sum(vals)
        changed += max(vals) > 24
    return {"mean_abs_rgb": round(sum_diff / (pixels * 3), 5),
            "changed_px_pct": round(changed * 100 / pixels, 5), "changed_px": changed, "pixels": pixels}


def mouth_open_area(image: bytes, closed: bytes):
    w, h, a = _ppm(image)
    rw, rh, b = _ppm(closed)
    if (w, h) != (rw, rh):
        raise ValueError("Renderer images have different dimensions.")
    start, end = 150 * w * 3, min(210, h) * w * 3
    if np is not None:
        left = np.frombuffer(a, dtype=np.uint8, count=end - start, offset=start).astype(np.int16).reshape(-1, 3)
        right = np.frombuffer(b, dtype=np.uint8, count=end - start, offset=start).astype(np.int16).reshape(-1, 3)
        return int(np.count_nonzero(np.any(np.abs(left - right) > MOUTH_OPEN_THRESHOLD, axis=1)))
    count = sum(max(abs(a[i + c] - b[i + c]) for c in range(3)) > MOUTH_OPEN_THRESHOLD
                for i in range(start, end, 3))
    return count


def mouth_level_flags(open_areas, mouth_band_pixels=320 * 60):
    """Return true when the speaking levels fail their progression checks."""
    if len(open_areas) not in (4, 5):
        raise ValueError("Four or five mouth open-area values are required.")
    if len(open_areas) == 5:
        open_areas = open_areas[1:]
    pct = [v * 100 / mouth_band_pixels for v in open_areas]
    return not (pct[0] < pct[1] < pct[2] and pct[3] - pct[2] >= FLAG_MOUTH_LEVELS)


def _recipe_list(data):
    chosen = [r for r in data["recipes"] if r.get("kind") == "character"]
    chosen += [r for r in data.get("friends", []) if r["name"] == "iris"]
    chosen += list(data["calm"])
    return chosen


def _measure(image, neutral):
    return {"overall": image_delta(image, neutral),
            "mouth": image_delta(image, neutral, 150, 210),
            "eyes": image_delta(image, neutral, 50, 150)}


def audit(names=None):
    data = json.loads((KIT / "recipes.json").read_text())
    selected = [r for r in _recipe_list(data) if names is None or r["name"] in names]
    if names is not None and {r["name"] for r in selected} != set(names):
        raise ValueError("Unknown face name in audit request.")
    try:
        exe = R.build(RENDER_OUT)
    except (SystemExit, OSError, subprocess_error()) as exc:  # type: ignore[misc]
        raise RuntimeError("renderer-unavailable") from exc
    # Each face retains its PPM images only while it is being analyzed.
    result = {"version": 1, "faces": [], "face_names": [r["name"] for r in selected],
              "thresholds": {"FLAG_SAME": FLAG_SAME, "FLAG_FRAME_SAME": FLAG_FRAME_SAME,
                             "FLAG_MOUTH_LEVELS": FLAG_MOUTH_LEVELS, "NO_MOUTH_EQUAL": NO_MOUTH_EQUAL}}
    frames = data["frames"]
    emotions = [n for n in data["emotions"] if n not in EMOTION_EXCLUSIONS]
    for rec in selected:
        name = rec["name"]
        def draw(frame):
            return R.render(exe, KIT / "kit.mpk2", rec, data["palettes"], frame,
                             RENDER_OUT / "frame.ppm", frames)

        images = {frame: draw(frame) for frame in frames}
        neutral = images["neutral"]
        frame_metrics = {frame: _measure(img, neutral) for frame, img in images.items()}
        speaking = {}
        for label, pose in zip(MOUTH_LABELS, MOUTH_POSES):
            poses = [0] * 14
            poses[2] = pose
            speaking[label] = draw(poses)
        closed = speaking["closed"]
        mouth_area = {label: mouth_open_area(img, closed) for label, img in speaking.items()}
        speaking_metrics = {label: _measure(img, neutral) for label, img in speaking.items()}
        emotion_images = {emotion: draw(R.emotion_poses(data, emotion)[0]) for emotion in emotions}
        emotion_metrics = {emotion: _measure(img, neutral) for emotion, img in emotion_images.items()}
        pairwise = []
        for left, right in combinations(PAIRWISE_FRAMES, 2):
            pairwise.append({"left": left, "right": right,
                             **image_delta(images[left], images[right])})

        flags = []
        frame_flags = []
        for frame, metrics in frame_metrics.items():
            if frame == "neutral":
                continue
            changed = metrics["overall"]["changed_px_pct"]
            if changed < FLAG_SAME:
                if frame == "camera_off" and changed >= FLAG_SAME:
                    continue
                if frame == "blink" and metrics["eyes"]["changed_px_pct"] >= FLAG_SAME:
                    continue
                frame_flags.append(frame)
        if frame_flags:
            flags.append("FLAG_SAME:" + ",".join(frame_flags))
        special = {f: frame_metrics[f]["overall"]["changed_px_pct"] for f in PAIRWISE_FRAMES}
        pair_fail = [f for f, value in special.items() if value < FLAG_FRAME_SAME]
        pair_fail += ["%s/%s" % (p["left"], p["right"]) for p in pairwise if p["changed_px_pct"] < FLAG_FRAME_SAME]
        if pair_fail:
            flags.append("FLAG_FRAME_SAME:" + ",".join(pair_fail))

        no_mouth = name == "glow" or all(speaking_metrics[label]["mouth"]["changed_px_pct"] < NO_MOUTH_EQUAL
                                          for label in MOUTH_LABELS[1:])
        if no_mouth:
            mouth_verdict = "NO MOUTH (halo or eyes carry speech)"
            if any(speaking_metrics[label]["eyes"]["changed_px_pct"] < FLAG_SAME for label in MOUTH_LABELS[1:]):
                flags.append("FLAG_MOUTH_LEVELS:eye-band-speech-same")
        else:
            mouth_verdict = "OK"
            if mouth_level_flags([mouth_area[label] for label in MOUTH_LABELS]):
                flags.append("FLAG_MOUTH_LEVELS")

        duplicates = []
        for emotion, metrics in emotion_metrics.items():
            if emotion != "neutral" and metrics["overall"]["changed_px_pct"] < FLAG_SAME:
                duplicates.append(emotion + "=neutral")
        for left, right in combinations(emotions, 2):
            if left == "neutral" or right == "neutral":
                continue
            if image_delta(emotion_images[left], emotion_images[right])["changed_px_pct"] < FLAG_SAME:
                duplicates.append(left + "=" + right)
        if duplicates:
            flags.append("FLAG_EMOTION:" + ",".join(duplicates))

        parts = rec.get("parts", {})
        signature = {part: parts.get(part, "") for part in SIGNATURE_PARTS}
        signature_missing = (rec.get("kind") == "character" and name not in ("iris", "glow") and
                             all(v in ("", "none") for v in signature.values()))
        if signature_missing:
            flags.append("FLAG_SIGNATURE:no signature")
        elif name in ("iris", "glow"):
            signature["exempt_reason"] = "iris is the imported friend face; glow is the halo calm face"

        tiles = {}
        for state in CONTACT_STATES:
            source = (images[state] if state in images else speaking[MOUTH_LABELS[int(state.split("_")[1])]]
                      if state.startswith("speaking_") else emotion_images[state])
            metric = (frame_metrics[state]["overall"]["changed_px_pct"] if state in frame_metrics else
                      speaking_metrics[MOUTH_LABELS[int(state.split("_")[1])]]["overall"]["changed_px_pct"]
                      if state.startswith("speaking_") else emotion_metrics[state]["overall"]["changed_px_pct"])
            flagged_emotion = any(state in pair.split("=") for pair in duplicates)
            flagged = ((state in frame_flags) or (state.startswith("speaking_") and "FLAG_MOUTH_LEVELS" in " ".join(flags)) or
                       flagged_emotion)
            tiles[state] = {"png": base64.b64encode(R.ppm_to_png(source)).decode("ascii"),
                            "changed_px_pct": metric, "flagged": flagged}
        result["faces"].append({"name": name, "kind": rec.get("kind"), "verdict": "TODO" if flags else "OK",
                                "flags": flags, "signature": signature, "frames": frame_metrics,
                                "speaking": {"mouth_open_area_px": mouth_area, "metrics": speaking_metrics,
                                             "verdict": mouth_verdict,
                                             "no_mouth_basis": "halo recipe classification" if name == "glow" else
                                                               "all mouth-level changes are under threshold" if no_mouth else None},
                                "emotions": emotion_metrics, "emotion_duplicates": duplicates,
                                "pairwise": pairwise, "contact_tiles": tiles})
    return result


def subprocess_error():
    # Kept lazy to preserve a minimal import surface for test helper callers.
    import subprocess
    return subprocess.SubprocessError


def html_page(data):
    rows = []
    for face in data["faces"]:
        rows.append('<section><h2>%s <small>%s%s</small></h2>' %
                    (face["name"], face["verdict"], " | " + ", ".join(face["flags"]) if face["flags"] else ""))
        rows.append('<div class="tiles">')
        for state in CONTACT_STATES:
            tile = face["contact_tiles"][state]
            cls = "tile flagged" if tile["flagged"] else "tile"
            rows.append('<figure class="%s"><img alt="%s %s" src="data:image/png;base64,%s"><figcaption>%s<br>%.2f%%</figcaption></figure>' %
                        (cls, face["name"], state, tile["png"], state.replace("speaking_", "mouth "), tile["changed_px_pct"]))
        rows.append('</div><table><caption>Listening, thinking, quiet and muted pairwise differences</caption><thead><tr><th>First</th><th>Second</th><th>Changed pixels</th></tr></thead><tbody>')
        for pair in face["pairwise"]:
            rows.append('<tr><td>%s</td><td>%s</td><td>%.3f%%</td></tr>' % (pair["left"], pair["right"], pair["changed_px_pct"]))
        rows.append('</tbody></table></section>')
    summary = ''.join('<tr><td>%s</td><td>%s</td><td>%s</td></tr>' %
                      (f["name"], f["verdict"], ", ".join(_flag_names(f["flags"])) or "none") for f in data["faces"])
    return ('<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">'
            '<title>Animation audit</title><style>body{font:14px system-ui,sans-serif;margin:24px;background:#10151c;color:#eef2f7}main{max-width:100%%;margin:auto}table{border-collapse:collapse;margin:12px 0 24px}th,td{padding:7px 10px;border:1px solid #46515e;text-align:left}.summary{width:100%%;table-layout:fixed}.summary th:first-child{width:110px}.summary th:nth-child(2){width:90px}.summary td{overflow-wrap:anywhere;vertical-align:top}section{margin:30px 0;border-top:1px solid #46515e;padding-top:8px}h2 small{font-size:12px;font-weight:400;color:#bac5d2}.tiles{display:grid;grid-template-columns:repeat(12,160px);gap:8px;overflow-x:auto;max-width:100%%;padding:4px}figure{margin:0;background:#202833;border:2px solid #46515e;padding:4px;border-radius:6px}figure.flagged{border-color:#ff5c5c}img{display:block;width:160px;height:120px;image-rendering:pixelated}figcaption{padding:5px;color:#cbd5e1;font-size:12px}caption{text-align:left;font-weight:600;margin:8px 0}</style><main><h1>Face animation audit</h1>'
            '<table class="summary"><thead><tr><th>Face</th><th>Verdict</th><th>Flags</th></tr></thead><tbody>%s</tbody></table>%s</main></html>\n') % (summary, ''.join(rows))


def summary_text(data):
    return "\n".join("%s: %s%s" % (f["name"], f["verdict"], " | " + ", ".join(_flag_names(f["flags"])) if f["flags"] else "")
                     for f in data["faces"])


def _flag_names(flags):
    return list(dict.fromkeys(flag.split(":", 1)[0] for flag in flags))


def main(argv=None):
    parser = argparse.ArgumentParser()
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args(argv)
    try:
        result = audit()
    except RuntimeError as exc:
        if str(exc) == "renderer-unavailable":
            print("Renderer unavailable. Set MAIPAI_PARTS_CORE to maipai_parts_core.h.")
            return 2
        raise
    raw_json = json.dumps(result, ensure_ascii=False, sort_keys=True, indent=2) + "\n"
    raw_html = html_page(result)
    print(summary_text(result))
    if args.check:
        if not JSON_OUT.exists() or JSON_OUT.read_text() != raw_json:
            print("out of date: docs/dev/anim-audit.json")
            return 1
    else:
        JSON_OUT.parent.mkdir(parents=True, exist_ok=True)
        JSON_OUT.write_text(raw_json)
        HTML_OUT.write_text(raw_html)
    return 0


if __name__ == "__main__":
    sys.exit(main())
