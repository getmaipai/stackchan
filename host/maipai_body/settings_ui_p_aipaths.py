# ruff: noqa: E501
# Placement: host dashboard only, no firmware
"""The AI page (owner request 2026-12-01): the four paths on the left, the chosen path's details on the right.

Left: MaiPai Mini AI, MaiPai Home AI, Your own model, Stock, each with one line; the one in use carries "In use now", the one being viewed is filled.
Right: only what that path needs. Home: the hub's address and Test connection. Your own model: model, speech-to-text and text-to-speech addresses with a test each, and the key
variable name. Stock: the notice that conversations leave the home, and a confirm step before the first switch to it. MaiPai Mini AI: Tiny, Small, Medium and Large bundles, then Download, a progress bar and Remove.
Nothing else sits on the page: the chosen AI handles speech, the interpreter and the language coach, and only Your own model needs its own speech addresses (set in its panel). It reads and writes through the same calls as the old Brain page (``GET /api/stackchan/brain``, ``.../brain/test``, ``.../brain/apply``,
``.../brain/install``, ``.../brain/stop``, ``.../brain/remove``, and the light ``.../brain/mini-ai`` it polls once a second while an install runs) and reuses the helpers of the brain wizard (``brainRead``, ``brwTest``, ``brwLocalPoll``). The page never holds or
sends a key: the own route takes the name of the variable that holds it."""

from __future__ import annotations

CSS = r"""
.aip{display:grid;grid-template-columns:minmax(210px,290px) minmax(0,1fr);gap:16px;align-items:start;margin:0 0 20px}
.aipl{display:flex;flex-direction:column;gap:8px}
.aipp{display:flex;flex-direction:column;gap:3px;text-align:left;width:100%;box-sizing:border-box;min-height:64px;padding:12px 14px;border:0;border-radius:14px;background:var(--grp);color:var(--fg);font:inherit;cursor:pointer}
.aipp b{display:flex;gap:8px;align-items:center;flex-wrap:wrap;font:600 16px/1.25 var(--font)}
.aipp span{color:var(--mut);font-size:13px;line-height:1.35}
.aipp.sel{box-shadow:0 0 0 3px var(--ac) inset;background:color-mix(in srgb,var(--ac) 12%,var(--grp))}
.aipp:focus-visible{outline:2px solid var(--ac);outline-offset:2px}
.aipp i{font:600 12px/1 var(--font);font-style:normal;padding:4px 9px;border-radius:99px;background:var(--ac);color:var(--on-ac)}.aipp i.aipbusy{background:transparent;color:var(--fg);box-shadow:0 0 0 2px var(--ac) inset}
.aipr{background:var(--grp);border-radius:14px;padding:18px;min-width:0;display:flex;flex-direction:column;gap:12px}
.aipr h2{margin:0;font:700 20px/1.25 var(--font)}
.aipr p{margin:0;color:var(--mut)}
.aipr .aipf{display:flex;flex-direction:column;gap:5px}
.aipr .aipf label{font:600 14px/1.3 var(--font);color:var(--mut)}
.aipr .aipf input{font:inherit;box-sizing:border-box;width:100%;min-height:44px;padding:8px 12px;border-radius:10px;border:1px solid var(--line,#8884);background:var(--bg);color:var(--fg)}
.aipr .brt{margin:0;max-width:none;align-items:flex-start}.aipr .wzres{margin:0;text-align:left}
.a2 .col:has(.aip){max-width:1240px}.aipr .aipfs{display:grid;grid-template-columns:repeat(auto-fit,minmax(300px,1fr));gap:16px 20px;align-items:start}.aipr .aipg{display:flex;flex-direction:column;gap:8px;min-width:0}
.aipr .aipbtns{display:flex;gap:8px;flex-wrap:wrap;align-items:center}
.aipr .aipwarn{padding:10px 12px;border-radius:10px;background:var(--hover,#8881)}
.aipr .aipsz{display:grid;grid-template-columns:1fr 1fr;gap:8px}
.aipr .aipsz button{display:flex;flex-direction:column;gap:3px;text-align:left;min-height:84px;padding:12px 14px;border:0;border-radius:12px;background:var(--bg);color:var(--fg);font:inherit;cursor:pointer}
.aipr .aipsz button[aria-checked=true]{box-shadow:0 0 0 3px var(--ac) inset}
.aipr .aipsz button b{font:600 16px/1.25 var(--font)}.aipr .aipsz button span{color:var(--mut);font-size:13px;line-height:1.35}
.aipr .aipsz em{font-style:normal;color:var(--ac);font-size:12px;font-weight:600}
.aipr .aipup{display:flex;flex-direction:column;gap:10px;padding:12px 14px;border-radius:12px;background:var(--bg);scroll-margin-top:12px}.aipup:focus-visible{outline:2px solid var(--ac);outline-offset:2px}
.aipup h3{margin:0;font:600 16px/1.3 var(--font)}.aipup .upl{display:flex;flex-direction:column;gap:10px;margin:0;padding:0;list-style:none}
.aipup .upr{display:grid;grid-template-columns:auto minmax(0,1fr) auto;gap:4px 12px;align-items:center}.aipup .upn{font:600 15px/1.3 var(--font);overflow-wrap:anywhere}.aipup .upm{color:var(--mut);font-size:13px;line-height:1.4}
.aipup .updot{width:10px;height:10px;border-radius:50%;background:var(--ok);flex:none}.aipup .updot.update_available,.aipup .updot.missing{background:var(--warn)}.aipup .updot.downloading{background:var(--ac)}.aipup .updot.failed{background:var(--bad)}
.aipup .upr .btn{justify-self:end}.aipup .upb{display:flex;gap:8px;flex-wrap:wrap;align-items:center}.aipup .wzres{margin:0;text-align:left}
@media(max-width:760px){.aipup .upr{grid-template-columns:auto minmax(0,1fr)}.aipup .upr .btn,.aipup .upr .upm.pct{grid-column:2;justify-self:start}}
@media(max-width:760px){.aip{grid-template-columns:1fr}.aipl{flex-direction:row;flex-wrap:wrap}.aipp{flex:1 1 220px}.aipr .aipsz{grid-template-columns:1fr}}
"""

