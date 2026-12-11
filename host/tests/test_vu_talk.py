"""Live playground Talk proxy, offline bridge, and browser behavior."""
import base64
import importlib.util
import json
import os
import shutil
import socket
import subprocess
import sys
import time
import urllib.error
import urllib.request
from http.server import ThreadingHTTPServer
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
VU = ROOT / "scripts" / "virtual-unit"
VIEW_SPEC = importlib.util.spec_from_file_location("vu_talk_view", VU / "view.py")
VIEW = importlib.util.module_from_spec(VIEW_SPEC)
sys.modules[VIEW_SPEC.name] = VIEW
VIEW_SPEC.loader.exec_module(VIEW)


def free_port():
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


def start_process(args, env=None):
    proc = subprocess.Popen(args, cwd=ROOT, env=env, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    line = proc.stdout.readline().strip()
    assert line, f"The server did not start: {proc.stderr.read()}"
    return proc, line


def start_handler(host):
    server = ThreadingHTTPServer(("127.0.0.1", 0), VIEW.Handler)
    thread = __import__("threading").Thread(target=server.serve_forever, daemon=True)
    thread.start()
    return server, thread, f"http://127.0.0.1:{server.server_port}"


def read_events(response, stop_type="turn_done"):
    events, data = [], []
    deadline = time.time() + 5
    while time.time() < deadline:
        line = response.readline().decode().strip()
        if line.startswith("data: "):
            data.append(line[6:])
        elif line == "" and data:
            event = json.loads("".join(data))
            events.append(event)
            data = []
            if event.get("type") == stop_type:
                return events
    raise AssertionError("The event stream did not deliver turn_done within five seconds")


def test_proxy_forwards_start_and_streams_events(monkeypatch):
    fake_port = free_port()
    env = os.environ.copy()
    env["MAIPAI_LAB_HOST"] = f"http://127.0.0.1:{fake_port}"
    monkeypatch.setenv("MAIPAI_LAB_HOST", env["MAIPAI_LAB_HOST"])
    fake, _ = start_process([sys.executable, str(VU / "fake_bridge.py"), "--port", str(fake_port)], env)
    view, thread, base = start_handler(env["MAIPAI_LAB_HOST"])
    try:
        req = urllib.request.Request(base + "/bridge/unit/start", data=b"{}", headers={"Content-Type": "application/json"}, method="POST")
        with urllib.request.urlopen(req, timeout=3) as response:
            assert json.load(response)["ok"]
        stream = urllib.request.urlopen(base + "/bridge/unit/events", timeout=3)
        wake = urllib.request.Request(base + "/bridge/unit/wake", data=b"{}", headers={"Content-Type": "application/json"}, method="POST")
        with urllib.request.urlopen(wake, timeout=3) as response:
            assert json.load(response)["ok"]
        events = read_events(stream)
        stream.close()
        assert [event["type"] for event in events] == ["state", "caption", "state", "expression", "state", "tts_audio", "tts_audio", "tts_stop", "turn_done"]
        assert any(e.get("type") == "tts_audio" and len(base64.b64decode(e["pcm_b64"])) == 4800 for e in events)
        assert next(e for e in events if e["type"] == "turn_done")["ms"] == 300
    finally:
        view.shutdown(); view.server_close(); thread.join(timeout=2)
        fake.terminate(); fake.wait(timeout=5)


def test_proxy_rejects_unknown_routes_and_reports_unavailable_host(monkeypatch):
    monkeypatch.setenv("MAIPAI_LAB_HOST", "http://127.0.0.1:1")
    view, thread, base = start_handler("http://127.0.0.1:1")
    try:
        with pytest.raises(urllib.error.HTTPError) as unknown:
            urllib.request.urlopen(base + "/bridge/other/path", timeout=3)
        assert unknown.value.code == 404
        assert unknown.value.read().decode() == "The bridge only forwards unit/start, unit/stop, unit/uplink, unit/wake and unit/events."
        req = urllib.request.Request(base + "/bridge/unit/start", data=b"{}", method="POST")
        with pytest.raises(urllib.error.HTTPError) as down:
            urllib.request.urlopen(req, timeout=3)
        assert down.value.code == 502
        body = down.value.read().decode()
        assert "The lab host did not answer on http://127.0.0.1:1." in body
        assert "Start it with MAIPAI_DEV_VIRTUAL=1 and try again." in body
    finally:
        view.shutdown(); view.server_close(); thread.join(timeout=2)


NODE_TEST = r'''const fs=require('fs'),vm=require('vm'),assert=require('assert');
const els={};
class El {constructor(id){this.id=id;this.style={};this.value='0';this.textContent='';this.innerHTML='';this.disabled=false;this.scrollHeight=0;this.scrollTop=0;this.listeners={};} addEventListener(k,f){this.listeners[k]=f;}}
const root={set innerHTML(s){for(const m of s.matchAll(/id="([^"]+)"/g))els[m[1]]=new El(m[1]);},querySelector(sel){return els[sel.slice(1)];}};
const calls=[],poses=[],posts=[],sources=[];let micTrackStopped=0,processor;
class AC {constructor(){this.sampleRate=48000;this.currentTime=4;this.destination={};this.audioWorklet=null;} async resume(){} createMediaStreamSource(){return {connect(){},disconnect(){}};} createScriptProcessor(){processor={connect(){},disconnect(){},onaudioprocess:null};return processor;} createBuffer(c,n,rate){return {duration:n/rate,copyToChannel(){}};} createBufferSource(){const s={connect(){},start(t){this.at=t;},stop(){this.stopped=true;},disconnect(){}};sources.push(s);return s;} async close(){}}
class ES {constructor(url){this.url=url;ES.last=this;}close(){this.closed=true;}}
const fetcher=async (url,init={})=>{if(init.method==='POST'){posts.push({url,body:JSON.parse(init.body||'{}')});return {ok:true,status:200,text:async()=>'{"ok":true}'};}return {ok:true,status:200,text:async()=>'{"ok":true}'};};
const context={console,Math,Date,Float32Array,Int16Array,ArrayBuffer,DataView,Uint8Array,atob,btoa,setTimeout,clearTimeout,URL:{createObjectURL(){return 'blob:test';},revokeObjectURL(){}},Blob,AudioWorkletNode:undefined,window:{EventSource:ES,AudioContext:AC,faceBlinksItself:false,setFacePose:p=>poses.push(p),addEventListener(){}},navigator:{mediaDevices:{getUserMedia:async()=>({getTracks:()=>[{stop(){micTrackStopped++;}}]})}},document:{hidden:false,addEventListener(){}},fetch:fetcher};
vm.runInNewContext(fs.readFileSync(process.argv[1],'utf8')+';globalThis.initTalk=initTalk;',context);
(async()=>{const talk=context.initTalk(root,{fetch:fetcher,EventSource:ES,AudioContext:AC,mediaDevices:context.navigator.mediaDevices,call:(...a)=>calls.push(a)});assert.equal(talk.micOpen,false);await els.tsession.onclick();await new Promise(r=>setTimeout(r,0));assert.equal(talk.active,true);assert.equal(posts[0].url,'/bridge/unit/start');
await els.tmic.onclick();assert.equal(talk.micOpen,true);assert.equal(els.tlive.style.display,'inline-block');processor.onaudioprocess({inputBuffer:{getChannelData:()=>new Float32Array(4800).fill(.25)}});await new Promise(r=>setTimeout(r,0));const chunk=posts.find(x=>x.url.endsWith('/uplink'));assert(chunk&&chunk.body.final===false);const bytes=Buffer.from(chunk.body.pcm_b64,'base64');assert.equal(bytes.length,3200);assert.equal(bytes.readInt16LE(0),8192);assert.equal(posts.filter(x=>x.url.endsWith('/uplink'))[0].body.pcm_b64,chunk.body.pcm_b64);
await els.tmic.onclick();await new Promise(r=>setTimeout(r,0));assert.equal(talk.micOpen,false);assert.equal(posts.filter(x=>x.url.endsWith('/uplink')).at(-1).body.final,true);
for(const [state,pose] of [['idle','neutral'],['listening','listening'],['thinking','thinking'],['speaking','speaking']]){ES.last.onmessage({data:JSON.stringify({type:'state',state})});assert.equal(poses.at(-1),pose);}ES.last.onmessage({data:JSON.stringify({type:'expression',name:'happy'})});assert.equal(poses.at(-1),'happy');ES.last.onmessage({data:JSON.stringify({type:'privacy',vision_off:true,mute:true,quiet:true})});assert.equal(poses.at(-1),'quiet');ES.last.onmessage({data:JSON.stringify({type:'privacy',vision_off:true,mute:true,quiet:false})});assert.equal(poses.at(-1),'muted');ES.last.onmessage({data:JSON.stringify({type:'privacy',vision_off:true,mute:false,quiet:false})});assert.equal(poses.at(-1),'camera_off');
const pcm=Buffer.alloc(320);for(let i=0;i<160;i++)pcm.writeInt16LE(6000,i*2);ES.last.onmessage({data:JSON.stringify({type:'tts_audio',pcm_b64:pcm.toString('base64'),rate:16000})});assert.equal(sources.at(-1).at,4.05);assert.equal(els.tspkl.style.width,'18.310546875%');ES.last.onmessage({data:JSON.stringify({type:'tts_stop'})});assert.equal(sources.at(-1).stopped,true);
await els.tmic.onclick();assert.equal(talk.micOpen,true);await els.tsession.onclick();assert.equal(micTrackStopped,2);assert.equal(talk.active,false);assert(posts.some(x=>x.url.endsWith('/stop')));console.log('node talk checks passed');})().catch(e=>{console.error(e);process.exit(1);});'''


def test_talk_browser_behavior_with_node_stubs(tmp_path):
    node = shutil.which("node")
    if not node:
        pytest.skip("node is not installed")
    done = subprocess.run([node, "-e", NODE_TEST, str(VU / "talk.js")], cwd=ROOT, capture_output=True, text=True, timeout=10)
    assert done.returncode == 0, done.stderr
    assert "node talk checks passed" in done.stdout
