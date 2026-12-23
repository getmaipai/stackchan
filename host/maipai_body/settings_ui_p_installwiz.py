# ruff: noqa: E501
# Placement: host dashboard (the full-screen install wizard: setup before the flash, then the install itself)
"""The install is the setup: one full-screen wizard that asks everything first, then writes a robot that boots already set up (docs/design/install-wizard.md).

``installWizard({mode, robot, port, chip_id})`` opens the shared wizard (maipai_bot_host/settings_ui/wizard.py ``wizard``, ``full: true``). ``mode`` is ``new`` (Adopt a robot this computer does not know),
``rebuild`` (a known robot: the saved record is written again, only the Wi-Fi password is asked unless this computer remembers it) or ``scratch`` (a known robot, every step with empty
fields, the old pairing erased after a confirm). The steps: 1 Choose and style your robot (a character with its own face, a color, and the name, which follows the character until it is typed), 2 Home Wi-Fi, 3 the shared brain steps
and a read-only line with this computer's address, 4 Away from home (optional Tailscale key), 5 Before you start (the privacy screen the robot would have shown), 6 Review (a card with an
Edit link per line), 7 Install (port auto-detect, Start, stage names and a progress bar from ``GET install/flash/<job>``, plain errors with the matching picture, then Hello and Done).

The state lives in the module object ``IW``, so a closed wizard resumes. The Wi-Fi passwords and the Tailscale key stay in the memory of this page only: never in local or session
storage, never in an address, never drawn back into a field (the key box is always empty; the review shows dots and "A key is set"). The host API is ``/api/stackchan/install/``
(``install_flash.py``): ``ports``, ``release``, ``records``, ``flash`` and ``flash/<job>``. A missing or failing route is one plain line, never a blank screen. The brain, character and
language the person picks are saved by the host after the robot says hello (``chAct use`` and the unit name), not inside the job.

A character list needs a paired robot on the host, and a new host has none, so the six shipped characters (``characters/*.json``) are embedded here at import time and replaced by the
live list (with the person's copies) when a robot is known. The pictures are ``assets/install/*.svg`` embedded as data URIs (the host serves only the brand and first-run asset folders).
Placement: host only."""

from __future__ import annotations

import base64
import json
from pathlib import Path

from maipai_body import characters_store

_ART = Path(__file__).parent / "assets" / "install"
_FILES = {
    "cable": "step-1-cable-and-port",
    "reset": "step-2-hold-reset",
    "nocable": "error-no-cable",
    "busy": "error-port-busy",
    "driver": "error-driver",
}
PICS = {name: "data:image/svg+xml;base64," + base64.b64encode((_ART / f"{file}.svg").read_bytes()).decode("ascii") for name, file in _FILES.items()}


def _shipped() -> list[dict[str, object]]:
    out: list[dict[str, object]] = []
    for path in sorted(characters_store.SHIPPED_DIR.glob("*.json")):
        data = json.loads(path.read_text(encoding="utf-8"))
        out.append({"id": data["id"], "name": data["name"], "about": data.get("about", ""), "lang": data.get("lang", ""), })
    return out


