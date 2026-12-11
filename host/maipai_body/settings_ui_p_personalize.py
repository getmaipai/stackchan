# ruff: noqa: E501
# Placement: host dashboard (Personalize > How it talks; the persona text of the own-model brain, one short box)
"""How it talks, under Personalize: the persona text in one short box (480 characters, with a counter) and three example lines the person can tap to fill the box.

The persona is the unit's ``persona`` setting, which the own-model brain sends with every turn. Home owns the persona when the robot is paired with it, and a hosted
vendor never gets one, so on those routes the page says so and shows no box (a missing brain half hides the feature). The example lines are written like the six
ready-made characters and are prompt text for the model, so they stay in English in every screen language."""

JS = r"""
/* ---- How it talks (settings_ui_p_personalize.py) ---- */
const IDEAS=[
 'You are a warm, funny robot friend. Keep replies to one or two sentences, ask one friendly question back now and then, and never be rude.',
 'You are a calm, patient helper. Use plain words, put the useful part first, and say so when you are not sure.',
 'You are a lively little robot who loves jokes and small wins. Keep it short, cheer people on, and stay kind.'
];
DETAIL['personalize/talks']=async v=>{add(v,...detailHead(T('How it talks'),'personalize'));if(!UNIT){add(v,need());return}
 const c=await cx(false,['ch','b']),ch=c.x.ch,br=c.x.b;
 if(br&&br.mode==='none'){add(v,grp(null,lockedRow(lockFor('brain',brainGo,{label:T('How it talks')}))));return}
 if(!ch||ch.route!=='own'){add(v,h('p',{class:'empty2'},T('The AI you chose sets how the robot talks.')));return}
 const max=ch.limits.persona,fmt=n=>T('{n} of {m}').replace('{n}',n).replace('{m}',max);
 const cnt=h('span',{class:'rv',style:'font-size:13px'},fmt((UNIT.persona||'').length));
 const l=c.fv&&c.fv.look,lookText=l&&l.message||T('Look: {look} {label}').replace('{look}',T(l&&l.mode||'character')).replace('{label}',l&&l.label||'');
 const keep=async text=>{const r=await unitSet(UNIT.device_id,{persona:text});if(r.ok){UNIT.persona=text;toast(T('Saved'))}return r.ok};
 const ta=h('textarea',{rows:6,maxlength:max,'aria-label':T('How it talks'),style:'width:100%;box-sizing:border-box;padding:10px;border-radius:8px;border:1px solid var(--sep);background:none;color:var(--fg);font:inherit',oninput:e=>{cnt.textContent=fmt(e.target.value.length)},onchange:e=>keep(e.target.value)});
 ta.value=UNIT.persona||'';
 const fill=text=>{ta.value=text;cnt.textContent=fmt(text.length);keep(text)};
 const taCard=grp(null,h('div',{class:'r col2'},h('div',{class:'rtop',style:'display:flex;justify-content:space-between'},h('span',{class:'rl'},T('How it talks')),cnt),ta));
 add(v,grp(null,h('p',{class:'sub'},lookText),h('div',{class:'r col2'},h('div',{class:'rtop',style:'display:flex;justify-content:space-between'},h('span',{class:'rl'},T('How it talks')),cnt),ta)),h('p',{class:'sub'},T('The model and where it runs are under AI.')),h('p',{class:'sub'},T('Tap a line to fill the box.')),grp(null,...IDEAS.map(t=>h('button',{type:'button',class:'r go',onclick:()=>fill(t)},h('span',{class:'rl',style:'white-space:normal'},t)))))};

/* ---- Clock look: live preview, style, color, digit shape, 24-hour and idle time, next to the Face row ---- */
DETAIL['personalize/clock']=async v=>{add(v,...detailHead(T('Clock look'),'personalize'));if(!UNIT){add(v,need());return}
 const id=UNIT.device_id,c=await cx(),fv=c.fv||{},vals=fv.values||{},has=f=>fv.features==null||(fv.features||[]).includes(f);
 if(!fv.values||!has('clock')){add(v,h('p',{class:'empty2'},T('net_error')));return}
 const pv=typeof clockPreview==='function'?clockPreview(vals):{el:h('span'),upd(){}};
 const put=(k,x)=>async s=>{const r=await save(facePath(id),{[k]:s});if(r.ok){vals[k]=s;pv.upd()}return r.ok};
 add(v,grp(null,h('div',{style:'padding:8px 12px'},pv.el),
  swRow(T('face.clock24'),!!vals.clock24,put('clock24')),
  sgRow(T('face.clock_style'),[{v:'digits',t:T('face.clock_digits')},{v:'ring',t:T('face.clock_ring')},{v:'desk',t:T('Desk')},{v:'flip',t:T('Flip')}],vals.clock_style||'digits',put('clock_style')),
  sgRow(T('Clock color'),['white','amber','green','cyan','blue','pink','red','violet'].map(k=>({v:k,t:T(k.charAt(0).toUpperCase()+k.slice(1))})),vals.clock_color||'white',put('clock_color')),
  sgRow(T('Clock font'),[{v:'segments',t:T('Segments')},{v:'round',t:T('Round')},{v:'slim',t:T('Slim')}],vals.clock_font||'segments',put('clock_font')),
  slRow(T('Clock when idle'),0,3600,30,vals.clock_idle_s||0,x=>x===0?T('face.never'):x+' '+T('face.seconds'),async x=>{const r=await save(facePath(id),{clock_idle_s:x});if(r.ok)vals.clock_idle_s=x})))};
/* ---- Shortcuts: 4 or 6 buttons for the robot's Shortcuts page, each with a label, color, icon and action, and a live preview (firmware patch SC01) ---- */
DETAIL['personalize/shortcuts']=async v=>{add(v,...detailHead(T('pg.sc.title'),'personalize'));if(!UNIT){add(v,need());return}
 const id=UNIT.device_id,r=await api(unitPath(id,'shortcuts'));if(!r.ok){add(v,h('p',{class:'empty2'},(r.d&&r.d.error)||T('net_error')));return}
 const pv=r.d,vals=pv.values,tb=pv.table,ready=a=>!!a&&(a.kind!=='ha_toggle'||pv.ha_enabled);
 const cv=h('canvas',{width:320,height:240,role:'img','aria-label':T('pg.preview'),style:'width:100%;max-width:320px;border-radius:12px;background:#000;display:block'});
 const draw=()=>pgScPreview(cv,{n:vals.n,buttons:vals.buttons.map(b=>Object.assign({},b,{on:ready(b.action)?1:0}))},'#f4f4f4');
 const gameName=g=>(g.title[LANG]||g.title.en);
 const okHa=a=>a&&a.kind==='ha_toggle'&&/^(light|switch|fan|input_boolean)\.[a-z0-9_]+$/.test(a.entity);
 const persist=async()=>{const send=vals.buttons.map(b=>Object.assign({},b,{action:b.action&&b.action.kind==='ha_toggle'&&!okHa(b.action)?null:b.action}));
  const q=await save(unitPath(id,'shortcuts'),{n:vals.n,buttons:send},true);
  if(q.ok){const mine=vals.buttons;vals.n=q.d.values.n;vals.buttons=q.d.values.buttons.map((b,i)=>mine[i]&&mine[i].action&&mine[i].action.kind==='ha_toggle'&&!okHa(mine[i].action)?Object.assign({},b,{action:mine[i].action}):b)}
  draw();return q.ok};
 const box=h('div',{class:'stack'});
 const kinds=[['','pg.sc.act.none'],['game','pg.sc.act.game'],['ha_toggle','pg.sc.act.ha'],['dance','pg.sc.act.dance']];
 const sel=(label,opts,val,fn)=>{const e=h('select',{'aria-label':label,style:'max-width:60%',onchange:ev=>fn(ev.target.value)},...opts.map(o=>h('option',{value:o[0],selected:o[0]===val},o[1])));return e};
 const drawList=()=>{box.replaceChildren();
  vals.buttons.forEach((b,i)=>{const a=b.action||null;
   const label=h('input',{class:'tx',type:'text',value:b.label,maxlength:tb.label_max,'aria-label':T('pg.sc.label'),onchange:async e=>{const old=b.label;b.label=e.target.value;if(!(await persist())){b.label=old;e.target.value=old}}});
   const color=h('input',{type:'color',value:b.color,'aria-label':T('pg.sc.color'),onchange:async e=>{const old=b.color;b.color=e.target.value;if(!(await persist())){b.color=old;e.target.value=old}}});
   const icon=sel(T('pg.sc.icon'),tb.icons.map(k=>[k,T('pg.icon.'+k)]),b.icon,async x=>{const old=b.icon;b.icon=x;if(!(await persist()))b.icon=old;drawList()});
   const kind=sel(T('pg.sc.action'),kinds.map(k=>[k[0],T(k[1])]),a?a.kind:'',async x=>{const old=b.action;b.action=x===''?null:x==='game'?{kind:'game',game:tb.games[0].id}:x==='dance'?{kind:'dance',name:tb.dances[0]}:{kind:'ha_toggle',entity:'light.'};if(x==='ha_toggle'){draw();drawList();return}if(!(await persist()))b.action=old;drawList()});
   let arg=null;
   if(a&&a.kind==='game')arg=sel(T('pg.sc.act.game'),tb.games.map(g=>[g.id,gameName(g)]),a.game,async x=>{a.game=x;await persist();drawList()});
   if(a&&a.kind==='dance')arg=sel(T('pg.sc.act.dance'),tb.dances.map(d=>[d,d.replace(/_/g,' ')]),a.name,async x=>{a.name=x;await persist();drawList()});
   if(a&&a.kind==='ha_toggle')arg=h('input',{class:'tx',type:'text',value:a.entity,maxlength:64,placeholder:'light.kitchen','aria-label':T('pg.sc.entity'),onchange:async e=>{const old=a.entity;a.entity=e.target.value.trim().toLowerCase();if(!(await persist())){a.entity=old;e.target.value=old}}});
   box.append(grp(T('pg.sc.button').replace('{n}',i+1),rowEl({label:T('pg.sc.label'),control:label}),rowEl({label:T('pg.sc.color'),control:color}),rowEl({label:T('pg.sc.icon'),control:icon}),rowEl({label:T('pg.sc.action'),control:kind}),arg?rowEl({label:T('pg.sc.detail'),control:arg}):null,
    a&&a.kind==='ha_toggle'&&!pv.ha_enabled?h('p',{class:'sub'},T('pg.sc.ha_off')):null,
    rowEl({label:T('pg.remove'),go:async()=>{const gone=vals.buttons.splice(i,1)[0];if(!(await persist()))vals.buttons.splice(i,0,gone);drawList()}})))});
  const full=vals.buttons.length>=vals.n;
  box.append(grp(null,h('button',{type:'button',class:'r go',disabled:full,onclick:async()=>{const k=vals.buttons.length+1;vals.buttons.push({id:'b'+Date.now().toString(36).slice(-6),label:T('pg.sc.new').replace('{n}',k),color:tb.default_color,icon:'none',action:null});if(!(await persist()))vals.buttons.pop();drawList()}},h('span',{class:'rl'},full?T('pg.sc.full'):T('pg.sc.add')))))};
 const size=sgRow(T('pg.sc.size'),tb.sizes.map(n=>({v:String(n),t:String(n)})),String(vals.n),async x=>{const old=vals.n;vals.n=Number(x);if(!(await persist())){vals.n=old;return false}drawList()});
 const soon=pv.unit_ready?null:h('p',{class:'sub'},h('span',{class:'badge'},T('pol.coming')));
 add(v,h('p',{class:'sub'},T('pg.sc.help')),soon,
  h('div',{style:'display:grid;grid-template-columns:repeat(auto-fit,minmax(300px,1fr));gap:16px;align-items:start'},
   h('div',{class:'stack'},cv,h('p',{class:'sub'},T('pg.prev_note')),grp(null,size)),box));
 draw();drawList()};
"""
