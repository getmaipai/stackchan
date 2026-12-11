"""Tab behavior and same-origin previews drawn by the firmware face parts core."""
import importlib.util
import json
import os
import re
import shutil
import socket
import subprocess
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
VU = ROOT / "scripts/virtual-unit"
KIT = ROOT / "host/tests/golden/face-kit"
RENDER_SPEC = importlib.util.spec_from_file_location("face_kit_render", VU / "face_kit_render.py")
RENDER = importlib.util.module_from_spec(RENDER_SPEC)
RENDER_SPEC.loader.exec_module(RENDER)


@pytest.fixture(scope="module")
def base_url():
    spec = importlib.util.spec_from_file_location("vu_view_face_tests", VU / "view.py")
    view = importlib.util.module_from_spec(spec)
    sys.path.insert(0, str(VU))
    spec.loader.exec_module(view)
    server = view.ThreadingHTTPServer(("127.0.0.1", 0), view.Handler)
    import threading
    worker = threading.Thread(target=server.serve_forever, daemon=True)
    worker.start()
    try:
        yield f"http://127.0.0.1:{server.server_port}"
    finally:
        server.shutdown()
        worker.join(timeout=5)
        server.server_close()


def get(base, path):
    return urllib.request.urlopen(base + path, timeout=30).read()


def test_faces_json_groups_poses_and_recipe_shapes(base_url):
    data = json.loads(get(base_url, "/faces"))
    assert [g["name"] for g in data["groups"]] == ["Characters", "Levels", "Calm faces", "Objects", "Samples"]
    assert len(data["poses"]) == 12 and data["anim"]
    assert set(data["frames"]) == {p["name"] for p in data["poses"]}
    for group in data["groups"]:
        for item in group["items"]:
            assert len(item["ids"]) == 14
            assert item["palette"] in json.loads((KIT / "recipes.json").read_text())["palettes"]


def test_unknown_recipe_sentence_does_not_need_compiler(base_url):
    with pytest.raises(urllib.error.HTTPError) as err:
        get(base_url, "/kitface.png?recipe=missing")
    assert err.value.code == 400
    assert err.value.read().decode() == "Unknown recipe 'missing'. Open /faces for the names."


def test_face_kit_renderer_poses_and_animation(base_url):
    if not shutil.which("cc"):
        pytest.skip("cc is unavailable")
    try:
        RENDER.header_text()
    except SystemExit:
        pytest.skip("firmware parts core header is unavailable")
    imgs = []
    for pose in range(12):
        image = get(base_url, f"/kitface.png?recipe=atlas-L1&pose={pose}")
        assert image[:8] == b"\x89PNG\r\n\x1a\n"
        assert int.from_bytes(image[16:20], "big") == 320
        assert int.from_bytes(image[20:24], "big") == 240
        imgs.append(image)
    assert imgs[0] != imgs[1]
    image = get(base_url, "/kitface.png?recipe=atlas-L1&poses=" + ",".join(map(str, [0] * 14)))
    assert image.startswith(b"\x89PNG\r\n\x1a\n")


def test_tabs_and_existing_page_ids():
    page = (VU / "view.html").read_text()
    names = ["robot", "faces", "voice", "games", "scenarios", "utilization", "faults", "systems"]
    for name in names:
        assert re.search(r'<button[^>]+role="tab"[^>]+id="tab-' + name + r'"[^>]+aria-controls="panel-' + name + r'"', page)
        assert re.search(r'<div[^>]+role="tabpanel"[^>]+id="panel-' + name + r'"[^>]+aria-labelledby="tab-' + name + r'"', page)
    ids = re.findall(r'\bid="([^"]+)"', page)
    assert len(ids) == len(set(ids))
    inline = page.split("<script>", 1)[1].split("</script>", 1)[0]
    refs = set(re.findall(r"\$\('([^']+)'\)", inline))
    assert refs <= set(ids)
    assert page.count('<div id="face-picker"></div>') == 1
    assert page.count('src="/face_picker.js"') == 1


