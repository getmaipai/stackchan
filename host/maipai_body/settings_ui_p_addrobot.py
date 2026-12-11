# ruff: noqa: E501
# Placement: host dashboard (the welcome screen of a brand-new host and the full-screen Add a robot wizard)
"""Add a robot: the first-run path of a brand-new customer, from an empty Home to a named robot that says hello (docs/dev/first-run-walkthrough.md has the whole path and its gaps).

The robot has no discovery yet. A factory-fresh robot opens a Wi-Fi named stackchan-XXXX and a setup page; the person types the setup code, picks the home Wi-Fi, types its
password and types this computer's address in Home address. So the dashboard shows that address (``addrCard``: the LAN IPv4 plus the voice-server port, and the name form when
known, both from ``/api/stackchan/settings`` as ``host_lan_address`` and ``host_name``; host_address.py) on the welcome screen and, big with a Copy button, in the wizard.

USB first (slice 1, 2026-11-20): the welcome screen ``emptyHome()`` moved to settings_ui_p_usb.py (plug in the cable and wait). This wizard is the old hotspot way: nothing in the menu or on
Home opens it any more; the hidden page ``#recovery`` does (docs/dev/recovery-paths.md). The pictures are in ``assets/firstrun/`` (PROVENANCE.md there), served at
``/assets/firstrun/<name>.svg``, fetched once and drawn inline by ``artEl`` so the page styles them with its own color tokens.

``addRobot({found, fresh})`` opens the shared wizard (settings_ui_wizard.py ``wizard``, ``full: true``: one question per screen, a progress line, large type, one picture per step)
with eight steps: Turn on your robot, Join its Wi-Fi, Open its setup page (a phone with the four fields marked), Type your computer's address (a big Copy button and the exact line),
Waiting for your robot (a radar that turns into the robot's face; polls ``/api/stackchan/pairings/found`` and the robot list; three checks after 60 seconds), Check the six digits
(Approve, a countdown ring for tapping Keep; a robot the host already knows uses the shared ``pairNowBox``), Name your robot (the name save route and the Start from picker of the
Characters page) and Your robot is ready (the robot's face greets in its chosen look). Every error says what went wrong and carries a fix button. The wizard state is ``ADDST``, so a
closed wizard resumes where it stopped. When no brain is set yet (and the host can say so), the shared brain steps of settings_ui_p_brainwiz.py (``brainSteps``: Choose a brain, the route's own screens, the done line; Choose later skips them) sit between the six digits and the name, so the step count is 10 instead of 8. A robot that is already found (a Found a robot card) opens it at the six digits; ``fresh`` starts over. Placement: host only."""

from __future__ import annotations

from maipai_body import settings_ui_p_brainwiz

