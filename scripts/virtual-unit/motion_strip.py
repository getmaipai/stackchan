#!/usr/bin/env python3
"""Build a self-contained before/after motion strip for the two sample faces."""
import base64
import importlib.util
import json
import pathlib
import shutil
import subprocess
import sys
import tempfile

ROOT = pathlib.Path(__file__).resolve().parents[2]
HERE = pathlib.Path(__file__).resolve().parent
OUT = ROOT / "docs" / "dev" / "face-motion.html"
KIT = ROOT / "host" / "tests" / "golden" / "face-kit"
RENDER_SPEC = importlib.util.spec_from_file_location("face_kit_render", HERE / "face_kit_render.py")
RENDER = importlib.util.module_from_spec(RENDER_SPEC)
RENDER_SPEC.loader.exec_module(RENDER)
LEVELS = [0, 3, 1, 4, 2, 3, 0, 4, 1, 2, 3, 0]
STATES = ("idle", "listening", "thinking", "speaking")


def offsets():
    node = shutil.which("node")
    if not node:
        print("node is required to generate the face motion strip.", file=sys.stderr)
        raise SystemExit(2)
    source = r'''const {createMotion}=require(process.argv[1]);const states=JSON.parse(process.argv[2]),levels=JSON.parse(process.argv[3]),out={};for(const state of states){const m=createMotion({seed:20261121,level:'normal'});out[state]=levels.map((level,i)=>m.offset(i*250,{state,level}));}process.stdout.write(JSON.stringify(out));'''
    done = subprocess.run([node, "-e", source, str(HERE / "face_motion.js"), json.dumps(STATES), json.dumps(LEVELS)], capture_output=True, text=True, timeout=30)
    if done.returncode:
        raise SystemExit("node could not compute face motion offsets: " + done.stderr.strip())
    return json.loads(done.stdout)


def image_data(png):
    return "data:image/png;base64," + base64.b64encode(png).decode("ascii")


def tile(label, png):
    return '<figure><img alt="" src="%s"><figcaption>%s</figcaption></figure>' % (image_data(png), label)


def recipe_map(data):
    return {r["name"]: r for r in data.get("recipes", []) + data.get("ladder", []) + data.get("calm", []) + data.get("friends", [])}


def face_frame(data, rec, state, level):
    frames = data["frames"]
    base_name = state if state in frames else "neutral"
    poses = list(frames[base_name]["poses"])
    if state == "speaking":
        poses[2] = [0, 12, 6, 13, 14][level]
    return poses


def build():
    data = json.loads((KIT / "recipes.json").read_text())
    records = recipe_map(data)
    names = (("Atlas", "atlas"), ("Big eyes", "bigeyes"))
    motion = offsets()
    exe = RENDER.build(ROOT / ".runs" / "vu-face-kit")
    sections = []
    with tempfile.TemporaryDirectory() as temp:
        ppm_path = pathlib.Path(temp) / "face.ppm"
        for title, recipe in names:
            rec = records[recipe]
            for state in STATES:
                before = tile("BEFORE: dx +0, dy +0", RENDER.ppm_to_png(RENDER.render(exe, KIT / "kit.mpk2", rec, data["palettes"], face_frame(data, rec, state, 0), ppm_path, data["frames"])))
                figures = []
                rows = []
                for i, offset in enumerate(motion[state]):
                    poses = face_frame(data, rec, state, LEVELS[i])
                    ppm = RENDER.render(exe, KIT / "kit.mpk2", rec, data["palettes"], poses, ppm_path, data["frames"])
                    # Expand RGB565 to 8-bit channels, matching the renderer's background conversion.
                    back = data["palettes"][rec["palette"]][1]
                    bg = ((back >> 11 & 31) * 255 // 31, (back >> 5 & 63) * 255 // 63, (back & 31) * 255 // 31)
                    moved = RENDER.shift_ppm(ppm, offset["dx"], offset["dy"], bg)
                    figures.append(tile("AFTER %d ms: dx %+d, dy %+d" % (i * 250, offset["dx"], offset["dy"]), RENDER.ppm_to_png(moved)))
                    rows.append("<tr><td>%d</td><td>%s</td><td>%s</td></tr>" % (i * 250, offset["dx"], offset["dy"]))
                sections.append('<section><h2>%s / %s</h2><div class="before">%s</div><div class="strip">%s</div><table><thead><tr><th>Time</th><th>dx</th><th>dy</th></tr></thead><tbody>%s</tbody></table></section>' % (title, state, before, "".join(figures), "".join(rows)))
    OUT.parent.mkdir(parents=True, exist_ok=True)
    page = '<!doctype html><meta charset="utf-8"><meta name="viewport" content="width=device-width"><title>Whole-face motion</title><style>body{font:15px system-ui,sans-serif;margin:24px;background:#f4f1e9;color:#20221f}h1{margin-bottom:4px}section{margin:26px 0;padding:16px;background:white;border:1px solid #d9d5c9;border-radius:12px}.before{width:160px;margin:0 0 10px}.strip{display:grid;grid-template-columns:repeat(auto-fill,minmax(150px,1fr));gap:10px}figure{margin:0;min-width:0}img{display:block;width:100%%;aspect-ratio:4/3;object-fit:contain;background:#111;border-radius:7px}figcaption{font-size:12px;padding:4px 1px}table{border-collapse:collapse;margin-top:12px;font-variant-numeric:tabular-nums}td,th{padding:3px 14px 3px 4px;text-align:left;border-bottom:1px solid #ddd}</style><h1>Whole-face motion</h1><p>Before is one still frame. After samples the deterministic motion model every 250 ms for 3 seconds. Edge fill uses the face frame background.</p>%s' % "".join(sections)
    OUT.write_text(page)
    print("wrote %s" % OUT.relative_to(ROOT))


if __name__ == "__main__":
    build()