def test_tabs_node_behavior():
    node = shutil.which("node")
    if not node:
        pytest.skip("node is unavailable")
    source = r'''const fs=require('fs'),vm=require('vm'),assert=require('assert');
const keys=['robot','faces','voice','games','scenarios','utilization','faults'];
class El{constructor(id){this.id=id;this.dataset={tab:id.replace('tab-','')};this.attrs={};this.handlers={};this.children=[];this.value='';this.tagName=id==='tab-select'?'SELECT':'BUTTON';this.style={};this.classList={toggle(){}};}setAttribute(k,v){this.attrs[k]=v;}addEventListener(k,f){this.handlers[k]=f;}appendChild(x){this.children.push(x);}focus(){doc.activeElement=this;}dispatch(k,e={}){this.handlers[k]&&this.handlers[k]({...e,key:e.key||'',target:this,preventDefault(){}});}}
const els={};keys.forEach(k=>{els['tab-'+k]=new El('tab-'+k);els['panel-'+k]=new El('panel-'+k)});els['tab-select']=new El('tab-select');
const doc={activeElement:{tagName:'BODY'},getElementById:id=>els[id],createElement:()=>new El('option'),addEventListener(k,f){this.handlers=this.handlers||{};this.handlers[k]=f;}};
const mem={'vu-tab':'faults'};const win={location:{hash:'#faces'},history:{replaceState(_a,_b,h){win.location.hash=h;}},sessionStorage:{getItem:k=>mem[k]||null,setItem:(k,v)=>mem[k]=v},addEventListener(k,f){this.handlers=this.handlers||{};this.handlers[k]=f;}};
vm.runInNewContext(fs.readFileSync(process.argv[1],'utf8'),{window:win,globalThis:win});win.initTabs(doc,win);assert.equal(win.location.hash,'#faces');assert.equal(els['tab-faces'].attrs['aria-selected'],'true');
els['tab-robot'].dispatch('click');assert.equal(win.location.hash,'#robot');assert.equal(mem['vu-tab'],'robot');win.location.hash='#voice';win.handlers.hashchange();assert.equal(els['tab-voice'].attrs['aria-selected'],'true');
els['tab-voice'].focus();els['tab-voice'].dispatch('keydown',{key:'ArrowRight'});assert.equal(els['tab-games'].attrs['aria-selected'],'true');assert.equal(doc.activeElement,els['tab-games']);
const keyHandler=doc.handlers.keydown;doc.activeElement={tagName:'BODY'};keyHandler({key:'7',target:doc.activeElement,preventDefault(){}});assert.equal(els['tab-faults'].attrs['aria-selected'],'true');const before=win.location.hash;for(const tagName of ['INPUT','TEXTAREA','SELECT']){doc.activeElement={tagName};keyHandler({key:'1',target:doc.activeElement,preventDefault(){}});assert.equal(win.location.hash,before);}
els['tab-select'].value='scenarios';els['tab-select'].dispatch('change');assert.equal(els['panel-scenarios'].hidden,false);assert.equal(win.location.hash,'#scenarios');
assert.match(fs.readFileSync(process.argv[2],'utf8'),/@media \(max-width:699px\)/);assert.match(fs.readFileSync(process.argv[2],'utf8'),/id="tab-select"/);'''
    subprocess.run([node, "-e", source, str(VU / "tabs.js"), str(VU / "view.html")], cwd=ROOT, check=True)