JS = r"""
/* ---- Add a robot (settings_ui_p_addrobot.py) ---- */
let ADDPOLL_MS=2000,ADDWIN_S=480,ADDHELP_S=60,ADDKEEP_S=60; /* poll every 2 s; the robot's setup window is 8 minutes; plain help after 60 s; wait 60 s for Keep (tests shorten these) */
const ADDST={at:null,dev:null,paired:false,name:'',before:null,t0:0,info:null,chars:null,char:null,face:null,radar:null,pairArt:null,brain:null};
const ADDARTS=['robot-hero','robot-happy','step-power','step-wifi','step-setup','step-computer','icon-power','icon-wifi','icon-pair'],ART={};
const ADDNAMES=['Buddy','Pixel','Mochi','Sunny','Poppy'];
/* the pictures of assets/firstrun, fetched once and drawn inline (the page colors them); a picture that cannot load leaves an empty space, never a broken box */
async function loadArt(names){await Promise.all(names.filter(n=>!ART[n]).map(async n=>{try{const r=await fetch('/assets/firstrun/'+n+'.svg');if(r.ok)ART[n]=await r.text()}catch(e){}}))}
function artEl(name,label){const s=h('span',{class:'art'});s.innerHTML=ART[name]||'';const v=s.firstElementChild;if(v){v.removeAttribute('role');v.removeAttribute('aria-label');v.setAttribute('aria-hidden','true')}
  if(label&&v){s.setAttribute('role','img');s.setAttribute('aria-label',label)}else s.setAttribute('aria-hidden','true');return s}
/* this computer's address for the robot, read from the settings API; empty strings when this computer has no network address */
async function hostInfo(){const r=await api('/api/stackchan/settings');
  return r.ok?{ip:r.d.host_lan_address||'',name:r.d.host_name||'',units:(r.d.units||[]).map(u=>u.device_id)}:{ip:'',name:'',units:[],bad:true}}
async function loadUnits(){const r=await api('/api/stackchan/settings');if(r.ok){UNITS=r.d.units||[];HOST=r.d.host_address;applyLocks()}return UNITS}
/* copy with the clipboard when the browser allows it; false means the caller selects the text so the person can copy it by hand */
async function copyValue(t){try{await navigator.clipboard.writeText(t);return true}catch(e){
  try{const x=h('textarea',{style:'position:fixed;opacity:0','aria-hidden':'true'},t);(document.activeElement.closest('dialog')||document.body).append(x);x.select();const ok=document.execCommand('copy');x.remove();return !!ok}catch(e2){return false}}}
/* the address card: one or two read-only values with a Copy button each; no address says so in plain words. o.big is the wizard's version: the exact line to type, then one big Copy button */
function addrCard(info,o){o=o||{};
  if(!info.ip)return h('div',{class:'addr none',role:'status'},h('p',{class:'addrn'},T('This computer has no network address. Connect it to your home network, then reload.')));
  const say=h('p',{class:'addrh',role:'status','aria-live':'polite'});
  const line=(v,label,big)=>{const inp=h('input',{class:'addrv',type:'text',readonly:true,value:v,'aria-label':label,onfocus:e=>e.target.select(),onclick:e=>e.target.select()});
    const b=h('button',{type:'button',class:'btn'+(big?' pri wcopy':''),'aria-label':T('Copy')+' '+v,onclick:async()=>{
      if(await copyValue(v)){b.textContent=T('Copied');say.textContent='';setTimeout(()=>{b.textContent=T('Copy')},2200)}
      else{inp.focus();inp.select();say.textContent=T('Copy was blocked. The address is selected: press Ctrl+C or Command+C.')}}},T('Copy'));
    return{inp,b,row:h('div',{class:'addrl'},inp,b)}};
  const label=T("Your computer's address for the robot");
  if(o.big){const a=line(info.ip,'Home address',true),n=info.name?line(info.name,label+' ('+T('name form')+')',false):null;
    return h('div',{class:'addr big'},h('div',{class:'addrline'},h('span',{class:'addrk'},'Home address'),a.inp),a.b,say,
      n?h('div',{class:'addrname'},h('p',{class:'addro'},T('Or type this name instead:')),n.row):null)}
  return h('div',{class:'addr'},h('p',{class:'addrt'},label),line(info.ip,label).row,
    info.name?h('p',{class:'addro'},T('Or')):null,info.name?line(info.name,label+' ('+T('name form')+')').row:null,say)}
/* emptyHome(), the welcome of an empty Home, is in settings_ui_p_usb.py (USB first); this wizard is the hotspot way, kept behind #recovery */
const addP=t=>h('p',{class:'wzp'},t);
const addFocus=()=>{const i=document.querySelector('dialog[open] input.wzbig');if(i){i.focus();i.select()}};
const RADAR='<svg viewBox="0 0 200 200"><circle cx="100" cy="100" r="92"/><circle cx="100" cy="100" r="62"/><circle cx="100" cy="100" r="32"/><g class="sweep"><path d="M100 100V8A92 92 0 0 1 180 54Z"/></g><circle class="rc0" cx="100" cy="100" r="6"/></svg>';
/* the radar of the waiting step: it sweeps while nothing answers and turns into the robot's face when a robot is found; the line under it is the live text for a screen reader */
function radarEl(){const gfx=h('span',{class:'rgfx','aria-hidden':'true'}),say=h('p',{class:'rsay',role:'status','aria-live':'polite'},T('Looking for your robot...'));gfx.innerHTML=RADAR;
  const el=h('div',{class:'radar'},gfx,h('span',{class:'rbot'},artEl('robot-hero')),say);el.say=say;return el}
/* the countdown ring of the six-digit step: the number in the middle, an arc that empties, and a spoken label (a timer, so it is not read out every second) */
function countRing(total){const C=2*Math.PI*52,el=h('div',{class:'cring',role:'timer'});
  el.innerHTML='<svg viewBox="0 0 120 120" aria-hidden="true"><circle class="trk" cx="60" cy="60" r="52"/><circle class="arc" cx="60" cy="60" r="52" transform="rotate(-90 60 60)"/></svg><span class="rn"></span>';
  const arc=el.querySelector('.arc'),rn=el.querySelector('.rn');arc.style.strokeDasharray=C.toFixed(1);
  const set=s=>{rn.textContent=s;el.setAttribute('aria-label',T('{n} seconds left').replace('{n}',s));arc.style.strokeDashoffset=(C*(1-s/total)).toFixed(1)};set(total);return{el,set}}
/* the Start from picker: the ready-made looks of the Characters page, one pressed; if the robot cannot be asked the picker stays out of the way */
async function addChars(box){if(!ADDST.dev)return;
  if(!ADDST.chars){const r=await api(chUrl(ADDST.dev.device_id,''));if(!r.ok||!r.d||!r.d.characters||!r.d.characters.length)return;ADDST.chars=r.d.characters;ADDST.char=(ADDST.chars.find(c=>c.active)||ADDST.chars[0]).id}
  const draw=()=>{if(!box.isConnected)return;box.replaceChildren(
    h('div',{class:'wzchars',role:'group','aria-label':T('Start from')},...ADDST.chars.slice(0,6).map(c=>h('button',{type:'button',class:'wzchar','aria-pressed':String(c.id===ADDST.char),onclick:()=>{ADDST.char=c.id;draw()}},chThumb(c),h('span',{},c.name)))))};draw()}
function addSteps(){
  const power={id:'power',title:T('Turn on your robot'),art:()=>artEl('step-power',T('The robot with a power symbol.')),body:()=>h('div',{},addP(T('Switch on your @@bot@@ and wait a moment.')),
    addP(T('A new robot opens its own Wi-Fi and shows its name on the screen.')))};
  const hotspot={id:'hotspot',title:T('Join its Wi-Fi'),art:()=>artEl('step-wifi',T('The robot with a Wi-Fi symbol above it.')),body:()=>h('div',{},
    addP(T('On your phone, open the Wi-Fi settings and join the network that starts with @@command@@.')),addP(T('It has no password. Your phone may say there is no internet. That is fine.')))};
  const setup={id:'setup',title:T('Open its setup page'),art:()=>artEl('step-setup',T("A phone showing the robot's setup page with four fields marked.")),body:()=>h('div',{},
    addP(T("The page opens by itself. If it does not, type the address from the robot's screen into your browser.")),
    h('ul',{class:'wzfields'},h('li',{},h('b',{},'Setup code'),' ',T('The six digits on the robot screen.')),h('li',{},h('b',{},'Network'),' ',T('Tap your home Wi-Fi.')),
      h('li',{},h('b',{},'Password'),' ',T('The password of your Wi-Fi.')),h('li',{},h('b',{},'Home address'),' ',T('The address on the next screen.'))),
    addP(T('Leave the other boxes empty and tap Save.')))};
  const address={id:'address',title:T("Type your computer's address"),art:()=>artEl('step-computer',T('A laptop with an address box.')),body:()=>h('div',{},
    addP(T('In the Home address box on your phone, type this line exactly as it is.')),addrCard(ADDST.info||{ip:'',name:''},{big:true}))};
  /* step 5: look for the robot every 2 s: a new unit that connects without a record is a pending request (the found list); a robot this host already knows shows in the robot list */
  const wait={id:'wait',title:T('Waiting for your robot'),art:()=>ADDST.radar=radarEl(),
    valid:()=>ADDST.dev?true:{error:T('Your robot has not shown up yet. Check the three things above, then press Next.'),fix:{label:T('Check the address'),go:'address'}},body:c=>{
    const box=h('div',{}),left=h('p',{class:'wzp mut'}),choose=h('div',{class:'wzlist'}),radar=ADDST.radar||radarEl(),
      help=h('div',{class:'wzhelp',hidden:true},addP(T('Nothing yet? Check these three things.')),
        h('ul',{class:'wzchecks'},...[T('The setup page said Saved after you tapped Save.'),T('Your Wi-Fi password is typed exactly right. Capital letters count.'),T('The Home address is the one from the earlier screen, with nothing extra.')].map(t=>h('li',{},h('span',{class:'tk'},SVG(IC.check)),h('span',{},t)))),
        h('div',{class:'wzhelpb'},h('button',{type:'button',class:'btn',onclick:()=>c.go('setup')},T('Back to the setup page')),h('button',{type:'button',class:'btn',onclick:()=>c.go('address')},T('Check the address')),h('button',{type:'button',class:'btn',onclick:()=>c.go('power')},T('Start over'))));
    if(!ADDST.dev)ADDST.t0=Date.now();
    const clock=()=>{const s=Math.max(0,ADDWIN_S-Math.round((Date.now()-ADDST.t0)/1000)),m=Math.floor(s/60)+':'+String(s%60).padStart(2,'0');
      left.textContent=ADDST.dev?'':s>0?T('About {time} left in the setup window of the robot.').replace('{time}',m):T('The setup window of the robot is closed. Restart the robot, press Back, and try again.');
      help.hidden=!!ADDST.dev||(Date.now()-ADDST.t0)/1000<ADDHELP_S};
    const show=()=>{radar.classList.toggle('found',!!ADDST.dev);radar.say.textContent=ADDST.dev?(ADDST.paired?T('Your robot connected and is already paired.'):T('Found your robot.')+' '+T('Press Next to pair it.')):T('Looking for your robot...');clock()};
    const poll=async()=>{if(!box.isConnected)return;const[fr,sr]=await Promise.all([api('/api/stackchan/pairings/found'),api('/api/stackchan/settings')]);if(!box.isConnected)return;
      const found=fr.ok&&fr.d&&fr.d.found?fr.d.found:[],now=sr.ok?(sr.d.units||[]):[],fresh=now.filter(u=>u.online&&!(ADDST.before||[]).includes(u.device_id));
      if(fresh.length&&!ADDST.dev){ADDST.dev={device_id:fresh[0].device_id,short:fresh[0].device_id.slice(-5),name:fresh[0].name};ADDST.paired=true;ADDST.name=fresh[0].name||''}
      else if(!ADDST.dev&&found.length===1){ADDST.dev={device_id:found[0].device_id,short:found[0].short,name:found[0].name};ADDST.paired=false}
      if(!ADDST.dev&&found.length>1)choose.replaceChildren(addP(T('More than one robot is asking. Pick yours.')),...found.map(f=>h('button',{type:'button',class:'btn',onclick:()=>{ADDST.dev={device_id:f.device_id,short:f.short,name:f.name};choose.replaceChildren();show()}},'\u2026'+f.short)));
      else if(ADDST.dev)choose.replaceChildren();
      show()};
    box.append(left,choose,help);show();poll();const tm=setInterval(()=>{if(!box.isConnected){clearInterval(tm);return}if(!ADDST.dev)poll()},ADDPOLL_MS);
    const tick=setInterval(()=>{if(!box.isConnected){clearInterval(tick);return}clock()},1000);return box}};
  /* step 6: the six digits. A robot this host already knows uses the shared pairNowBox; a robot that only knocked uses the same code-entry call with its own digit field and a ring that counts the seconds for tapping Keep. */
  const pair={id:'pair',title:T('Check the six digits'),art:()=>ADDST.pairArt=h('div',{class:'cringbox'},artEl('robot-hero')),hidden:()=>ADDST.paired,
    valid:()=>ADDST.paired?true:{error:T('Not paired yet. Type the six digits, press Approve, then tap Keep on the robot.'),fix:{label:T('Try the digits again'),go:addFocus}},body:c=>{
    if(!ADDST.dev)return addP(T('No robot has connected yet. Press Back and wait for it.'));
    const id=ADDST.dev.device_id,box=h('div',{}),line=h('p',{class:'wzp rcap',role:'status','aria-live':'polite'});
    const finish=async()=>{ADDST.paired=true;c.save(T('Paired'));await loadUnits();const u=UNITS.find(x=>x.device_id===id);if(u)ADDST.name=u.name||ADDST.name;if(box.isConnected)c.go('name')};
    const inp=h('input',{class:'wzbig',type:'text',inputmode:'numeric',maxlength:6,autocomplete:'one-time-code',placeholder:'000000','aria-label':T('Six digits shown on the robot')});
    const ok=h('button',{type:'button',class:'btn pri',onclick:()=>go()},T('pair.approve'));inp.onEnter=()=>ok.click();
    const robotBack=()=>{if(ADDST.pairArt&&ADDST.pairArt.isConnected)ADDST.pairArt.replaceChildren(artEl('robot-hero'))};
    const keep=async()=>{c.err('');line.textContent=T('Tap Keep on the robot');ok.disabled=true;inp.disabled=true;const total=ADDKEEP_S,t0=Date.now(),r=countRing(total);
      if(ADDST.pairArt&&ADDST.pairArt.isConnected)ADDST.pairArt.replaceChildren(r.el);
      const tk=setInterval(()=>{if(!box.isConnected){clearInterval(tk);return}r.set(Math.max(0,total-Math.floor((Date.now()-t0)/1000)))},250);
      try{while(box.isConnected&&Date.now()-t0<total*1000){await new Promise(x=>setTimeout(x,ADDPOLL_MS));if(!box.isConnected)return;const p=await api(unitPath(id,'pairing'));if(p.ok&&p.d.tick){await finish();return}}}finally{clearInterval(tk)}
      if(!box.isConnected)return;robotBack();ok.disabled=false;inp.disabled=false;line.textContent='';
      c.err(T('The robot did not confirm. Tap Keep on the robot, or type the six digits again.'),{label:T('Try again'),go:addFocus})};
    const go=async()=>{const code=inp.value.trim();if(!/^\d{6}$/.test(code)){c.err(T('Type the six digits shown on the robot.'),{label:T('Try the digits again'),go:addFocus});inp.focus();return}
      c.err('');ok.disabled=true;const x=await api('/api/stackchan/pairings/code-entry',{device_id:id,code});ok.disabled=false;
      if(!x.ok){c.err((x.d&&x.d.error)||T('pair.error'),{label:T('Try the digits again'),go:addFocus});inp.focus();return}keep()};
    box.append(addP(T('Look at the robot. Type the six digits it shows and press Approve. Then tap Keep on the robot.')),h('div',{class:'wzline'},inp,ok),line);
    (async()=>{const pr=await api(unitPath(id,'pairing'));if(!box.isConnected||!pr.ok)return;
      if(pr.d.tick){line.textContent=T('The robot is paired. Press Next.');ADDST.paired=true;ok.disabled=true;inp.disabled=true}
      else if(pr.d.button)box.replaceChildren(pairNowBox({device_id:id,name:ADDST.dev.name||''},pr.d,async()=>{await finish()}))})();
    return box}};
  const name={id:'name',title:T('Name your robot'),valid:()=>ADDST.name.trim()?true:{error:T('Type a name for your robot.'),fix:{label:T('Suggest a name'),go:()=>{ADDST.name=ADDNAMES[Math.floor(Math.random()*ADDNAMES.length)];const i=document.querySelector('dialog[open] input.wzbig');if(i){i.value=ADDST.name;i.focus()}}}},body:()=>{
    const inp=h('input',{class:'wzbig',type:'text',maxlength:40,value:ADDST.name,placeholder:T('Name'),'aria-label':T('Name'),oninput:e=>{ADDST.name=e.target.value}}),picks=h('div',{class:'wzpicks'});
    addChars(picks);return h('div',{},addP(T('Give your robot a name. You can change it later in Personalize.')),inp,h('h4',{class:'wzsub'},T('Start from')),picks)},
    next:async c=>{const id=ADDST.dev.device_id,nm=ADDST.name.trim(),r=await unitSet(id,{name:nm},true);
      if(!r.ok)return{error:(r.d&&r.d.error)||T('net_error'),fix:{label:T('Try again'),go:x=>x.next()}};
      c.save(T('Name')+' '+nm);
      if(ADDST.chars&&ADDST.char){const pick1=ADDST.chars.find(x=>x.id===ADDST.char);ADDST.face=pick1?pick1.face:null;const now=ADDST.chars.find(x=>x.active);if(pick1&&(!now||now.id!==pick1.id))await chAct(id,'use',{id:pick1.id})}
      await loadUnits()}};
  /* the last screen: the robot's face greets in the look the person picked. Calm: no confetti, one live face that blinks (the Face drawing already stops moving for prefers-reduced-motion). */
  const hello={id:'hello',title:T('Your robot is ready'),art:()=>{const f=ADDST.face||{},cv=h('canvas',{width:480,height:360,role:'img','aria-label':T('preview')+': '+ADDST.name.trim()});
    try{new Face(cv,{recipe:f.recipe||'bigeyes',state:'happy',live:true})}catch(e){}return h('div',{class:'wzhello'},cv)},
    body:()=>h('div',{},h('p',{class:'wzgreet'},T('Hello, I am {name}.').replace('{name}',ADDST.name.trim())),addP(T('Everything stays in your home.')))};
  return[power,hotspot,setup,address,wait,pair,...brainSteps(ADDST,{skippable:true,hidden:()=>brainHidden(ADDST)}),name,hello]}
/* open the wizard; a found robot ({device_id, short, name}) starts it at the six digits; fresh starts over. A closed wizard resumes where it stopped. */
async function addRobot(o){o=o||{};await loadArt(ADDARTS);ADDST.info=await hostInfo();
  if(o.fresh)Object.assign(ADDST,{at:null,dev:null,paired:false,name:'',before:null,t0:0,chars:null,char:null,face:null,brain:null});
  await brainRead(ADDST);
  if(ADDST.before===null)ADDST.before=ADDST.info.units;
  if(o.found){ADDST.dev={device_id:o.found.device_id,short:o.found.short||o.found.device_id.slice(-5),name:o.found.name||''};ADDST.paired=false;ADDST.at='pair'}
  const start=ADDST.at||'power';
  return wizard({title:T('Add a robot'),steps:addSteps(),state:ADDST,start,full:true,onCancel:c=>{ADDST.at=c.current},
    onDone:async()=>{const id=ADDST.dev&&ADDST.dev.device_id;Object.assign(ADDST,{at:null,dev:null,paired:false,name:'',before:null,t0:0,chars:null,char:null,face:null,radar:null,pairArt:null,brain:null});await loadUnits();if(id)pick(id);nav('home')}})}
"""

