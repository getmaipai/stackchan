#!/usr/bin/env python3
"""Build docs/dev/face-kit-studio.html: one self-contained page to look at the face kit.

The page reads the real pack bytes (host/tests/golden/face-kit/kit.mpk2, embedded), draws every layer in the
firmware's order from the shapes the pack holds (not from the drawing code), and offers a recipe picker, a part
picker per shelf, locks, a shuffle button with a short seed, recall and undo. The rules and the shuffle are the
JavaScript port in scripts/face-kit-studio.js of scripts/face-kit-art.py; host/tests/test_face_kit_studio.py
compares them. No network, no firmware, no robot.

  python3 scripts/face-kit-studio.py          write the page
  python3 scripts/face-kit-studio.py --check  fail when the page differs
"""
import base64
import importlib.util
import json
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
OUT = ROOT / "docs" / "dev" / "face-kit-studio.html"
KIT = ROOT / "host" / "tests" / "golden" / "face-kit"
_spec = importlib.util.spec_from_file_location("face_kit_art", ROOT / "scripts" / "face-kit-art.py")
K = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(K)


def data():
    rec = json.loads((KIT / "recipes.json").read_text())
    # Picker entries come from the regenerated level-0 through level-3 ladder.
    ladder = [entry for entry in rec["ladder"] if entry["name"].rsplit("-L", 1)[-1] in ("0", "1", "2", "3")]
    pals = {n: dict({s: p[s] for s in rec["slots"]}, head=p["head"]) for n, p in K.PAL.items()}
    return {
        "shelves": K.SHELVES,
        "hues": {n: p["hue"] for n, p in K.PAL.items()},
        "forbidden": sorted(K.FORBIDDEN_HEADS),
        "shuffle_palettes": K.SHUFFLE_PALETTES,
        "contrast_rules": [list(c) for c in K.CONTRAST_RULES],
        "palettes": pals,
        "palettes565": rec["palettes"],
        "recipes": rec["recipes"],
        "friends": rec.get("friends", []),
        "calm": rec["calm"],
        "ladder": ladder,
        "states": rec["states"],
    }


CSS = """
:root{--bg:#fff;--fg:#1a1a1f;--mut:#555a66;--card:#f1f2f5;--line:#d4d6dd;--acc:#2a6cd6;--bad:#b3261e}
@media (prefers-color-scheme:dark){:root:not([data-theme=light]){--bg:#16161a;--fg:#ececf0;--mut:#a0a4b0;--card:#202026;--line:#34343c;--acc:#7aa7ff;--bad:#ff8a80}}
*{box-sizing:border-box}body{margin:0;padding:16px;background:var(--bg);color:var(--fg);font:15px/1.5 system-ui,sans-serif}
main{max-width:1100px;margin:0 auto}h1{font-size:22px;margin:0 0 4px}h2{font-size:16px;margin:24px 0 8px}p{color:var(--mut);margin:0 0 8px;max-width:70ch}
.top{display:grid;grid-template-columns:minmax(0,480px) minmax(0,1fr);gap:16px;align-items:start}
@media (max-width:760px){.top{grid-template-columns:1fr}}
.stage{background:var(--card);border:1px solid var(--line);border-radius:10px;padding:8px}
.stage svg{display:block;width:100%;height:auto;border-radius:6px}
.row{display:flex;flex-wrap:wrap;gap:6px;margin:8px 0}
button,select,input{font:inherit;color:var(--fg);background:var(--card);border:1px solid var(--line);border-radius:6px;padding:6px 10px}
button{cursor:pointer}button.on,button.primary{background:var(--acc);color:#fff;border-color:var(--acc)}
.shelf{display:grid;grid-template-columns:90px minmax(0,1fr) 28px;gap:6px;align-items:center;margin:3px 0}
.shelf label{font-size:13px;color:var(--mut)}.shelf select{width:100%}
.msg{min-height:1.4em;color:var(--bad);font-size:14px}
.play{margin-top:12px}.level{height:8px;background:var(--line);border-radius:5px;overflow:hidden;width:160px}.level i{display:block;height:100%;width:0;background:var(--acc)}.cross{position:relative}.cross>svg:first-child{position:relative}.cross>span>svg{position:absolute;inset:0}
textarea{width:100%;height:120px;font:12px/1.4 ui-monospace,monospace;background:var(--card);color:var(--fg);border:1px solid var(--line);border-radius:6px;padding:6px}
.gal{display:grid;grid-template-columns:repeat(auto-fill,minmax(150px,1fr));gap:8px}
.gal figure{margin:0;background:var(--card);border:1px solid var(--line);border-radius:8px;padding:4px;cursor:pointer}
.gal figure.sel{border-color:var(--acc);outline:2px solid var(--acc)}
.gal .calmhead{grid-column:1/-1}
.gal svg{display:block;width:100%;height:auto;border-radius:4px}.gal figcaption{font-size:12px;color:var(--mut);padding:2px 4px}
"""

