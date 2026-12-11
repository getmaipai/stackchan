# ruff: noqa: E501
"""The shared brain wizard (lane brainwiz): one set of steps that picks where the robot thinks, used in two places.

``brainSteps(state, opts)`` returns wizard steps (``opts.skippable`` adds Choose later to the first one, ``opts.hidden()`` hides them all). The Add a robot wizard puts them after pairing
and before naming (settings_ui_p_addrobot.py). ``brainWizard(opts)`` opens the same steps alone, from the Brain row of the AI page.
Steps: Choose a brain (three equal choices, none picked), then one set of screens per route (Home: the hub's address and Test connection; Your own model: the model server, then the speech
engines; Stock: the vendor route, with a confirm step before the first switch, locked until the host says it works), then the done line. The calls are the old Brain page's (``GET /api/stackchan/brain``, ``POST .../brain/test`` and
``POST .../brain/apply``; brain_page.py and the API are unchanged). The small-stack install lives on the AI page (settings_ui_p_aipaths.py); the own-model step has one row that opens it. The page never holds, sends or stores a key:
the own route takes the name of the variable that holds the key, and a box that gets what looks like a key itself is emptied and refused. Placement: host dashboard only, no firmware."""

from __future__ import annotations

JS = r"""
/* ---- the shared brain wizard (settings_ui_p_brainwiz.py) ---- */
const BRW_URL=/^https?:\/\/\S+$/,BRW_VAR=/^(?:[A-Z_][A-Z0-9_]*|[A-Za-z_]+)$/;
const BRW_ROUTES=o=>[['home',T('MaiPai Home AI'),T('A Home hub on your network does the thinking.')],['own',T('Your own model'),T('A model server you run, such as Ollama or LM Studio.')],['stock',T('Stock'),T("StackChan as shipped: the maker's service handles voice.")],...(o&&o.localSetup?[['setup',T('MaiPai Mini AI'),T('Managed for you on this computer. Choose a bundle and we set it up.')]]:[])];
const BRW_NAME=r=>({home:T('MaiPai Home AI'),own:T('Your own model'),stock:T('Stock'),setup:T('MaiPai Mini AI')})[r]||'';
const brwSize=b=>b>=1e9?(b/1e9).toFixed(1)+' GB':Math.round(b/1e6)+' MB'; /* sizes in plain units, the same in every language */
/* what the steps hold lives in the caller's state (st.brain), so a closed Add wizard resumes. Never a key. */
function brwState(st){return st.brain=st.brain||{route:null,mode:null,can:false,stockOk:false,was:null,loaded:false,homeUrl:'',llmUrl:'',model:'',keyEnv:'',sttUrl:'',ttsUrl:'',res:{},applied:null,saved:false,skipped:false,msg:'',note:''}}
/* read what is set now; can is false when this host cannot answer, so a caller can leave the steps out */
async function brainRead(st){const B=brwState(st),r=await api('/api/stackchan/brain'),d=r.ok&&r.d&&typeof r.d.mode==='string'?r.d:null;B.can=!!d;
 if(d){B.local={overview:d.overview||null,install:d.install||{},choice:d.installed_choice||'',updates:d.updates||null};B.mode=d.mode;B.stockOk=!!d.stock_proven;B.stockNotice=(d.stock_consent&&d.stock_consent.notice)||'';B.was=d.route==='stock'?'stock':null;
  if(!B.loaded){Object.assign(B,{homeUrl:d.home_url||'',llmUrl:d.llm_url||'',model:d.model||'',keyEnv:d.api_key_env||'',sttUrl:d.stt_url||'',ttsUrl:d.tts_url||'',loaded:true})}}
 return B}
/* the Add wizard leaves the brain steps out when a brain is set or the host cannot be asked */
function brainHidden(st){const B=st.brain;return!B||!B.can||B.mode!=='none'}
function brwField(label,name,val,ph,on,mode){const id=uid();
 return h('div',{class:'brf'},h('label',{class:'brl',for:id},label),h('input',{class:'wzbig',type:'text',id,name,value:val||'',placeholder:ph||'',inputmode:mode||'url',autocomplete:'off',spellcheck:'false',autocapitalize:'off',oninput:e=>on(e.target.value)}))}
/* Test connection: one button and one answer line. The answer stays when the screen is redrawn and goes when the address changes. */
function brwTest(B,kind,get){const out=h('p',{class:'wzres',role:'status','aria-live':'polite','data-for':kind});
 const show=()=>{const r=B.res[kind];out.textContent=r?r.t:'';if(r)out.setAttribute('data-state',r.s);else out.removeAttribute('data-state');out.className='wzres'+(r&&r.s==='bad'?' bad':'')};
 const b=h('button',{type:'button',class:'btn','data-test':kind,onclick:async()=>{const g=get(),url=(g.url||'').trim();
   if(!BRW_URL.test(url)){B.res[kind]={s:'bad',t:T('Type the address first, as http:// or https:// followed by the name or number of the computer. Then press Test connection.')};show();return}
   b.disabled=true;B.res[kind]={s:'busy',t:T('Testing')+'...'};show();
   const r=await api('/api/stackchan/brain/test',{kind:kind==='home'?'stt':kind,url,model:g.model||''}),d=r.d||{},bad=!(r.ok&&d.ok);b.disabled=false;
   let t=d.message||d.error||T('net_error');
   if(kind==='home')t=bad?t.replace(/^The (?:speech-to-text|text-to-speech) server/,T('MaiPai Home')):T('Connected.')+' '+T('MaiPai Home answered at this address.');else if(!bad)t=T('Connected.')+' '+t;
   B.res[kind]={s:bad?'bad':'ok',t};show()}},T('Test connection'));
 show();return{row:h('div',{class:'brt'},b,out),reset:()=>{delete B.res[kind];show()}}}
/* POST the apply call. When the host answers needs_consent (Stock, first time or after the notice changed) the notice is shown with a confirm step and the call is sent again
   with confirm_notice:true; Cancel returns null and nothing is saved. The host records the consent only on that second call. */
async function brwApplyPost(mode,body){
 let r=await api('/api/stackchan/brain/apply',Object.assign({mode},body));
 if(r&&r.d&&r.d.needs_consent){const ok=await confirmBox({title:T('Switch to Stock?'),text:T(r.d.notice||''),okLabel:T('Confirm'),danger:false});if(!ok)return null;
  r=await api('/api/stackchan/brain/apply',Object.assign({mode,confirm_notice:true},body))}
 return r}
/* save the route; leaving the hosted brain asks first (Cancel stays on the screen and saves nothing) */
async function brwApply(B,c,mode,body,route){
 if(B.was==='stock'&&mode!=='stock'){const ok=await confirmBox({text:T('You are leaving the hosted AI. The saved link to the vendor is removed from this computer and the robot. What the vendor already kept stays on their side, and only they can delete it.'),okLabel:T('Leave hosted')});if(!ok)return false}
 const r=await brwApplyPost(mode,body);if(!r)return false;
 const d=r.d||{};
 if(!r.ok||d.ok===false)return{error:d.error||d.message||T('net_error'),fix:{label:T('Try again'),go:x=>x.next()}};
 Object.assign(B,{applied:route,saved:true,was:mode==='stock'?'stock':null,msg:d.message||'',note:d.note||''});
 try{delete CXD.x.b;CXD.t=0}catch(e){}
 c.save(T('AI')+': '+BRW_NAME(route))}
/* the AI that runs on this computer: the host's four-bundle installer (brain_setup). Nothing downloads until the person presses Download. */
const brwLocalOk=B=>!!(B.local&&B.local.overview&&B.local.overview.supported);
async function brwLocalPoll(B){const r=await api('/api/stackchan/brain');if(r.ok&&r.d){B.local=Object.assign(B.local||{},{overview:r.d.overview||(B.local||{}).overview,install:r.d.install||{},choice:r.d.installed_choice||'',updates:r.d.updates||null})}return(B.local||{}).install||{}}
/* the light read the page polls every second while an install runs: just the install state (GET .../brain/mini-ai), not the speed probe of the full read */
async function brwInstallPoll(B){const r=await api('/api/stackchan/brain/mini-ai');if(r.ok&&r.d&&r.d.install){B.local=Object.assign(B.local||{},{install:r.d.install});return r.d.install}return(B.local||{}).install||{}}
const BRW_BUSY=['downloading','unpacking','testing'];
const brwSpeed=b=>b>=1e6?(b/1e6).toFixed(1)+' MB':Math.max(1,Math.round(b/1e3))+' KB';
/* The install progress, one element that is built once and updated in place (so a screen reader hears a change, not a rebuild every second):
   what is happening, which file, one bar with the percent for the whole install, megabytes done and speed and minutes left when they are known, and the Stop button.
   flags is {starting, stopping}; the page sets starting the moment Download is pressed, so the view appears before the host has answered. */
function brwProgress(flags){const set=(el,t)=>{if(el.textContent!==t)el.textContent=t},phase=h('p',{class:'brphase',role:'status'}),file=h('p',{class:'brfile'}),fill=h('i'),bar=h('div',{class:'upbar',role:'progressbar','aria-label':T('Download'),'aria-valuemin':0,'aria-valuemax':100,'aria-valuenow':0},fill),pct=h('b',{class:'brpct'}),nums=h('p',{class:'brnums'}),
  stop=h('button',{type:'button',class:'btn brcancel brstop',onclick:async()=>{flags.stopping=true;stop.disabled=true;set(stop,T('Stopping')+'...');await api('/api/stackchan/brain/stop',{})}},T('Stop')),
  root=h('div',{class:'brprog'},phase,file,h('div',{class:'brbar'},bar,pct,stop),nums);
  const PART=()=>({runtime:T('AI runtime'),model:T('Language model'),stt:T('Hearing'),tts:T('Voice'),embed:T('Small understanding model'),kws:T('Stop words'),vision:T('Person and face detectors'),speech:T('Speech runtime')});
  root.update=ins=>{ins=ins||{};const busy=BRW_BUSY.includes(ins.state),starting=!!flags.starting&&!busy;if(!busy&&!flags.starting)flags.stopping=false;
   const p=starting?0:Math.max(0,Math.min(100,ins.percent||0)),ph=ins.phase||'';
   const words={starting:()=>T('Starting')+'...',downloading:()=>T('Downloading from {site}').replace('{site}',ins.source||'...'),checking:()=>T('Checking the file'),unpacking:()=>T('Unpacking'),switching:()=>T('Putting the new AI in place'),speech:()=>T('Installing the speech runtime'),testing:()=>T('Testing the AI')};
   set(phase,starting?words.starting():(words[ph]?words[ph]():ins.message?T(ins.message):T('Working')+'...'));
   const name=PART()[ins.part];const line=!starting&&name&&ins.number&&ins.of?T('{part}, file {n} of {of}').replace('{part}',name).replace('{n}',ins.number).replace('{of}',ins.of):'';set(file,line);file.hidden=!line;
   fill.style.width=p+'%';bar.setAttribute('aria-valuenow',p);bar.setAttribute('aria-valuetext',p+'%');set(pct,p+'%');
   const bits=[];if(!starting&&ins.bytes_total>0&&['downloading','checking'].includes(ph)){bits.push(T('{done} of {total}').replace('{done}',brwSize(ins.bytes_done||0)).replace('{total}',brwSize(ins.bytes_total)));
    if(ins.speed_bps>0)bits.push(T('{speed} per second').replace('{speed}',brwSpeed(ins.speed_bps)));
    if(ins.eta_s!=null){const m=Math.ceil(ins.eta_s/60);bits.push(ins.eta_s<60?T('Less than a minute left'):m===1?T('About 1 minute left'):T('About {minutes} minutes left').replace('{minutes}',m))}}
   set(nums,bits.join(' \u00b7 '));nums.hidden=!bits.length;
   const can=starting||['starting','downloading','checking'].includes(ph)||!ph;stop.disabled=!can||!!flags.stopping;set(stop,flags.stopping?T('Stopping')+'...':T('Stop'));
   root.setAttribute('data-phase',starting?'starting':ph)};
  root.update({});return root}
function brwLocalStep(B,gone){let live=0;
 return{id:'brlocal',title:T('An AI on this computer'),hidden:()=>gone()||B.route!=='setup',
  blocked:()=>B.localReady?'':T('Download the AI first, or go back and pick another way.'),
  next:c=>{c.save(T('AI')+': '+BRW_NAME('setup'));return undefined},
  body:c=>{const ov=(B.local&&B.local.overview)||{},opts=ov.options||{},box=h('div',{class:'brloc'}),mine=++live;
   if(!B.localChoice)B.localChoice=ov.recommended||'tiny';
   const notes={tiny:T('Smallest memory footprint.'),small:T('Stronger everyday replies than Tiny.'),medium:T('A stronger instruct model for everyday conversation.'),large:T('The most capable local model in this set.')},names={tiny:T('Tiny'),small:T('Small'),medium:T('Medium'),large:T('Large')},gb=mb=>(mb/1000).toFixed(1)+' GB';
   const flags={starting:false,stopping:false},prog=brwProgress(flags);
    const draw=async first=>{if(mine!==live||(first!==true&&!box.isConnected))return;const ins=(B.local&&B.local.install)||{},busy=flags.starting||BRW_BUSY.includes(ins.state),ready=B.localReady||(!flags.starting&&ins.state==='ready');
    if(ready&&!B.localReady){B.localReady=true;B.applied='setup';B.saved=true;B.msg=ins.message||'';c.err('');c.recheck()}
    const rows=Object.keys(opts).filter(k=>!(busy||ready)||k===B.localChoice).map(k=>{const o=opts[k];return h('button',{type:'button',role:'radio','aria-checked':String(B.localChoice===k),class:'brpick brlopt','data-choice':k,disabled:busy||ready,'aria-pressed':String(B.localChoice===k),onclick:()=>{B.localChoice=k;draw()}},h('b',{},names[k]||k,ov.recommended===k?h('em',{class:'brsug'},' \u00b7 '+T('Suggested for this computer')):null),h('span',{},notes[k]||''),h('span',{class:'brfacts'},(ov.gpu_backend===false?T('{download} to download, {memory} of memory (RAM) while it runs'):T('{download} to download, {memory} of GPU memory while it runs')).replace('{download}',brwSize(o.download_bytes)).replace('{memory}',gb(o.memory_mb))))});
    const sel=opts[B.localChoice]||{},sites=(sel.addresses||[]).join(', ');
    const status=ready?h('p',{class:'wzres',role:'status','data-state':'ok'},T('The AI is ready on this computer.')):busy?(prog.update(ins),prog):(ins.state==='failed'||ins.state==='stopped')&&ins.message?h('p',{class:'wzres bad',role:'status','data-state':'bad'},T(ins.message)):null;
    const go=ready||busy?null:h('p',{},h('button',{type:'button',class:'btn pri brdl','data-choice':B.localChoice,onclick:async e=>{const b=e.currentTarget;b.disabled=true;b.textContent=T('Starting')+'...';c.err('');flags.starting=true;draw();const r=await api('/api/stackchan/brain/install',{choice:B.localChoice});flags.starting=false;if(!r.ok||(r.d&&r.d.ok===false)){c.err(T((r.d&&r.d.error)||'net_error'));draw();return}poll()}},T('Download {size}').replace('{size}',brwSize(sel.download_bytes||0))));
    box.replaceChildren(...[ready||busy?null:wp0(T('Pick the size. Nothing is downloaded until you press the button.')),status,h('div',{class:'brgrid brlocopts',role:'radiogroup','aria-label':T('An AI on this computer')},...rows),h('p',{class:'wzp mut brgpu'},T("GPU memory means the graphics memory the AI runs in: VRAM on a graphics card, or your computer's shared memory on a Mac. With no graphics card the AI uses normal memory (RAM) and answers more slowly.")),sel.addresses&&!(ready||busy)?h('p',{class:'wzp mut brsites'},T('Downloads from {sites}. Nothing else is contacted.').replace('{sites}',sites)):null,go,ready||busy?null:h('p',{class:'wzp mut'},T('You can remove it later on the AI page.'))].filter(Boolean))};
   const wp0=t=>h('p',{class:'wzp'},t);
   const poll=async()=>{const s=(await brwInstallPoll(B)).state;if(!BRW_BUSY.includes(s))await brwLocalPoll(B);await draw();if(mine===live&&box.isConnected&&BRW_BUSY.includes(s))setTimeout(poll,1000)};
   if(!brwLocalOk(B))return h('p',{class:'wzp'},ov.message||T('This computer cannot run an AI itself. Pick another way.'));
   draw(true);if(BRW_BUSY.includes((B.local.install||{}).state))poll();return box}}}
function brainSteps(st,o){o=o||{};const B=brwState(st),S=[],gone=()=>!!(o.hidden&&o.hidden()),reset=()=>S.forEach(s=>{if(s.id!=='brain')s.keep=false}),wp=t=>h('p',{class:'wzp'},t);
 const choose={id:'brain',title:T('Choose your AI'),hidden:gone,valid:()=>B.skipped||B.route?true:T('Pick one of the ways, then press Next.'),body:c=>{B.skipped=false;
  const cur=B.was==='stock'?'stock':({home:'home',own:'own',local:'setup'})[B.mode]||null;
  const pick=r=>h('button',{type:'button',class:'brpick'+(r[0]==='setup'&&!brwLocalOk(B)?' off':''),'data-route':r[0],disabled:r[0]==='setup'&&!brwLocalOk(B),'aria-pressed':String(B.route===r[0]),onclick:()=>{if(B.route!==r[0]){B.route=r[0];B.applied=null;reset()}c.err('');c.refresh()}},h('b',{},r[1],cur===r[0]?h('i',{class:'brcur'},T('In use now')):null,B.route===r[0]?h('i',{class:'brsel'},T('Selected')):null),h('span',{},r[2]));
  const skip=o.skippable&&!B.saved?h('p',{class:'brskip'},h('button',{type:'button',class:'btn',onclick:()=>{B.skipped=true;B.route=null;reset();c.err('');c.next()}},T('Choose later'))):null;
  return h('div',{},wp(T('Where should your robot do its thinking?')),h('div',{class:'brgrid',role:'group','aria-label':T('Choose your AI')},...BRW_ROUTES(o).map(pick)),B.mode==='local'&&B.route&&B.route!=='setup'?h('p',{class:'wzp brwarn'},T('Choosing this removes MaiPai Mini AI from this computer and frees its disk space.')):null,skip)}};
 const home={id:'brhome',title:T('Your Home hub'),primary:()=>T('Save'),hidden:()=>gone()||B.route!=='home',
  valid:()=>BRW_URL.test(B.homeUrl.trim())?true:T('Type the address as http:// or https:// followed by the name or number of your hub, like http://192.0.2.10:8000.'),
  body:()=>{const t=brwTest(B,'home',()=>({url:B.homeUrl}));
   return h('div',{},wp(T('Type the address of your MaiPai Home hub. Home keeps the household and the voices.')),brwField(T('The address of your hub'),'home_url',B.homeUrl,'http://192.0.2.10:8000',v=>{B.homeUrl=v;t.reset()}),t.row)},
  next:c=>brwApply(B,c,'home',{url:B.homeUrl.trim()},'home')};
 const model={id:'brmodel',title:T('Your model server'),hidden:()=>gone()||B.route!=='own',
  valid:()=>{if(!BRW_URL.test(B.llmUrl.trim()))return T('Type the address as http:// or https:// followed by the name or number of your model server, the part before /v1.');
   const k=B.keyEnv.trim();if(k&&(k.length>40||!BRW_VAR.test(k))){B.keyEnv='';const i=document.querySelector('dialog[open] input[name=key_env]');if(i)i.value='';return T('That looks like a key, not a name. Type only the name of the variable that holds your key, like MY_MODEL_KEY. Your key never goes in this page.')}return true},
  body:()=>{const t=brwTest(B,'model',()=>({url:B.llmUrl,model:B.model}));
   return h('div',{},wp(T('Type the address of the model server you run, the part before /v1.')),brwField(T('Model server address'),'llm_url',B.llmUrl,'http://192.0.2.10:8080',v=>{B.llmUrl=v;t.reset()}),
    brwField(T('Model name (optional)'),'model',B.model,T('the name your server uses'),v=>{B.model=v;t.reset()},'text'),
    brwField(T('Name of the variable that holds your key (optional)'),'key_env',B.keyEnv,'MY_MODEL_KEY',v=>{B.keyEnv=v},'text'),t.row,
    grp(null,rowEl({label:T('Install a small model'),icon:'gear',go:()=>{location.href='/brain'}})),h('p',{class:'wzp mut'},T('It runs on this computer. This opens the AI page.')))}};
 const speech={id:'brspeech',title:T('Speech engines'),primary:()=>T('Save'),hidden:()=>gone()||B.route!=='own',
  valid:()=>BRW_URL.test(B.sttUrl.trim())&&BRW_URL.test(B.ttsUrl.trim())?true:T('Type both speech addresses as http:// or https:// followed by the name or number of the computer that runs them.'),
  body:()=>{const a=brwTest(B,'stt',()=>({url:B.sttUrl})),b=brwTest(B,'tts',()=>({url:B.ttsUrl}));
   return h('div',{},wp(T('Your robot needs a speech-to-text address to hear you and a text-to-speech address to talk.')),brwField(T('Speech to text address'),'stt_url',B.sttUrl,'http://192.0.2.10:9000',v=>{B.sttUrl=v;a.reset()}),a.row,
    brwField(T('Text to speech address'),'tts_url',B.ttsUrl,'http://192.0.2.10:9001',v=>{B.ttsUrl=v;b.reset()}),b.row)},
  next:c=>brwApply(B,c,'own',{llm_url:B.llmUrl.trim(),model:B.model.trim(),stt_url:B.sttUrl.trim(),tts_url:B.ttsUrl.trim(),api_key_env:B.keyEnv.trim()},'own')};
 const stock={id:'brstock',title:T('Stock'),primary:()=>T('Save'),hidden:()=>gone()||B.route!=='stock',
  needs:()=>B.stockOk?null:{needs:'stock',label:T('Stock'),message:T('The hosted route is not ready yet. It sends your voice outside your home, so it stays off until it works. Choose MaiPai Home or Your own model.'),fix:{label:T('Choose another route'),go:'brain'}},
  body:()=>h('div',{},wp(T('Your voice goes to the servers of the vendor, outside your home.')),wp(T('Press Save to use the hosted route. You can change it later in AI.'))),
  next:c=>brwApply(B,c,'stock',{},'stock')};
 const done={id:'brdone',title:T('AI saved'),hidden:()=>gone()||B.skipped,
  body:()=>h('div',{},h('p',{class:'wzp brdone'},T('Your AI is set: {route}').replace('{route}',BRW_NAME(B.applied))),B.msg?h('p',{class:'wzp mut'},B.msg):null,B.note?h('p',{class:'wzp mut'},B.note):null)};
 S.push(choose,home,model,speech,stock,brwLocalStep(B,gone),done);return S}
/* the steps alone: the Brain row of the AI page. o: after() runs when something was saved, from, skippable. */
const BRW_NONE=()=>T('The AI settings did not answer. Restart the host, then try again, or open the AI page at /brain.');
async function brainWizard(o){o=o||{};const st={},B=await brainRead(st);
 if(!B.can){toast(BRW_NONE(),'bad');return null}
 return wizard({title:T('AI'),steps:brainSteps(st,{skippable:!!o.skippable,localSetup:true}),state:st,from:o.from,nothing:T('Nothing was changed.'),
  onCancel:()=>{if(B.saved&&o.after)o.after()},onDone:()=>{if(o.after)o.after()}})}
"""

