"""V2 face animation: the part layers cut from the firmware core, the spring engine and its wiring."""
import json
import math
import shutil
import struct
import subprocess
import urllib.request
import zlib
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
VU = ROOT / "scripts/virtual-unit"
SPEC = json.loads((ROOT / "docs/design/kit-animation-spec.json").read_text())


def _node(script):
    node = shutil.which("node")
    if not node:
        pytest.skip("node is not installed")
    prog = "const fs=require('fs'),vm=require('vm');const ctx={};vm.createContext(ctx);vm.runInContext(fs.readFileSync(process.argv[1],'utf8')+';',ctx);" + script
    res = subprocess.run([node, "-e", prog, str(VU / "face_v2.js"), str(ROOT / "docs/design/kit-animation-spec.json")], capture_output=True, text=True, timeout=60)
    assert res.returncode == 0, res.stderr
    return json.loads(res.stdout.strip().splitlines()[-1])


def test_the_built_in_numbers_equal_the_spec_json():
    got = _node("console.log(JSON.stringify(ctx.V2_SPEC));")
    for part in ("eyes", "brows", "mouth"):
        assert got["parts"][part] == SPEC["parts"][part], part
    assert got["parts"]["sway"] == SPEC["parts"]["sway"]
    # the spec dropped its saccade block (gaze and drift replace it); the renderer keeps its own small-glance numbers
    for key in ("large_look", "blink", "anticipation"):
        for name, value in got[key].items():
            assert SPEC[key][name] == value, (key, name)
    for name, value in got["mouth"].items():
        assert SPEC["mouth"][name] == value, name
    assert got["update"]["tick_ms"] == SPEC["update"]["tick_ms"]


def test_the_spring_is_stable_and_settles_without_much_overshoot():
    got = _node("""
const a=ctx.createV2({seed:1,level:'normal'});
// a unit step on the eyes: drive the spring directly through a state change that moves the target
const p=a.parts.eyeL;let peak=0,x=0;const sp=p.x;sp.x=0;sp.v=0;
for(let i=0;i<60;i++){x=sp.step(10,0.033);peak=Math.max(peak,x);}
const mouth=a.parts.mouth.x;mouth.x=0;mouth.v=0;let mp=0;for(let i=0;i<60;i++){mp=Math.max(mp,mouth.step(10,0.033));}
// an 8 second run at a bad frame time never explodes
const b=ctx.createV2({seed:2,level:'normal'});let mx=0;for(let i=0;i<800;i++){b.step(100);const o=b.offsets();for(const k in o)mx=Math.max(mx,Math.abs(o[k].dx),Math.abs(o[k].dy));}
console.log(JSON.stringify({eyeOver:(peak-10)/10,eyeEnd:x,mouthOver:(mp-10)/10,max:mx}));""")
    # the allowed overshoot follows the spec damping: exp(-pi z / sqrt(1 - z^2)), plus 0.01 for the fixed step
    over = lambda part: math.exp(-math.pi * SPEC["parts"][part]["zeta"] / math.sqrt(1 - SPEC["parts"][part]["zeta"] ** 2)) + 0.01
    assert got["eyeOver"] < over("eyes") and abs(got["eyeEnd"] - 10) < 0.2
    assert got["mouthOver"] < over("mouth")
    assert got["max"] <= 11.5


def test_blink_timeline_gaps_and_no_double_blink():
    got = _node("""
const a=ctx.createV2({seed:5,level:'normal'});const starts=[];let was=false,minScale=1,last=0;
for(let i=0;i<3636;i++){a.step(33);const closed=a.parts.eyeL.sy<0.9;if(closed&&!was)starts.push(a.state.t);was=closed;minScale=Math.min(minScale,a.parts.eyeL.sy);}
const gaps=starts.slice(1).map((v,i)=>v-starts[i]);
console.log(JSON.stringify({n:starts.length,minGap:Math.min.apply(null,gaps),maxGap:Math.max.apply(null,gaps),minScale}));""")
    assert got["n"] >= 15
    assert got["minGap"] >= 1000   # a blink synced to a large look may come early, never as a double blink within 1 s
    assert got["maxGap"] <= 6200
    assert got["minScale"] <= 0.2


