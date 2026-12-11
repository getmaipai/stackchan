# ruff: noqa: E501
"""Characters in the dashboard, under Personalize, Start from (owner decision 2026-11-19: the section is called Personalize; the word Character lives here and in the editor): the picker (six cards plus the person's copies, Copy and Use, the active one marked, a
back-to-plain button) and the edit view of an owner copy. The host side is ``characters_store.py``; the routes are
``/api/stackchan/characters/<unit>[/use|copy|edit|delete|reset]`` (``settings_page.py``). Thumbnails and the preview are the kit's own picture of the face
(``kitSrc``, the host proxies the face server), so no picture files ship. A character wears one kit recipe. Words are ``T('...')``
keys of ``i18n_dash.py``. The edit view shows only what the brain route uses: the server sends ``editable_paths`` and no persona, voice or wake for a hosted vendor."""

JS = r"""
/* ---- Characters under Personalize (settings_ui_p_characters.py) ---- */
const CHR={edit:null};
const chUrl=(id,what)=>'/api/stackchan/characters/'+encodeURIComponent(id)+(what?'/'+what:'');
function lookStatus(){const el=h('p',{class:'rh',role:'status','aria-live':'polite',hidden:true});return{el,say(m,bad){el.textContent=m||'';el.hidden=!m;el.style.color=bad?'var(--bad,#c0392b)':''}}}
function fwLine(f){return f&&f.older?h('p',{class:'rh',role:'status'},T("This robot's firmware ({x}) is older than this host expects ({y}). Some faces and features will not show. Update the firmware from the web flasher page.").replace('{x}',f.version).replace('{y}',f.expected)):null}
async function lookFirmware(id){const r=await api(unitPath(id,'firmware'));return r.ok?r.d:null}
function chThumb(c){return h('img',{src:kitSrc(c.face.recipe,'neutral'),alt:c.name,width:320,height:240,style:'width:100%;height:auto;border-radius:12px;background:#000;display:block'})}
function chAskId(suggest){return new Promise(res=>{const inp=h('input',{type:'text',value:suggest,maxlength:12,'aria-label':T('Short name for the copy'),style:'width:100%;box-sizing:border-box;margin:8px 0;padding:10px;border-radius:8px;border:1px solid var(--sep);background:none;color:var(--fg);font:inherit'});
 const d=h('dialog',{},h('p',{},T('Short name for the copy')),inp,h('div',{class:'btns'},h('button',{class:'btn',type:'button',onclick:()=>d.close('ok')},T('Copy')),h('button',{class:'btn',type:'button',onclick:()=>d.close('no')},T('cancel'))));
 d.addEventListener('close',()=>{res(d.returnValue==='ok'?inp.value.trim():null);d.remove()});document.body.append(d);d.showModal()})}
async function chAct(id,what,body,say){const x=await api(chUrl(id,what),body||{});if(!x.ok){toast(x.d.error||T('net_error'),'bad');if(say)say(x.d.error||T('net_error'),true);return null}
 (x.d.messages||[]).forEach(m=>toast(m,'warn'));if(x.d.message)toast(x.d.message);return x.d}
/* the shuffle panel styles are with the install wizard (settings_ui_p_installwiz.py) */
function chDraw(box){const id=UNIT.device_id;return askRobot(box,{lk:chUrl(id,''),fw:unitPath(id,'firmware')},(el,r)=>chBuild(el,r,()=>{delete LASTK[chUrl(id,'')];chDraw(box)}))}
function chBuild(box,r,again){const id=UNIT.device_id;
 if(!r.lk.ok){add(box,h('p',{class:'empty2'},r.lk.d.error||T('net_error')));return}
 const d=r.lk.d,btn=(t,fn,o)=>h('button',Object.assign({class:'btn',type:'button',onclick:fn},o||{}),t),st=lookStatus();
 const fw=r.fw.ok?r.fw.d:null;
 const cards=[...d.characters].sort((a,b)=>(b.active?1:0)-(a.active?1:0)).map(c=>h('div',{class:'chc',style:'display:flex;flex-direction:column;gap:8px;padding:10px;border-radius:16px;background:var(--grp);'+(c.active?'box-shadow:0 0 0 2px var(--ac)':'')},
  chThumb(c),
  h('div',{style:'display:flex;justify-content:space-between;gap:6px;align-items:baseline'},h('b',{},c.name),h('span',{class:'rv',style:'font-size:13px'},c.active?T('In use'):(c.editable?T('Made at home'):T('Signed')))),
  c.about?h('span',{class:'rv',style:'font-size:14px'},c.about):null,
  h('div',{class:'btns'},
   btn(T('Use'),async()=>{const x=await chAct(id,'use',{id:c.id},st.say);if(x){st.say('');try{localStorage.setItem('looked.'+UNIT.device_id,'1')}catch(e){}again()}},{'aria-pressed':String(!!c.active)}),
   btn(T('Copy'),async()=>{const nid=await chAskId(c.copy_id);if(nid===null)return;const x=await chAct(id,'copy',{id:c.id,new_id:nid});if(x){CHR.edit=x.id;nav('personalize','character-edit')}}),
   c.editable?btn(T('Edit'),()=>{CHR.edit=c.id;nav('personalize','character-edit')}):null,
   c.editable?btn(T('Delete'),async()=>{if(await ask(T('Delete this copy? The original stays.'),T('Delete')))if(await chAct(id,'delete',{id:c.id}))again()}):null)));
 const gridCss='display:grid;grid-template-columns:repeat(auto-fill,minmax(150px,1fr));gap:12px;margin:0 0 16px';
 add(box,h('div',{style:gridCss},...cards.slice(0,4)),...(cards.length>4?[h('details',{class:'more'},h('summary',{},T('More cards')),h('div',{style:gridCss},...cards.slice(4)))]:[]),
  grp(null,rowEl({label:T('Back to the plain robot'),icon:'face',go:async()=>{if(await chAct(id,'reset'))again()}})),
  ...[st.el,fwLine(fw)].filter(Boolean),
  ...(d.problems||[]).map(p=>h('p',{class:'rh',role:'status'},p)))}
/* Start from: the six ready-made characters and the person's copies */
DETAIL['personalize/start']=async v=>{add(v,...detailHead(T('Start from'),'personalize'));if(!UNIT){add(v,need());return}
 const box=h('div'),redo=()=>{delete LASTK[chUrl(UNIT.device_id,'')];chDraw(box)};add(v,h('p',{class:'sub'},T('Pick one to change the face, the voice and the way of talking together.')),box);await chDraw(box)};
/* edit one of your own copies */
DETAIL['personalize/character-edit']=async v=>{add(v,...detailHead(T('Characters'),'personalize'));
 const id=UNIT.device_id,r=await api(chUrl(id,''));if(!r.ok){add(v,h('p',{class:'empty2'},r.d.error||T('net_error')));return}
 const d=r.d,c=d.characters.find(x=>x.id===CHR.edit);
 if(!c||!c.editable){add(v,h('p',{class:'empty2'},T('Pick one of your copies to edit.')),grp(null,rowEl({label:T('Characters'),go:()=>nav('personalize','start')})));return}
 const ww=await api('/api/stackchan/wakeword'),wakeLock=ww.ok&&ww.d.enabled&&ww.d.installed?null:lockFor('wakemodel','personalize/wakeword',{label:T('Wake phrase')});
 const ok=p=>d.editable_paths.includes(p),ch={},put=(p,val)=>{const k=p.split('.');let o=ch;for(const x of k.slice(0,-1))o=o[x]=o[x]||{};o[k[k.length-1]]=val},
  cur=p=>p.split('.').reduce((o,k)=>o==null?undefined:o[k],c),pick=(p,def)=>{const x=cur(p);return x==null?def:x};
 const cv=h('img',{width:320,height:240,alt:T('preview'),style:'width:100%;height:auto;border-radius:12px;background:#000;display:block',src:kitSrc(pick('face.recipe','bigeyes'),'neutral')});
 const sel=(label,opts,val,fn)=>{const s=h('select',{'aria-label':label,style:'border:0;background:none;color:var(--fg);font:inherit;text-align:right;max-width:60%',onchange:e=>fn(e.target.value)});for(const[x,t]of opts)s.append(h('option',{value:x,selected:x===val},t));return s};
 const txt=(label,p,max)=>h('input',{class:'tx',type:'text',value:pick(p,''),maxlength:max,'aria-label':label,onchange:e=>put(p,e.target.value)});
 const draw=()=>{cv.src=kitSrc((ch.face&&ch.face.recipe)||pick('face.recipe','bigeyes'),'neutral')};
 const faceSel=(label,opts,val,p)=>sel(label,opts,val,x=>{put(p,x);draw()});
 const ta=h('textarea',{rows:5,maxlength:d.limits.persona,'aria-label':T('Persona'),style:'width:100%;box-sizing:border-box;padding:10px;border-radius:8px;border:1px solid var(--sep);background:none;color:var(--fg);font:inherit',oninput:e=>{cnt.textContent=T('{n} of {m}').replace('{n}',e.target.value.length).replace('{m}',d.limits.persona);put('persona',e.target.value)}},pick('persona',''));
 const cnt=h('span',{class:'rv',style:'font-size:13px'},T('{n} of {m}').replace('{n}',(pick('persona','')).length).replace('{m}',d.limits.persona));
 const idp=d.route==='home'?'voice.ids.home':'voice.ids.local';
 const main=[ok('name')?rowEl({label:T('Name'),control:txt(T('Name'),'name',d.limits.name)}):null,
  ok('face.recipe')?rowEl({label:T('Face'),control:faceSel(T('Face'),d.choices.recipe.map(s=>[s.id,s.label]),pick('face.recipe','bigeyes'),'face.recipe')}):null];
 const fold=[ok('about')?rowEl({label:T('About'),control:txt(T('About'),'about',d.limits.about)}):null,
  ok('lang')?rowEl({label:T('Language'),control:sel(T('Language'),d.choices.lang.map(l=>[l,S['settings.lang.'+l]||l]),pick('lang','en'),x=>put('lang',x))}):null,
  ok('voice.speed')?slRow(T('Speaking speed'),.75,1.5,.05,pick('voice.speed',1),x=>x.toFixed(2)+'x',x=>put('voice.speed',x),{icon:'talk'}):null,
  ok('voice.pitch')?slRow(T('Voice pitch'),-12,12,1,pick('voice.pitch',0),x=>(x>0?'+':'')+x,x=>put('voice.pitch',Math.round(x))):null,
  ok(idp)&&d.route!=='home'?(d.voices.local.length?rowEl({label:T('Voice'),control:sel(T('Voice'),[['',T('Default voice')],...d.voices.local.map(x=>[x.id,voiceLabel(x)])],pick(idp,''),x=>put(idp,x))}):rowEl({label:T('Voice'),help:T('Your speech engine has one voice. Voices appear here when it offers more.')})):null,
  ok('wake')?gate(wakeLock,()=>rowEl({label:T('Wake phrase'),control:txt(T('Wake phrase'),'wake',d.limits.wake),help:T('A wake phrase needs a trained wake model. Without one it does nothing.')})):null];
 const save=async()=>{const x=await api(chUrl(id,'edit'),{id:c.id,changes:ch});if(!x.ok){toast(x.d.error||T('net_error'),'bad');return}
  if(c.active)await api(chUrl(id,'use'),{id:c.id});toast(T('Saved'));nav('personalize','start')};
 add(v,h('div',{class:'pv2'},cv),grp(null,...main),
  ok('persona')?h('section',{class:'grp'},h('div',{class:'rows'},h('div',{class:'r col2'},h('div',{class:'rtop',style:'display:flex;justify-content:space-between'},h('span',{class:'rl'},T('Persona')),cnt),ta))):null,
  moreFold(...fold),h('div',{class:'btns'},h('button',{class:'btn',type:'button',onclick:save},T('Save'))))};
"""