APP = """
(function(){
var D=JSON.parse(document.getElementById('kitdata').textContent);
var PACK=FaceKit.parsePack(Uint8Array.from(atob(document.getElementById('kitpack').textContent.trim()),function(c){return c.charCodeAt(0);}));
var R=FaceKit.kit(D), SHELVES=Object.keys(D.shelves), state=0, cur=null, locks={}, hist=[], seed='';
function ids(r){var a=new Array(14).fill(0);SHELVES.forEach(function(s){a[FaceKit.SHELF_NUM[s]]=FaceKit.partId(D.shelves,s,r[s]);});a[13]=1;return a;}
function draw(r,w,poses){return FaceKit.renderFace(PACK,ids(r),D.palettes565[r.palette],poses||state,r.group_pct||(r.head&&r.head!=='none'?92:100),w,w*0.75);}
function fromRec(x){var r={palette:x.palette,scary:!!x.scary,group_pct:x.group_pct};SHELVES.forEach(function(s){r[s]=x.parts[s];});return r;}
function $(id){return document.getElementById(id);}
function push(){hist.push(JSON.stringify({r:cur,l:locks,s:seed}));if(hist.length>10)hist.shift();}
function show(){
  var why=R.banned(cur);$('msg').textContent=why?('Not allowed: '+why+'. Change a part or press Shuffle.'):'';
  if(play==='crossfade') paintCross(); else $('stage').innerHTML=draw(cur,480,activePoses);
  SHELVES.forEach(function(s){$('sel-'+s).value=cur[s];$('lock-'+s).checked=locks.hasOwnProperty(s);});
  $('sel-palette').value=cur.palette;$('lock-palette').checked=locks.hasOwnProperty('palette');
  $('seed').value=seed;
  var ids14=ids(cur);
  $('json').value=JSON.stringify({v:1,palette:cur.palette,parts:SHELVES.reduce(function(o,s){o[s]=cur[s];return o;},{}),ids:ids14,seed:seed||undefined},null,1);
  Array.prototype.forEach.call(document.querySelectorAll('#states button'),function(b,i){b.className=i===state?'on':'';});
  gallery();
}
var play='',activePoses=null,timer=0,level=0,blinkIndex=0,blinkSeq=[0,12,5,12,0],browSeq=[0,5,3,2,0],crossHappy=false;
function stopPlay(){play='';activePoses=null;clearTimeout(timer);$('level').style.width='0';if(cur)$('stage').innerHTML=draw(cur,480);}
function custom(eye,brow,mouth){var a=new Array(14).fill(0);a[0]=eye||0;a[1]=brow||0;a[2]=mouth||0;return a;}
function paintCross(){var a=drawFrameRecipe(cur,'neutral',480),happy=drawFrameRecipe(cur,'happy',480);$('stage').innerHTML='<div class="cross">'+a+'<span style="position:absolute;inset:0;opacity:'+(crossHappy?1:0)+';transition:opacity 300ms">'+happy+'</span></div>';}
function drawFrameRecipe(r,frame,w){var copy=Object.assign({},r);return FaceKit.renderFace(PACK,ids(copy),D.palettes565[copy.palette],frame==='happy'?1:0,copy.group_pct||(copy.head&&copy.head!=='none'?92:100),w,w*.75);}
function tick(){if(!play)return;var now=Date.now();if(play==='blink'){if(blinkIndex>=blinkSeq.length){activePoses=custom(0,0,0);$('stage').innerHTML=draw(cur,480,activePoses);blinkIndex=0;timer=setTimeout(tick,2500);return;}activePoses=custom(blinkSeq[blinkIndex++],0,0);}
  if(play==='brows'){activePoses=custom(0,browSeq[Math.floor(now/700)%browSeq.length],0);}
  if(play==='speak'){level=Math.max(0,Math.min(4,level+(Math.random()<.5?-1:1)));var map=[0,12,6,13,14];activePoses=custom(0,0,map[level]);$('level').style.width=(level*25)+'%';}
  if(play==='crossfade'){crossHappy=!crossHappy;paintCross();timer=setTimeout(tick,300);return;}
  $('stage').innerHTML=draw(cur,480,activePoses);timer=setTimeout(tick,play==='speak'?90:play==='brows'?700:70);
}
function startPlay(name){stopPlay();play=name;level=0;blinkIndex=0;crossHappy=false;tick();}
function gallery(){
  var all=D.recipes.concat(D.friends,D.ladder,D.calm);var h='';all.forEach(function(x,i){if(x.kind==='character'&&i===D.recipes.length)h+='<h2 class="calmhead">Characters</h2>';if(x.kind==='calm'&&i===D.recipes.length+D.friends.length+D.ladder.length)h+='<h2 class="calmhead">Calm faces</h2>';var r=fromRec(x);h+='<figure data-i="'+i+'" class="'+(cur&&x.name===cur.name?'sel':'')+'">'+draw(r,200)+'<figcaption>'+x.name+' ('+x.kind+')</figcaption></figure>';});
  $('gal').innerHTML=h;
  Array.prototype.forEach.call($('gal').children,function(f){f.onclick=function(){push();cur=fromRec(all[+f.dataset.i]);cur.name=all[+f.dataset.i].name;locks={};seed='';$('pick').value=cur.name;show();};});
}
function build(){
  var h='';SHELVES.forEach(function(s){h+='<div class="shelf"><label>'+s+'</label><select id="sel-'+s+'">'+D.shelves[s].map(function(p){return '<option>'+p+'</option>';}).join('')+'</select><input type="checkbox" id="lock-'+s+'" title="Lock '+s+'"></div>';});
  h+='<div class="shelf"><label>palette</label><select id="sel-palette">'+Object.keys(D.palettes565).map(function(p){return '<option>'+p+'</option>';}).join('')+'</select><input type="checkbox" id="lock-palette" title="Lock palette"></div>';
  $('shelves').innerHTML=h;
  $('play-controls').innerHTML='<div class="row"><button data-play="blink">Blink loop</button><button data-play="speak">Speak loop</button><button data-play="brows">Brows</button><button data-play="crossfade">Crossfade</button><button id="stop">Stop</button><span class="level" aria-label="Audio level"><i id="level"></i></span></div><p>Gaze moves need runtime support in the robot core; they are not played here.</p>';
  Array.prototype.forEach.call($('play-controls').querySelectorAll('[data-play]'),function(b){b.onclick=function(){startPlay(b.dataset.play);};});$('stop').onclick=stopPlay;
  $('pick').innerHTML=D.recipes.concat(D.friends,D.ladder).map(function(x){return '<option>'+x.name+'</option>';}).join('')+'<optgroup label="Calm faces">'+D.calm.map(function(x){return '<option>'+x.name+'</option>';}).join('')+'</optgroup>';
  SHELVES.concat(['palette']).forEach(function(s){
    $('sel-'+s).onchange=function(){push();cur[s]=this.value;cur.scary=cur.scary&&cur.eyes==='glowing';show();};
    $('lock-'+s).onchange=function(){if(this.checked)locks[s]=cur[s];else delete locks[s];};
  });
  $('pick').onchange=function(){push();var x=D.recipes.concat(D.friends,D.ladder,D.calm).filter(function(q){return q.name===$('pick').value;})[0];cur=fromRec(x);cur.name=x.name;locks={};seed='';show();};
  $('shuffle').onclick=function(){
    var sd=R.intToSeed(Math.floor(Math.random()*1073741824));
    try{push();var res=R.shuffle(sd,locks);cur=res.recipe;seed=sd;show();}catch(e){hist.pop();$('msg').textContent=e.message;}
  };
  $('recall').onclick=function(){try{var sd=$('seed').value.trim();push();cur=R.shuffle(sd,locks).recipe;seed=sd.toUpperCase();show();}catch(e){hist.pop();$('msg').textContent=e.message;}};
  $('undo').onclick=function(){if(!hist.length){$('msg').textContent='Nothing to undo yet.';return;}var h=JSON.parse(hist.pop());cur=h.r;locks=h.l;seed=h.s;show();};
  var sb='';D.states.forEach(function(s,i){sb+='<button>'+s+'</button>';});$('states').innerHTML=sb;
  Array.prototype.forEach.call($('states').children,function(b,i){b.onclick=function(){state=i;show();};});
  $('copy').onclick=function(){$('json').select();try{document.execCommand('copy');}catch(e){}};
}
build();cur=fromRec(D.recipes[0]);cur.name=D.recipes[0].name;show();
})();
"""


