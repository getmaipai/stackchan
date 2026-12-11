"""Whole-face motion model and virtual-unit wiring checks."""
import json
import pathlib
import re
import shutil
import subprocess

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[2]
VU = ROOT / "scripts" / "virtual-unit"


def run_motion(source):
    node = shutil.which("node")
    if not node:
        pytest.skip("node is unavailable")
    script = r'''const fs=require('fs'),vm=require('vm'),assert=require('assert'),file=process.argv[1],module={exports:{}};const box={module,exports:module.exports,globalThis:null};box.globalThis=box;vm.runInNewContext(fs.readFileSync(file,'utf8'),box,{filename:file});const {createMotion}=module.exports;''' + source
    return subprocess.run([node, "-e", script, str(VU / "face_motion.js")], cwd=ROOT, capture_output=True, text=True, timeout=30)


def test_off_low_and_deterministic_motion():
    result = run_motion(r'''
const off=createMotion({seed:12,level:'off'});for(let t=0;t<60000;t+=125){const o=off.offset(t,{state:'idle'});assert.equal(o.dx,0);assert.equal(o.dy,0);}
const a=createMotion({seed:17,level:'normal'}),b=createMotion({seed:17,level:'normal'}),low=createMotion({seed:17,level:'low'});let normal=0,half=0,range=Infinity,lo=Infinity,hi=-Infinity;
for(let t=0;t<60000;t+=125){const x=a.offset(t,{state:'idle'}),y=b.offset(t,{state:'idle'}),z=low.offset(t,{state:'idle'});assert.deepEqual(x,y);normal=Math.max(normal,Math.abs(x.dx),Math.abs(x.dy));half=Math.max(half,Math.abs(z.dx),Math.abs(z.dy));lo=Math.min(lo,x.dx);hi=Math.max(hi,x.dx);}
assert.ok(Math.abs(half-normal/2)<=1,'low amplitude should be half of normal');assert.ok(hi-lo>=3,'idle drift moves at least 3 px across x');''');
    assert result.returncode == 0, result.stderr


def test_motion_bounds_and_step_size():
    result = run_motion(r'''
const states=['idle','listening','thinking','speaking','sleepy'];for(const state of states){const m=createMotion({seed:991,level:'normal'}),steps=[];let prev=null;for(let t=0;t<=120000;t+=125){const o=m.offset(t,{state,level:t%5});assert.ok(Math.abs(o.dx)<=9&&Math.abs(o.dy)<=8,JSON.stringify({state,t,o}));if(prev)steps.push({t,d:Math.max(Math.abs(o.dx-prev.dx),Math.abs(o.dy-prev.dy))});prev=o;}const starts=m.glanceStarts();for(const p of steps){const inGlance=starts.some(start=>p.t>=start&&p.t<=start+800);if(!inGlance)assert.ok(p.d<=3,state+' has a step of '+p.d+' at '+p.t);}}
const m=createMotion({seed:8});for(let t=0;t<=120000;t+=125)m.offset(t,{state:'idle'});const starts=m.glanceStarts();assert.ok(starts.length>10);for(let i=1;i<starts.length;i++)assert.ok(starts[i]-starts[i-1]>=4000&&starts[i]-starts[i-1]<=9000);''');
    assert result.returncode == 0, result.stderr


def test_breathing_and_state_targets():
    result = run_motion(r'''
const quiet={drift:false,glances:false};const breath=createMotion({seed:1,components:{...quiet,state:false}});const values=[0,1000,2000,3000,4000].map(t=>breath.offset(t,{state:'idle'}).dy);assert.deepEqual(values,[0,2,0,-1,0]);
const stateOnly={drift:false,glances:false,breathing:false};const listening=createMotion({seed:2,components:stateOnly});listening.offset(0,{state:'idle'});listening.offset(0,{state:'listening'});const l=listening.offset(300,{state:'listening'});assert.ok(Math.abs(l.dx+2)<=1&&Math.abs(l.dy-3)<=1,JSON.stringify(l));
const thinking=createMotion({seed:2,components:stateOnly});thinking.offset(0,{state:'idle'});thinking.offset(0,{state:'thinking'});const th=thinking.offset(600,{state:'thinking'});assert.ok(Math.abs(th.dx+5)<=1&&Math.abs(th.dy+4)<=1,JSON.stringify(th));
const sleepy=createMotion({seed:2,components:stateOnly});sleepy.offset(0,{state:'idle'});sleepy.offset(0,{state:'sleepy'});const sl=sleepy.offset(4000,{state:'sleepy'});assert.ok(Math.abs(sl.dy-6)<=1,JSON.stringify(sl));''');
    assert result.returncode == 0, result.stderr


def test_motion_page_wiring_and_picker_urls():
    html = (VU / "view.html").read_text()
    picker = (VU / "face_picker.js").read_text()
    view = (VU / "view.py").read_text()
    gate = (VU / "remote_gate.py").read_text()
    assert re.search(r'<select id="motion-level">.*?<option value="off">.*?<option value="low">.*?<option value="normal">', html, re.S)
    assert 'src="/face_motion.js"' in html and '"/face_motion.js"' in view and '"/face_motion.js"' in gate
    assert "localStorage.setItem('vu-face-motion'" in html and "motion.setLevel" in html
    assert "function bareUrl(url)" in picker and "setInterval(motionTick,125)" in picker
    node = shutil.which("node")
    if not node:
        pytest.skip("node is unavailable")
    source = r'''const fs=require('fs'),vm=require('vm'),assert=require('assert'),calls=[];class El{constructor(){this.children=[];this.style={};this.firstElementChild={style:{}};this.dataset={};this.value='';this.checked=false;}set innerHTML(v){this.children=[];}get innerHTML(){return '';}appendChild(x){this.children.push(x);}addEventListener(){}querySelectorAll(){return [];}setAttribute(){}}
class Mount{set innerHTML(v){this.map={};for(const x of v.matchAll(/id="([^"]+)"/g))this.map[x[1]]=new El();}querySelector(s){return this.map[s.slice(1)];}}
const root={createFaceMotion:()=>({offset:()=>({dx:2,dy:-1}),setLevel(){}}),setTimeout(){return 1;},clearTimeout(){},document:{createElement:()=>new El()},setInterval(){}};root.window=root;root.globalThis=root;const box={window:root,globalThis:root,document:root.document,sessionStorage:{getItem:()=>null,setItem(){}},setTimeout(){return 1;},clearTimeout(){},setInterval(){},fetch(){}};vm.runInNewContext(fs.readFileSync(process.argv[1],'utf8'),box);const api=root.initFacePicker(new Mount(),{fetch:async()=>({json:async()=>({groups:[]})}),setScreenSource:u=>{calls.push(u);return Promise.resolve(true);}});api.setImg('/kitface.png?recipe=atlas&pose=neutral&dx=9&dy=-8');assert.equal(calls[0],'/kitface.png?recipe=atlas&pose=neutral&dx=2&dy=-1');'''
    subprocess.run([node, "-e", source, str(VU / "face_picker.js")], cwd=ROOT, check=True)
