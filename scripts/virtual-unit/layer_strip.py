#!/usr/bin/env python3
"""Before and after strip for the V2 face animation: docs/dev/face-v2.html.

For Atlas and Big eyes, three rows of twelve pictures taken every 400 ms of the same scripted sequence (idle, listening, thinking, speaking with
mouth levels): row 1 a still face, row 2 the whole picture sliding (the version 1 motion), row 3 V2, where each part moves on its own. The page is
one file: the part pictures are cut from the firmware parts core and embedded, a few lines of script put them together.

  python3 scripts/virtual-unit/layer_strip.py          writes docs/dev/face-v2.html
Needs node (runs face_v2.js and face_motion.js) and the parts core renderer; prints one line and exits 2 when either is missing.
"""
import base64
import json
import pathlib
import shutil
import subprocess
import sys

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import face_kit_render as R  # noqa: E402

ROOT = HERE.parents[1]
OUT = ROOT / "docs" / "dev" / "face-v2.html"
FACES = [("atlas", "Atlas"), ("bigeyes", "Big eyes")]
SAMPLES = 12
STEP_MS = 400
SCRIPT = ["idle"] * 5 + ["listening"] * 2 + ["thinking"] * 2 + ["speaking"] * 3
MOUTH = {9: 3, 10: 1, 11: 4}   # sample index -> mouth level while speaking
STATE_FRAME = {"idle": "neutral", "listening": "listening", "thinking": "thinking", "speaking": "speaking"}
LEVEL_POSE = [0, 12, 6, 13, 14]


def node_offsets(node, face):
    prog = r"""
const fs=require('fs'),vm=require('vm');const ctx={};vm.createContext(ctx);
vm.runInContext(fs.readFileSync(process.argv[1],'utf8')+';'+fs.readFileSync(process.argv[2],'utf8')+';',ctx);
const script=JSON.parse(process.argv[3]),mouth=JSON.parse(process.argv[4]),step=Number(process.argv[5]);
const spec=Object.assign({},ctx.V2_SPEC,JSON.parse(fs.readFileSync(process.argv[6],'utf8')));const e=ctx.createV2({seed:11,level:'normal',spec:spec}),m=ctx.createFaceMotion({seed:11,level:'normal'});e.setFace(process.argv[7]);
const rows=[];let t=0;
for(let i=0;i<script.length;i++){
  e.setState(script[i]);if(mouth[i]!==undefined)e.setMouthLevel(mouth[i]);
  for(let k=0;k<step/33;k++){e.step(33);t+=33;}
  const mm=m.offset(t,{state:script[i],level:mouth[i]||0});
  rows.push({state:script[i],level:mouth[i]||0,v2:e.offsets(),drift:{dx:mm.dx,dy:mm.dy}});
}
console.log(JSON.stringify(rows));"""
    res = subprocess.run([node, "-e", prog, str(HERE / "face_v2.js"), str(HERE / "face_motion.js"), json.dumps(SCRIPT), json.dumps(MOUTH), str(STEP_MS), str(ROOT / "docs/design/kit-animation-spec.json"), face],
                         capture_output=True, text=True, timeout=60)
    if res.returncode != 0:
        raise RuntimeError(res.stderr.strip()[-300:])
    return json.loads(res.stdout.strip().splitlines()[-1])


def main():
    node = shutil.which("node")
    if not node:
        print("Node is not installed: install it (brew install node) and run this again.")
        return 2
    try:
        exe = R.build(ROOT / ".runs" / "face-v2-strip")
    except SystemExit as err:
        print("The parts core renderer cannot be built (%s): set MAIPAI_PARTS_CORE as the playground page says." % str(err).splitlines()[0])
        return 2
    data = json.loads((R.KIT / "recipes.json").read_text())
    pack = R.KIT / "kit.mpk2"
    faces = []
    for name, title in FACES:
        rows = node_offsets(node, name)
        rec = next(r for key in ("recipes", "friends", "calm") for r in data[key] if r["name"] == name)
        tmp = ROOT / ".runs" / "face-v2-strip" / "t.ppm"
        images, samples = {}, []
        for i, row in enumerate(rows):
            poses = list(data["frames"][STATE_FRAME[row["state"]]]["poses"])
            if row["state"] == "speaking":
                poses[2] = LEVEL_POSE[row["level"]]
            other = poses[3]
            needed = {"bg": (0, other), "top": (other, other), "eyeL": (poses[0], other), "eyeR": (poses[0], other), "glasses": (other, other), "browL": (poses[1], other),
                      "browR": (poses[1], other), "mouth": (poses[2], other), "props": (poses[13], other)}
            keys = {}
            for layer, (pose, oth) in needed.items():
                k = "%s:%d:%d" % (layer, pose, oth)
                if k not in images:
                    png, box = R.layer_image(exe, pack, rec, data["palettes"], data["frames"], layer, pose, oth, tmp)
                    images[k] = {"src": "data:image/png;base64," + base64.b64encode(png).decode(), "box": list(box)}
                keys[layer] = k
            samples.append({"state": row["state"], "level": row["level"], "keys": keys, "v2": row["v2"], "drift": row["drift"]})
        faces.append({"name": name, "title": title, "images": images, "samples": samples})
    page = PAGE.replace("__DATA__", json.dumps({"faces": faces, "stepMs": STEP_MS}))
    OUT.write_text(page)
    print("wrote %s (%d bytes)" % (OUT.relative_to(ROOT), len(page)))
    return 0