CSS = r"""
.brgrid{display:grid;gap:12px;margin:0 auto 12px;max-width:34em;width:100%;text-align:left}
.brpick{display:flex;flex-direction:column;gap:4px;width:100%;box-sizing:border-box;min-height:84px;padding:16px 20px;border:0;border-radius:18px;background:var(--grp);color:var(--fg);font:400 17px/1.35 var(--font);cursor:pointer;text-align:left;box-shadow:0 0 0 2px transparent inset}
.wzd .brpick{background:var(--grp2)}
@media (min-width:721px){.wzd.full .brgrid{max-width:none;grid-template-columns:repeat(2,minmax(0,1fr))}}
.brlopt .brfacts{font-size:15px}.brsug{font-style:normal;color:var(--ac);font-weight:600}.brlopt:disabled{opacity:.7;cursor:default}.brprog .upbar{height:12px;border-radius:6px;background:var(--sep);overflow:hidden;margin:8px 0}.brprog .upbar i{display:block;height:100%;background:var(--ac);transition:width .4s linear}.brsites{margin-top:4px}.brdl{min-width:min(260px,70vw)}
.brprog{display:flex;flex-direction:column;gap:6px}.brprog p{margin:0}.brphase{font:600 16px/1.35 var(--font)}.brfile,.brnums{color:var(--mut);font-size:14px;line-height:1.4}.brprog .brbar{display:flex;align-items:center;gap:10px}.brprog .brbar .upbar{flex:1 1 auto;margin:8px 0}.brpct{font:700 16px/1 var(--font);min-width:3.2em;text-align:right}.brprog [hidden]{display:none}.brstop{flex:none}
.brpick.off{opacity:.6;cursor:not-allowed}.brpick b{font:700 clamp(20px,2.6vw,24px)/1.2 var(--font)}.brpick span{color:var(--mut)}
.brpick[aria-pressed=true]{box-shadow:0 0 0 3px var(--ac) inset;background:color-mix(in srgb,var(--ac) 14%,var(--grp2))}.brpick b{display:flex;gap:8px;align-items:center;flex-wrap:wrap}.brpick i{font:600 13px/1 var(--font);font-style:normal;padding:4px 9px;border-radius:99px;background:var(--grp);color:var(--fg)}.brpick i.brcur{background:var(--ac);color:var(--on-ac)}.brpick i.brsel::before{content:'\2713 '}.brwarn{color:var(--mut)}.brpick:focus-visible{outline:2px solid var(--ac);outline-offset:2px}
.wzd .brf{display:flex;flex-direction:column;gap:6px;margin:0 auto 14px;max-width:34em;text-align:left}
.brl{font:600 16px/1.3 var(--font);color:var(--mut)}
.wzd.full .brf input.wzbig{text-align:left;font-size:20px;min-height:56px}
.brt{display:flex;flex-direction:column;gap:8px;align-items:flex-start;max-width:34em;margin:0 auto 14px}.brt .wzres{margin:0;text-align:left}
.brskip{margin:14px 0 0}
.wzd .brdone{font:600 clamp(20px,3vw,26px)/1.3 var(--font)}
"""