def test_face_picker_node_behavior():
    node = shutil.which("node")
    if not node:
        pytest.skip("node is unavailable")
    source = r'''const fs=require('fs'),vm=require('vm'),assert=require('assert');
class El{constructor(id){this.id=id;this.children=[];this.handlers={};this.style={};this.dataset={};this.value='';this.checked=false;this.textContent='';this.firstElementChild={style:{}};}set innerHTML(_v){this.children=[];}get innerHTML(){return '';}appendChild(x){this.children.push(x);}addEventListener(k,f){this.handlers[k]=f;}dispatch(k,e={}){(this.onchange||this.handlers[k])&& (this.onchange||this.handlers[k])({...e,target:this});}}
class Mount{constructor(){this.map={};}set innerHTML(html){for(const id of html.matchAll(/id="([^"]+)"/g))this.map[id[1]]=new El(id[1]);}querySelector(s){return this.map[s.slice(1)];}}
const timers=[],urls=[],groups=[{name:'Characters',items:[{name:'atlas-L1',title:'Atlas',ids:Array(14).fill(0),palette:'teal'}]},{name:'Calm faces',items:[{name:'stock',title:'Stock',ids:Array(14).fill(0),palette:'teal'}]}];
let random=[.1,.9,.9,.9,.9];const sandbox={window:{},globalThis:null,document:{createElement:tag=>new El(tag)},sessionStorage:{getItem:()=>null,setItem(){}},Math:Object.create(Math)};sandbox.globalThis=sandbox.window;sandbox.window.setTimeout=(fn,ms)=>{timers.push(fn);return timers.length;};sandbox.window.clearTimeout=()=>{};sandbox.setTimeout=(fn,ms)=>{timers.push(fn);return timers.length;};sandbox.clearTimeout=()=>{};sandbox.Math.random=()=>random.shift()||.9;
vm.runInNewContext(fs.readFileSync(process.argv[1],'utf8'),sandbox);const mount=new Mount(),api=sandbox.window.initFacePicker(mount,{fetch:async url=>({json:async()=>groups}),setScreenSource:url=>urls.push(url)});
(async()=>{await new Promise(resolve=>setImmediate(resolve));mount.querySelector('#fp-group').value='Characters';mount.querySelector('#fp-group').onchange({target:mount.querySelector('#fp-group')});mount.querySelector('#fp-face').value='atlas-L1';mount.querySelector('#fp-face').onchange({target:mount.querySelector('#fp-face')});assert(urls.at(-1).includes('/kitface.png?recipe=atlas-L1&pose=neutral'));
urls.length=0;mount.querySelector('#fp-blink').onclick();for(let i=0;i<4;i++)timers.shift()();assert.equal(urls.length,5);assert.deepEqual(urls.map(x=>decodeURIComponent(x.split('poses=')[1])).map(x=>{const a=x.split(',').map(Number);return a[0];}),[0,12,5,12,0]);
urls.length=0;random=[.1,.9,.9,.9,.9];mount.querySelector('#fp-speak').checked=true;mount.querySelector('#fp-speak').onchange({target:mount.querySelector('#fp-speak')});for(let i=0;i<4;i++)timers.shift()();assert.equal(urls.length,5);assert.deepEqual(urls.map(x=>Number(decodeURIComponent(x.split('poses=')[1]).split(',')[2])),[0,12,6,13,14]);
mount.querySelector('#fp-own').onclick();assert.equal(urls.at(-1),null);})().catch(e=>{console.error(e);process.exitCode=1});'''
    subprocess.run([node, "-e", source, str(VU / "face_picker.js")], cwd=ROOT, check=True)