JS = r"""
/* ---- the AI page: four paths left, details right (settings_ui_p_aipaths.py) ---- */
const AIP={sel:null,st:null,size:null};
/* a switch under MaiPai Mini AI posts to its own address; aiPaths has its own save() for the AI choice, so these switches must not use that name */
const aipFlip=async(path,body)=>{const r=await api(path,body);if(!r.ok)toast((r.d&&r.d.error)||T('net_error'),'bad');return r};
const AIP_PATHS=()=>[['setup',T('MaiPai Mini AI'),T('Managed for you on this computer. Choose a bundle and we set it up.')],['home',T('MaiPai Home AI'),T('A Home hub on your network does the thinking.')],['own',T('Your own model'),T('A model server you run, such as Ollama or LM Studio.')],['stock',T('Stock'),T("StackChan as shipped: the maker's service handles voice.")]];
const AIP_BUSY=['downloading','unpacking','testing'];
function aipField(label,name,val,ph,on,mode){const id=uid();return h('div',{class:'aipf'},h('label',{for:id},label),h('input',{type:'text',id,name,value:val||'',placeholder:ph||'',inputmode:mode||'url',autocomplete:'off',spellcheck:'false',autocapitalize:'off',oninput:e=>on(e.target.value)}))}
async function aiPaths(v){const f=FRONT.ai;add(v,...lt(T(f.title),f.help?T(f.help):''));
 const st=AIP.st=AIP.st||{},B=await brainRead(st);
 if(!B.can){add(v,h('p',{class:'empty2'},BRW_NONE()));return}
 const act=()=>B.was==='stock'?'stock':({home:'home',own:'own',local:'setup'})[B.mode]||null;
 if(!AIP.sel)AIP.sel=act()||'setup';
 if(AIP.starting||AIP_BUSY.includes(((B.local||{}).install||{}).state))AIP.sel='setup'; /* an install is running (also one somebody else started): the page opens on it */
 const left=h('div',{class:'aipl',role:'radiogroup','aria-label':T('Choose your AI')}),right=h('div',{class:'aipr','aria-live':'polite'});
 const wrap=h('div',{class:'aip'},left,right);add(v,wrap);
 let live=0;
 const localOk=()=>brwLocalOk(B);
 const insNow=()=>(B.local&&B.local.install)||{};
 const busyNow=()=>!!AIP.starting||AIP_BUSY.includes(insNow().state);
 const busyPct=()=>AIP_BUSY.includes(insNow().state)?(insNow().percent||0):0;
 const drawLeft=()=>{if(wrap.isConnected)left.replaceChildren(...AIP_PATHS().map(p=>h('button',{type:'button',class:'aipp'+(AIP.sel===p[0]?' sel':''),role:'radio','aria-checked':String(AIP.sel===p[0]),'data-path':p[0],onclick:()=>{AIP.sel=p[0];redraw()}},h('b',{},p[1],act()===p[0]?h('i',{},T('In use now')):null,p[0]==='setup'&&busyNow()?h('i',{class:'aipbusy'},T('Installing {percent}%').replace('{percent}',busyPct())):null),h('span',{},p[2]))))};
 const redraw=()=>{if(!wrap.isConnected)return;drawLeft();right.replaceChildren(detail(AIP.sel))};
 const result=h('p',{class:'wzres',role:'status'});
 const say=(t,bad)=>{result.textContent=t||'';result.className='wzres'+(bad?' bad':'')};
 /* While an install runs the page asks the light route once a second and repaints only the progress and the card; when it ends it reads everything again. */
 let ticking=false;
 const tick=async()=>{if(ticking)return;ticking=true;
 try{while(wrap.isConnected){await brwInstallPoll(B);AIP.starting=false; /* the host has answered: its state is the truth from here on */
 if(!wrap.isConnected)return;
 if(!AIP_BUSY.includes(insNow().state))break;
 drawLeft();if(AIP.paint)AIP.paint();await new Promise(r=>setTimeout(r,1000))}
 if(wrap.isConnected){AIP.stopping=false;await brainRead(st);redraw()}}
 finally{ticking=false}};
 /* A button that starts a download: the Mini AI panel with the progress view and Starting... appears at once, then the host is asked; a second press is impossible while it runs. */
 const begin=async(path,body)=>{AIP.sel='setup';AIP.starting=true;AIP.stopping=false;redraw();
 const r=await api(path,body);
 if(!r.ok||(r.d&&r.d.ok===false)){AIP.starting=false;await brwInstallPoll(B);drawLeft();if(AIP.draw)AIP.draw();say(T((r.d&&r.d.error)||'net_error'),true);return false}
 try{delete CXD.x.b;CXD.t=0}catch(e){}
 tick();return true};
 const save=async(mode,body,okMsg)=>{
  if(B.was==='stock'&&mode!=='stock'){const ok=await confirmBox({text:T('You are leaving the hosted AI. The saved link to the vendor is removed from this computer and the robot. What the vendor already kept stays on their side, and only they can delete it.'),okLabel:T('Leave hosted')});if(!ok)return}
  if(act()==='setup'&&mode!=='setup'){const ok=await confirmBox({text:T('Choosing this removes MaiPai Mini AI from this computer and frees its disk space.'),okLabel:T('Save')});if(!ok)return}
  say('');
  const r=await brwApplyPost(mode==='setup'?'local':mode,body);if(!r)return; /* null: the person did not confirm the Stock notice, nothing changed */
  const d=r.d||{};
  if(!r.ok||d.ok===false){say(d.error||d.message||T('net_error'),true);return}
  try{delete CXD.x.b;CXD.t=0}catch(e){}
  await brainRead(st);toast(T('AI')+': '+BRW_NAME(AIP.sel));if(mode==='setup')await brwLocalPoll(B);say([d.message,d.note].filter(Boolean).join(' '));redraw()};
 const leaveNote=k=>act()==='setup'&&k!=='setup'?h('p',{class:'aipwarn'},T('Choosing this removes MaiPai Mini AI from this computer and frees its disk space.')):null;
 const detail=k=>{live++;say('');AIP.paint=AIP.draw=null;
  if(k==='home'){const t=brwTest(B,'home',()=>({url:B.homeUrl}));
   return h('div',{style:'display:contents'},h('h2',{},T('MaiPai Home AI')),h('p',{},T('Type the address of your MaiPai Home hub. Home keeps the household and the voices.')),leaveNote(k),aipField(T('The address of your hub'),'home_url',B.homeUrl,'http://192.0.2.10:8000',x=>{B.homeUrl=x;t.reset()}),t.row,
    h('div',{class:'aipbtns'},h('button',{type:'button',class:'btn pri',onclick:()=>{if(!BRW_URL.test(B.homeUrl.trim())){say(T('Type the address as http:// or https:// followed by the name or number of your hub, like http://192.0.2.10:8000.'),true);return}save('home',{url:B.homeUrl.trim()})}},T('Save'))),result)}
  if(k==='own'){const tm=brwTest(B,'model',()=>({url:B.llmUrl,model:B.model})),ts=brwTest(B,'stt',()=>({url:B.sttUrl})),tt=brwTest(B,'tts',()=>({url:B.ttsUrl}));
   return h('div',{style:'display:contents'},h('h2',{},T('Your own model')),h('p',{},T('Type the address of the model server you run, the part before /v1.')),leaveNote(k),
    h('div',{class:'aipfs'},
     h('div',{class:'aipg'},aipField(T('Model server address'),'llm_url',B.llmUrl,'http://192.0.2.10:8080',x=>{B.llmUrl=x;tm.reset()}),aipField(T('Model name (optional)'),'model',B.model,T('the name your server uses'),x=>{B.model=x;tm.reset()},'text'),tm.row),
     h('div',{class:'aipg'},aipField(T('Speech to text address'),'stt_url',B.sttUrl,'http://192.0.2.10:9000',x=>{B.sttUrl=x;ts.reset()}),ts.row),
     h('div',{class:'aipg'},aipField(T('Text to speech address'),'tts_url',B.ttsUrl,'http://192.0.2.10:9001',x=>{B.ttsUrl=x;tt.reset()}),tt.row),
     h('div',{class:'aipg'},aipField(T('Name of the variable that holds your key (optional)'),'key_env',B.keyEnv,'MY_MODEL_KEY',x=>{B.keyEnv=x},'text'))),
    h('div',{class:'aipbtns'},h('button',{type:'button',class:'btn pri',onclick:()=>{
      if(!BRW_URL.test(B.llmUrl.trim())){say(T('Type the address as http:// or https:// followed by the name or number of your model server, the part before /v1.'),true);return}
      if(!BRW_URL.test(B.sttUrl.trim())||!BRW_URL.test(B.ttsUrl.trim())){say(T('Type both speech addresses as http:// or https:// followed by the name or number of the computer that runs them.'),true);return}
      const kv=B.keyEnv.trim();if(kv&&(kv.length>40||!BRW_VAR.test(kv))){B.keyEnv='';redraw();say(T('That looks like a key, not a name. Type only the name of the variable that holds your key, like MY_MODEL_KEY. Your key never goes in this page.'),true);return}
      save('own',{llm_url:B.llmUrl.trim(),model:B.model.trim(),stt_url:B.sttUrl.trim(),tts_url:B.ttsUrl.trim(),api_key_env:kv})}},T('Save'))),result)}
  if(k==='stock'){return h('div',{style:'display:contents'},h('h2',{},T('Stock')),h('p',{},T("StackChan as shipped: the maker's service handles voice.")),B.stockNotice?h('p',{class:'aipwarn'},T(B.stockNotice)):null,leaveNote(k),
    B.stockOk?null:h('p',{class:'aipwarn'},T('The hosted route is not ready yet. It sends your voice outside your home, so it stays off until it works. Choose MaiPai Home or Your own model.')),
    h('div',{class:'aipbtns'},h('button',{type:'button',class:'btn pri',disabled:!B.stockOk,onclick:()=>save('stock',{})},T('Save'))),result)}
  return localDetail(live)};
 const localDetail=mine=>{const box=h('div',{style:'display:contents'});
  const draw=()=>{if(mine!==live)return;
   const ov=(B.local&&B.local.overview)||{},opts=ov.options||{},ins=insNow(),busy=busyNow(),inUse=act()==='setup',ready=inUse||(!AIP.starting&&ins.state==='ready')||!!ov.installed;
   const keys=['tiny','small','medium','large'].filter(x=>opts[x]);
   if(!AIP.size)AIP.size=ov.recommended||'tiny';
   const cur=ready&&B.local&&B.local.choice||'';if(cur&&!AIP.touched&&!busy)AIP.size=keys.includes(cur)?cur:(ov.recommended||'tiny');if(busy&&ins.tier&&keys.includes(ins.tier))AIP.size=ins.tier;
   const names={tiny:T('Tiny'),small:T('Small'),medium:T('Medium'),large:T('Large')},models={tiny:T('Qwen2.5 0.5B'),small:T('Qwen3 1.7B'),medium:T('Qwen3 4B Instruct 2507'),large:T('Qwen3 8B')},hearing={tiny:T('Moonshine tiny'),small:T('Moonshine base'),medium:T('Moonshine base'),large:T('Moonshine base')},voices={tiny:T('Piper LJSpeech medium'),small:T('Piper LJSpeech medium'),medium:T('Piper LJSpeech medium'),large:T('Piper LJSpeech medium')},pros={tiny:T('Smallest memory footprint.'),small:T('Stronger everyday replies than Tiny.'),medium:T('A stronger instruct model for everyday conversation.'),large:T('The most capable local model in this set.')},cons={tiny:T('It can miss details and invent answers.'),small:T('It still makes mistakes on facts and names.'),medium:T('It needs more memory and may answer slowly on CPU.'),large:T('It needs the most memory and can be slow on CPU.')},gb=mb=>(mb/1000).toFixed(1)+' GB';
   const head=[h('h2',{},T('MaiPai Mini AI')),h('p',{},T('Managed for you on this computer. Choose a bundle and we set it up.'))];
   if(!localOk()){box.replaceChildren(...head,h('p',{class:'aipwarn'},ov.message||T('This computer cannot run an AI itself. Pick another way.')));return}
   const sizes=h('div',{class:'aipsz',role:'radiogroup','aria-label':T('An AI on this computer')},...keys.filter(x=>!busy||x===AIP.size).map(x=>{const o=opts[x];return h('button',{type:'button',role:'radio','aria-checked':String(AIP.size===x),'data-choice':x,disabled:busy,onclick:()=>{AIP.size=x;AIP.touched=true;draw()}},h('b',{},names[x]),ov.recommended===x?h('em',{},T('Suggested for this computer')):null,h('span',{},T('Model: {name}').replace('{name}',models[x])),h('span',{},T('Hearing: {name}').replace('{name}',hearing[x])),h('span',{},T('Voice: {name}').replace('{name}',voices[x])),h('span',{},pros[x]),h('span',{},cons[x]),h('span',{},(ov.gpu_backend===false?T('{download} to download, {memory} of memory (RAM) while it runs'):T('{download} to download, {memory} of GPU memory while it runs')).replace('{download}',brwSize(o.download_bytes)).replace('{memory}',gb(o.memory_mb))))}));
   const sel=opts[AIP.size]||{};
    const UPM=i=>({update_stopped:()=>T('The download stopped at {percent}%. Your current AI still works. Try again.').replace('{percent}',i.percent||0),update_checksum:()=>T('A downloaded file did not match its pinned checksum, so it was thrown away. Your current AI still works. Try again.'),update_reverted:()=>T('The new version did not start, so the old one was put back. Your current AI still works. Try again later.'),update_failed:()=>T('The update stopped. Your current AI still works. Try again.'),update_done:()=>AIP.upJust?T('The update is installed and your AI is running it.')+(i.restart?' '+T('Restart the host so the new hearing, voice or stop-word model is used.'):''):''})[i.code];
    const msgOf=i=>i.code&&UPM(i)?UPM(i)():T(i.message);
    const failNote=(ins.state==='stopped'||(ins.state==='failed'&&(!ready||ins.tier)))&&ins.message?h('p',{class:'wzres bad',role:'status','data-state':'bad'},msgOf(ins)):null;
    const okLine=ready?h('p',{class:'wzres',role:'status','data-state':'ok'},inUse?T('In use now'):T('The AI is ready on this computer.')):null;
    const prog=brwProgress(AIP);if(busy)prog.update(ins);AIP.draw=()=>draw();AIP.paint=()=>prog.update(insNow());
    const status=busy?prog:[failNote,okLine];
   const upBlock=()=>{const u=(B.local&&B.local.updates)||{},parts=(u.components||[]).filter(c=>c.state!=='current'),working=u.state==='downloading'||busy,todo=parts.filter(c=>['update_available','missing','failed'].includes(c.state));
    const run=async(ids,e)=>{e.currentTarget.disabled=true;AIP.upJust=true;AIP.upCheck='';await begin('/api/stackchan/brain/update',ids?{components:ids}:{})};
    const row=c=>h('li',{class:'upr','data-part':c.id,'data-state':c.state},h('span',{class:'updot '+c.state}),
     h('div',{},h('div',{class:'upn'},T(c.name)+(c.catalog?' ('+(c.installed&&c.installed!==c.catalog?c.installed+' \u2192 ':'')+c.catalog+')':'')),h('div',{class:'upm'},T(c.reason)+(c.bytes?' '+brwSize(c.bytes)+'.':'')+(c.released?' '+c.released+'.':''))),
     c.state==='downloading'?h('span',{class:'upm pct'},(c.percent||0)+'%'):h('button',{type:'button',class:'btn aipupone','data-part':c.id,disabled:working,onclick:e=>run([c.id],e)},T('Update')));
    const note=ins.code&&UPM(ins)&&!ins.tier&&['failed','ready'].includes(ins.state)?UPM(ins)():'';
    const chk=h('button',{type:'button',class:'btn aipcheck',disabled:working,onclick:async e=>{e.currentTarget.disabled=true;const r=await api('/api/stackchan/brain/check-updates',{});const d=r.d||{};AIP.upCheck=r.ok&&d.ok!==false?(d.found?T("This host's catalog has newer parts. Press Update all to install them."):T("Updates come with host updates; this host's catalog has nothing newer.")):T(d.error||'net_error');await brwLocalPoll(B);draw()}},T('Check for updates'));
    return h('div',{class:'aipup',id:'aipupdates',tabindex:'-1'},h('h3',{},T('Updates')),
     parts.length?h('ul',{class:'upl'},...parts.map(row)):working?h('p',{class:'upm'},T('Updating')+'...'):h('p',{class:'upm'},T('Everything is up to date.')),
     note?h('p',{class:'wzres'+(ins.state==='failed'?' bad':''),role:'status','data-state':ins.state==='failed'?'bad':'ok'},note):null,AIP.upCheck?h('p',{class:'upm',role:'status'},AIP.upCheck):null,
     h('div',{class:'upb'},todo.length>1?h('button',{type:'button',class:'btn pri aipupall',disabled:working,onclick:e=>run(null,e)},T('Update all')):null,chk))};
   const swap=ready&&!busy&&cur&&AIP.size!==cur;const useBtn=ready&&!busy&&!inUse&&!swap?h('button',{type:'button',class:'btn pri aipuse',onclick:()=>save('setup',{})},T('Save')):null;
   const swapBtn=swap?h('button',{type:'button',class:'btn pri aipswap','data-choice':AIP.size,onclick:async e=>{const b=e.currentTarget;b.disabled=true;const ok=await confirmBox({text:T('This downloads the new AI first. Your current AI keeps working until it is ready.'),okLabel:T('Download {size}').replace('{size}',brwSize(sel.download_bytes||0))});if(!ok){draw();return}b.textContent=T('Starting')+'...';AIP.touched=false;await begin('/api/stackchan/brain/install',{choice:AIP.size})}},T('Download {size}').replace('{size}',brwSize(sel.download_bytes||0))):null;
   const upgradeBtn=ready&&!busy&&ov.hearing_upgrade&&inUse?h('button',{type:'button',class:'btn pri aipupgrade',onclick:async e=>{e.currentTarget.disabled=true;await begin('/api/stackchan/brain/upgrade-hearing',{})}},T('Better hearing: download 250 MB')):null;
   const btns=h('div',{class:'aipbtns'},swapBtn,useBtn,upgradeBtn,ready&&!busy?h('button',{type:'button',class:'btn aipremove',onclick:async()=>{const ok=await confirmBox({text:T('Choosing this removes MaiPai Mini AI from this computer and frees its disk space.'),okLabel:T('Remove MaiPai Mini AI')});if(!ok)return;await api('/api/stackchan/brain/remove',{});try{delete CXD.x.b;CXD.t=0}catch(e){}await brainRead(st);await brwLocalPoll(B);redraw()}},T('Remove MaiPai Mini AI')):busy?null:h('button',{type:'button',class:'btn pri brdl','data-choice':AIP.size,onclick:async e=>{const b=e.currentTarget;b.disabled=true;b.textContent=T('Starting')+'...';await begin('/api/stackchan/brain/install',{choice:AIP.size})}},T('Download {size}').replace('{size}',brwSize(sel.download_bytes||0))));
   const wsBox=h('div',{class:'aipws'}),rcBox=h('div',{class:'aipws'});api('/api/stackchan/web-search').then(r=>{const d=r.ok?r.d:null;if(!d||!d.available)return;wsBox.replaceChildren(grp(null,swRow(T('Search the web'),d.active,async enabled=>(await aipFlip('/api/stackchan/web-search/set',{enabled})).ok,{icon:'info'}),h('p',{class:'sub'},T('Sends what you ask to Wikipedia, Google News or Bing News, or a web search engine (Yahoo, Brave, Startpage or DuckDuckGo). Turn it off to keep everything in your home.'))))});
   api('/api/stackchan/recent-chats').then(r=>{const d=r.ok?r.d:null;if(!d||(!d.available&&!d.active))return;rcBox.replaceChildren(grp(null,swRow(T('Keep chats for review'),d.active,async enabled=>(await aipFlip('/api/stackchan/recent-chats/set',{enabled})).ok,{icon:'info'}),h('p',{class:'sub'},T('Saves 50 recent turns in a private local file. Off clears it.'))))});
   const legacyNote=cur==='legacy_better'?h('p',{class:'aipwarn'},T('This computer is running the legacy Qwen2.5 1.5B. It still works. Choose a tier above to replace it.')):null;
   const advanced=h('details',{class:'aipadvanced'},h('summary',{},T('Advanced')),h('p',{},T('Change the voice in Settings > Voice. Hearing selection is not available yet.')));
   const smBox=h('div',{class:'aipws'}),drawSm=()=>api('/api/stackchan/smarter-understanding').then(r=>{const d=r.ok?r.d:null;if(!d||!d.available)return;const need=!d.installed&&!d.downloading;smBox.replaceChildren(grp(null,swRow(T('Smarter understanding'),d.active,async enabled=>(await aipFlip('/api/stackchan/smarter-understanding/set',{enabled})).ok,{icon:'info'}),h('p',{class:'sub'},T('Uses a small extra model to understand you. Stays on this computer.')),need?h('button',{type:'button',class:'btn aipsmdl',onclick:async e=>{e.currentTarget.disabled=true;const x=await api('/api/stackchan/smarter-understanding/download',{});if(!x.ok||(x.d&&x.d.ok===false))say((x.d&&x.d.error)||T('net_error'),true);setTimeout(drawSm,1000)}},T('Download {size}').replace('{size}',brwSize(d.download_bytes))):null,d.downloading?h('p',{class:'sub',role:'status'},T('Download')+' '+(d.percent||0)+'%'):null));if(d.downloading)setTimeout(drawSm,1000)});drawSm();
   const cmBox=h('div',{class:'aipws'});api('/api/stackchan/chat-memory').then(r=>{const d=r.ok?r.d:null;if(!d||!d.available)return;cmBox.replaceChildren(grp(null,swRow(T('Remember things I say'),d.active,async enabled=>(await aipFlip('/api/stackchan/chat-memory/set',{enabled})).ok,{icon:'people'}),h('p',{class:'sub'},T('Stays on this computer.')),h('button',{type:'button',class:'btn aipforget',onclick:async()=>{const ok=await confirmBox({text:T('This deletes everything it remembered from your chats. It cannot be undone.'),okLabel:T('Forget everything')});if(!ok)return;const f=await aipFlip('/api/stackchan/chat-memory/forget',{});if(f.ok)toast(T('Forgotten'))}},T('Forget everything'))))});
   box.replaceChildren(...[...head,leaveNote('setup'),...[].concat(status),ready?upBlock():null,sizes,h('p',{class:'sub aipgpu'},T("GPU memory means the graphics memory the AI runs in: VRAM on a graphics card, or your computer's shared memory on a Mac. With no graphics card the AI uses normal memory (RAM) and answers more slowly.")),advanced,legacyNote,sel.addresses&&!ready&&!busy?h('p',{},T('Downloads from {sites}. Nothing else is contacted.').replace('{sites}',(sel.addresses||[]).join(', '))):null,btns,wsBox,smBox,cmBox,rcBox,result].filter(Boolean));
   if(AIP.focus==='updates'){AIP.focus=null;setTimeout(()=>{const el=box.querySelector('#aipupdates');if(el&&el.isConnected){el.scrollIntoView({block:'start'});el.focus({preventScroll:true})}},300)}};
  draw();return box};
  redraw();if(busyNow())tick()}
PAGE2.ai=v=>aiPaths(v);
"""
