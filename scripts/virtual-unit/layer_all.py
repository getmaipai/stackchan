#!/usr/bin/env python3
"""The owner review page for the V2 face animation: docs/dev/face-v2-all.html.

All 15 faces, each cycling through its states (idle, listening, thinking, speaking with the five mouth levels, sleepy, muted, quiet) and emotions
(happy, angry with its shake, sad, surprised, crying with tears, laughing with its bounce) on the real V2 engine. The part pictures are cut from the
firmware parts core and embedded, so the file opens by itself with no server.

  python3 scripts/virtual-unit/layer_all.py
"""
import base64
import json
import pathlib
import sys

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import face_kit_render as R  # noqa: E402

ROOT = HERE.parents[1]
OUT = ROOT / "docs" / "dev" / "face-v2-all.html"
FACES = ["atlas", "bruno", "clover", "cosmo", "daisy", "ember", "robo", "iris", "glow", "bigeyes", "hose", "stock", "simple", "pixelbot", "eyesonly"]
FRAME_SCENES = [("idle", "neutral", "idle"), ("listening", "listening", "listening"), ("thinking", "thinking", "thinking"), ("sleepy", "sleepy", "sleepy"),
                ("muted", "muted", "muted"), ("quiet", "quiet", "quiet")]
EMOTION_SCENES = ["happy", "angry", "sad", "surprised", "crying", "laughing"]
EMOTION_STATE = {"surprised": "surprised", "sleepy": "sleepy"}
LEVEL_POSES = [0, 12, 6, 13, 14]
SPEAK_CYCLE = [0, 3, 1, 4, 2, 3, 0, 4, 1, 2]


def layer_keys(exe, pack, rec, data, poses, variant, images, tmp):
    other = poses[3]
    needed = {"bg": (0, other), "top": (other, other), "eyeL": (poses[0], other), "eyeR": (poses[0], other), "glasses": (other, other),
              "browL": (poses[1], other), "browR": (poses[1], other), "mouth": (poses[2], other), "props": (poses[13], other)}
    pals = R.variant_palettes(data, rec["palette"], variant) if variant else data["palettes"]
    keys = {}
    for layer, (pose, oth) in needed.items():
        k = "%s:%s:%d:%d" % (variant or "-", layer, pose, oth)
        if k not in images:
            png, box = R.layer_image(exe, pack, rec, pals, data["frames"], layer, pose, oth, tmp, variant)
            images[k] = {"src": "data:image/png;base64," + base64.b64encode(png).decode(), "box": list(box)}
        keys[layer] = k
    return keys


def main():
    try:
        exe = R.build(ROOT / ".runs" / "face-v2-all")
    except SystemExit as err:
        print("The parts core renderer cannot be built (%s): set MAIPAI_PARTS_CORE as the playground page says." % str(err).splitlines()[0])
        return 2
    data = json.loads((R.KIT / "recipes.json").read_text())
    pack = R.KIT / "kit.mpk2"
    tmp = ROOT / ".runs" / "face-v2-all" / "t.ppm"
    faces = []
    for name in FACES:
        rec = next(r for key in ("recipes", "friends", "calm") for r in data[key] if r["name"] == name)
        images, scenes = {}, []
        for label, frame, state in FRAME_SCENES:
            poses = list(data["frames"][frame]["poses"])
            scenes.append({"label": label, "state": state, "sets": [layer_keys(exe, pack, rec, data, poses, "", images, tmp)], "ms": 3000})
        speak = list(data["frames"]["speaking"]["poses"])
        sets = []
        for lv in range(5):
            poses = list(speak)
            poses[2] = LEVEL_POSES[lv]
            sets.append(layer_keys(exe, pack, rec, data, poses, "", images, tmp))
        scenes.append({"label": "speaking", "state": "speaking", "sets": sets, "cycle": SPEAK_CYCLE, "step_ms": 130, "ms": 3500})
        for emo in EMOTION_SCENES:
            target = data["emotion_aliases"].get(emo, emo)
            entry = data["emotions"].get(target, {})
            variant = entry.get("palette_variant") or ""
            anim = entry.get("anim") or {}
            names = anim.get("frames") if anim.get("kind") == "tear" else [emo]
            sets = []
            for nm in names:
                poses, _ = R.emotion_poses(data, nm)
                sets.append(layer_keys(exe, pack, rec, data, list(poses), variant, images, tmp))
            scene = {"label": emo, "state": EMOTION_STATE.get(emo, "idle"), "sets": sets, "ms": 3500}
            if anim.get("kind") == "tear":
                scene["step_ms"] = anim.get("ms", 250)
                scene["cycle"] = list(range(len(sets)))
            if anim.get("kind") in ("shake", "bounce"):
                scene["motion"] = anim
            scenes.append(scene)
        faces.append({"name": name, "images": images, "scenes": scenes})
    spec = json.loads((ROOT / "docs/design/kit-animation-spec.json").read_text())
    engine = (HERE / "face_v2.js").read_text()
    page = PAGE.replace("__ENGINE__", engine).replace("__SPEC__", json.dumps(spec)).replace("__DATA__", json.dumps({"faces": faces}, separators=(",", ":")))
    OUT.write_text(page)
    print("wrote %s (%d bytes)" % (OUT.relative_to(ROOT), len(page)))
    return 0


