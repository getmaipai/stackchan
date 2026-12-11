#!/usr/bin/env python3
"""A live page of the V2 face animation for the owner: docs/dev/face-v2-live.html.

Atlas, Big eyes and Iris, each cycling through three emotions (happy, angry, surprised) with the V2 engine running in the page: the part pictures are
cut from the firmware parts core and embedded, face_v2.js and the spec numbers are embedded too, so the file opens by itself with no server.

  python3 scripts/virtual-unit/layer_live.py
"""
import base64
import json
import pathlib
import sys

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import face_kit_render as R  # noqa: E402

ROOT = HERE.parents[1]
OUT = ROOT / "docs" / "dev" / "face-v2-live.html"
FACES = [("atlas", "Atlas"), ("bigeyes", "Big eyes"), ("iris", "Iris")]
EMOTIONS = ["happy", "angry", "surprised"]


def main():
    try:
        exe = R.build(ROOT / ".runs" / "face-v2-live")
    except SystemExit as err:
        print("The parts core renderer cannot be built (%s): set MAIPAI_PARTS_CORE as the playground page says." % str(err).splitlines()[0])
        return 2
    data = json.loads((R.KIT / "recipes.json").read_text())
    pack = R.KIT / "kit.mpk2"
    tmp = ROOT / ".runs" / "face-v2-live" / "t.ppm"
    faces = []
    for name, title in FACES:
        rec = next(r for key in ("recipes", "friends", "calm") for r in data[key] if r["name"] == name)
        images, scenes = {}, []
        sets = [("neutral", list(data["frames"]["neutral"]["poses"]), "")]
        for emo in EMOTIONS:
            poses, _ = R.emotion_poses(data, emo)
            entry = data["emotions"].get(data["emotion_aliases"].get(emo, emo), {})
            sets.append((emo, list(poses), entry.get("palette_variant") or ""))
        for label, poses, variant in sets:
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
            scenes.append({"label": label, "keys": keys})
        faces.append({"name": name, "title": title, "images": images, "scenes": scenes})
    spec = json.loads((ROOT / "docs/design/kit-animation-spec.json").read_text())
    engine = (HERE / "face_v2.js").read_text()
    page = PAGE.replace("__ENGINE__", engine).replace("__SPEC__", json.dumps(spec)).replace("__DATA__", json.dumps({"faces": faces}))
    OUT.write_text(page)
    print("wrote %s (%d bytes)" % (OUT.relative_to(ROOT), len(page)))
    return 0


PAGE = """<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Face animation V2, live</title>
<style>body{font:14px/1.45 system-ui,sans-serif;margin:24px auto;max-width:1100px;padding:0 16px;color:#1d2330;background:#f4f1ea}
h1{font-size:22px}p{max-width:720px}.grid{display:flex;flex-wrap:wrap;gap:18px}figure{margin:0}canvas{width:320px;height:240px;border-radius:10px;background:#111;display:block}
figcaption{font-size:13px;margin-top:4px}button{font:inherit;padding:4px 12px;margin:0 8px 12px 0}</style></head><body>
<h1>Face animation V2, live</h1>
<p>Each face runs the V2 animation in this page: the eyes, brows and mouth each move on their own spring, the eyes glance and blink, and the face changes emotion every four seconds (happy, angry, surprised). Nothing here is recorded: it is the real animation code.</p>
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
    const e=createV2({seed:7+f.name.length,level:'normal',spec:SPEC});e.setFace(f.name);
    let scene=0,t0=0,last=performance.now();
    function frame(now){
      requestAnimationFrame(frame);if(paused){last=now;return;}
      const dt=Math.min(100,now-last);last=now;e.setLevel(low?'low':'normal');
      if(now-t0>4000){t0=now;scene=(scene+1)%f.scenes.length;e.setState(f.scenes[scene].label==='neutral'?'idle':'idle');
        e.setShake(0,0);}
      e.step(dt);
      const s=f.scenes[scene],o=e.offsets();
      x.clearRect(0,0,320,240);x.globalAlpha=1;x.drawImage(pics[s.keys.bg],0,0);
      for(const n of ORDER){const k=s.keys[n],im=pics[k],b=f.images[k].box;if(!b[2])continue;const p=o[n]||{dx:0,dy:0,sx:1,sy:1,rot:0,alpha:1};
        const cx=b[0]+b[2]/2,cy=n==='top'?b[1]+b[3]:b[1]+b[3]/2;x.save();x.globalAlpha=p.alpha;x.translate(cx+p.dx,cy+p.dy);if(p.rot)x.rotate(p.rot*Math.PI/180);x.scale(p.sx,p.sy);x.translate(-cx,-cy);x.drawImage(im,0,0);x.restore();}
      cap.textContent=f.title+': '+s.label;
    }
    requestAnimationFrame(frame);
  }
})();
</script></body></html>"""


if __name__ == "__main__":
    sys.exit(main())
