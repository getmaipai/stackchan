"""Compare and Sheet review views in the playground Faces tab."""
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
VU = ROOT / "scripts/virtual-unit"


def test_review_script_is_wired_and_gated():
    html = (VU / "view.html").read_text()
    assert 'id="face-review"' in html and "/face_review.js" in html and "initFaceReview" in html
    assert '"/face_review.js"' in (VU / "view.py").read_text()
    assert '"/face_review.js"' in (VU / "remote_gate.py").read_text()


def test_review_script_limits_requests_and_stays_same_origin():
    js = (VU / "face_review.js").read_text()
    assert "S.inflight<6" in js
    assert "/kitface.png?recipe=" in js
    assert not re.search(r"https?://", js)
    assert chr(0x2013 + 1) not in js


def test_review_script_has_keyboard_stepping_and_copy_link():
    js = (VU / "face_review.js").read_text()
    assert "rv-copy" in js
    assert "ArrowRight" in js
    assert "navigator.clipboard" in js


def test_review_script_runs_against_a_stub_dom():
    import shutil
    import subprocess
    import pytest
    node = shutil.which("node")
    if not node:
        pytest.skip("node is not installed; the Compare and Sheet check needs it")
    script = r'''
const fs=require("fs");
function El(tag){this.tag=tag;this.children=[];this.attrs={};this.listeners={};this.className="";this.classList={remove:()=>{}};this._t="";}
El.prototype={appendChild(c){this.children.push(c);return c;},setAttribute(k,v){this.attrs[k]=v;},getAttribute(k){return this.attrs[k];},addEventListener(){},set textContent(v){this._t=v;},get textContent(){return this._t;},set innerHTML(v){this.children=[];},get innerHTML(){return "";}};
const imgs=[];
const doc={createElement(t){const e=new El(t);if(t==="img")imgs.push(e);return e;},addEventListener(){}};
const root={};
new Function("window","document",fs.readFileSync(process.argv[1],"utf8")).call(root,root);
const data={groups:[{name:"Characters",items:[{name:"atlas-L1",title:"Atlas"},{name:"bruno-L1",title:"Bruno"}]}],emotions:{joy:{palette_variant:"warm"},neutral:{base:true}},emotion_aliases:{}};
const mount=new El("div");
const api=root.initFaceReview(mount,{document:doc,fetch:()=>Promise.resolve({json:()=>Promise.resolve(data)})});
setTimeout(()=>{api.set("sheet");const first=imgs.filter(i=>i.src);
 console.log(JSON.stringify({faces:api.state.faces.length,mode:api.state.mode,inflight:api.state.inflight,loaded:first.length,src:first[0]&&first[0].src}));},20);
'''
    out = subprocess.run([node, "-e", script, str(VU / "face_review.js")], capture_output=True, text=True, timeout=30)
    assert out.returncode == 0, out.stderr
    import json
    got = json.loads(out.stdout.strip().splitlines()[-1])
    assert got["faces"] == 2 and got["mode"] == "sheet" and got["inflight"] <= 6
    assert got["src"].startswith("/kitface.png?recipe=atlas-L1&pose=neutral")