PAGE = """<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Face animation V2, all faces</title>
<style>body{font:14px/1.45 system-ui,sans-serif;margin:24px auto;max-width:1240px;padding:0 16px;color:#1d2330;background:#f4f1ea}
h1{font-size:22px}p{max-width:760px}.grid{display:flex;flex-wrap:wrap;gap:16px}figure{margin:0;width:230px}canvas{width:230px;height:172px;border-radius:8px;background:#111;display:block}
figcaption{font-size:12px;margin-top:3px}button{font:inherit;padding:4px 12px;margin:0 8px 12px 0}</style></head><body>
<h1>Face animation V2, all 15 faces</h1>
<p>Each face runs the V2 animation in this page and cycles through its states and emotions: idle, listening, thinking, sleepy, muted, quiet, speaking (the five mouth levels), then happy, angry (with its shake), sad, surprised, crying (with tears) and laughing (with its bounce). The eyes, brows and mouth move on their own springs; hair, ears and glows have their own small idle life. It is the real animation code, not a recording.</p>
<div><button id="pause">Pause</button><label><input type="checkbox" id="calm"> Low motion</label></div>
<div class="grid" id="grid"></div>
<script>__ENGINE__</script>
<script>
const SPEC=Object.assign({},window.V2_SPEC,__SPEC__),D=__DATA__;
function img(src){return new Promise(r=>{const i=new Image();i.onload=()=>r(i);i.src=src;});}
const ORDER=['top','eyeL','eyeR','glasses','browL','browR','mouth','props'];
let paused=false,low=false;
document.getElementById('pause').onclick=e=>{paused=!paused;e.target.textContent=paused?'Play':'Pause';};
document.getElementById('calm').onchange=e=>{low=e.target.checked;};
(async function(){
  const grid=document.getElementById('grid');
  for(const f of D.faces){
    const pics={};for(const k in f.images)pics[k]=await img(f.images[k].src);
    const fig=document.createElement('figure'),c=document.createElement('canvas');c.width=320;c.height=240;const x=c.getContext('2d');
    const cap=document.createElement('figcaption');fig.appendChild(c);fig.appendChild(cap);grid.appendChild(fig);
    const e=createV2({seed:7+f.name.length*13,level:'normal',spec:SPEC});e.setFace(f.name);
    let scene=0,t0=performance.now(),last=t0;
    function enter(){const s=f.scenes[scene];e.setState(s.state);e.setMotion(s.motion||null);e.setShake(0,0);}
    enter();
    function frame(now){
      requestAnimationFrame(frame);if(paused){last=now;t0+=0;return;}
      const dt=Math.min(100,now-last);last=now;e.setLevel(low?'low':'normal');
      let s=f.scenes[scene];if(now-t0>s.ms){t0=now;scene=(scene+1)%f.scenes.length;s=f.scenes[scene];enter();}
      let set=s.sets[0];
      if(s.cycle){const i=Math.floor((now-t0)/s.step_ms)%s.cycle.length;set=s.sets[s.cycle[i]];if(s.label==='speaking')e.setMouthLevel(s.cycle[i]);}
      e.step(dt);
      const o=e.offsets();
      x.clearRect(0,0,320,240);x.globalAlpha=1;x.drawImage(pics[set.bg],0,0);
      for(const n of ORDER){const k=set[n],im=pics[k],b=f.images[k].box;if(!b[2])continue;const p=o[n]||{dx:0,dy:0,sx:1,sy:1,rot:0,alpha:1};
        const cx=b[0]+b[2]/2,cy=n==='top'?b[1]+b[3]:b[1]+b[3]/2;x.save();x.globalAlpha=p.alpha;x.translate(cx+p.dx,cy+p.dy);if(p.rot)x.rotate(p.rot*Math.PI/180);x.scale(p.sx,p.sy);x.translate(-cx,-cy);x.drawImage(im,0,0);x.restore();}
      cap.textContent=f.name+': '+s.label;
    }
    requestAnimationFrame(frame);
  }
})();
</script></body></html>"""


if __name__ == "__main__":
    sys.exit(main())
