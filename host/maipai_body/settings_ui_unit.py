# ruff: noqa: E501
# Placement: host dashboard (the unit layer: this bot's data, rows, pairing and unit pages on top of the shared settings engine)
"""What only this robot adds to the shared settings page engine (``maipai_bot_host.settings_ui``).

The engine draws the shell, the navigation, the search, the row kit and the dialogs. This module is the page script that plugs the bot into it: the robot list and the open
robot (``UNITS``, ``UNIT``), the base read of every row (``CTX``, the overview and the face view), the extra reads (``XLOAD``), the setting rows that are not in a shared module
(``SET.push``), the Home and recovery pages, Get started and the pairing box, the Network tabs, the "ask the robot" reads, the old card panels in the new frame (``legacyView``),
the Face page, the detail pages, and the hooks (``HOOKS``: boot, locks, the offline dimming, the robot selector on top of the left column). The CSS is the part of the old
shell style that only the Home and the face pages use. Placement: host only."""

CSS = r"""
.a2 .col:has(.facecols){max-width:1240px}
.facecols .tiles,.facecols .tiles4{grid-template-columns:repeat(auto-fill,minmax(120px,1fr))}
.facecols{display:grid;grid-template-columns:minmax(0,1fr) minmax(240px,320px);gap:20px;align-items:start}
@media(max-width:900px){.facecols{grid-template-columns:1fr}}
.lvpanel{border:1px solid var(--sep,var(--line));border-radius:14px;padding:14px;position:sticky;top:12px}
.lvpanel h3{margin:0 0 4px;font-size:1rem}
.lvhelp,.lvnote{margin:0 0 10px;font-size:.85rem;opacity:.75}
.lvrow{display:flex;gap:10px;align-items:flex-start;padding:8px;border-radius:10px;cursor:pointer}
.lvrow.on{background:color-mix(in srgb,var(--ac,#4aa3ff) 16%,transparent)}
.lvrow small{display:block;opacity:.75;margin-top:2px}
.lvtx b{font-weight:600}
.lvbadge{display:block;font-size:.72rem;opacity:.75;margin-top:2px}
.tiles4{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:12px;margin:0 0 28px}
.big{display:flex;flex-direction:column;align-items:flex-start;gap:14px;min-height:104px;padding:16px;border:0;border-radius:18px;background:var(--grp);color:var(--fg);font:600 17px/1.2 var(--font);text-align:left;cursor:pointer;transition:transform .15s,background .15s}
.big:hover{background:color-mix(in srgb,var(--grp) 92%,var(--ac))}
.big:active{transform:scale(.98)}
.big .ri{width:36px;height:36px;border-radius:10px}
.big .ri svg{width:20px;height:20px}
.big .ri{background:var(--ac);color:var(--on-ac);display:grid;place-items:center}
.big .ri svg{stroke:currentColor;fill:none;stroke-width:1.9;stroke-linecap:round;stroke-linejoin:round}
.big[aria-pressed=true]{background:var(--ac);color:var(--on-ac)}
.big[aria-pressed=true] .ri{background:var(--on-ac);color:var(--ac)}
.meter2{height:8px;border-radius:99px;background:var(--hover);overflow:hidden;width:140px}
.meter2 i{display:block;height:100%;background:var(--ok);border-radius:99px;transition:width .3s}
.step{display:flex;align-items:center;gap:12px;min-height:48px;padding:6px 16px}
.step.pn{flex-wrap:wrap;padding:10px 16px}
.step.pn .pnb{flex:1 1 100%;padding-left:34px;display:flex;flex-direction:column;gap:8px;align-items:flex-start}
.pnb .r{gap:8px;padding:0;min-height:0}
.step .pb{margin-left:auto;flex:none}
.step .pl{flex:1 1 100%;margin:0;padding-left:34px}
.step .tick{width:22px;height:22px;border-radius:50%;border:2px solid var(--sep);flex:none;display:grid;place-items:center;font-size:13px;color:var(--on-ac)}
.step.done .tick{background:var(--ok);border-color:var(--ok)}
.step.done .rl{color:var(--mut)}
.prof{display:flex;align-items:center;gap:16px;padding:16px;margin:0 0 24px;border-radius:14px;background:var(--grp)}
.prof .ring,.prof .av{width:64px;height:64px;flex:none}
.prof .av{border-radius:50%;background:var(--ac);color:var(--on-ac);display:grid;place-items:center}
.prof .av svg{width:32px;height:32px;stroke:currentColor;fill:none;stroke-width:1.8;stroke-linecap:round;stroke-linejoin:round}
.ring .rg0,.ring .rg1{fill:none;stroke-width:6}
.ring .rg0{stroke:var(--sep)}
.ring .rg1{stroke:var(--ac);stroke-linecap:round;transition:stroke-dashoffset .4s}
.ring .rgt{fill:var(--fg);font:600 15px var(--font)}
.prof .pi{min-width:0}
.prof .pn{font:600 22px/1.2 var(--font);overflow-wrap:anywhere}
.prof .ps{display:flex;align-items:center;gap:6px;color:var(--mut);font-size:15px;line-height:1.5}
.prof .dotl{width:10px;height:10px;border-radius:50%;background:var(--mut);flex:none}
.prof .dotl.on{background:var(--ok)}
.face-send{width:min(92vw,420px);text-align:center;border:1px solid var(--sep);border-radius:18px;background:var(--grp);color:var(--fg);padding:24px;box-shadow:0 18px 56px rgba(0,0,0,.28)}
.face-send::backdrop{background:rgba(0,0,0,.55)}
.face-send img{display:block;width:min(100%,240px);height:auto;margin:0 auto 16px;border-radius:14px;background:#000}
.face-send h2{font-size:1.2rem;margin:0 0 10px}
.face-send p{color:var(--mut);margin:0 0 18px}
.face-send .btns{justify-content:center}
.face-send-spin{width:22px;height:22px;border:3px solid var(--sep);border-top-color:var(--ac);border-radius:50%;animation:face-send-spin .8s linear infinite;margin:0 auto 12px}
@keyframes face-send-spin{to{transform:rotate(360deg)}}
.face-send{height:min(440px,90vh);box-sizing:border-box;overflow:hidden;overscroll-behavior:contain}
.face-send[open]{display:flex;flex-direction:column;align-items:center}
.face-send img{flex:none;width:240px;max-width:100%;aspect-ratio:4/3;object-fit:cover}
.face-send h2{flex:none;width:100%;height:2.7em;overflow:hidden;display:flex;align-items:center;justify-content:center}
.face-send p{flex:1 1 auto;width:100%;min-height:0;overflow:hidden}
.face-send-spin{flex:none}
html:has(dialog.face-send[open]),body:has(dialog.face-send[open]),body:has(dialog.face-send[open]) .pane{overflow:hidden}
@media(prefers-reduced-motion:reduce){.face-send-spin{animation:none}}
.legacy .panel{display:block;animation:none}
.legacy h1.title{display:none}
.legacy .grid,.legacy .two{grid-template-columns:minmax(0,1fr)!important}
.legacy .card{border-radius:14px;box-shadow:none;border:0}
.pv2{border-radius:18px;overflow:hidden;background:#000;margin:0 auto 20px;max-width:340px;line-height:0}
.pv2 canvas{width:100%;height:auto;aspect-ratio:4/3;display:block}
.legacy .card.fold>h3{display:flex;align-items:center;justify-content:space-between;gap:8px;min-height:44px;margin:0;cursor:pointer}
.legacy .card.fold>h3::after{content:"";flex:none;width:8px;height:8px;margin-right:4px;border-right:2px solid var(--mut);border-bottom:2px solid var(--mut);transform:rotate(45deg);transition:transform .15s}
.legacy .card.fold.open>h3::after{transform:rotate(-135deg)}
.legacy .card.fold:not(.open)>*:not(h3){display:none}
.legacy .card.dup>h3:first-child{display:none}
.legacy details.sec{border-top:1px solid var(--sep);margin:0}
.legacy details.sec>summary{cursor:pointer;min-height:44px;display:flex;align-items:center;justify-content:space-between;font-weight:600}
.legacy details.sec>summary::after{content:"";width:8px;height:8px;margin-right:4px;border-right:2px solid var(--mut);border-bottom:2px solid var(--mut);transform:rotate(45deg)}
.legacy details.sec[open]>summary::after{transform:rotate(-135deg)}
.legacy details.sec[open]>summary{margin-bottom:8px}
@media(min-width:861px){.legacy .rx:not(.h) label.f{font-size:0;gap:0}.legacy .rx:not(.h) label.f>*{font-size:.88rem;font-weight:600}}
.awc{background:var(--grp);border-radius:18px;padding:22px 20px;margin:0 0 16px;display:flex;flex-direction:column;gap:6px;align-items:flex-start}
.awc .awk{font:700 40px/1.1 var(--font);letter-spacing:-.02em;margin:0;display:flex;align-items:center;gap:12px}
.awc .awk i{width:14px;height:14px;border-radius:50%;background:var(--mut);flex:none}.awc.on .awk i{background:var(--ok)}.awc.join .awk i{background:var(--warn)}
.awc .awl{margin:0;color:var(--mut)}.awc .awip{margin:0;font:600 20px/1.3 var(--font);font-variant-numeric:tabular-nums}
.awc .awb{margin-top:10px;display:flex;gap:10px;flex-wrap:wrap}
"""