_JS = r"""
/* ---- the install wizard (settings_ui_p_installwiz.py) ---- */
let IWJOB_MS=1000; /* the install job is asked once a second (tests shorten it) */
const IWPICS=__PICS__,IWCHARS=__CHARS__,IWNAMES=['Astro','Clover','Ember','Nova','Pippa','Rover','StackChan'],IWKEYRE=/^tskey-\S+$/,IWHUBRE=/^100\.\d{1,3}\.\d{1,3}\.\d{1,3}$/,IWHUBNAME=/^[a-z0-9][a-z0-9-]*(\.[a-z0-9-]+)*\.ts\.net\.?$/i,IWDOTS='\u2022\u2022\u2022\u2022\u2022\u2022\u2022\u2022';
const iwStageName=s=>({Preparing:T('Preparing'),Erasing:T('Erasing'),'Writing settings':T('Writing settings'),'Writing software':T('Writing software'),Restarting:T('Restarting'),Connecting:T('Connecting'),'Setting up':T('Setting up'),Hello:T('Hello')})[s]||s;
const iwBlank=()=>({key:'',at:null,mode:'new',robot:null,port:'',desc:'',name:'',nameEdited:false,char:IWCHARS.length?IWCHARS[0].id:null,chars:null,charsTried:false,kitFace:'bigeyes',kitLevel:3,kitLoaded:false,kitCharacter:null,
  ssids:['','',''],pws:['','',''],second:false,remember:false,tskey:'',keyDraft:'',hub:'',hubTried:false,ts:null,privacy:false,confirmed:false,back:null,
  rel:null,rec:null,recErr:null,hostIp:'',portState:'checking',shuf:{code:'',hist:[],lockChar:false,lockColor:false,msg:''},brain:null,phase:'ready',stage:'',percent:0,job:null,err:null,msg:'',deviceId:'',warn:'',run:0,wake:null,done:false,ui:null});
const IW=iwBlank();
function iwReset(){for(const k of Object.keys(IW))delete IW[k];Object.assign(IW,iwBlank())}
const iwBytes=s=>new TextEncoder().encode(s).length,iwCtl=s=>/[\u0000-\u001f\u007f]/.test(s);
const iwIndex=n=>{const i=IWNAMES.findIndex(x=>x.toLowerCase()===String(n).trim().toLowerCase());return i<0?6:i};
const iwLang=l=>['es','pt','it','fr','ca'].includes(String(l||'').slice(0,2).toLowerCase())?'es':'en'; /* the robot speaks en or es: the nearest of the two */
const iwList=()=>IW.chars||IWCHARS,iwChar=()=>iwList().find(c=>c.id===IW.char)||iwList()[0]||{id:'',name:''};
const iwId=()=>String((IW.robot&&IW.robot.device_id)||IW.deviceId||'').toLowerCase();
const iwName=()=>IW.mode==='rebuild'&&IW.rec?IW.rec.name:IW.name.trim();
const iwRebuild=()=>IW.mode==='rebuild',iwRemembered=()=>iwRebuild()&&!!(IW.rec&&IW.rec.remember_wifi);
const iwNets=()=>iwRebuild()&&IW.rec?IW.rec.ssids.slice():IW.ssids.filter(Boolean);
const iwKinds={no_port:'nocable',cable_out:'nocable',port_busy:'busy',permission_denied:'driver',bootloader_needed:'reset',chip_unreadable:'reset',write_failed:'write',finish_failed:'finish'};
/* the host's errors carry a message and a fix but no code, so the picture is picked from the message */
function iwKind(m){m=m||'';return iwKinds[m]||(/No robot port|cable came out/i.test(m)?'nocable':/Another program is using/i.test(m)?'busy':/permission|driver/i.test(m)?'driver':/flashing mode|tell this computer who it is|reset button/i.test(m)?'reset':/did not finish setting up/i.test(m)?'finish':/Writing to the robot did not finish/i.test(m)?'write':'')}
function iwErrOf(d){d=d||{};let m=d.error,f=d.fix;if(m&&typeof m==='object'){f=f||m.fix;m=m.message||m.error}
  if(!m||m==='not found')return{message:T('The installer did not answer.'),fix:T('Restart the host, then press Try again.'),kind:'',plain:true};
  return{message:m,fix:f||'',kind:iwKind(d.code||m)}}
function iwPic(kind,alt){return h('span',{class:'usbart iwpic','data-kind':kind},h('img',{src:IWPICS[kind],alt,width:480,height:360}))}
function iwField(label,name,o){o=o||{};const id=uid(),inp=h('input',{class:'wzbig',type:o.type||'text',id,name,value:o.get?o.get():'',placeholder:o.ph||'',autocomplete:o.ac||'off',spellcheck:'false',autocapitalize:'off',oninput:e=>o.set(e.target.value)});
  return{inp,el:h('div',{class:'brf'},h('label',{class:'brl',for:id},label),inp)}}
function iwPwRow(label,name,get,set){const f=iwField(label,name,{type:'password',ac:'new-password',get,set}),show=h('button',{type:'button',class:'btn iwshow','aria-pressed':'false',onclick:()=>{const on=f.inp.type==='password';f.inp.type=on?'text':'password';show.setAttribute('aria-pressed',String(on));show.textContent=on?T('Hide'):T('Show')}},T('Show'));
  return h('div',{class:'iwpw'},f.el,show)}
/* a status pill: icon plus bold text, so color is never the only signal (kinds: ok, busy, bad) */
const iwPill=(kind,text)=>h('p',{class:'iwpill '+kind,role:'status'},h('span',{class:'iwpi','aria-hidden':'true'},kind==='ok'?'\u2713':kind==='bad'?'!':''),h('b',{},text));
const iwP=(t,c)=>h('p',{class:'wzp'+(c?' '+c:'')},t);
const iwBold=t=>h('p',{class:'wzp'},...String(t).split(/(Tailscale)/).map(x=>x==='Tailscale'?h('b',{class:'iwts'},x):x)); /* the name Tailscale stands out in a sentence, in every language */
/* the brain route the robot's record gets: 0 Home, 1 own, 2 set up for me (also when the choice was left for later), 3 stock (firmware mode 3) */
function iwRoute(){const B=IW.brain||{},r=B.applied||null; /* only what the person chose here: an AI that was already set on this computer is never taken silently */
  return r==='home'?{n:0,name:T('MaiPai Home AI')}:r==='own'?{n:1,name:T('Your own model')}:r==='stock'?{n:3,name:T('Stock')}:r==='setup'?{n:2,name:T('MaiPai Mini AI')}:{n:2,name:T('Choose later')}}
const iwRouteName=r=>r==='home'?T('MaiPai Home AI'):r==='own'?T('Your own model'):r==='stock'?T('Stock'):T('Choose later');
function iwBody(mode){const b={mode,port:IW.port,remember_wifi:!!IW.remember},pw=i=>IW.pws[i],n=iwNets().length;
  if(mode==='rebuild'){b.device_id=iwId();
    if(!iwRemembered()){b.password=pw(0);if(n>1)b.password2=pw(1);if(n>2)b.password3=pw(2)}
    if(IW.tskey){b.tskey=IW.tskey;b.hub=IW.hub.trim()}else if(IW.rec&&IW.rec.away)b.away=false;
    return b}
  Object.assign(b,{ssid:IW.ssids[0].trim(),password:pw(0),name:IW.name.trim(),name_index:iwIndex(IW.name),character:iwChar().id,lang:iwLang(iwChar().lang||LANG),route:iwRoute().n,kit_face:IW.kitFace||IW.kitDefault||'bigeyes'});
  if(IW.second&&IW.ssids[1].trim()){b.ssid2=IW.ssids[1].trim();b.password2=pw(1)}
  if(IW.tskey){b.tskey=IW.tskey;b.hub=IW.hub.trim()}
  if(mode==='scratch'){b.device_id=iwId();b.confirm_erase=true}
  return b}
/* validation like the robot's own record: a name of 1 to 32 bytes, a password of 8 to 63 characters or none (an open network) */
const iwPwBad=p=>iwCtl(p)||(p!==''&&(iwBytes(p)<8||iwBytes(p)>63))?T('The Wi-Fi password must have 8 to 63 characters, or be empty for an open network. Type it again, then press Next.'):'';
const iwSsidBad=s=>!s.trim()?T('Type your Wi-Fi name.'):iwBytes(s.trim())>32||iwCtl(s)?T('The Wi-Fi name can have at most 32 characters and no line breaks. Shorten it, then press Next.'):'';
function iwWifiCheck(){
  if(iwRebuild()){if(!IW.rec)return IW.recErr||T('This computer has no record of this robot. Go back and choose Set up again from scratch.');
    for(let i=0;i<IW.rec.ssids.length;i++){const p=IW.pws[i];if(p==='')return T('Type the Wi-Fi password for {name}.').replace('{name}',IW.rec.ssids[i]);const e=iwPwBad(p);if(e)return e}return true}
  let e=iwSsidBad(IW.ssids[0]);if(e)return{error:e,field:['.wfp [role=radiogroup]','input[name=ssid]']};e=iwPwBad(IW.pws[0]);if(e)return{error:e,field:'input[name=password]'};
  if(IW.second){if(!IW.ssids[1].trim())return{error:T('Type the name of the second network, or remove it.'),field:'input[name=ssid2]'};e=iwSsidBad(IW.ssids[1]);if(e)return{error:e,field:'input[name=ssid2]'};e=iwPwBad(IW.pws[1]);if(e)return{error:e,field:'input[name=password2]'}}
  return true}
function iwWhere(c,id){if(IW.back){IW.back=null;c.go('review');return false}}
/* step 1 */
function iwSuggest(){const pool=IWNAMES.slice(0,6).filter(n=>n.toLowerCase()!==IW.name.trim().toLowerCase());IW.name=pool[Math.floor(Math.random()*pool.length)];IW.nameEdited=true;const i=document.querySelector('dialog[open] input[name=name]');if(i){i.value=IW.name;i.focus()}}
function iwSuggest(){const pool=IWNAMES.slice(0,6).filter(n=>n.toLowerCase()!==IW.name.trim().toLowerCase());IW.name=pool[Math.floor(Math.random()*pool.length)];IW.nameEdited=true;const i=document.querySelector('dialog[open] input[name=name]');if(i){i.value=IW.name;i.focus()}}
function iwUnitId(){const own=IW.robot&&IW.robot.device_id,u=typeof UNITS!=='undefined'&&UNITS||[];return u.some(x=>x.device_id===own)?own:(typeof UNIT!=='undefined'&&UNIT&&UNIT.device_id)||(u[0]&&u[0].device_id)||''}
/* step 1: select a face recipe and the robot name. */
function iwFaceStep(){return{id:'char',title:T('Choose and style your robot'),hidden:iwRebuild,
 valid:()=>{const n=IW.name.trim();if(!n)return{error:T('Type a name for your robot.'),fix:{label:T('Suggest a name'),go:iwSuggest},field:'input[name=name]'};return [...n].length>20?{error:T('The name can have 1 to 20 characters. Shorten it, then press Next.'),field:'input[name=name]'}:true},
 primary:()=>IW.back?T('Back to review'):T('Next'),next:c=>iwWhere(c),
 body:()=>{if(!IW.nameEdited&&!IW.name.trim())IW.name=IWCHARS[0]?.name||'';
  const list=h('div',{class:'iwkitfaces',role:'radiogroup','aria-label':T('Choose a face')}),name=iwField(T('Name'),'name',{get:()=>IW.name,ph:IWNAMES[0],set:v=>{IW.name=v;IW.nameEdited=true}}),levelbox=h('div',{class:'iwlevels'});
  const label=f=>f.name[0].toUpperCase()+f.name.slice(1);
  const draw=()=>{const rows=(IW.kitFaces||[]).map(f=>{const on=IW.kitFace===f.id||(f.kind==='character'&&IW.kitCharacter===f.character);return h('button',{type:'button',role:'radio',class:'tile','aria-checked':String(on),title:label(f),'data-face':f.id,onclick:()=>{IW.kitFace=f.id;IW.kitCharacter=f.kind==='character'?f.character:null;if(f.kind==='character'){IW.kitLevel=3;IW.kitFace=f.id}draw()}},h('img',{src:kitSrc(f.id,'neutral'),alt:'',width:160,height:120,loading:'lazy',style:'width:100%;height:auto;border-radius:8px;background:#000;display:block'}),label(f))});list.replaceChildren(...rows);
   const selected=(IW.kitFaces||[]).find(f=>f.id===IW.kitFace)||(IW.kitCharacter?(IW.kitFaces||[]).find(f=>f.kind==='character'&&f.character===IW.kitCharacter):null)||{};
   if(selected.kind==='character') {const names={3:T('Full look'),2:T('Simple'),1:T('Basic'),0:T('Plain')},keys=(IW.kitLevels||{})[selected.character]||[0,1,2,3],cur=IW.kitLevel??3;levelbox.replaceChildren(h('label',{},T('Level'),h('select',{value:String(cur),onchange:e=>{IW.kitLevel=Number(e.target.value);IW.kitFace=selected.character.toLowerCase()+'-L'+IW.kitLevel;draw()}},...keys.slice().reverse().map(n=>h('option',{value:String(n),selected:n===cur},names[n])))))}else levelbox.replaceChildren();
  };
  if(!IW.kitLoaded){IW.kitLoaded=true;api('/api/stackchan/kit-faces').then(r=>{if(r.ok&&r.d){IW.kitFaces=r.d.faces||[];IW.kitLevels=r.d.levels||{};IW.kitDefault=r.d.default||'bigeyes';if(!IW.kitFace)IW.kitFace=IW.kitDefault;draw()}})}
  draw();return h('div',{class:'iwcharbox'},list,levelbox,name.el)}}}
/* step 3 */
function iwWifiStep(){return{id:'wifi',title:T('Home Wi-Fi'),hidden:iwRemembered,primary:()=>IW.back?T('Back to review'):T('Next'),valid:iwWifiCheck,next:c=>iwWhere(c),
  blocked:()=>{if(iwRebuild())return'';if(!IW.ssids[0].trim())return T('Choose your Wi-Fi network to continue.');return IW.secure0===true&&!IW.pws[0]?T('Type the Wi-Fi password to continue.'):''},
  body:c=>{const box=h('div',{class:'iwwifi'}),rb=iwRebuild(),remember=()=>h('label',{class:'iwchk'},h('input',{type:'checkbox',name:'remember',checked:!!IW.remember,onchange:e=>{IW.remember=e.target.checked}}),h('span',{},T('Remember my Wi-Fi password on this computer')));
    if(rb){const nets=IW.rec?IW.rec.ssids:[];
      box.append(iwP(IW.rec?T('Type the Wi-Fi password again. The saved settings are written to the robot again.'):(IW.recErr||T('This computer has no record of this robot. Go back and choose Set up again from scratch.'))));
      nets.forEach((s,i)=>box.append(h('p',{class:'wzp iwnet'},h('b',{},s)),iwPwRow(T('Wi-Fi password'),'password'+(i?i+1:''),()=>IW.pws[i],v=>{IW.pws[i]=v})))}
    else{const draw=()=>{const ssidF=iwField(T('Wi-Fi name'),'ssid',{get:()=>IW.ssids[0],set:v=>{IW.ssids[0]=v}}),pk=wifiPicker(ssidF.inp,{robot:true}),pw=iwPwRow(T('Wi-Fi password'),'password',()=>IW.pws[0],v=>{IW.pws[0]=v}),pwHint=h('p',{class:'wzp mut iwpwhint'},T('Choose a network first')),
          sync=()=>{const has=!!IW.ssids[0].trim(),pi=pw.querySelector('input[name=password]');pi.disabled=!has;pwHint.hidden=has;IW.secure0=has?pk.secureOf(IW.ssids[0]):null;c.recheck()},
          k=[h('div',{class:'brf'},h('span',{class:'brl'},T('Wi-Fi name')),pk),pw,pwHint,
          iwP(T('It stays on this computer. It is only written to the robot.'),'mut iwhelp'),iwP(T('Checked here: the password has 8 to 63 characters. Whether it is the right password is only known when the robot joins your network.'),'mut iwhelp iwpwcheck'),remember()];
        if(IW.second)k.push(iwField(T('Second Wi-Fi name'),'ssid2',{get:()=>IW.ssids[1],set:v=>{IW.ssids[1]=v}}).el,iwPwRow(T('Second Wi-Fi password'),'password2',()=>IW.pws[1],v=>{IW.pws[1]=v}));
        k.push(h('p',{class:'iwmore'},h('button',{type:'button',class:'btn iwsecond',onclick:()=>{IW.second=!IW.second;if(!IW.second){IW.ssids[1]='';IW.pws[1]=''}draw()}},IW.second?T('Remove the second network'):T('Add a second network'))));
        ssidF.inp.addEventListener('input',sync);pw.querySelector('input[name=password]').addEventListener('input',()=>c.recheck());sync();
        box.replaceChildren(h('div',{class:'iwcol'},k[0]),h('div',{class:'iwcol'},...k.slice(1)))};draw()}
    if(rb)box.append(iwP(T('It stays on this computer. It is only written to the robot.'),'mut iwhelp'),remember());
    return box}}}
/* step 4: the shared brain steps; the first one also says which address the robot will call */
function iwBrainSteps(){const S=brainSteps(IW,{skippable:true,localSetup:true,hidden:iwRebuild}),first=S[0],was=first.body;
  const done=S.find(x=>x.id==='brdone'),doneWas=done.hidden;done.hidden=()=>doneWas()||!(IW.brain&&IW.brain.saved);
  first.body=c=>{const n=was(c);n.append(h('p',{class:'wzp mut iwhost'},IW.hostIp?T('This computer')+': '+IW.hostIp:T('This computer has no network address. Connect it to your home network, then reload.')));return n};return S}
/* step 5 */
/* the computer the robot connects to when away: this computer's tailnet devices by name (read locally by the host), this computer first and chosen; a typed name only under "Enter a name instead".
   The stored value is the device's Tailscale name; the host turns it into the address the robot's record holds. */
function iwHubPicker(){const box=h('div',{class:'iwhubp'});let manual=false;
  const sel=d=>IW.hub===d.name||IW.hub===d.ip,pick=d=>{IW.hub=d.name;manual=false;draw()};
  function draw(){const t=IW.ts;
    if(!t){box.replaceChildren(h('p',{class:'wzp mut'},T('Looking for networks...')));return}
    if(!t.ok){box.replaceChildren(h('p',{class:'wzp iwtsno',role:'status'},t.reason||T('net_error')),h('button',{type:'button',class:'btn',onclick:load},T('Check again')));return}
    const devs=t.devices||[],typed=!!IW.hub&&!devs.some(sel),show=manual||typed;
    const rows=devs.map(d=>h('button',{type:'button',role:'radio','aria-checked':String(sel(d)&&!show),class:'wfr iwdev'+(sel(d)&&!show?' sel':'')+(d.online?'':' off'),onclick:()=>pick(d)},
      h('i',{class:'iwdot'+(d.online?' on':''),title:d.online?T('Online'):T('Offline'),'aria-label':d.online?T('Online'):T('Offline')}),h('span',{class:'wfs'},d.short),d.self?h('span',{class:'iwme'},T('This computer')):null));
    const f=iwField(T('Your computer\'s Tailscale name'),'hub',{get:()=>IW.hub,set:v=>{IW.hub=v},ph:'maipai-studio.cow-tint.ts.net'});
    box.replaceChildren(h('p',{class:'wzp iwq'},T('Which computer should the robot connect to when you are away?')),h('div',{class:'wfl',role:'radiogroup','aria-label':T('Which computer should the robot connect to when you are away?')},...rows),
      show?h('div',{},f.el,iwP(T('Find it in the Tailscale menu bar icon: click your computer\'s name to copy it.'),'mut')):h('button',{type:'button',class:'btn iwmanual',onclick:()=>{manual=true;IW.hub='';draw();const i=box.querySelector('input[name=hub]');if(i)i.focus()}},T('Enter a name instead')))}
  async function load(){IW.ts=null;draw();const r=await api('/api/stackchan/install/tailscale');IW.ts=r.ok&&r.d?r.d:{ok:false,devices:[],reason:T('net_error')};
    const me=(IW.ts.devices||[]).find(d=>d.self);if(IW.ts.ok&&me&&(!IW.hub||IW.hub===me.ip))IW.hub=me.name;draw()}
  load();return box}
function iwAway(){const o=(label,val,why)=>h('li',{},h('span',{class:'tk'},SVG(IC.check)),h('span',{class:'tx2'},h('b',{},label),h('span',{class:'why'},why)),h('button',{type:'button',class:'btn','aria-label':T('Copy')+' '+val,onclick:async e=>{const b=e.currentTarget,ok=await copyValue(val);b.textContent=ok?T('Copied'):T('Copy failed');setTimeout(()=>{b.textContent=T('Copy')},2200)}},T('Copy')));
  return{id:'away',title:T('Away from home with Tailscale'),art:()=>h('span',{class:'iwtseye'},T('Tailscale \u00b7 optional')),hidden:()=>iwRebuild()&&!(IW.rec&&IW.rec.away),primary:()=>IW.back?T('Back to review'):T('Next'),
    valid:()=>{const k=IW.keyDraft.trim()||IW.tskey,hub=IW.hub.trim();if(!k)return true;
      if(!IWKEYRE.test(k))return T('The key starts with tskey-. Paste the whole key from Tailscale, then press Next.');
      return IWHUBRE.test(hub)||IWHUBNAME.test(hub)?true:T('Paste your computer\'s Tailscale name, like maipai-studio.cow-tint.ts.net.')},
    next:c=>{if(IW.keyDraft.trim())IW.tskey=IW.keyDraft.trim();IW.keyDraft='';if(!IW.tskey)IW.hub='';return iwWhere(c)},
    body:c=>{const key=h('input',{class:'wzbig',type:'password',name:'tskey',autocomplete:'off',spellcheck:'false',placeholder:'tskey-auth-...','aria-label':T('Tailscale key'),oninput:e=>{IW.keyDraft=e.target.value}}),
        res=h('p',{class:'wzres',role:'status','aria-live':'polite'}),hub=iwHubPicker();
      IW.keyDraft='';const hubBox=h('div',{class:'iwhub',hidden:!IW.tskey},hub,iwP(T('This is how the robot finds this computer when away.'),'mut')),showHub=()=>{hubBox.hidden=!(IW.keyDraft.trim()||IW.tskey)};
      key.addEventListener('input',showHub);
      const pill=h('span',{class:'iwtspill',role:'status','aria-live':'polite'}),pillDraw=()=>{const k=IW.keyDraft.trim()||IW.tskey,hub=IW.hub.trim(),ok=!!k&&IWKEYRE.test(k)&&(IWHUBRE.test(hub)||IWHUBNAME.test(hub));pill.textContent=!k?T('Not set up (optional)'):!IWKEYRE.test(k)?T('Needs a key'):ok?T('Ready'):T('Needs a computer');pill.className='iwtspill '+(ok?'ok':k?'bad':'off')};
      pillDraw();key.addEventListener('input',pillDraw);const pillTimer=setInterval(()=>{if(!pill.isConnected)clearInterval(pillTimer);else pillDraw()},500);
      const paste=h('button',{type:'button',class:'btn iwpaste',onclick:async()=>{try{const t=await navigator.clipboard.readText();key.value=(t||'').trim();IW.keyDraft=key.value;showHub();key.focus()}catch(e){res.textContent=T('Paste is blocked here. Click the field, then press Ctrl+V or Command+V.');res.className='wzres bad';key.focus()}}},T('Paste'));
      const skip=h('button',{type:'button',class:'btn iwskip',onclick:()=>{IW.tskey='';IW.keyDraft='';IW.hub='';c.err('');c.next()}},T('Skip'));
      return h('div',{class:'iwaway'},iwBold(IW.rec&&IW.rec.away?T('This robot used Away from home. Paste a key again to keep it, or skip to turn it off for now.'):T('Tailscale lets your robot reach this computer when you are away. Skip it if you only use the robot at home.')),
        IW.tskey?iwP(T('A key is set. Paste a new one only to replace it.'),'iwset'):null,
        h('div',{class:'wzline'},key,paste,pill),res,iwP(T('The key stays in this page until the robot is written. It is never saved.'),'mut iwnote'),hubBox,
        h('div',{class:'iwrow'},h('details',{class:'iwhow'},h('summary',{class:'iwlinkbtn'},T('How to get a Tailscale key')),
          h('p',{},h('button',{type:'button',class:'btn',onclick:()=>window.open('https://login.tailscale.com/admin/settings/keys','_blank','noopener,noreferrer')},T('Open Tailscale keys'))),
          iwP(T('Open the Tailscale keys page and make one key with these three choices.')),
          h('ul',{class:'wzlist'},o(T('One-time'),'One-time',T('The key works once, so nobody can reuse a copy.')),o(T('Ephemeral'),'Ephemeral',T('The robot leaves your Tailscale list when it goes offline.')),o(T('Tag: robot'),'tag:robot',T('The tag keeps the robot\u2019s access small.')))),skip))}}}
/* step 6: the privacy promise the robot's own first run would have shown (finish=1 skips those screens, so it is shown here) */
function iwPrivacy(){return{id:'privacy',title:T('Before you start'),primary:()=>T('I understand'),next:c=>{IW.privacy=true;return iwWhere(c)},
  body:()=>h('div',{class:'iwpriv'},h('p',{class:'wzgreet'},T('Private by design')),iwP(T('Your voice and pictures stay in your home. Nothing goes to the internet unless you turn it on.')),iwP(T('The robot talks to this computer.')),iwP(T('You can change anything later in the dashboard.')))}}
/* step 7: one card, an Edit link per line; the password is dots, the key is "A key is set" */
function iwReview(){return{id:'review',title:T('Review'),
  body:c=>{IW.back=null;const rb=iwRebuild(),rec=IW.rec||{},line=(id,label,val,go)=>h('div',{class:'iwline','data-for':id},h('span',{class:'iwk'},label),h('span',{class:'iwv'},val),go?h('button',{type:'button',class:'btn iwedit','aria-label':T('Edit')+': '+label,onclick:()=>{IW.back='review';c.go(go)}},T('Edit')):null);
    const nets=iwNets(),away=!!IW.tskey,edit=!rb;
    const faceName=(IW.kitFaces||[]).find(f=>f.id===IW.kitFace)||(IW.kitCharacter?(IW.kitFaces||[]).find(f=>f.kind==='character'&&f.character===IW.kitCharacter):null),faceLabel=faceName?faceName.name[0].toUpperCase()+faceName.name.slice(1):IW.kitFace,dev=((IW.ts&&IW.ts.devices)||[]).find(d=>d.name===IW.hub||d.ip===IW.hub),awayName=dev?dev.short:IW.hub;
    const rows=[line('robot',T('Robot'),rb?[rec.name,rec.character].filter(Boolean).join(' \u00b7 '):[IW.name.trim(),faceLabel].join(' \u00b7 '),edit?'char':null),
      line('wifi',T('Wi-Fi name'),nets.join(', '),iwRemembered()?null:'wifi'),
      line('password',T('Wi-Fi password'),iwRemembered()?T('Saved on this computer'):IWDOTS,iwRemembered()?null:'wifi'),
      line('brain',T('AI'),rb?iwRouteName(rec.brain):iwRoute().name,edit?'brain':null),
      line('away',T('Tailscale'),away?awayName||T('A key is set'):T('Not set'),rb&&!rec.away?null:'away')];
    const r=IW.rel,relLine=r&&r.ok?(r.dev?T('Version {version}, Development build'):T('Version {version}')).replace('{version}',r.version||''):r&&r.err&&!r.err.plain?r.err.message+' '+r.err.fix:T('The software version could not be checked.');
    return h('div',{class:'iwrev'},h('div',{class:'iwcard'},...rows),h('p',{class:'wzp mut iwrel',role:'status'},relLine))}}}
/* step 8 */
function iwPaint(){const u=IW.ui;if(!u||!u.stage.isConnected)return;u.stage.textContent=iwStageName(IW.stage||'Preparing')+' '+IW.percent+'%';u.bar.style.width=IW.percent+'%';u.prog.setAttribute('aria-valuenow',IW.percent)}
/* what the adoption announce got back, in one plain line while the install runs */
function iwTold(){const t=IW.told,m=t==='adopting'?T('Your robot was told. It shows that it is being set up.'):t==='old_firmware'?T("This robot's software is older, so its own screen may keep saying it is waiting. The install is still running."):'';return m?h('p',{class:'wzp mut iwtold',role:'status'},m):h('span',{})}
function iwFail(c,err){IW.phase='error';IW.err=err;c.refresh()}
async function iwPort(){const r=await api('/api/stackchan/install/ports'),list=r.ok&&r.d&&Array.isArray(r.d.ports)?r.d.ports:null;
  if(list===null)return IW.port?{ok:true}:{ok:false,err:iwErrOf(r.d)};
  if(IW.port&&list.some(p=>p.path===IW.port))return{ok:true};
  const likely=list.filter(p=>p.likely_robot),pick1=likely.length?likely:list.length===1?list:[];
  if(pick1.length){IW.port=pick1[0].path;IW.desc=pick1[0].description||'';return{ok:true}}
  IW.port='';
  if(list.length>1)return{ok:false,err:{message:T('More than one USB device is plugged in.'),fix:T('Unplug the others, then press Try again.'),kind:'nocable'}};
  return{ok:false,err:r.d&&r.d.error?iwErrOf(r.d):{message:T('No robot port was found.'),fix:T('Plug the robot into this computer with a USB-C data cable, then press Try again.'),kind:'nocable'}}}
/* the host side of the choices, once the robot is there: its name and character (persona, voice, language); the job only wrote the robot */
async function iwApply(id){try{await loadUnits();if(!id||!(UNITS||[]).some(u=>u.device_id===id))return;
  const nm=iwName();if(nm)await unitSet(id,{name:nm},true);if(!iwRebuild())await save(unitPath(id,'device'),{dance_to_music:false},true); /* a new adoption never starts with a stale "React to music: on" (2026-11-20: the robot danced to talking) */
}catch(e){console.error(e)}}
async function iwStart(c){const sleep=ms=>new Promise(r=>{IW.wake=r;setTimeout(r,ms)}); /* Cancel wakes the wait, so the run ends at once */let mode=IW.mode;
  if(IW.err&&IW.err.kind==='finish'&&IW.deviceId)mode='rebuild';
  else if(mode==='scratch'&&!IW.confirmed){const ok=await confirmBox({title:T('Set up again from scratch'),text:T('This erases the robot and removes its old pairing and saved settings from this computer. It cannot be undone.'),okLabel:T('Erase and set up again')});if(!ok)return false;IW.confirmed=true}
  const pr=await iwPort();if(!pr.ok){iwFail(c,pr.err);return false}
  const me=++IW.run;Object.assign(IW,{phase:'running',err:null,msg:'',stage:'Preparing',percent:0,warn:'',told:''});c.refresh();
  const r=await api('/api/stackchan/install/flash',iwBody(mode));
  if(IW.run!==me){if(r.ok&&r.d&&r.d.job)api('/api/stackchan/install/flash/'+encodeURIComponent(r.d.job)+'/cancel',{});return false} /* canceled while the start was on its way: stop that job too */
  if(!r.ok||!r.d||!r.d.job){iwFail(c,iwErrOf(r.d));return false}
  IW.job=r.d.job;const path='/api/stackchan/install/flash/'+encodeURIComponent(IW.job);
  for(;;){await sleep(IWJOB_MS);if(IW.run!==me)return false;const s=await api(path);if(IW.run!==me)return false;
    if(!s.ok){IW.job=null;iwFail(c,iwErrOf(s.d));return false}
    const v=s.d||{};if(v.device_id)IW.deviceId=v.device_id;if(v.stage)IW.stage=v.stage;if(v.told)IW.told=v.told;IW.percent=v.percent||0;iwPaint();
    if(!v.done)continue;
    IW.job=null;
    if(v.error){iwFail(c,iwErrOf({error:v.error}));return false}
    if(v.canceled){Object.assign(IW,{phase:'ready',msg:T('Install canceled. Press Start to try again.'),confirmed:false});c.refresh();return false}
    IW.phase='hello';IW.done=true;IW.warn=v.warning||'';await iwApply(IW.deviceId);c.refresh();return false}}
function iwStop(){IW.run++;if(IW.wake)IW.wake();if(IW.phase==='running'){if(IW.job)api('/api/stackchan/install/flash/'+encodeURIComponent(IW.job)+'/cancel',{});IW.job=null;Object.assign(IW,{phase:'ready',msg:T('Install canceled. Press Start to try again.'),confirmed:false})}}
function iwInstall(){return{id:'install',get title(){return IW.phase==='hello'?T('Your robot is ready'):T('Install')},
  primary:()=>IW.phase==='hello'?T('Done'):IW.phase==='error'?T('Try again'):IW.phase==='running'?T('Installing...'):T('Start'),
  blocked:()=>IW.phase==='ready'&&IW.portState==='none'?T('No robot found on the cable yet. Plug it in, then press Check again.'):'',
  art:()=>IW.phase==='hello'?(()=>{const cv=h('canvas',{width:480,height:360,role:'img','aria-label':T('preview')+': '+iwName()});return h('div',{class:'wzhello'},h('p',{},IW.kitCharacter?IW.kitCharacter[0].toUpperCase()+IW.kitCharacter.slice(1)+' full look':((IW.kitFaces||[]).find(f=>f.id===IW.kitFace)?.name||IW.kitFace)))})()
    :IW.phase==='error'?(IWPICS[IW.err&&IW.err.kind]?iwPic(IW.err.kind,IW.err.message):null):iwPic('cable',T('A USB-C cable plugged into the back of the robot.')),
  next:async c=>{if(IW.phase==='hello')return;if(IW.phase==='running')return false;return iwStart(c)},
  body:c=>{const box=h('div',{class:'iwins','data-phase':IW.phase}),dlg=document.querySelector('dialog.full[open]');if(dlg)dlg.dataset.iwphase=IW.phase;
    if(IW.phase==='hello'){box.append(h('p',{class:'wzgreet'},T('Hello, I am {name}.').replace('{name}',iwName())),iwP(T('Everything stays in your home.')));if(IW.warn)box.append(iwP(IW.warn,'mut'));return box}
    if(IW.phase==='error'){const e=IW.err||{};box.append(h('div',{class:'iwerr',role:'alert'},h('p',{class:'wzp iwem'},e.message),e.fix?h('p',{class:'wzp mut iwfix'},e.fix):null));
      if(e.kind==='finish')box.append(iwP(T('Try again starts a Rebuild of this robot with the settings you gave.'),'mut'));return box}
    if(IW.phase==='running'){const stage=h('p',{class:'iwstage',role:'status','aria-live':'polite'},iwStageName(IW.stage||'Preparing')+' '+IW.percent+'%'),bar=h('i'),prog=h('div',{class:'upbar',role:'progressbar','aria-label':T('Install'),'aria-valuemin':0,'aria-valuemax':100,'aria-valuenow':IW.percent},bar);
      bar.style.width=IW.percent+'%';IW.ui={stage,bar,prog};
      return h('div',{class:'iwins iwprog iwcover','data-phase':'running'},h('span',{class:'iwring','aria-hidden':'true'}),stage,prog,iwTold(),iwP(T('Keep the cable plugged in. This takes about three minutes.'),'mut'),
        h('p',{},h('button',{type:'button',class:'btn iwcancel',onclick:()=>{IW.run++;if(IW.wake)IW.wake();if(IW.job)api('/api/stackchan/install/flash/'+encodeURIComponent(IW.job)+'/cancel',{});IW.job=null;Object.assign(IW,{phase:'ready',msg:T('Install canceled. Press Start to try again.'),confirmed:false});c.refresh()}},T('Cancel install'))))}
    const found=h('div',{class:'iwport'});found.append(iwPill('busy',T('Looking for your robot on the cable...')));IW.portState='checking';c.recheck();
    iwPort().then(r=>{if(!found.isConnected)return;IW.portState=r.ok?'ok':'none';c.recheck();found.replaceChildren(r.ok?iwPill('ok',IW.name.trim()?T('Ready: {name} is on the cable').replace('{name}',IW.name.trim()):T('Ready: your robot is on the cable')):iwPill('bad',T('No robot on the cable')))});
    box.append(iwP(IW.mode==='scratch'?T('Set up again from scratch erases the old setup of this robot. You confirm before anything is erased.'):T('This installs the software on your robot and sets it up. It takes about 2 minutes. Keep the cable plugged in.')),iwP(T('Your robot will restart a few times. That is normal.'),'mut'),found,
      h('p',{},h('button',{type:'button',class:'btn iwcheck',onclick:()=>{IW.port='';c.refresh()}},T('Check again'))));
    if(IW.msg)box.append(h('p',{class:'wzp iwmsg',role:'status'},IW.msg));return box}}}
function iwSteps(){return[iwFaceStep(),iwWifiStep(),...iwBrainSteps(),iwAway(),iwPrivacy(),iwReview(),iwInstall()]}
async function iwLoad(){const rid=iwId();
  const [info,rel,recs,tail]=await Promise.all([hostInfo(),api('/api/stackchan/install/release'),iwRebuild()?api('/api/stackchan/install/records'):Promise.resolve(null),
    (!IW.hubTried&&typeof UNIT!=='undefined'&&UNIT&&UNIT.device_id)?api(unitPath(UNIT.device_id,'travel')):Promise.resolve(null)]);
  IW.hostIp=info.ip||'';
  IW.rel=rel.ok&&rel.d&&rel.d.ok?rel.d:{ok:false,err:iwErrOf(rel.d&&rel.d.error?{error:rel.d.error}:rel.d)};
  if(recs){const list=recs.ok&&recs.d&&Array.isArray(recs.d.robots)?recs.d.robots:null;IW.rec=list?list.find(r=>String(r.device_id).toLowerCase()===rid)||null:null;
    IW.recErr=IW.rec?null:list?T('This computer has no record of this robot. Go back and choose Set up again from scratch.'):iwErrOf(recs.d).message}
  if(tail&&tail.ok&&tail.d&&tail.d.host_tailnet_address&&!IW.hub){IW.hub=String(tail.d.host_tailnet_address)}IW.hubTried=true}
/* open the wizard: Adopt (mode new) or, for a robot this computer knows, Rebuild (mode rebuild) or Set up again from scratch (mode scratch). The same robot and mode resumes where it stopped. */
/* the robot is installed: forget the answers, show it on Home and select it */
async function iwFinish(){const id=IW.deviceId;iwReset();await loadUnits();if(id&&UNITS.some(u=>u.device_id===id))pick(id);nav('home')}
async function installWizard(o){o=o||{};const mode=['new','rebuild','scratch'].includes(o.mode)?o.mode:(o.robot?'rebuild':'new'),rid=o.robot&&o.robot.device_id||'',key=mode+'|'+String(rid).toLowerCase();
  if(IW.key!==key||IW.done)iwReset();
  Object.assign(IW,{key,mode,robot:o.robot||null});if(o.port)IW.port=o.port;
  const free=()=>{if(typeof USBST!=='undefined')USBST.paused=false};if(typeof USBST!=='undefined')USBST.paused=true;
  try{await iwLoad();await brainRead(IW)}catch(e){console.error(e)}
  const w=wizard({title:mode==='rebuild'?T('Rebuild'):T('Set up your robot'),steps:iwSteps(),state:IW,start:IW.at,full:true,
    onCancel:c=>{IW.at=c.current;iwStop();free();if(IW.phase==='hello')iwFinish()},
    onDone:async c=>{c.save(T('Robot installed'));free();await iwFinish()}});
  const dlg=document.querySelector('dialog.full[open]');if(dlg)dlg.classList.add('iw'); /* a marker so short windows get the compact rules of this wizard only */
  return w}
"""

