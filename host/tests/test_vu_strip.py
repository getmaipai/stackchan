"""Status strip and lab health route behavior."""
from __future__ import annotations

import importlib.util
import json
import os
import shutil
import socket
import subprocess
import sys
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
VU = ROOT / "scripts" / "virtual-unit"
SPEC = importlib.util.spec_from_file_location("vu_strip_view", VU / "view.py")
VIEW = importlib.util.module_from_spec(SPEC)
sys.modules[SPEC.name] = VIEW
SPEC.loader.exec_module(VIEW)


class LabHandler(BaseHTTPRequestHandler):
    status_code = 200
    seen_authorization = ""

    def log_message(self, *_args):
        pass

    def do_GET(self):
        type(self).seen_authorization = self.headers.get("Authorization", "")
        body = json.dumps({"running": True, "connected": True, "device_id": "virtual-test"}).encode()
        self.send_response(type(self).status_code)
        self.send_header("Content-Type", "application/json")
        self.end_headers()
        self.wfile.write(body)


def request_health(monkeypatch, host):
    monkeypatch.setenv("MAIPAI_LAB_HOST", host)
    server = ThreadingHTTPServer(("127.0.0.1", 0), VIEW.Handler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        import urllib.request
        with urllib.request.urlopen(f"http://127.0.0.1:{server.server_port}/lab-health", timeout=3) as response:
            return json.load(response)
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=2)


def test_lab_health_running_dev_off_down_and_token_hidden(monkeypatch):
    upstream = ThreadingHTTPServer(("127.0.0.1", 0), LabHandler)
    thread = threading.Thread(target=upstream.serve_forever, daemon=True)
    thread.start()
    monkeypatch.setenv("MAIPAI_LAB_TOKEN", "marker-secret-token")
    try:
        host = f"http://127.0.0.1:{upstream.server_port}"
        LabHandler.status_code = 200
        running = request_health(monkeypatch, host)
        assert LabHandler.seen_authorization == "Bearer marker-secret-token"
        assert running["lab"] == "running"
        assert running["bridge"] == {"running": True, "connected": True, "device_id": "virtual-test"}
        LabHandler.status_code = 404
        off = request_health(monkeypatch, host)
        assert off["lab"] == "running" and off["bridge"] is None
        assert off["detail"] == "The lab host answers but the dev voice bridge is off. Start it with MAIPAI_DEV_VIRTUAL=1."
        down = request_health(monkeypatch, "http://127.0.0.1:1")
        assert down["lab"] == "not running" and down["bridge"] is None
        assert "http://127.0.0.1:1/api/stackchan/dev/virtual/unit/status" in down["detail"]
        assert "marker-secret-token" not in json.dumps([running, off, down])
    finally:
        upstream.shutdown()
        upstream.server_close()
        thread.join(timeout=2)


NODE_RETRY_TEST = r'''const fs=require('fs'),vm=require('vm'),assert=require('assert');
const source=fs.readFileSync(process.argv[1],'utf8');
async function make({failures=0,autostart=true}={}){
 const timers=[],els={},messages=[];let starts=0;
 class El{constructor(){this.style={};this._text='';this.innerHTML='';this.disabled=false;this.value='0';}set textContent(value){this._text=String(value);messages.push(this._text);}get textContent(){return this._text;} }
 const root={set innerHTML(s){for(const m of s.matchAll(/id="([^"]+)"/g))els[m[1]]=new El();},querySelector(s){return els[s.slice(1)];}};
 class AC{constructor(){this.destination={};this.currentTime=0;}async resume(){}async close(){}}
 class ES{close(){}}
 const fetch=async(url,init={})=>{if(init.method==='POST'&&url.endsWith('/start')){starts++;if(starts<=failures)return{ok:false,status:400,text:async()=>'{"text":"The lab bridge refused the session. Check the lab host."}'};}return{ok:true,status:200,text:async()=>'{"ok":true}'};};
 const context={console,Math,Date,Float32Array,Int16Array,ArrayBuffer,DataView,Uint8Array,atob,btoa,Blob,URL:{createObjectURL(){return'blob:test';},revokeObjectURL(){}},setTimeout:(fn,ms)=>{timers.push({fn,ms});return timers.length;},clearTimeout(){},window:{EventSource:ES,AudioContext:AC,faceBlinksItself:false,addEventListener(){}},navigator:{mediaDevices:{}},document:{hidden:false,addEventListener(){}},fetch};
 vm.runInNewContext(source+';globalThis.initTalk=initTalk;',context);
 const talk=context.initTalk(root,{fetch,EventSource:ES,AudioContext:AC,autostart});
 const flush=async()=>{for(let i=0;i<50;i++)await Promise.resolve();};
 const fire=async ms=>{const index=timers.findIndex(t=>t.ms===ms);assert(index>=0,'missing '+ms+'ms timer');const [t]=timers.splice(index,1);t.fn();await flush();};
 return{talk,els,timers,fire,flush,messages,get starts(){return starts;}};
}
(async()=>{
 const success=await make({failures:1});await success.fire(300);await success.flush();assert.equal(success.starts,1);assert.equal(success.timers.some(t=>t.ms===1500),true);await success.fire(1500);assert.equal(success.starts,2);assert.equal(success.talk.active,true);assert(!success.timers.some(t=>[3000,4500,6000].includes(t.ms)));
 const stopped=await make({failures:9});await stopped.fire(300);await stopped.flush();assert.equal(stopped.starts,1);await stopped.els.tsession.onclick();await stopped.fire(1500);assert.equal(stopped.starts,1);assert.equal(stopped.talk.active,false);
 const exhausted=await make({failures:9});await exhausted.fire(300);await exhausted.flush();for(const wait of [1500,3000,4500,6000]){assert.equal(exhausted.timers.some(t=>t.ms===wait),true);await exhausted.fire(wait);}assert.equal(exhausted.starts,5);for(let n=1;n<=5;n++)assert(exhausted.messages.includes('Starting the voice session (attempt '+n+' of 5)...'));assert.equal(exhausted.els.tmsg.textContent,'The lab bridge refused the session. Check the lab host. Press Start session to try again.');
 const manual=await make({failures:9,autostart:false});await manual.els.tsession.onclick();await manual.flush();assert.equal(manual.starts,1);assert.equal(manual.timers.filter(t=>[1500,3000,4500,6000].includes(t.ms)).length,0);
 console.log('node retry checks passed');
})().catch(e=>{console.error(e);process.exit(1);});'''


def test_talk_autostart_retries_with_cancellation_and_manual_once():
    node = shutil.which("node")
    if not node:
        import pytest
        pytest.skip("node is not installed")
    done = subprocess.run([node, "-e", NODE_RETRY_TEST, str(VU / "talk.js")], cwd=ROOT, capture_output=True, text=True, timeout=10)
    assert done.returncode == 0, done.stderr
    assert "node retry checks passed" in done.stdout