JS = r"""
/* ---- the unit layer on top of the shared settings engine (settings_ui_unit.py) ---- */
const LEG={home:['home',''],remote:['control','remote'],look:['personalize','face'],voice:['personalize','voice'],network:['network',''],behavior:['system','behavior'],play:['control','games'],system:['system','advanced'],packs:['system','packs'],security:['control','lock']};
function go(g){const m=LEG[g];if(m)nav(m[0],m[1])}
function applyAccent(){document.documentElement.style.removeProperty('--accent');if(UNIT)document.documentElement.style.setProperty('--chipc',accentFor(UNIT))}
function drawChips(){drawPick()}
function statLine(u,o){const on=!!u.online;return h('p',{class:'stl'+(on?' on':'')},h('span',{class:'dotl'}),u.name+' '+(on?T('is online'):T('is offline')))}
/* data for the rows (one read, shared by the pages and the search). The engine keeps the read (cx, CXD): the base read is the robot's overview and its face view; a row that needs more names it in x (ch characters, tv away from home, ps the pairing truth, ra remote access and the parent view, fw the unit's version, ww wake word, lk lock, gm games, tm time source, vo voices; b brain, ia interpreter, ws web search and cc language coach are registered by their shared page modules). An answer that does not come leaves null, and the row shows a plain fallback. */
CTX.key=()=>UNIT?UNIT.device_id:'';
CTX.base=async()=>{const id=UNIT.device_id,[ov,fv]=await Promise.all([api(unitPath(id,'overview')),faceView(id)]);return{id,o:ov.ok?ov.d:{reachable:false},v:fv.values||{},fv,baseError:!ov.ok||!!fv.error}};
Object.assign(XLOAD,{vo:()=>api('/api/stackchan/voices'),ch:id=>api(chUrl(id,'')),tv:id=>api(unitPath(id,'travel')),ps:id=>api(unitPath(id,'pairing')),ra:()=>api('/api/stackchan/remote-access'),fw:id=>api(unitPath(id,'firmware')),ww:()=>api('/api/stackchan/wakeword'),lk:id=>api(unitPath(id,'lock')),gm:id=>api(unitPath(id,'games')),tm:id=>api(unitPath(id,'time'))});
Object.assign(NOC,{o:{},v:{},fv:{}});
const dev=body=>save(unitPath(UNIT.device_id,'device'),body);
const svd=c=>c.o.saved||{};
function quietVal(c){const s=svd(c);if(s.quiet_now)return T('On now');const q=s.quiet_schedule;return q&&q.enabled?q.from+' - '+q.to:T('Off')}
const tapGo=to=>to==='picker'?()=>{(()=>{const m=document.getElementById('main');if(m)m.scrollTo({top:0})})();pickMenu()}:tapTo(to);
/* the setting list: one entry per row, used by the pages and by search (plain words and synonyms). page is the front page the row sits on; at names a deeper place when the row is not on the front page. The AI rows (AI, Model and address, Speech) are in the shared aipaths module. */
SET.push(
 {id:'home',page:'home',label:'Home',words:'home general robots dashboard overview all robots hero battery online selected',row:()=>UNIT?vrow(T('Home'),'face','',()=>nav('home','')):null},
 {id:'dashlang',page:'home',label:'Dashboard language',words:'language dashboard screen settings words english spanish french german translate flag',row:()=>UNIT?vrow(T('Dashboard language'),'talk',dashLangNow().native,()=>{nav('home','');setTimeout(()=>{const b=[...document.querySelectorAll('.dl')].find(x=>x.offsetParent);if(b)b.click()},400)}):null},
 {id:'language',page:'personalize',label:'Language',words:'language robot english spanish french german words screen speak talk shows',row:c=>{const id=UNIT.device_id,vals=c.v||{},ls=(c.fv&&c.fv.choices&&c.fv.choices.lang)||LANGS_ALL,sel=h('select',{'aria-label':T('Language'),style:gray,onchange:async e=>{const old=vals.lang,r=await save(facePath(id),{screen_lang:e.target.value});if(r.ok)vals.lang=e.target.value;else e.target.value=old}});
  if(!vals.lang)sel.append(h('option',{value:'',selected:true},T('Not set')));for(const l of ls)sel.append(h('option',{value:l,selected:l===vals.lang},S['settings.lang.'+l]||l));return h('div',{class:'rw'},rowEl({label:T('Language'),icon:'talk',control:sel,chev:true}),h('div',{class:'rh'},T("What the robot speaks and shows. Not this screen's language.")))}},
 {id:'time',page:'system',label:'Time',words:'time clock zone time zone time server ntp sntp sync date hour source',x:['tm'],row:c=>{const t=c.x.tm;return UNIT?vrow(T('Time'),'gear',t&&t.source?(t.source==='host'?T('This computer'):t.source):'',()=>nav('system','time'),T('This computer')):null}},
 {id:'quiet',page:'personalize',label:'Quiet',words:'quiet silent sleep mute hush night mode schedule bedtime hours do not disturb focus',row:c=>vrow(T('Quiet'),'moon',quietVal(c),()=>nav('personalize','quiet'),T('Off'))},
 {id:'quietnow',page:'personalize',at:'quiet',label:'Quiet now',words:'quiet now silent mute hush do not disturb',row:c=>swRow(T('Quiet now'),svd(c).quiet_now,async on=>(await dev({quiet_now:on})).ok,{icon:'moon',help:T('Holds until you turn it off. Alarms and timers you set still ring.')})},
 {id:'volume',page:'personalize',label:'Volume',words:'sound loud louder quieter speaker audio',row:c=>{const sv=svd(c),hint=h('p',{class:'rh volhint',role:'status'}),muted=sv.muted===true;
   const show=x=>{hint.textContent=x===0?T('Volume is 0: the robot will not be heard.'):(muted?T('This robot is saved as muted: it may not answer.'):'');hint.hidden=!hint.textContent};
   const el=slRow(T('Volume'),0,100,5,sv.volume??70,x=>x+'%',async x=>{const r=await dev({volume:x});show(x);return r},{icon:'vol'});show(sv.volume??70);
   const inp=el.querySelector('input[type=range]');if(inp)inp.addEventListener('input',()=>show(+inp.value));
   return h('div',{class:'vrow'},el,hint)}},
 {id:'brightness',page:'personalize',label:'Screen brightness',words:'dim bright light display screen',row:c=>slRow(T('Screen brightness'),10,100,5,svd(c).brightness??100,x=>x+'%',x=>dev({brightness:x}),{icon:'sun'})},
 {id:'music',page:'personalize',label:'React to music',words:'music dance react eyes move moving talking noise meeting still sway nod',row:c=>swRow(T('React to music'),!!((c.o.saved||{}).dance_to_music),async on=>{const r=await dev({dance_to_music:on});if(r.ok){if(!c.o.saved)c.o.saved={};c.o.saved.dance_to_music=on;if(r.d&&r.d.status)toast(T('pol.dance.status.'+r.d.status))}return r.ok},{icon:'talk',help:T('Off keeps the robot still when it hears talking or room noise.')})},
 {id:'captions',page:'personalize',label:'Captions',words:'captions subtitles words text screen show',row:c=>swRow(T('Captions'),!!c.v.captions,async on=>{const r=await save(facePath(UNIT.device_id),{captions:on});if(r.ok)c.v.captions=on;return r.ok},{icon:'talk'})},
 {id:'start',page:'personalize',label:'Start from',words:'character characters persona personality identity personalize pick copy edit ready made voice together',x:['ch'],row:c=>{const a=c.x.ch&&(c.x.ch.characters||[]).find(k=>k.active);return vrow(T('Start from'),'box',a?a.name:'',()=>nav('personalize','start'),c.x.ch?T(T('Plain')):T('Not set'))}},
 {id:'name',page:'personalize',label:'Name',words:'name call rename robot identity personalize',row:()=>{const u=UNIT,nm=h('input',{class:'tx',type:'text',value:u.name,maxlength:40,'aria-label':T('Name'),style:'color:var(--mut)',onchange:async e=>{const r=await unitSet(u.device_id,{name:e.target.value});if(r.ok){u.name=e.target.value;drawPick()}else e.target.value=u.name}});return rowEl({label:T('Name'),icon:'people',control:nm,chev:true})}},
 {id:'face',page:'personalize',label:'Face',words:'face eyes look appearance character personalize',row:c=>vrow(T('Face'),'face',c.fv&&c.fv.look?c.fv.look.label:'',()=>nav('personalize','face'),'')},
 {id:'clock',page:'personalize',label:'Clock look',words:'clock time digits style color font flip desk ring classic idle personalize',row:()=>vrow(T('Clock look'),'M12 3a9 9 0 100 18 9 9 0 000-18zM12 7v5l3 2','',()=>nav('personalize','clock'),'')},
 {id:'shortcuts',page:'personalize',label:'Shortcuts',words:'shortcuts buttons stream deck grid swipe page lights game dance home assistant personalize',row:()=>vrow(T('pg.sc.title'),'check','',()=>nav('personalize','shortcuts'),'')},
 {id:'voice',page:'personalize',label:'Voice',words:'voice speed pitch speaking talk faster slower wait noise listen personalize',x:['vo'],row:c=>{const d=c.x&&c.x.vo;let nm='';if(d&&Array.isArray(d.voices)){const cur=UNIT.speech_voice||d.default||'';const v=d.voices.find(x=>x.id===cur)||d.voices.find(x=>x.id===d.default);nm=v&&v.name&&v.id!==''?v.name:''}const sp=UNIT.speech_speed||1,spd=sp===1?'':sp.toFixed(2)+'x';return vrow(T('Voice'),'mic',nm?(spd?nm+' \u00b7 '+spd:nm):(sp===1?T('Normal'):sp.toFixed(2)+'x'),()=>nav('personalize','voice'),T('Normal'))}},
 {id:'talks',page:'personalize',label:'How it talks',words:'persona personality character identity prompt style talk talks words personalize',x:['ch'],row:c=>{const ch=c.x.ch;if(!ch||ch.route!=='own')return null;return vrow(T('How it talks'),'talk',(UNIT.persona||'').trim(),()=>nav('personalize','talks'),T(T('Plain')))}},
 {id:'wakeword',page:'personalize',label:'Wake word',words:'wake word phrase hey name call listen personalize',x:['ww'],row:c=>{const w=c.x.ww;return w&&w.enabled?vrow(T('Wake word'),'mic',w.installed?w.installed.word:'',()=>nav('personalize','wakeword'),T('Off')):null}},
 {id:'wifi',page:'network',label:'Wi-Fi',words:'wifi network internet connect connection offline router',row:()=>vrow('Wi-Fi','wifi',UNIT.online?T('Connected'):(UNIT.wifi==='set'?T('Not connected yet'):T('Not set')),()=>goNet('wifi'),T('Not set'))},
 {id:'away',page:'network',label:'Away from home',words:'away tailscale private network travel trip remote outside vpn',x:['tv'],row:c=>{const t=c.x.tv;return vrow(T('Away from home'),'remote',t&&t.available?(t.enabled?T('On'):(t.ready_to_use?T('Off'):T('Not set'))):'',()=>goNet('away'),T('Off'))}},
 {id:'pair',page:'network',label:'Pair a robot',words:'pair add new robot code connect paired',x:['ps'],row:c=>vrow(T('Pair a robot'),'plus',c.x.ps?c.x.ps.status:'',()=>nav('network','pair'))},
 {id:'robots',page:'network',label:'Paired robots',words:'paired robots list home hub address id',row:()=>vrow(T('Paired robots'),'people',String(UNITS.length),()=>nav('network','robots'),'0')},
 {id:'check',page:'network',label:'Run a check',words:'check test connection network problem fix',row:()=>vrow(T('Run a check'),'check','',()=>nav('network','check'))},
 {id:'mic',page:'control',label:'Microphone off',words:'mute microphone mic listening privacy',row:c=>swRow(T('Microphone off'),c.o.privacy?c.o.privacy.mute:UNIT.muted,async on=>(await dev({mute:on})).ok,{icon:'mic',help:T('The robot stops listening, even for its wake word.')})},
 {id:'camera',page:'control',label:'Camera off',words:'camera vision privacy see watch photo',row:c=>swRow(T('Camera off'),c.o.privacy?c.o.privacy.vision_off:false,async on=>(await dev({vision_off:on})).ok,{icon:'cam',off:!c.o.privacy,help:T('The robot cannot see anything while this is on.')})},
 {id:'lock',page:'control',label:'Lock',words:'passcode code pin lock screen kids parent',x:['lk'],row:c=>vrow(T('Lock'),'lock',c.x.lk&&c.x.lk.has_code!=null?onOff(c.x.lk.has_code===true):'',()=>nav('control','lock'),T('Off'))},
 {id:'remote',page:'control',label:'Remote control',words:'remote drive move say talk speak look around control browser dance find my robot beacon photo',row:()=>vrow(T('Remote control'),'remote',UNIT.online?T('Online'):T('Offline'),()=>nav('control','remote'),T('Offline'))},
 {id:'find',page:'control',at:'remote',label:'Find my robot',words:'find my robot lost where beacon sound locate remote',row:()=>vrow(T('Find my robot'),'remote','',()=>nav('control','remote'))},
 {id:'games',page:'control',label:'Games',words:'game play scores jokes riddles trivia fun',x:['gm'],row:c=>vrow(T('Games'),'game',c.x.gm&&c.x.gm.games?String(c.x.gm.games.length):'',()=>nav('control','games'),UNIT.online?'':T('Offline'))},
 {id:'updates',page:'system',label:'Updates',words:'update upgrade version new release install check',row:()=>vrow(T('Updates'),'plus',UNIT&&UNIT.firmware_version?UNIT.firmware_version:'',()=>UNIT?nav('system','updates'):nav('network','pair'),S['settings.firmware.unknown'])},
 {id:'status',page:'system',label:'Status',words:'status health problem working ok check',row:()=>vrow(T('Status'),'check',UNIT?(UNIT.online?T('Online'):T('Offline')):'',()=>{location.href='/health'},T('Offline'))},
 {id:'onrobot',page:'system',label:'On my robot',words:'installed packs on robot what is on my robot',row:()=>vrow(T('On my robot'),'box','',()=>{location.href='/on-my-robot'})},
 {id:'about',page:'system',label:'About',words:'about license legal version support credits',row:()=>vrow(T('About'),'info',HOSTV,()=>{location.href='/about'})},
 {id:'support',page:'system',label:'Support the project',words:'support sponsor donate github sponsors help project',row:()=>rowEl({label:T('Support the project'),icon:'people',go:()=>window.open('https://github.com/sponsors/JesseWebDotCom','_blank','noopener,noreferrer')})},
 {id:'advanced',page:'system',label:'Advanced',words:'advanced more rare settings',row:()=>vrow(T('Advanced'),'gear','',()=>nav('system','advanced'))},
 /* rarer settings: found by search, and listed under System, Advanced */
 {id:'packs',page:'system',at:'advanced',label:'Packs library',words:'packs languages look packs character pack pictures sounds overlays download library',row:()=>vrow(T('Packs library'),'box','',()=>nav('system','packs'))},
 {id:'behavior',page:'system',at:'advanced',label:'Behavior',words:'behavior head movement idle turn faces timers alarms clock people reactions dance',row:()=>vrow(T('Behavior'),'gear','',()=>nav('system','behavior'))},
 {id:'reset',page:'system',at:'advanced',label:'Reset',words:'reset restore factory erase start over',row:()=>vrow(T('Reset'),'lock','',()=>nav('system','reset'))},
 {id:'details',page:'system',at:'advanced',label:'Diagnostics',words:'diagnostics details memory storage version tag host',row:()=>vrow(T('Diagnostics'),'info','',()=>nav('system','details'))},
 {id:'access',page:'system',at:'advanced',label:'Remote access',words:'who can control paired controllers access phone safety policy activity log',row:()=>vrow(T('Remote access'),'key','',()=>nav('system','access'))},
 {id:'family',page:'system',at:'advanced',label:'Family',words:'family parent parents child kids safety view activity phone code controlled',x:['ra'],row:c=>vrow(T('Family'),'people',c.x.ra&&c.x.ra.enabled!=null?onOff(c.x.ra.enabled===true):'',()=>nav('system','family'),T('Off'))},
 {id:'link',page:'system',at:'advanced',label:'Encrypted link',words:'encrypted link secure tls safety policy private connection',row:()=>vrow(T('Encrypted link'),'lock','',()=>nav('system','link'))}
);
function drawPick(){applyLocks()}
function pickMenu(){lcToggle()}
function pick(id){UNIT=UNITS.find(u=>u.device_id===id)||UNITS[0];try{sessionStorage.setItem('unit',UNIT.device_id)}catch(e){}applyAccent();drawPick();BUILT={};BUILDP={};FIND=null;for(const g of GROUPS){const p=panels[g];if(p)p.querySelectorAll(':scope>:not(h1)').forEach(n=>n.remove())}CXD.k='';render()}
const LOCKNAV=new Set(['personalize','ai','network','control','system']);
function navLocked(id){return LOCKNAV.has(id)&&!UNITS.length}
function need(){return h('div',{class:'rows'},h('p',{class:'empty2'},T('Add your first robot to begin.')),h('div',{class:'r go',onclick:()=>nav('network','pair')},h('span',{class:'rl'},T('Pair your robot')),chev()))}
Object.assign(PAGE2,{home:v=>homePage(v),recovery:v=>recoveryPage(v)});
/* Get started: the required steps (GSTART), each one click away; one open step shows alone. The card and its ring go away when every required step is done. "Paired" means the six-digit key pairing. */
function PICKED(){try{return!!sessionStorage.getItem('unit')}catch(e){return false}}
function REMOTED(){try{return localStorage.getItem('remoted.'+UNIT.device_id)==='1'}catch(e){return false}}
/* the pairing truth (lane pairtruth): the tick is true only when the robot says it holds a pairing key and this computer holds the same one; an old token record on this computer proves nothing */
function startState(c){const t=c.x.tv,b=c.x.b,awayOn=!!(t&&t.available);
 const ps=c.x.ps,done={pair:!!(ps&&ps.state==='paired'),robot:!!UNIT&&(UNITS.length<2||PICKED()),wifi:UNIT.wifi==='set'||!!UNIT.online,brain:!!(b&&b.mode&&b.mode!=='none'),look:LOOKED(),remote:REMOTED(),away:!awayOn||!!t.ready_to_use};
 const req=GSTART.filter(s=>!s.optional);return{done,ps,total:req.length,got:req.filter(s=>done[s.id]).length,left:req.filter(s=>!done[s.id])}}
function ringEl(got,total){const NS='http://www.w3.org/2000/svg',el=(tag,a)=>{const n=document.createElementNS(NS,tag);for(const k in a)n.setAttribute(k,a[k]);return n},R=26,C=2*Math.PI*R;
 const s=el('svg',{viewBox:'0 0 64 64',class:'ring',role:'img','aria-label':T('Get started')+' '+got+'/'+total});
 s.append(el('circle',{cx:32,cy:32,r:R,class:'rg0'}),el('circle',{cx:32,cy:32,r:R,class:'rg1','stroke-dasharray':C.toFixed(1),'stroke-dashoffset':(C*(1-got/total)).toFixed(1),transform:'rotate(-90 32 32)'}));
 const tx=el('text',{x:32,y:37,'text-anchor':'middle',class:'rgt'});tx.textContent=got+'/'+total;s.append(tx);return s}
function startCard(st){const done=st.done,list=st.left.length===1?st.left:GSTART.filter(s=>!s.optional);
 const rows=list.map(s=>{const d=!!done[s.id],ps=st.ps;
  if(s.id==='pair'&&!d&&ps&&UNIT){
   if(ps.state==='unknown')return h('div',{class:'step'},h('span',{class:'tick'}),h('span',{class:'rl'},T(s.label)),h('span',{class:'rv'},ps.line));
   if(ps.button)return h('div',{class:'step pn'},h('span',{class:'tick'}),h('span',{class:'rl'},T(s.label)),h('button',{type:'button',class:'btn pri pb',onclick:e=>pairWizard(UNIT,()=>render(),e.currentTarget)},ps.button),ps.line?h('p',{class:'sub pl'},ps.line):null)}
  return h(d?'div':'button',{class:'step'+(d?' done':' go r'),type:d?null:'button',onclick:d?null:tapGo(s.to)},h('span',{class:'tick'},d?SVG(IC.check):null),h('span',{class:'rl'},T(s.label)),d?null:chev())});
 return grp(T('Get started'),...rows)}
/* Pair now: the same box in Get started, the Away tab and the Network pairing page. The words come from the server (ps: the explaining line, the button, the digit instructions, the Keep and timeout lines).
   The button asks the robot to start the exchange (the answer has no digits: the robot shows six digits on its own screen); the digit field takes them. After a good approval the page says to tap Keep on the robot
   and shows Waiting, polling the pairing state every 3 s, until the result (a tick) or 330 s. Forget pairing asks first, then erases the key on the robot and on this computer. */
const PAIRNOTE={};
/* the countdown line of the six-digit prompt: whole minutes while there are 2 or more, then plain words */
function pairLeft(s){return s<=0?'':s>=120?T('About {n} minutes left.').replace('{n}',Math.round(s/60)):s>=60?T('Less than 2 minutes left.'):T('Less than a minute left.')}
function pairNowBox(u,ps,after,o){o=o||{};const id=u.device_id,box=h('div',{class:'pnb'});let timer=0;
  const reread=()=>{delete CXD.x.ps;CXD.t=0;if(after)after();else render()};
  const stop=()=>{if(timer){clearInterval(timer);timer=0}};
  const say=(...lines)=>box.replaceChildren(...lines.map(t=>h('p',{class:'sub',role:'status'},t)));
  const forgetBtn=()=>h('button',{class:'btn bad',type:'button',onclick:async()=>{if(!await ask(ps.forget_ask,ps.forget_button))return;
   const r=await api(unitPath(id,'pair-forget'),{});if(!r.ok){toast((r.d&&r.d.error)||T('net_error'),'bad');return}
   PAIRNOTE[id]=r.d.message;toast(r.d.message);reread()}},ps.forget_button);
  const tooLong=()=>{stop();box.replaceChildren(h('p',{class:'sub',role:'status'},ps.too_long),btn);watch()};
  const waiting=t0=>{say(ps.after_approve,ps.waiting+' ...');stop();
   timer=setInterval(async()=>{if(!document.body.contains(box)){stop();return}
    const r=await api(unitPath(id,'pairing'));
    if(r.ok&&r.d.tick){stop();PAIRNOTE[id]='';toast(T('pair.paired'));reread();return}
    if(Date.now()-t0>ps.total_s*1000||(r.ok&&!r.d.running))tooLong()},3000)};
  /* the six digits are on the robot: ask for them at once and count down from the seconds the robot reports (330 at the start); at zero say the too-slow line */
  const digits=(t0,left)=>{stop();const end=Date.now()+left*1000,line=h('p',{class:'sub',role:'status'}),
    tick=()=>{const s=Math.ceil((end-Date.now())/1000);if(s<=0){tooLong();return}line.textContent=T('Type the six digits shown on the robot.')+' '+pairLeft(s)};
   const inp=h('input',{class:'tx',type:'text',inputmode:'numeric',maxlength:6,autocomplete:'one-time-code',placeholder:'000000','aria-label':T('Type the six digits shown on the robot.')});
   box.replaceChildren(line,h('div',{class:'r'},inp,h('button',{class:'btn',type:'button',onclick:async()=>{
    const x=await api('/api/stackchan/pairings/code-entry',{device_id:id,code:inp.value.trim()});
    if(!x.ok){toast((x.d&&x.d.error)||T('pair.error'),'bad');return}
    waiting(t0)}},T('pair.approve'))));tick();
   timer=setInterval(()=>{if(!document.body.contains(box)){stop();return}tick()},1000);inp.focus()};
  /* the robot's own event (link_pair_waiting) reaches this page through the pairing state: while the box is idle it looks every 3 s and shows the prompt as soon as the robot says it waits */
  const watch=()=>{if(!ps.button)return;stop();
   timer=setInterval(async()=>{if(!document.body.contains(box)){stop();return}
    const r=await api(unitPath(id,'pairing'));if(r.ok&&r.d.unit_waiting&&r.d.expires_s>0&&!r.d.tick)digits(Date.now(),r.d.expires_s)},3000)};
  /* o.auto starts the exchange as the box opens (the pairing wizard) and says a refusal inside the box; o.wizard makes the button open the pairing wizard instead of starting here (the Network pair page) */
  const start=async()=>{btn.disabled=true;const t0=Date.now(),r=await api(unitPath(id,'pair-start'),{});btn.disabled=false;
   if(!r.ok){const m=(r.d&&r.d.error)||T('net_error');if(o.auto)box.replaceChildren(h('p',{class:'sub',role:'alert'},m),btn);else toast(m,'bad');
    if(r.d&&r.d.code==='has_key'&&!box.querySelector('.fg'))box.append(h('div',{class:'r fg'},forgetBtn()));return}
   PAIRNOTE[id]='';digits(t0,ps.total_s)};
  const btn=h('button',{class:'btn',type:'button',onclick:()=>{if(o.wizard)pairWizard(u,after,btn);else start()}},ps.button);
  const note=ps.notice||PAIRNOTE[id];if(ps.notice)PAIRNOTE[id]=ps.notice;
  box.append(...[note?h('p',{class:'sub'},note):(ps.line?h('p',{class:'sub'},ps.line):null),btn,ps.can_forget?h('div',{class:'r fg'},forgetBtn()):null].filter(Boolean));
  if(ps.unit_waiting&&ps.expires_s>0)digits(Date.now(),ps.expires_s);else if(o.auto){say(T('Asking your robot...'));start()}else watch();return box}
/* the Network page: two tabs, the last one chosen is kept in this browser; a link that names a tab opens that tab */
const NETTABS=[['wifi','Wi-Fi'],['away','Away from home']];
const NETTAB={away:null};
function netTab(){try{const t=localStorage.getItem('nettab');if(NETTABS.some(x=>x[0]===t))return t}catch(e){}return'wifi'}
function setNetTab(t){try{localStorage.setItem('nettab',t)}catch(e){}}
function goNet(t,swap){setNetTab(t);if(swap){location.replace('#network/wifi');return}nav('network','wifi')}
function netTabs(cur){return h('div',{class:'nt'},sgEl(T('Network'),NETTABS.map(x=>({v:x[0],t:T(x[1])})),cur,k=>{setNetTab(k);render();return true},true))}
function LOOKED(){try{return localStorage.getItem('looked.'+UNIT.device_id)==='1'}catch(e){return false}}
/* ---- ask the robot (fwexpect) ---- */
/* Calls that reach the robot get a 4 second limit. The last answer is kept in memory per path, so a page opens with the last known state at once, marked, while the fresh call runs. */
let ASK_MS=4000;const LASTK={},ASKING={};
async function apiT(path,body){const ac=new AbortController(),tm=setTimeout(()=>ac.abort(),ASK_MS);
 try{const url=body===undefined?path+(path.includes('?')?'&':'?')+'lang='+LANG:path;
  const r=await fetch(url,Object.assign({signal:ac.signal},body===undefined?{}:{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(Object.assign({},BASE,body))}));
  let d={};try{d=await r.json()}catch(e){}return{ok:r.ok,d,status:r.status}}
 catch(e){return{ok:false,timeout:ac.signal.aborted,d:{error:T('net_error')}}}finally{clearTimeout(tm)}}
function askUnit(path){if(ASKING[path])return ASKING[path];
 const p=(async()=>{const r=await apiT(path);if(r.ok){LASTK[path]=r.d;return{ok:true,d:r.d}}
  return LASTK[path]!==undefined?{ok:true,d:LASTK[path],stale:true,timeout:!!r.timeout}:{ok:false,d:r.d,timeout:!!r.timeout}})();
 ASKING[path]=p;p.then(()=>{delete ASKING[path]},()=>{delete ASKING[path]});return p}
async function askRobot(box,paths,draw){
 const keys=Object.keys(paths),last={};let seen=true;
 for(const k of keys){if(LASTK[paths[k]]===undefined)seen=false;else last[k]={ok:true,d:LASTK[paths[k]],stale:true}}
 if(seen){const body=h('div');draw(body,last);box.replaceChildren(h('p',{class:'rh',role:'status','aria-live':'polite'},T('Asking your robot...')+' '+T('Showing the last known state.')),body)}
 else box.replaceChildren(askLine(T('Asking your robot...')));
 const got=await Promise.all(keys.map(k=>askUnit(paths[k]))),res={};keys.forEach((k,i)=>{res[k]=got[i]});
 const body=h('div');draw(body,res);
 box.replaceChildren(...(got.some(r=>r.timeout||r.stale)?[h('p',{class:'rh',role:'status'},T('Your robot did not answer. Showing what was last known. Try again.')),h('button',{class:'btn',type:'button',onclick:()=>askRobot(box,paths,draw)},T('Try again'))]:[]),body)}
OWNASK.add('personalize/start');OWNASK.add('personalize/face');OWNASK.add('network/pair');
/* ---- end ask the robot ---- */
/* detail views */
/* the old cards inside the new frame: the first card of each tab stays open, the others are one tap-to-open title row each (nothing is removed) */
function foldCards(p){const cards=[...p.querySelectorAll('section.card')].filter(c=>!c.parentElement.closest('section.card')&&!c.dataset.adv&&!c.dataset.fold),seen=new Set();
 for(const c of cards){const t=c.querySelector(':scope>h3'),k=p._ownTab?p._ownTab.get(c):0;if(!t)continue;if(!seen.has(k)){seen.add(k);continue}
  c.dataset.fold='1';c.classList.add('fold');t.setAttribute('role','button');t.tabIndex=0;t.setAttribute('aria-expanded','false');
  const tog=()=>t.setAttribute('aria-expanded',String(c.classList.toggle('open')));t.addEventListener('click',tog);t.addEventListener('keydown',e=>{if(e.key==='Enter'||e.key===' '){e.preventDefault();tog()}})}}
/* one long card: the text under the title goes behind About this, and each heading with its content becomes a closed section */
function foldHeads(c){c.classList.add('dup');const desc=c.querySelector(':scope>p.hint');
 for(const hd of [...c.children].filter((k,i)=>i>0&&k.tagName==='H3')){const body=[];let n=hd.nextElementSibling;while(n&&n.tagName!=='H3'&&!n.matches('p.hint,.btns')){body.push(n);n=n.nextElementSibling}
  hd.replaceWith(h('details',{class:'sec'},h('summary',{},hd.textContent),...body))}
 if(desc)desc.replaceWith(h('details',{class:'sec'},h('summary',{},T('About this')),desc.cloneNode(true)))}
function legacyView(g,title,page){return async v=>{add(v,...detailHead(title,page));const p=panels[g];const box=h('div',{class:'legacy'});add(v,box);box.append(p);
  if(!BUILT[g]&&UNIT){BUILT[g]=true;BUILDP[g]=Promise.resolve(BUILDERS[g](p,UNIT)).then(()=>layoutPanel(g)).catch(e=>{toast(T('net_error'),'bad');console.error(e)})}await BUILDP[g];foldCards(p)}}
function lookDraw(v,r){
 const req=Promise.all([api('/api/stackchan/kit-faces'),faceView(UNIT.device_id),api('/api/stackchan/kit-support/'+encodeURIComponent(UNIT.device_id))]);req.then(([x,fv,ks])=>{if(!x.ok){add(v,h('p',{class:'empty2'},x.d.error||T('net_error')));return}
 const data=x.d,rows=h('div',{class:'tiles',role:'radiogroup','aria-label':T('Choose a face')}),id=UNIT.device_id,tiles=[];
 let current=(fv&&fv.look&&fv.look.recipe)||data.default||'bigeyes';
 let sending=false;
 const markCurrent=recipe=>tiles.forEach(t=>t.setAttribute('aria-checked',String(t.dataset.recipe===recipe||t.dataset.character&&recipe.indexOf(t.dataset.character+'-L')===0)));
 const sendImg=h('img',{alt:'',width:240,height:180}),sendTitle=h('h2',{'id':'face-send-title'}),sendSpin=h('div',{class:'face-send-spin','aria-hidden':'true'}),sendText=h('p',{'aria-live':'polite'});
 const sendDialog=h('dialog',{class:'face-send',role:'dialog','aria-live':'polite','aria-labelledby':'face-send-title'},sendImg,sendTitle,sendSpin,sendText);sendDialog.addEventListener('click',e=>{if(e.target===sendDialog)sendDialog.close()});sendDialog.addEventListener('close',()=>{if(sendDialog._returnFocus&&sendDialog._returnFocus.isConnected)sendDialog._returnFocus.focus({preventScroll:true})});
 const showSending=(recipe,entry,tile,pending,message)=>{const name=entry.name.replace(/(^|\s)\S/g,c=>c.toUpperCase());sendDialog._returnFocus=tile;sendImg.src=kitSrc(recipe,'neutral');sendTitle.textContent=(pending?T('face.drawing_title'):T('face.sending_title')).replace('{name}',name);sendText.textContent=message||T('face.sending');if(!sendDialog.open)sendDialog.showModal()};
 let tok=0;
 const settle=async(recipe,previous)=>{const mine=++tok,w=await waitForFace(api,id,recipe,{canceled:()=>mine!==tok});if(w.result==='canceled')return;if(sendDialog.open)sendDialog.close();
  if(w.result==='ready'){current=w.recipe||recipe;markCurrent(current);paintLevels();toast(T('Saved'))}
  else if(w.result==='failed'){current=previous;markCurrent(previous);paintLevels();toast(w.error||T('net_error'),'bad')}
  else toast(T('face.still_drawing'))};
 const tabOfFace=id=>{const f=(data.faces||[]).find(x=>x.id===id||(x.character&&String(id).indexOf(x.character+'-L')===0));return f?(data.tabs||[]).find(x=>x.id===f.tab):null};
 const saveRecipe=async(recipe,tile,entry)=>{if(sending)return false;sending=true;tok++;const previous=current;if(tile){markCurrent(recipe);const nt=tabOfFace(recipe),ot=tabOfFace(previous);showSending(recipe,entry||data.faces.find(x=>x.id===recipe)||{name:recipe},tile,false,nt&&ot&&nt.pack!==ot.pack?T('face.pack_installing').replace('{tab}',T(nt.label)):T('face.sending'))}tiles.forEach(t=>t.disabled=true);const z=await api('/api/stackchan/faces/'+encodeURIComponent(id)+'/recipe',{recipe});tiles.forEach(t=>t.disabled=false);sending=false;if(!z.ok){if(tile)markCurrent(previous);if(sendDialog.open)sendDialog.close();toast(z.d.error||T('net_error'),'bad');return false}current=recipe;if(z.d.pending){showSending(recipe,entry||data.faces.find(x=>x.id===recipe)||{name:recipe},tile,true,z.d.message||T('face.sending'));settle(recipe,previous)}else{if(sendDialog.open)sendDialog.close();toast(z.d.message||T('Saved'))}return true};

 const LV=[3,2,1,0],LVN={3:T('Full look'),2:T('Simple'),1:T('Basic'),0:T('Plain')},LVF={3:5,2:4,1:3,0:2},LVD={3:T('face.lvl3'),2:T('face.lvl2'),1:T('face.lvl1'),0:T('face.lvl0')};
 const lvOf=r=>{const m=/-L(\d)$/.exec(r||'');return m?+m[1]:null};
 let level=lvOf(current)!=null?lvOf(current):3;
 const panel=h('aside',{class:'lvpanel','aria-label':T('face.lvl_title')}),badges=[];
 const curChar=()=>{const t=tiles.find(x=>x.dataset.character&&current.indexOf(x.dataset.character+'-L')===0||x.dataset.recipe===current&&x.dataset.character);return t||null};
 const paintLevels=()=>{panel.replaceChildren(h('h3',null,T('face.lvl_title')),h('p',{class:'lvhelp'},T('face.lvl_help')));const cc=curChar();
  for(const n of LV){const r=h('input',{type:'radio',name:'face-detail-level',value:String(n),checked:level===n,onchange:()=>pickLevel(n)});panel.append(h('label',{class:'lvrow'+(level===n?' on':'')},r,h('span',{class:'lvtx'},h('b',null,LVN[n]+' · '+LVF[n]+' '+T('face.lvl_features')),h('small',null,LVD[n]))))}
  panel.append(h('p',{class:'lvnote'},cc?T('face.lvl_now').replace('{name}',cc.title).replace('{level}',LVN[lvOf(current)!=null?lvOf(current):3]):T('face.lvl_calm')));
  for(const b of badges){const own=b.t.dataset.character&&current.indexOf(b.t.dataset.character+'-L')===0||b.t.dataset.recipe===current;b.s.textContent=own&&lvOf(current)!=null?LVN[lvOf(current)]:own?LVN[3]:LVN[level]}};
 const pickLevel=async n=>{const old=level;level=n;paintLevels();const cc=curChar();if(cc){const ok=await saveRecipe(cc.dataset.character.toLowerCase()+'-L'+n,cc,data.faces.find(x=>x.id===cc.dataset.recipe)||{name:cc.dataset.character});if(!ok){level=old;paintLevels()}else paintLevels()}};
 for(const f of data.faces||[]){const title=f.name.replace(/(^|\s)\S/g,c=>c.toUpperCase()),own=f.id===current||(f.character&&current.indexOf(f.character+'-L')===0),
  img=h('img',{src:kitSrc(f.id,'neutral'),alt:'',width:160,height:120,loading:'lazy',style:'width:100%;height:auto;border-radius:10px;background:#000;display:block'}),
  b=h('button',{type:'button',role:'radio',class:'tile','aria-checked':String(own),title,onclick:async()=>{if(sending)return;if(f.kind==='character'){const prev=level;const ok=await saveRecipe(f.character.toLowerCase()+'-L'+level,b,f);if(ok)paintLevels()}else{const ok=await saveRecipe(f.id,b,f);if(ok)paintLevels()}}},img,title);b.title=title;b.dataset.recipe=f.id;if(f.character)b.dataset.character=f.character;tiles.push(b);rows.append(b)}
 for(const t of tiles)if(t.dataset.character){const sp=h('span',{class:'lvbadge'});t.append(sp);badges.push({t,s:sp})}
 paintLevels();
 const tabs=data.tabs||[];let tabId=(tabs.find(x=>x.id===((data.faces||[]).find(f=>f.id===current||(f.character&&current.indexOf(f.character+'-L')===0))||{}).tab)||tabs[0]||{}).id;
 const tabBar=h('div',{class:'subtabs facetabs',role:'tablist','aria-label':T('Face groups'),hidden:tabs.length<2});
 const showTab=id=>{tabId=id;for(const b of tabBar.children)b.setAttribute('aria-selected',String(b.dataset.tab===id));tiles.forEach(t=>{t.hidden=tabs.length>1&&t.dataset.tab!==id})};
 for(const x of tabs)tabBar.append(h('button',{type:'button',role:'tab','data-tab':x.id,onclick:()=>showTab(x.id)},T(x.label)));
 tiles.forEach(t=>{t.dataset.tab=((data.faces||[]).find(f=>f.id===t.dataset.recipe)||{}).tab||''});showTab(tabId);
 add(v,grp(null,h('p',{class:'rl'},T('Choose a face')),tabBar,h('div',{class:'facecols'},rows,panel),...(ks.ok&&ks.d.supported===false?[h('p',{class:'rh',role:'status'},ks.d.message)]:[])),sendDialog);});
}
Object.assign(DETAIL,{
 'personalize/face':async v=>{add(v,...detailHead(T('Face'),'personalize'));if(!UNIT){add(v,need());return}const id=UNIT.device_id,box=h('div',{class:'lookbox'});add(v,box);
  lookDraw(box,{})},
 'personalize/looks':legacyView('look',T('Every look setting'),'personalize'),
 'control/remote':legacyView('remote',T('Remote control'),'control'),
 'network/wifi':async v=>{const cur=netTab(),gen=RG;add(v,...detailHead(T(cur==='away'?'Away from home':'Wi-Fi'),'network'),netTabs(cur));
 if(!UNIT){add(v,need());return}
 if(cur==='away'){if(NETTAB.away)await NETTAB.away(v,UNIT,gen);return}
 const c=await cx();const nt=await api(unitPath(UNIT.device_id,'network-test'),{});const steps=nt.ok&&nt.d.steps?nt.d.steps:[];const wl=steps.find(s=>/wifi/i.test(s.step||''));
  const ok=UNIT.wifi==='set'||UNIT.online;
  add(v,ok?h('div',{class:'ok2'},SVG(IC.check),T('Connected to Wi-Fi')+(wl?': '+wl.line.replace(/^Wi-Fi:\s*/i,''):'')):h('div',{class:'ok2',style:'background:color-mix(in srgb,var(--warn) 16%,var(--grp))'},T('Not connected yet')),
   grp(null,rowEl({label:T('Status'),value:S['settings.wifi.'+UNIT.wifi]||''}),rowEl({label:T('Run a check'),icon:'wifi',go:async()=>{toast(T('Checking')+'...');const r=await api(unitPath(UNIT.device_id,'network-test'),{});toast((r.d.summary||r.d.error||'').toString())}})),
   h('p',{class:'sub'},T('Join a new network on the robot: open its Wi-Fi settings and pick your network.')),
   h('div',{class:'next'},grp(T('Next'),rowEl({label:T('Choose your AI'),icon:'brain',go:()=>nav('ai','')}))))},
 'network/pair':async v=>{add(v,...detailHead(T('Pair your robot'),'network'));
  if(UNIT){const pr=await api(unitPath(UNIT.device_id,'pairing')),ps=pr.ok?pr.d:null;
   if(ps)add(v,grp(null,rowEl({label:T('Status'),value:ps.status,icon:'check'})),ps.button?h('div',{class:'step pn'},pairNowBox(UNIT,ps,null,{wizard:true})):(ps.line&&!ps.tick?h('p',{class:'sub'},ps.line):null))}
  add(v,h('p',{class:'sub'},T('pair.help')));
  const code=h('div',{class:'ok2',hidden:true,style:'font-size:34px;letter-spacing:.3em;font-weight:700;justify-content:center'}),wait=h('div');
  add(v,grp(null,rowEl({label:T('pair.button'),icon:'plus',go:async()=>{const r=await api('/api/stackchan/pairings/code',{});if(r.ok&&r.d.code){code.textContent=r.d.code;code.hidden=false;toast(T('pair.minutes'))}else toast(T('pair.error'),'bad')}})),code,wait);
  const shown=new Set();const poll=async()=>{const r=await api('/api/stackchan/pairings/waiting');const w=r.ok&&r.d.waiting?r.d.waiting:[];
   if(w.join()!==[...shown].join()){shown.clear();w.forEach(d=>shown.add(d));wait.replaceChildren(...(w.length?[grp(T('pair.waiting'),...w.map(d=>{const inp=h('input',{class:'tx',type:'text',inputmode:'numeric',maxlength:6,autocomplete:'one-time-code',placeholder:'000000','aria-label':T('pair.waiting')+' '+d});
     return rowEl({label:d,control:[inp,h('button',{class:'info',style:'width:auto;padding:0 12px;height:30px;color:var(--ac)',type:'button',onclick:async()=>{const x=await api('/api/stackchan/pairings/code-entry',{device_id:d,code:inp.value});toast(x.ok?T('pair.paired'):(x.d.error||T('pair.error')),x.ok?'':'bad');if(x.ok){location.hash='#home';location.reload()}}},T('pair.approve'))]})}))]:[]))}
   if(document.body.contains(wait)&&loc().detail==='pair')setTimeout(poll,2000)};poll()},
 'control/lock':legacyView('security',T('Lock'),'control'),
 'personalize/quiet':async v=>{add(v,...detailHead(T('Quiet'),'personalize'));const c=await cx();const sv=c.o.saved||{};const q=Object.assign({enabled:false,from:'22:00',to:'07:00',days:[0,1,2,3,4,5,6]},sv.quiet_schedule||{});
  const persist=async()=>(await dev({quiet_schedule:q})).ok;const dn=['Sun','Mon','Tue','Wed','Thu','Fri','Sat'];
  const tm=k=>h('input',{type:'time',value:q[k],style:'border:0;background:none;color:var(--fg);font:inherit',onchange:e=>{q[k]=e.target.value||q[k];persist()}});
  const days=h('div',{class:'sg',role:'group'});dn.forEach((n,i)=>days.append(h('button',{type:'button','aria-checked':String(q.days.includes(i)),onclick:e=>{const on=!q.days.includes(i);q.days=on?[...q.days,i].sort():q.days.filter(d=>d!==i);e.currentTarget.setAttribute('aria-checked',String(on));persist()}},T(n))));
  add(v,grp(null,rowOf('quietnow',c),swRow(T('Quiet on a schedule'),q.enabled,async on=>{q.enabled=on;return persist()},{icon:'moon',help:T('Sounds stay quiet in these hours. Alarms and timers still ring.')}),rowEl({label:T('From'),control:tm('from')}),rowEl({label:T('To'),control:tm('to')}),h('div',{class:'r col2'},h('span',{class:'rl'},T('Days')),days)))},
 'system/access':legacyView('remote',T('Remote access'),'system'),
 'system/family':async v=>{add(v,...detailHead(T('Family'),'system'));if(!UNIT){add(v,need());return}
  const c=await famCards(UNIT);add(v,h('div',{class:'legacy'},c.fam,c.phone))},
 'system/behavior':legacyView('behavior',T('Behavior'),'system'),
 'system/packs':legacyView('packs',T('Packs'),'system'),
 'control/games':legacyView('play',T('Games'),'control'),
 'system/advanced':legacyView('system',T('System'),'system'),
});
function legacyHolder(g){return h('div',{})}
/* Personalize needs the robot: while it is offline every group is dimmed and inert, with the one reason above them (Back and the page head stay live) */
function offlineGrey(v,page){if(page!=='personalize'||!UNIT||UNIT.online)return;const gs=[...v.querySelectorAll('.grp')];if(!gs.length)return;gs.forEach(g=>{g.setAttribute('inert','');g.classList.add('offg')});v.insertBefore(h('p',{class:'sub offn',role:'status'},T('rem.offline')),gs[0])}
/* ---- the one pairing step, and the wizard around it (Home and the Network pair page); the Away wizard builds its step 0 from the same pairStep ----
   o: ps() the pairing state the server gave, paired() whether the robot holds the key now, reload() async rereads both, onPaired(c) lets the caller move on, intro, pairedNote, title, hidden, auto (start the exchange as the step opens). */
function pairStep(u,o){let auto=!!o.auto;
 return{id:'pair',title:o.title||T('First, pair the robot'),hidden:o.hidden,
  body:c=>{if(o.paired())return h('div',{},h('div',{class:'ok2'},SVG(IC.check),T('The robot is paired.')),o.pairedNote?h('p',{class:'wzp'},o.pairedNote):null);
   const ps=o.ps()||{},go=auto&&!!ps.button;auto=false;
   return h('div',{},o.intro?h('p',{class:'wzp'},o.intro):null,
    ps.button?pairNowBox(u,ps,async()=>{await o.reload();if(o.paired()&&o.onPaired)o.onPaired(c);else c.refresh()},{auto:go}):h('p',{class:'wzp'},ps.line||T('The robot did not answer. Check that it is on, then try again.')))},
  valid:()=>o.paired()?true:T('The robot is not paired yet. Pair it, then press Next.')}}
/* the pairing wizard: the pairing step (it asks the robot to start at once), then a plain Paired summary; Done or a Cancel after a save refreshes the page that opened it */
async function pairWizard(u,after,from){const id=u.device_id,opener=from||document.activeElement,st={ps:null,paired:false},again=after||(()=>render());
 const reload=async()=>{delete CXD.x.ps;CXD.t=0;const r=await api(unitPath(id,'pairing'));if(r.ok){st.ps=r.d;st.paired=r.d.state==='paired'}return r};
 const r0=await reload();if(!r0.ok){toast((r0.d&&r0.d.error)||T('net_error'),'bad');return null}
 const steps=[pairStep(u,{title:T('Pair a robot'),ps:()=>st.ps,paired:()=>st.paired,reload,auto:true,onPaired:c=>{c.save(T('Paired'));c.go('done')}}),
  {id:'done',title:T('Paired'),body:()=>h('div',{},h('div',{class:'ok2'},SVG(IC.check),T('The robot is paired.')))}];
 return wizard({title:T('Pair your robot'),steps,state:st,from:opener,nothing:T('Nothing was changed.'),onCancel:c=>{if(c.saved.length)again()},onDone:()=>again()})}

/* the needs only this bot has, next to the shared ones (settings_ui/wizard.py DEPS) */
Object.assign(DEPS,{sealed:['Needs a firmware update that takes a sealed key.','Update firmware'],tailscale:['Needs a firmware update with Tailscale built in.','Update firmware'],
 hostaddr:['Needs this computer on Tailscale to fill this in.','Get Tailscale'],wakepkg:['Needs the wake word package switched on.','How to turn it on'],wakemodel:['Needs a trained wake model.','Make a wake word'],
 timesrc:['Needs a firmware update with a time source.','Update firmware'],adopted:['Needs the robot adopted. Plug it in with the USB cable.','Show me how']});
/* the old cards (legacy panels) wait in #store while they are not on screen; the menu lock also redraws the robot selector */
const storeBuild=()=>{document.body.append(h('div',{id:'store',hidden:true}));for(const g of GROUPS){const p=h('section',{class:'panel on',id:'p-'+g},h('h1',{class:'title'},S['settings.ui.'+NAMEKEY[g]]));panels[g]=p;$('#store').append(p)}};
const storeBack=()=>{const st=$('#store');if(!st)return;for(const g of GROUPS){const p=panels[g];if(p&&p.parentElement!==st)st.append(p)}};
applyLocks=(engine=>function(){engine.apply(this,arguments);document.querySelectorAll('[data-nav].nl').forEach(a=>{a.title=T('Plug in your first robot first.')});if(typeof lcDraw==='function')lcDraw()})(applyLocks);  /* the hover line of a locked item stays the short one; the toast says the longer one (HOOKS.lockText) */
/* what this bot tells the engine (settings_ui/shell.py HOOKS) */
Object.assign(HOOKS,{
 boot:async()=>{storeBuild();const r=await api('/api/stackchan/settings');
  if(!r.ok){toast(r.d.error||T('net_error'),'bad');throw new Error('The settings did not load.')}
  UNITS=r.d.units;HOST=r.d.host_address;HOSTV=r.d.host_version||'';
  let keep=null;try{keep=sessionStorage.getItem('unit')}catch(e){}
  const want=new URLSearchParams(location.search).get('unit');
  UNIT=UNITS.find(u=>u.device_id===want)||UNITS.find(u=>u.device_id===keep)||UNITS.find(u=>u.device_id===r.d.default_unit)||UNITS[0]||null;
  applyAccent();LC.ready=true;drawPick();addEventListener('hashchange',storeBack)},
 locked:(page,detail)=>LOCKNAV.has(page)&&!UNITS.length&&!(page==='network'&&detail==='pair'),
 lockText:()=>T('Plug in your first robot to unlock this'),
 gate:page=>!UNIT&&page!=='system'&&page!=='ai'?need():null,
 context:want=>UNIT?cx(false,want):NOC,
 leftTop:()=>lcSelector(),
 closeMenus:()=>lcClose(false),
 tab:t=>setNetTab(t),
 after:(v,page)=>offlineGrey(v,page),
 relang:()=>{document.querySelectorAll('body>#store').forEach(n=>n.remove());storeBuild();BUILT={};BUILDP={};drawPick()}
});

"""
