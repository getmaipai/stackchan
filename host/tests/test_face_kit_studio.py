"""The face kit studio page: its JavaScript rules and shuffle must give what the Python reference gives."""
import importlib.util
import json
import pathlib
import shutil
import subprocess
import sys

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[2]


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, ROOT / path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


K = load("face_kit_art_t", "scripts/face-kit-art.py")
S = load("face_kit_studio_t", "scripts/face-kit-studio.py")
needs_node = pytest.mark.skipif(shutil.which("node") is None, reason="node is not installed")


def run_node(tmp_path, program, payload):
    (tmp_path / "in.json").write_text(json.dumps(payload))
    (tmp_path / "data.json").write_text(json.dumps(S.data()))
    js = ('const FK=require(%s);const D=require(%s);const IN=require(%s);const R=FK.kit(D);' % (
        json.dumps(str(ROOT / "scripts/face-kit-studio.js")), json.dumps(str(tmp_path / "data.json")), json.dumps(str(tmp_path / "in.json")))) + program
    out = subprocess.run(["node", "-e", js], capture_output=True, text=True)
    assert out.returncode == 0, out.stderr
    return json.loads(out.stdout)


@needs_node
def test_js_shuffle_matches_python(tmp_path):
    seeds = [K.int_to_seed(i * 104729 + 7) for i in range(200)] + ["K7M2QD", "000000", "ZZZZZZ"]
    lock_sets = [{}, {"eyes": "sparkle", "brows": "soft"}, {"palette": "teal"}]
    want = []
    for sd in seeds:
        for lk in lock_sets:
            r, a = K.shuffle(sd, lk)
            want.append([sd, lk, r, a])
    got = run_node(tmp_path, 'const o=IN.map(x=>{const r=R.shuffle(x[0],x[1]);return [x[0],x[1],r.recipe,r.attempts];});console.log(JSON.stringify(o));', want)
    for w, g in zip(want, got):
        assert w[2] == g[2] and w[3] == g[3], (w[0], w[1])


@needs_node
def test_js_rules_match_python(tmp_path):
    import random
    rng = random.Random(5)
    recs = []
    for _ in range(4000):
        r = {sh: rng.choice(parts) for sh, parts in K.SHELVES.items()}
        r["palette"] = rng.choice(list(k for k in K.PAL))
        recs.append(r)
    want = [K.banned(r) for r in recs]
    got = run_node(tmp_path, 'console.log(JSON.stringify(IN.map(r=>R.banned(r))));', recs)
    assert want == got


@needs_node
def test_js_reads_the_pack_and_draws_every_recipe(tmp_path):
    rec = json.loads((ROOT / "host/tests/golden/face-kit/recipes.json").read_text())
    payload = {"recipes": rec["recipes"] + rec["friends"] + rec["calm"], "pal": rec["palettes"], "shelves": K.SHELVES}
    prog = ('const fs=require("fs");const b=fs.readFileSync(%s);const pk=FK.parsePack(new Uint8Array(b));const out=[];'
            'IN.recipes.forEach(r=>{for(let s=0;s<5;s++){const svg=FK.renderFace(pk,r.ids,IN.pal[r.palette],s,r.group_pct);out.push(svg.length>500&&svg.indexOf("NaN")<0);}});'
            'console.log(JSON.stringify([pk.count,pk.size,out.every(x=>x)]));') % json.dumps(str(ROOT / "host/tests/golden/face-kit/kit.mpk2"))
    count, size, ok = run_node(tmp_path, prog, payload)
    assert ok and count == 94 and size < 65535


def test_page_is_up_to_date():
    out = subprocess.run([sys.executable, str(ROOT / "scripts/face-kit-studio.py"), "--check"], capture_output=True, text=True)
    assert out.returncode == 0, out.stdout


def test_studio_lists_calm_faces_in_picker_and_gallery():
    page = S.build()
    assert '<optgroup label="Calm faces">' in page
    assert '<h2 class="calmhead">Calm faces</h2>' in page
    for name in K.CALM:
        assert name in page


@needs_node
def test_pose_array_renders_animation_for_every_recipe(tmp_path):
    rec = json.loads((ROOT / "host/tests/golden/face-kit/recipes.json").read_text())
    payload = {"recipes": rec["recipes"] + rec["ladder"] + rec["calm"], "pal": rec["palettes"]}
    prog = ('const b=require("fs").readFileSync(%s);const pk=FK.parsePack(new Uint8Array(b));const out=[];'
            'IN.recipes.forEach(r=>{const a=FK.renderFace(pk,r.ids,IN.pal[r.palette],0,r.group_pct);'
            'const p=new Array(14).fill(0);p[0]=12;p[2]=14;const x=FK.renderFace(pk,r.ids,IN.pal[r.palette],p,r.group_pct);'
            'out.push(x.length>500&&x.indexOf("NaN")<0&&x!==a);});console.log(JSON.stringify(out));') % json.dumps(str(ROOT / "host/tests/golden/face-kit/kit.mpk2"))
    assert all(run_node(tmp_path, prog, payload))