def build():
    d = data()
    pack = base64.b64encode((KIT / "kit.mpk2").read_bytes()).decode()
    logic = (ROOT / "scripts" / "face-kit-studio.js").read_text()
    wrapped = "\n".join(pack[i:i + 120] for i in range(0, len(pack), 120))
    return ("<!doctype html><html lang=\"en\"><head><meta charset=\"utf-8\"><meta name=\"viewport\" content=\"width=device-width,initial-scale=1\">"
            "<title>Face kit studio</title><style>%s</style></head><body><main>"
            "<h1>Face kit studio</h1>"
            "<p>Pick a recipe, change any part, lock the parts you like and press Shuffle. The face is drawn from the real kit pack bytes in the "
            "firmware's layer order and 16-bit colors, so what you see is what the pack holds. Nothing here has run on a unit.</p>"
            "<div class=\"top\"><div><div class=\"stage\" id=\"stage\"></div>"
            "<section class=\"play\"><h2>Play</h2><div id=\"play-controls\"></div></section>"
            "<div class=\"row\" id=\"states\"></div>"
            "<div class=\"row\"><button class=\"primary\" id=\"shuffle\">Shuffle</button><button id=\"undo\">Undo</button>"
            "<input id=\"seed\" size=\"8\" maxlength=\"12\" aria-label=\"Seed\" placeholder=\"seed\"><button id=\"recall\">Recall seed</button></div>"
            "<div class=\"msg\" id=\"msg\" role=\"status\"></div></div>"
            "<div><div class=\"row\"><select id=\"pick\" aria-label=\"Recipe\"></select></div><div id=\"shelves\"></div>"
            "<p>The box next to each part locks it, so Shuffle keeps it and changes the rest.</p>"
            "<h2>Recipe</h2><textarea id=\"json\" readonly aria-label=\"Recipe JSON\"></textarea><div class=\"row\"><button id=\"copy\">Select recipe</button></div></div></div>"
            "<h2>All recipes, including the face ladder</h2><div class=\"gal\" id=\"gal\"></div>"
            "<script type=\"application/json\" id=\"kitdata\">%s</script><script type=\"text/plain\" id=\"kitpack\">%s</script>"
            "<script>%s</script><script>%s</script></main></body></html>\n") % (CSS, json.dumps(d, separators=(",", ":")), wrapped, logic, APP)


def main():
    text = build()
    if "--check" in sys.argv:
        if not OUT.exists() or OUT.read_text() != text:
            print("out of date:", OUT.relative_to(ROOT))
            sys.exit(1)
        sys.exit(0)
    OUT.write_text(text)
    print("wrote %s (%d KB)" % (OUT.relative_to(ROOT), len(text) // 1024))


if __name__ == "__main__":
    main()