PAGE = """<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Face animation V2, before and after</title>
<style>body{font:14px/1.45 system-ui,sans-serif;margin:24px auto;max-width:1180px;padding:0 16px;color:#1d2330;background:#f4f1ea}
h1{font-size:22px}h2{font-size:17px;margin:28px 0 4px}p{margin:4px 0 10px;max-width:760px}.row{display:flex;flex-wrap:wrap;gap:6px;margin:6px 0 14px}
figure{margin:0}canvas{width:150px;height:112px;border-radius:6px;background:#111;display:block}figcaption{font-size:11px;color:#59606e;max-width:150px}
.label{font-weight:600;margin:10px 0 2px}table{border-collapse:collapse;font-size:12px}td,th{border:1px solid #cfc9bc;padding:2px 8px;text-align:right}th{text-align:left}</style></head><body>
<h1>Face animation V2, before and after</h1>
<p>Twelve pictures every 400 ms of one scripted sequence: idle, listening, thinking, then speaking. Row 1 is a still face. Row 2 is the earlier motion, the whole picture sliding as one piece. Row 3 is V2: the eyes, brows and mouth each move on their own spring, the eyes glance and blink, the brows and mouth follow a little later, and the background stays still.</p>
<div id="root"></div>
<script>
const D=__DATA__;
function img(src){return new Promise(r=>{const i=new Image();i.onload=()=>r(i);i.src=src;});}
const ORDER=['top','eyeL','eyeR','glasses','browL','browR','mouth','props'];
async function build(){
  const root=document.getElementById('root');
  for(const f of D.faces){
    const h=document.createElement('h2');h.textContent=f.title;root.appendChild(h);
    const pics={};for(const k in f.images)pics[k]=await img(f.images[k].src);
    for(const [mode,label] of [['still','Row 1: still'],['drift','Row 2: the whole picture slides'],['v2','Row 3: V2, each part on its own spring']]){
      const l=document.createElement('div');l.className='label';l.textContent=label;root.appendChild(l);
      const row=document.createElement('div');row.className='row';root.appendChild(row);
      f.samples.forEach((s,i)=>{
        const fig=document.createElement('figure'),c=document.createElement('canvas');c.width=320;c.height=240;const x=c.getContext('2d');
        const bgk=s.keys.bg,bg=pics[bgk];
        let sx=0,sy=0;if(mode==='drift'){sx=s.drift.dx;sy=s.drift.dy;}
        x.fillStyle='#000';x.fillRect(0,0,320,240);
        x.save();x.translate(sx,sy);x.drawImage(bg,0,0);
        for(const n of ORDER){const k=s.keys[n],im=pics[k],b=f.images[k].box;if(!b[2])continue;
          let dx=0,dy=0,scx=1,scy=1,rot=0,al=1;if(mode==='v2'&&s.v2[n]){const o=s.v2[n];dx=o.dx;dy=o.dy;scx=o.sx;scy=o.sy;rot=o.rot||0;al=o.alpha===undefined?1:o.alpha;}
          const cx=b[0]+b[2]/2,cy=n==='top'?b[1]+b[3]:b[1]+b[3]/2;x.save();x.globalAlpha=al;x.translate(cx+dx,cy+dy);if(rot)x.rotate(rot*Math.PI/180);x.scale(scx,scy);x.translate(-cx,-cy);x.drawImage(im,0,0);x.restore();}
        x.restore();
        const cap=document.createElement('figcaption');cap.textContent=(i*D.stepMs/1000).toFixed(1)+' s '+s.state+(s.state==='speaking'?' mouth '+s.level:'');
        fig.appendChild(c);fig.appendChild(cap);row.appendChild(fig);
      });
    }
    const t=document.createElement('table');t.innerHTML='<tr><th>Time</th><th>State</th><th>Left eye dx, dy, height</th><th>Left brow dx, dy</th><th>Mouth dx, dy</th></tr>'+f.samples.map((s,i)=>'<tr><th>'+(i*D.stepMs/1000).toFixed(1)+' s</th><td>'+s.state+'</td><td>'+s.v2.eyeL.dx+', '+s.v2.eyeL.dy+', '+s.v2.eyeL.sy+'</td><td>'+s.v2.browL.dx+', '+s.v2.browL.dy+'</td><td>'+s.v2.mouth.dx+', '+s.v2.mouth.dy+'</td></tr>').join('');
    root.appendChild(t);
  }
}
build();
</script></body></html>"""


if __name__ == "__main__":
    sys.exit(main())