def test_play_all_node_behavior():
    node = shutil.which("node")
    if not node:
        pytest.skip("node is unavailable")
    source = r'''const fs=require('fs'),vm=require('vm'),assert=require('assert');
class El{constructor(id){this.id=id;this.children=[];this.style={};this.firstElementChild={style:{}};this.dataset={};this.value='';this.checked=false;this.textContent='';this.classList={add(){},remove(){},toggle(){}};}
 set innerHTML(v){this.children=[];}get innerHTML(){return '';}appendChild(c){this.children.push(c);return c;}addEventListener(){}querySelectorAll(){return [];}setAttribute(){}}
class Mount{constructor(){this.map={};}set innerHTML(html){for(const m of html.matchAll(/id="([^"]+)"[^>]*>([^<]*)/g))this.map[m[1]]=Object.assign(new El(m[1]),{textContent:m[2]});}querySelector(s){return this.map[s.slice(1)];}}
const timers=[],urls=[];let clock=0,now=0;
const emotions={angry:{anim:null,palette_variant:null},sad:{anim:null,palette_variant:null},laughing:{anim:null,palette_variant:null}};
const groups=[{name:'Characters',items:[{name:'atlas-L1',title:'Atlas',ids:Array(14).fill(0),palette:'teal'}]}];
const fakeTimeout=(f,ms)=>{timers.push({id:++clock,f,at:now+(Number(ms)||0)});return clock;};const fakeClearTimeout=(id)=>{const i=timers.findIndex(t=>t.id===id);if(i>=0)timers.splice(i,1);};
const nextTimer=()=>{let bi=0;for(let i=1;i<timers.length;i++)if(timers[i].at<timers[bi].at)bi=i;const t=timers.splice(bi,1)[0];now=Math.max(now,t.at);t.f();};
const random=[.1,.9];const fakeMath=Object.create(Math);fakeMath.random=()=>random.shift()||.9;
const sandbox={window:{},globalThis:null,document:{createElement:t=>new El(t)},sessionStorage:{getItem:()=>null,setItem(){}},setTimeout:fakeTimeout,clearTimeout:fakeClearTimeout,Math:fakeMath};
sandbox.globalThis=sandbox;sandbox.window.setTimeout=sandbox.setTimeout;sandbox.window.clearTimeout=sandbox.clearTimeout;
vm.runInNewContext(fs.readFileSync(process.argv[1],'utf8'),sandbox);
const mount=new Mount();
const api=sandbox.window.initFacePicker(mount,{fetch:async()=>({json:async()=>({groups,emotions,emotion_aliases:{},poses:[],frames:{}})}),setScreenSource:u=>{urls.push(u);return Promise.resolve(true);}});
(async()=>{await new Promise(r=>setImmediate(r));
 assert.ok(mount.map['fp-playall'],'play all button is in the row');assert.equal(mount.map['fp-playall'].textContent,'Play all');
 urls.length=0;api.choose('atlas-L1','neutral');await new Promise(r=>setImmediate(r));assert.equal(api.state.own,false);
 const token=u=>{const m=u.match(/[?&](?:pose|emotion)=([^&]+)/);return m?decodeURIComponent(m[1]):'poses';};
 const click=()=>mount.map['fp-playall'].onclick({target:mount.map['fp-playall']});
 urls.length=0;click();assert.equal(mount.map['fp-playall'].textContent,'Stop');
 for(let i=0;i<4;i++)nextTimer();assert.equal(urls.length,5,'blink plays its five eye frames');
 const eyes=urls.map(u=>Number(decodeURIComponent(u.split('poses=')[1]).split(',')[0]));assert.deepEqual(eyes,[0,12,5,12,0]);
 urls.length=0;let guard=0;while(timers.length&&guard++<80)nextTimer();
 const steps=urls.map(token);
 const expected=['happy','thinking','surprised','angry','sad','laughing','sleepy','poses','neutral'];
 assert.ok(steps.every(s=>expected.includes(s)),'only expected steps appear, got '+JSON.stringify(steps));
 let ei=0;for(const s of steps){if(s===expected[ei])ei++;}
 assert.equal(ei,expected.length,'steps run in the listed order, got '+JSON.stringify(steps));
 const speaking=urls.filter(u=>/poses=/.test(u))[0];assert.ok(speaking&&speaking.indexOf('poses=')>0,'speaking animates the mouth position row');
 assert.equal(mount.map['fp-playall'].textContent,'Play all','label returns to Play all');assert.equal(mount.map['fp-status'].textContent.indexOf('Kit face'),0);
 assert.ok(Object.prototype.hasOwnProperty.call(api,'playAll'),'playAll is exported');
 urls.length=0;timers.length=0;click();assert.equal(mount.map['fp-playall'].textContent,'Stop');
 assert.equal(mount.map['fp-status'].textContent,'Playing: blink');
 const before=urls.length;click();assert.equal(mount.map['fp-playall'].textContent,'Play all');
 const b2=urls.length;while(timers.length&&guard++<100)nextTimer();
 assert.equal(urls.length,b2,'Stop cancels: no later step fires');assert.ok(urls.slice(before).every(u=>/poses=/.test(u)),'after Stop only the in-flight blink frames remain');})().catch(e=>{console.error(e);process.exitCode=1});'''
    subprocess.run([node, "-e", source, str(VU / "face_picker.js")], cwd=ROOT, check=True)