CSS = r"""
.wzd.full .art svg{display:block}
.wzd.full .addr{text-align:left;max-width:520px;margin:0 auto 14px}
.wzd.full .addr.big{padding:16px;border-radius:20px;background:var(--grp);display:flex;flex-direction:column;align-items:stretch;gap:10px}
.addr.big .addrline{display:flex;flex-direction:column;gap:6px}.addr.big .addrk{color:var(--mut);font:600 15px/1.2 var(--font)}
.addr.big .addrv{width:100%;min-height:60px;font-size:clamp(22px,5vw,30px);text-align:center;border-radius:14px}
.addr.big .btn.wcopy{width:100%;min-height:56px;font-size:19px;border-radius:16px}
.addr.big .addrname{border-top:1px solid var(--sep);padding-top:10px}.addr.big .addrname .addrl .addrv{min-height:48px;font-size:19px}
.addr.big .addro{margin:0 0 6px;text-transform:none}
.wzfields{list-style:none;margin:0 auto 14px;padding:0;max-width:30em;text-align:left;display:grid;gap:8px;font-size:clamp(17px,2.2vw,20px)}
.wzfields li{padding:10px 14px;border-radius:14px;background:var(--grp)}.wzfields b{color:var(--ac)}.wzfields b::after{content:":"}
.radar{display:flex;flex-direction:column;align-items:center;gap:10px}
.radar .rgfx svg{display:block;width:clamp(130px,24vh,200px);height:clamp(130px,24vh,200px)}.radar .rgfx circle{fill:none;stroke:var(--sep);stroke-width:2}.radar .rgfx .rc0{fill:var(--ac);stroke:none}
.radar .sweep{fill:var(--ac);opacity:.3;transform-origin:100px 100px;animation:radarspin 2.4s linear infinite}
.radar .rbot{display:none}.radar .rbot svg{display:block;height:clamp(120px,24vh,200px);width:auto}.radar.found .rgfx{display:none}.radar.found .rbot{display:block}
.radar .rsay{margin:0;color:var(--fg);font:600 clamp(17px,2.4vw,20px)/1.3 var(--font)}
@keyframes radarspin{to{transform:rotate(360deg)}}
.wzhelp{margin:6px auto 0;max-width:34em;text-align:left}.wzhelp .wzp{text-align:left;font-weight:600}
.wzchecks{list-style:none;margin:0 0 12px;padding:0;display:grid;gap:10px}.wzchecks li{display:flex;gap:12px;align-items:flex-start;padding:12px 14px;border-radius:14px;background:var(--grp);font-size:17px;line-height:1.4}
.wzchecks .tk{width:28px;height:28px;border-radius:50%;background:var(--ac);color:var(--on-ac);display:grid;place-items:center;flex:none}
.wzchecks .tk svg{width:16px;height:16px;stroke:currentColor;fill:none;stroke-width:3;stroke-linecap:round;stroke-linejoin:round}
.wzhelpb{display:flex;flex-wrap:wrap;gap:8px}
.cringbox{display:flex;justify-content:center;align-items:center;min-height:clamp(120px,24vh,260px)}
.cring{position:relative;width:clamp(130px,24vh,210px);aspect-ratio:1}.cring svg{display:block;width:100%;height:100%}
.cring circle{fill:none;stroke-width:9}.cring .trk{stroke:var(--sep)}.cring .arc{stroke:var(--ac);stroke-linecap:round;transition:stroke-dashoffset 1s linear}
.cring .rn{position:absolute;inset:0;display:grid;place-items:center;font:700 clamp(44px,8vh,64px)/1 var(--font);color:var(--fg);font-variant-numeric:tabular-nums}
.wzd.full .rcap{font:700 clamp(20px,3vw,26px)/1.25 var(--font);min-height:1.25em;margin:8px 0 0}
.wzd.full .wzline{max-width:30em;margin:0 auto 12px}.wzd.full .wzline input.wzbig{letter-spacing:.3em;text-indent:.3em}
.wzsub{margin:20px 0 4px;font:600 18px/1.3 var(--font);color:var(--mut)}
.wzchars{display:grid;grid-template-columns:repeat(auto-fit,minmax(130px,1fr));gap:10px;margin:8px 0 0;text-align:center}
.wzchar{display:flex;flex-direction:column;gap:6px;padding:8px;border:0;border-radius:16px;background:var(--grp);color:var(--fg);font:600 15px/1.2 var(--font);cursor:pointer;box-shadow:0 0 0 2px transparent inset}
.wzchar[aria-pressed=true]{box-shadow:0 0 0 3px var(--ac) inset}.wzchar:focus-visible{outline:2px solid var(--ac);outline-offset:2px}
.wzchar canvas{pointer-events:none}
.wzhello{display:flex;justify-content:center}.wzhello canvas{width:min(340px,76vw);height:auto;aspect-ratio:4/3;border-radius:22px;background:#000;display:block}
.wzd.full .wzgreet{margin:0 0 10px;font:600 clamp(22px,3.4vw,28px)/1.25 var(--font)}
@media (max-width:760px){.wzd.full .wzs{font-size:30px}}
@media (prefers-reduced-motion:reduce){
 .radar .sweep{animation:none}
 .cring .arc{transition:none}
}
"""
CSS += settings_ui_p_brainwiz.CSS  # the choice buttons and fields of the shared brain steps
