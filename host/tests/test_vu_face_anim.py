"""The Animations card and the drivers that make the playground unit's face act like the robot's (Talk events, audio level, idle)."""
import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
VU = ROOT / "scripts/virtual-unit"


def test_animation_card_is_wired_gated_and_hooked_into_talk():
    html = (VU / "view.html").read_text()
    assert 'id="face-anim"' in html and "/face_anim.js" in html and "initFaceAnimations" in html
    assert '"/face_anim.js"' in (VU / "view.py").read_text() and '"/face_anim.js"' in (VU / "remote_gate.py").read_text()
    talk = (VU / "talk.js").read_text()
    for hook in ("FACE_ANIM.setState", "FACE_ANIM.emotionCue", "FACE_ANIM.speakLevels", "FACE_ANIM.speakEndSoon"):
        assert hook in talk, hook
    js = (VU / "face_anim.js").read_text()
    assert not re.search(r"https?://", js) and chr(0x2013 + 1) not in js


def test_animation_behavior_with_fake_timers():
    node = shutil.which("node")
    if not node:
        pytest.skip("node is not installed")
    script = r'''
const fs=require("fs");
function El(t){this.tag=t;this.children=[];this.attrs={};this.className="";this.textContent="";}
El.prototype={appendChild(c){this.children.push(c);return c;},setAttribute(k,v){this.attrs[k]=v;},querySelector(){return null;},set innerHTML(v){this.children=[];},get innerHTML(){return "";}};
const doc={createElement:t=>new El(t)};
const timers=[];let now=0,id=0;
const setT=(f,ms)=>{timers.push({id:++id,f,at:now+ms});return id;};
const clrT=i=>{const k=timers.findIndex(t=>t.id===i);if(k>=0)timers.splice(k,1);};
function run(to){for(;;){let bi=-1;for(let i=0;i<timers.length;i++)if(timers[i].at<=to&&(bi<0||timers[i].at<timers[bi].at))bi=i;if(bi<0)break;const t=timers.splice(bi,1)[0];now=Math.max(now,t.at);t.f();}now=to;}
const calls=[];
const picker={ensureKit(){calls.push("ensure");},blink(){calls.push("blink");},mouth(l){calls.push("mouth"+l);},choose(i,p){calls.push("choose:"+p);},emotion(n){calls.push("emotion:"+n);},
  state:{own:false,item:"atlas-L1",emotions:{angry:{},sleepy:{}},aliases:{}}};
const root={};
new Function("window",fs.readFileSync(process.argv[1],"utf8")).call(root,root);
let r=[0.5,0.1];const rand=()=>r.length?r.shift():0.5;
const api=root.initFaceAnimations(new El("div"),{document:doc,picker:()=>picker,setTimeout:setT,clearTimeout:clrT,random:rand});
const out={};
// audio level mapping
const quiet=new Float32Array(1280).fill(0.005),loud=new Float32Array(1280).fill(0.5);
out.quiet=api.levelsFromSamples(quiet,16000)[0];out.loud=api.levelsFromSamples(loud,16000)[0];out.steps=api.levelsFromSamples(new Float32Array(16000),16000).length;
// speaking follows the levels then returns to neutral
calls.length=0;api.speakLevels([0,4,2],0);run(400);
out.speak=calls.filter(c=>c.startsWith("mouth")).join(",");out.endNeutral=calls.includes("choose:neutral");
// chunks that arrive in a burst all play, in order, and the end waits for the last one
calls.length=0;const t1=now;api.speakLevels([1],0,60);api.speakLevels([3],60,60);api.speakLevels([2],120,60);run(t1+130);
out.burst=calls.filter(c=>c.startsWith("mouth")).join(",");out.burstEnded=calls.includes("choose:neutral");run(t1+400);out.burstEnded2=calls.includes("choose:neutral");
// playback going quiet between chunks does not end the speech if the next chunk shows up
calls.length=0;const g0=now;api.speakLevels([3],0,60);run(g0+70);api.speakEndSoon();run(g0+200);api.speakLevels([2],0,60);run(g0+700);
out.gap=calls.filter(c=>c.startsWith("mouth")).join(",");
// a state that arrives while the reply is still playing waits for the end
calls.length=0;const w0=now;api.speakLevels([2,2],0,60);api.setState("thinking");run(w0+60);out.midState=calls.includes("choose:thinking");run(w0+500);out.afterState=calls.includes("choose:thinking");
// emotion cue returns to neutral after the timeout
calls.length=0;const e0=now;out.known=api.emotionCue("angry",1000);out.unknown=api.emotionCue("nonesuch",1000);run(e0+900);out.before=calls.includes("choose:neutral");run(e0+1500);out.after=calls.includes("choose:neutral");
// blink interval in range and idle rest
out.blinkRange=[api.nextBlinkMs(()=>0),api.nextBlinkMs(()=>0.999)];
calls.length=0;out.sleepy=api.emotionCue("sleepy",500);run(now+100);out.sleepy=out.sleepy&&calls.includes("emotion:sleepy");
// own face is never hijacked by the idle or blink loops
run(now+1000);picker.state.own=true;calls.length=0;const s0=now;api.start();run(s0+70000);out.ownCalls=calls.length;
console.log(JSON.stringify(out));
'''
    res = subprocess.run([node, "-e", script, str(VU / "face_anim.js")], capture_output=True, text=True, timeout=30)
    assert res.returncode == 0, res.stderr
    got = json.loads(res.stdout.strip().splitlines()[-1])
    assert got["quiet"] == 0 and got["loud"] == 4 and got["steps"] == 13
    assert got["speak"] == "mouth0,mouth4,mouth2" and got["endNeutral"] is True
    assert got["burst"] == "mouth1,mouth3,mouth2" and got["burstEnded"] is False and got["burstEnded2"] is True
    assert got["gap"] == "mouth3,mouth2"
    assert got["midState"] is False and got["afterState"] is True
    assert got["known"] is True and got["unknown"] is False and got["before"] is False and got["after"] is True
    assert 2500 <= got["blinkRange"][0] and got["blinkRange"][1] <= 6000
    assert got["sleepy"] is True and got["ownCalls"] == 0