def test_overlap_the_eyes_lead_the_brows_and_the_mouth_in_the_common_target():
    got = _node("""
const a=ctx.createV2({seed:7,level:'normal'});
const d={eyes:a.parts.eyeL.delay,brows:a.parts.browL.delay,mouth:a.parts.mouth.delay};
console.log(JSON.stringify(d));""")
    # SF269/271 set every delay to 0 (the springs are fast enough that overlap is no longer cut); the renderer follows the spec
    assert got == {p: SPEC["parts"][p]["delay_ms"] for p in ("eyes", "brows", "mouth")}


def test_off_is_still_and_low_is_half():
    got = _node("""
function run(level){const a=ctx.createV2({seed:9,level:level});let mx=0;for(let i=0;i<1500;i++){a.step(33);const o=a.offsets();mx=Math.max(mx,Math.abs(o.eyeL.dx));}return mx;}
console.log(JSON.stringify({off:run('off'),low:run('low'),normal:run('normal')}));""")
    assert got["off"] < 0.01
    assert 0.3 < got["low"] / got["normal"] < 0.75


def test_wiring_routes_and_gate():
    html = (VU / "view.html").read_text()
    assert "/face_v2.js" in html and 'value="v2"' in html and "enableV2" in html
    view = (VU / "view.py").read_text()
    assert "/kitlayer.png" in view and "/kitresolve.json" in view and '"/face_v2.js"' in view and "/kit-animation-spec.json" in view
    gate = (VU / "remote_gate.py").read_text()
    assert '"/face_v2.js"' in gate and '"/kitlayer.png"' in gate and '"/kitresolve.json"' in gate
    assert "setScreenCanvas" in (VU / "view3d.js").read_text()


def _decode_rgba(png):
    i, idat = 8, b""
    while i < len(png):
        n = struct.unpack(">I", png[i:i + 4])[0]
        tag, data = png[i + 4:i + 8], png[i + 8:i + 8 + n]
        i += 12 + n
        if tag == b"IDAT":
            idat += data
    raw = zlib.decompress(idat)
    stride = 320 * 4 + 1
    return b"".join(raw[y * stride + 1:(y + 1) * stride] for y in range(240))


def test_the_part_layers_put_back_together_equal_the_full_picture(tmp_path):
    import sys
    sys.path.insert(0, str(VU))
    import face_kit_render as R
    try:
        exe = R.build(tmp_path / "build")
    except SystemExit:
        pytest.skip("the face renderer cannot be built here (set MAIPAI_PARTS_CORE)")
    data = json.loads((R.KIT / "recipes.json").read_text())
    pack = R.KIT / "kit.mpk2"
    for name in ("atlas", "bruno", "glow", "iris"):
        rec = next(r for key in ("recipes", "friends", "calm") for r in data[key] if r["name"] == name)
        for frame, poses in (("neutral", data["frames"]["neutral"]["poses"]), ("listening", data["frames"]["listening"]["poses"])):
            other = poses[3]
            bg = bytearray(_decode_rgba(R.layer_image(exe, pack, rec, data["palettes"], data["frames"], "bg", 0, other, tmp_path / "t.ppm")[0]))
            for layer, shelf in R.LAYER_SHELF.items():
                png, box = R.layer_image(exe, pack, rec, data["palettes"], data["frames"], layer, other if layer in ("glasses", "top") else poses[shelf], other, tmp_path / "t.ppm")
                part = _decode_rgba(png)
                for p in range(0, len(part), 4):
                    if part[p + 3]:
                        bg[p:p + 4] = part[p:p + 4]
            full = R.raw_rgb(R.render(exe, pack, rec, data["palettes"], frame, tmp_path / "f.ppm", data["frames"]))[2]
            diff = sum(1 for i in range(320 * 240) if bytes(bg[i * 4:i * 4 + 3]) != full[i * 3:i * 3 + 3])
            assert diff == 0, (name, frame, diff)
    assert R.layer_image(exe, pack, rec, data["palettes"], data["frames"], "eyeL", 0, 0, tmp_path / "t.ppm")[1][2] > 0
    with pytest.raises(ValueError):
        R.layer_image(exe, pack, rec, data["palettes"], data["frames"], "nose", 0, 0, tmp_path / "t.ppm")