JS = _JS.replace("__PICS__", json.dumps(PICS)).replace("__CHARS__", json.dumps(_shipped()))

CSS = r"""
.iwpw{display:flex;gap:8px;align-items:flex-end;max-width:34em;margin:0 auto 12px;text-align:left}.iwpw .brf{flex:1 1 auto;min-width:0;margin:0}.iwpw .iwshow{min-height:56px;flex:none}
.iwwifi{display:grid;grid-template-columns:minmax(0,1fr) minmax(0,1fr);gap:0 36px;align-items:start;text-align:left}.iwwifi .iwcol{min-width:0}.iwwifi .iwpw{max-width:none;margin:0 0 10px}.iwwifi .iwchk{justify-content:flex-start;margin:0 0 6px}.iwwifi .iwpwhint,.iwwifi .iwhelp{text-align:left;margin:0 0 10px}.iwwifi .iwmore{margin:6px 0 0}
@media (max-width:860px){.iwwifi{grid-template-columns:1fr}}
.iwwifi .iwhelp{text-align:center;font-size:16px;margin:0 auto 10px}.iwwifi .iwnet{margin:0 auto 6px;max-width:34em;text-align:left}.iwmore{margin:6px 0 0}.iwmore .btn{background:none;border-color:transparent;color:var(--ac);min-height:44px}
.iwchk{display:flex;gap:12px;align-items:center;justify-content:center;margin:0 auto 6px;font-size:clamp(16px,2.2vw,19px);cursor:pointer;text-align:left}.iwchk input{width:24px;height:24px;flex:none;accent-color:var(--ac)}
.iwcharbox .iwprev canvas{width:min(240px,40vw);border-radius:16px;background:#000}.iwtop{display:grid;grid-template-columns:auto minmax(0,1fr);gap:8px 32px;align-items:center;text-align:left;margin:0 0 6px}.iwside .iwabout{margin:0 0 8px;max-width:none}.iwside .iwsws{justify-content:flex-start;margin:4px 0 6px}.iwside .brf{margin:0 0 4px;max-width:none}.iwside .iwsuggest{min-height:40px}.iwside p{margin:0}
@media (max-width:720px){.iwtop{grid-template-columns:1fr;text-align:center}.iwside .iwsws{justify-content:center}}
.iwcharbox .iwabout{margin:6px auto}.iwchars{margin:8px auto 0;max-width:none;grid-template-columns:repeat(6,minmax(0,1fr));gap:10px}.iwchars .wzchar{padding:6px;font-size:16px}
@media (max-width:720px){.iwchars{grid-template-columns:repeat(3,minmax(0,1fr))}}
.iwdot{width:12px;height:12px;border-radius:50%;border:2px solid var(--mut);flex:none;box-sizing:border-box}.iwdot.on{background:var(--ok);border-color:var(--ok)}.iwme{color:var(--mut);font-size:14px}.iwhubp .iwq{margin:0 0 8px}.iwhubp .wfl{max-width:34em;margin:0 auto 10px}.iwhubp .btn{margin:0 auto}.iwtsno{font-weight:600}
.iwpwhint{margin:-6px auto 8px;font-size:15px}.iwpw input:disabled{opacity:.55;cursor:not-allowed}
.iwtseye{display:inline-block;padding:8px 20px;border-radius:99px;background:#1b4fd8;color:#fff;font:800 clamp(18px,2.4vw,24px)/1.3 var(--font);letter-spacing:.02em;box-shadow:0 2px 10px color-mix(in srgb,#1b4fd8 45%,transparent)}.iwaway .iwts{font-weight:800;color:#1b4fd8}.iwlinkbtn{display:inline-flex;align-items:center;justify-content:center;gap:6px;min-height:48px;padding:0 20px;border-radius:14px;border:2px solid var(--ac);color:var(--ac);font-weight:700;list-style:none}.iwlinkbtn::-webkit-details-marker{display:none}
.iwpill{display:flex;align-items:center;justify-content:center;gap:10px;margin:0 auto 10px;padding:10px 18px;border-radius:14px;max-width:34em;font-size:clamp(17px,2.2vw,20px);line-height:1.3;color:var(--fg);border:2px solid transparent}.iwpill b{font-weight:700}
.iwpill .iwpi{flex:none;width:26px;height:26px;border-radius:50%;display:grid;place-items:center;font:700 16px/1 var(--font);color:#fff}
.iwpill.ok{background:color-mix(in srgb,var(--ok) 16%,var(--bg));border-color:color-mix(in srgb,var(--ok) 55%,transparent)}.iwpill.ok .iwpi{background:#1f7a3d}
.iwpill.bad{background:color-mix(in srgb,#e8a100 18%,var(--bg));border-color:color-mix(in srgb,#e8a100 60%,transparent)}.iwpill.bad .iwpi{background:#9a5b00}
.iwpill.busy{background:color-mix(in srgb,#e8a100 14%,var(--bg));border-color:color-mix(in srgb,#e8a100 45%,transparent)}.iwpill.busy .iwpi{border:3px solid #9a5b00;border-top-color:transparent;background:none;animation:iwspin .9s linear infinite;box-sizing:border-box}
@keyframes iwspin{to{transform:rotate(360deg)}}@media (prefers-reduced-motion:reduce){.iwpill.busy .iwpi{animation:none}}
/* the test answers of the AI steps get the same pill look: icon plus text */
.wzres[data-state]{display:flex;align-items:center;gap:10px;padding:8px 14px;border-radius:12px;font-weight:700;color:var(--fg);background:color-mix(in srgb,#e8a100 14%,var(--bg))}.wzres[data-state=ok]{background:color-mix(in srgb,var(--ok) 16%,var(--bg))}.wzres[data-state=bad]{background:color-mix(in srgb,#e8a100 18%,var(--bg))}
.wzres[data-state]::before{content:'';flex:none;width:24px;height:24px;border-radius:50%;display:grid;place-items:center;color:#fff;font:700 15px/24px var(--font);text-align:center;box-sizing:border-box}.wzres[data-state=ok]::before{content:'\2713';background:#1f7a3d}.wzres[data-state=bad]::before{content:'!';background:#9a5b00}.wzres[data-state=busy]::before{border:3px solid #9a5b00;border-top-color:transparent;animation:iwspin .9s linear infinite}
.iwshuf{display:flex;flex-wrap:wrap;gap:6px;align-items:center;margin:0 0 2px}.iwshuf .btn{min-height:44px;padding:0 10px;font-size:15px}.iwshuf .iwshufbtn{background:var(--ac);color:var(--on-ac);border-color:transparent;font-weight:700}.iwshuf .btn:disabled{opacity:.5}.iwlock[aria-pressed=true]{box-shadow:0 0 0 2px var(--ac) inset;font-weight:700}.wzd.full .iwshuf input.iwcode{width:104px;flex:none;min-height:44px;font-size:16px;text-align:center;box-sizing:border-box;padding:0 10px;border-radius:12px;border:2px solid color-mix(in srgb,var(--fg) 40%,transparent);background:var(--bg);color:var(--fg);font:600 16px/1 var(--font);letter-spacing:.12em;text-transform:uppercase}.iwshufmsg{flex:1 1 100%;color:var(--mut);font-size:15px}
.chshuf{margin:0 0 14px}.chshufrow{display:flex;flex-wrap:wrap;gap:8px;align-items:center}.chshufrow .btn{min-height:44px}.chcode{font:600 16px/1 var(--font);letter-spacing:.12em;color:var(--mut)}.chshufcard{display:flex;gap:14px;align-items:center;margin:10px 0 0;padding:10px;border-radius:16px;background:var(--grp)}.chshufcard p{margin:2px 0 0}
.iwtspill{display:inline-block;padding:2px 10px;border-radius:999px;font-size:.78rem;font-weight:600;white-space:nowrap;align-self:center;background:var(--card2);border:1px solid var(--line)}.iwtspill.ok{background:color-mix(in srgb,#35c79a 22%,transparent);border-color:#35c79a}.iwtspill.bad{background:color-mix(in srgb,#e5484d 18%,transparent);border-color:#e5484d}.iwkitfaces{display:grid;gap:8px;grid-template-columns:repeat(auto-fill,minmax(92px,1fr))}.iwkitfaces .tile{padding:5px 5px 6px;font-size:.78rem;gap:4px}.iwkitrow{display:flex;gap:12px;align-items:center;min-height:44px}.iwlevels{margin:8px 0}.iwcharbox .brf{max-width:34em;margin:0 auto 8px;text-align:left}
.iwaway .wzline{max-width:34em}.wzd.full .iwaway .wzline input.wzbig{letter-spacing:0;text-indent:0;text-align:left;font-size:20px}.iwaway .wzlist{max-width:34em;margin:0 auto 12px;text-align:left}
.iwaway .iwset{color:var(--ok);font-weight:600}.iwaway .iwnote{font-size:15px;margin:0 auto 10px}.iwrow{display:flex;gap:12px;align-items:flex-start;justify-content:center;flex-wrap:wrap;max-width:34em;margin:0 auto}.iwrow .iwhow{flex:1 1 14em;text-align:left;margin:0}.iwrow .iwskip{flex:none}
.iwhow summary{cursor:pointer;color:var(--ac);font-weight:600;min-height:44px;display:flex;align-items:center;justify-content:center}
.iwpriv{max-width:34em;margin:0 auto}.iwpriv .wzgreet{margin:0 0 12px;font:700 clamp(24px,4vw,32px)/1.2 var(--font)}
.iwcard{display:flex;flex-direction:column;max-width:34em;margin:0 auto 12px;border-radius:20px;background:var(--grp);text-align:left;overflow:hidden}
.iwline{display:grid;grid-template-columns:minmax(0,9em) minmax(0,1fr) auto;gap:4px 12px;align-items:center;padding:6px 16px;min-height:48px;border-top:1px solid var(--sep)}.iwline:first-child{border-top:0}
.iwline .iwk{color:var(--mut);font:600 15px/1.2 var(--font)}.iwline .iwv{font:600 clamp(17px,2.2vw,20px)/1.3 var(--font);overflow-wrap:anywhere}
.iwline .iwedit{min-height:44px;padding:0 14px;background:none;border-color:transparent;color:var(--ac)}
.iwrel{margin:0 auto;max-width:34em}
.iwcover{background:#000;color:#fff;border-radius:22px;padding:34px 28px 26px;text-align:center;box-shadow:0 8px 30px rgba(0,0,0,.35)}
.iwcover .iwstage{font:700 clamp(26px,4.4vw,40px)/1.2 var(--font);margin:6px 0 16px;color:#fff;font-variant-numeric:tabular-nums}
.iwins.iwcover .upbar{height:14px;border-radius:7px;background:#202028;margin:0 auto 18px;max-width:26em}.iwins.iwcover .upbar i{background:#5aaaff}
.iwins.iwcover p{color:#aab3c6!important}.iwcover .iwtold{color:#cfd6e6}
.iwcover .iwcancel{background:#202028;color:#fff;border-color:#2c2c36}
.iwring{display:block;width:64px;height:64px;margin:0 auto 10px;border-radius:50%;border:5px solid #202028;border-top-color:#5aaaff;animation:iwcalm 2.4s linear infinite}
@keyframes iwcalm{to{transform:rotate(360deg)}}@media (prefers-reduced-motion:reduce){.iwring{animation:none;border-top-color:#5aaaff}}
.iwins{max-width:34em;margin:0 auto}.iwprog .iwstage{margin:0 0 10px;font:600 clamp(19px,2.6vw,24px)/1.3 var(--font);font-variant-numeric:tabular-nums}
.iwprog .upbar{height:12px;border-radius:6px;background:var(--sep);overflow:hidden;margin:0 0 14px}.iwprog .upbar i{display:block;height:100%;width:0;background:var(--ac);transition:width .4s linear}
.iwerr .iwem{font-weight:700;color:var(--bad)}.iwerr .iwfix{color:var(--fg)}
.iwpic{margin:0}.wzart .iwpic img{width:min(360px,80vw,36vh)}
@media (max-height:660px){
 .wzd.iw .wzh{padding-top:8px}.wzd.iw .wzhr{margin-bottom:6px}.wzd.iw .wzc{min-height:36px}.wzd.iw .wzk{margin-top:4px}
 .wzd.iw .wzb{padding-top:0;padding-bottom:4px}.wzd.iw .wzs{font-size:clamp(24px,4.4vw,32px);margin:4px 0 8px}
 .wzd.iw .wzp{font-size:17px;line-height:1.4;margin-bottom:8px}.wzd.iw .wzf{padding-top:6px;padding-bottom:calc(10px + env(safe-area-inset-bottom))}.wzd.iw .wzf .btn{min-height:50px}
 .wzd.iw .brpick{min-height:56px;padding:8px 16px;gap:2px;border-radius:14px}.wzd.iw .brpick b{font-size:19px}.wzd.iw .brpick span{font-size:15px}.wzd.iw .brgrid{gap:8px}
 .wzd.iw .brf{margin-bottom:8px}.wzd.iw .brf input.wzbig,.wzd.iw .iwpw .iwshow{min-height:50px}
 .wzd.iw .iwline{min-height:42px;padding-top:2px;padding-bottom:2px}.wzd.iw .iwcard{margin-bottom:6px}.wzd.iw .iwline .iwedit{min-height:40px}
 .wzd.iw .iwpriv .wzgreet{font-size:22px;margin-bottom:6px}.wzd.iw .wzart{margin:0 0 4px}.wzd.iw .wzart .iwpic img{width:min(240px,60vw,30vh)}.wzd.iw .iwcharbox .iwprev canvas{width:min(180px,50vw)}
 .wzd.iw .wzgreet{font-size:22px}.wzd.iw .wzchars{gap:6px}.wzd.iw .wzchar{padding:4px;font-size:14px}
}
/* nothing to go back to once the robot says hello */
.wzd.iw[data-iwphase=hello] .wzf .btn:not([data-primary]){visibility:hidden}
@media (max-width:760px){.iwline{grid-template-columns:minmax(0,1fr) auto}.iwline .iwk{grid-column:1/-1}}
@media (prefers-reduced-motion:reduce){.iwprog .upbar i{transition:none}}
"""