def test_emotion_row_node_behavior():
    node = shutil.which("node")
    if not node:
        pytest.skip("node is unavailable")
    source = r'''const fs=require('fs'),vm=require('vm'),assert=require('assert');
class El{constructor(id){this.id=id;this.children=[];this.style={};this.dataset={};this.value='';this.checked=false;this.textContent='';this.classList={add(){},remove(){},toggle(){}};}
 set innerHTML(v){this.children=[];}get innerHTML(){return '';}appendChild(c){this.children.push(c);return c;}addEventListener(){}querySelectorAll(){return [];}setAttribute(){}}
class Mount{constructor(){this.map={};}set innerHTML(html){for(const m of html.matchAll(/id="([^"]+)"/g))this.map[m[1]]=new El(m[1]);}querySelector(s){return this.map[s.slice(1)];}}
const timers=[],urls=[];
const emotions={neutral:{eyes:0,brows:0,mouth:0,props:0,cheeks:0,anim:null,palette_variant:null},
 angry:{eyes:13,brows:6,mouth:15,props:7,cheeks:0,anim:{kind:'shake',dx:[-4,4,-3,3,0],ms:55},palette_variant:'angry'},
 crying:{eyes:14,brows:7,mouth:15,props:8,cheeks:0,anim:{kind:'tear',frames:['crying','crying_tear1','crying_tear2','crying_tear3'],ms:250},palette_variant:null},
 crying_tear1:{eyes:14,brows:7,mouth:15,props:13,cheeks:0,helper:true},
 laughing:{eyes:1,brows:1,mouth:13,props:0,cheeks:0,anim:{kind:'bounce',dy:[0,-5,0],ms:110},palette_variant:null}};
const groups=[{name:'Characters',items:[{name:'atlas-L1',title:'Atlas',ids:Array(14).fill(0),palette:'teal'}]}];
const sandbox={window:{},globalThis:null,document:{createElement:t=>new El(t)},sessionStorage:{getItem:()=>null,setItem(){}},setTimeout:(f)=>{timers.push(f);return timers.length;},clearTimeout(){},Math};
sandbox.globalThis=sandbox;sandbox.window.setTimeout=sandbox.setTimeout;sandbox.window.clearTimeout=sandbox.clearTimeout;
vm.runInNewContext(fs.readFileSync(process.argv[1],'utf8'),sandbox);
const mount=new Mount();
const api=sandbox.window.initFacePicker(mount,{fetch:async()=>({json:async()=>({groups,emotions,emotion_aliases:{love:'loving'},poses:[],frames:{}})}),setScreenSource:u=>{urls.push(u);return Promise.resolve(true);}});
(async()=>{await new Promise(r=>setImmediate(r));
 const names=mount.map['fp-emotions'].children.map(b=>b.dataset.value);
 assert.ok(names.includes('angry')&&names.includes('crying')&&!names.includes('crying_tear1'),'helper frames are not buttons');
 api.state.item='atlas-L1';
 urls.length=0;mount.map['fp-emotions'].children.find(b=>b.dataset.value==='angry').onclick();
 assert.ok(/emotion=angry/.test(urls[0])&&/variant=angry/.test(urls[0]),urls[0]);
 let guard=0;while(timers.length&&guard++<20){timers.shift()();}
 const dxs=urls.filter(u=>/dx=/.test(u)).map(u=>Number(u.match(/dx=(-?\d+)/)[1]));
 assert.deepEqual(dxs,[-4,4,-3,3],'shake emits the table dx steps (the 0 step is the plain picture)');
 urls.length=0;timers.length=0;mount.map['fp-emotions'].children.find(b=>b.dataset.value==='crying').onclick();
 for(let i=0;i<4;i++){if(timers.length)timers.shift()();}
 const frames=urls.map(u=>u.match(/emotion=([a-z_0-9]+)/)[1]);
 assert.deepEqual(frames.slice(1,5),['crying','crying_tear1','crying_tear2','crying_tear3']);
 urls.length=0;timers.length=0;mount.map['fp-emotions'].children.find(b=>b.dataset.value==='crying').onclick();api.choose('atlas-L1','happy');
 const before=urls.length;while(timers.length){timers.shift()();}
 assert.ok(urls.slice(before).every(u=>!/crying_tear/.test(u)),'choosing another pose cancels the tear loop');
})().catch(e=>{console.error(e);process.exitCode=1});'''
    subprocess.run([node, "-e", source, str(VU / "face_picker.js")], cwd=ROOT, check=True)