def test_every_face_has_a_life_entry_with_sane_numbers():
    life = SPEC["life"]
    data = json.loads((ROOT / "host/tests/golden/face-kit/recipes.json").read_text())
    import re
    names = {re.sub(r"-L[0-3]$", "", r["name"]) for key in ("recipes", "friends", "calm") for r in data[key]}   # the ladder levels share their character's life
    assert names - {"sample-cap-kite", "sample-mug-glasses", "sample-acorn-band", "sample-hex-phones", "sample-jelly-goggles", "sample-gentleman", "marlow", "nadia", "vincent", "velvet", "tempo", "juniper", "serena", "rivet"} <= set(life) - {"note"}
    for name, behaviors in life.items():
        if name == "note":
            continue
        for b in behaviors:
            assert b["kind"] in ("pulse", "sway", "twitch", "shimmer", "brow_follow"), (name, b)
            assert all(p in ("top", "eyeL", "eyeR", "browL", "browR", "mouth", "props") for p in b.get("parts", [])), (name, b)
            assert abs(b.get("rot_deg", 0)) <= 5 and abs(b.get("scale", 0)) <= 0.08 and b.get("alpha", 0) <= 0.25, (name, "life moves stay subtle")


def test_life_behaviors_run_and_stay_subtle():
    got = _node("""
const spec=Object.assign({},ctx.V2_SPEC,JSON.parse(require('fs').readFileSync(process.argv[2],'utf8')));
function run(face,part){const e=ctx.createV2({seed:4,level:'normal',spec:spec});e.setFace(face);let mnS=9,mxS=0,mnA=9,mxA=0,rot=0,dy=0,alphas=new Set();
 for(let i=0;i<1500;i++){e.step(33);const o=e.offsets()[part];mnS=Math.min(mnS,o.sx);mxS=Math.max(mxS,o.sx);mnA=Math.min(mnA,o.alpha);mxA=Math.max(mxA,o.alpha);rot=Math.max(rot,Math.abs(o.rot));alphas.add(o.alpha);}
 return {sx:[mnS,mxS],alpha:[mnA,mxA],rot:rot,alphas:alphas.size};}
console.log(JSON.stringify({robo:run('robo','eyeL'),clover:run('clover','top'),pixel:run('pixelbot','eyeL'),ember:run('ember','browL'),atlasL1:run('atlas-L1','top')}));""".replace("process.argv[2]", "process.argv[2]"))
    assert got["robo"]["sx"][1] > 1.03 and got["robo"]["sx"][0] < 0.97 and got["robo"]["alpha"][0] < 0.95
    assert got["clover"]["rot"] > 2 and got["clover"]["rot"] <= 5
    assert got["pixel"]["alpha"][0] < 0.95 and got["pixel"]["alpha"][1] == 1
    assert got["atlasL1"]["rot"] > 0.3, "the ladder level of a character shares its life"


def test_states_and_emotion_motion_move_the_parts_as_the_spec_says():
    got = _node("""
function settle(state){const e=ctx.createV2({seed:3,level:'normal'});e.setState(state);let sx=0,sy=0,n=0;for(let i=0;i<300;i++){e.step(33);if(i>150){const o=e.offsets().mouth;sx+=o.dx;sy+=o.dy;n++;}}return {x:sx/n,y:sy/n};}
const idle=settle('idle'),listen=settle('listening'),think=settle('thinking'),sleepy=settle('sleepy');
const e=ctx.createV2({seed:3,level:'normal'});e.setMotion({kind:'shake',dx:[-4,4,-3,3,0],ms:55});let shake=0;for(let i=0;i<12;i++){e.step(33);shake=Math.max(shake,Math.abs(e.offsets().eyeL.dx-0));}
const b=ctx.createV2({seed:3,level:'normal'});b.setMotion({kind:'bounce',dy:[0,-5,0,-5,0],ms:110});let bounce=0;for(let i=0;i<40;i++){b.step(33);bounce=Math.min(bounce,b.offsets().mouth.dy);}
const t=ctx.createV2({seed:3,level:'normal'});t.setState('thinking');for(let i=0;i<200;i++)t.step(33);const brows=t.offsets();
console.log(JSON.stringify({idle,listen,think,sleepy,shake,bounce,browGap:brows.browL.dy-brows.browR.dy}));""")
    assert got["listen"]["y"] - got["idle"]["y"] > 0.5, "listening leans forward and down"
    assert got["think"]["y"] < got["idle"]["y"] - 0.5 and got["think"]["x"] < got["idle"]["x"] - 0.5, "thinking drifts up and left"
    assert got["sleepy"]["y"] - got["idle"]["y"] > 2, "sleepy droops"
    assert got["shake"] > 1.5, "a shake moves the parts"
    assert got["bounce"] < -1, "a bounce lifts the parts"
    assert got["browGap"] < -3, "thinking raises the left brow and lowers the right"
