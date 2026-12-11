# ruff: noqa: E501
# Placement: host dashboard (System > Time; the host half is UnitExtras.time_view and friends in unit_extras.py, the unit half is the firmware's self.time.* tools)
"""System > Time: the time zone and where the robot gets the time (docs/user/time.md).

The default is this computer: the robot asks the host and contacts no time server. The person can pick a public server from a short list (each with its address in
view) or type their own. Test asks one SNTP question from this computer and says how far its clock is from that server. A robot whose firmware has no time source
tools gets the page with the controls off and one plain line; the saved choice is kept and goes to it after the update. The zone is the same setting as
System > Advanced > Time zone (one definition: the unit's clock store)."""

JS = r"""
/* ---- System > Time (settings_ui_p_time.py) ---- */
DETAIL['system/time']=async v=>{add(v,...detailHead(T('Time'),'system'));if(!UNIT){add(v,need());return}
 const id=UNIT.device_id,[cv,tr]=await Promise.all([api(unitPath(id,'clock')),api(unitPath(id,'time'))]),d=tr.ok?tr.d:null;
 if(!d){add(v,h('p',{class:'empty2'},(tr.d&&tr.d.error)||T('net_error')));return}
 const off=d.supported===false,box=h('div'),tick=()=>{const s=SVG(IC.check,'chev');s.setAttribute('style','stroke:var(--ac);opacity:1');return s};
 let result='',own='';
 const{servers}=d,known=a=>(servers||[]).some(s=>s.address===a),custom=d.source!=='host'&&!known(d.source);
 const reread=async()=>{const x=await api(unitPath(id,'time'));if(x.ok)Object.assign(d,x.d);draw()};
 const pick=async src=>{if(off)return;const r=await save(unitPath(id,'time'),{source:src});if(r.ok){result='';own='';await reread()}return r.ok};
 const choice=(title,sub,sel,fn)=>h('button',{type:'button',class:'r go',disabled:off,'aria-pressed':String(sel),style:off?'opacity:.5':null,onclick:fn},h('span',{class:'rl'},title),sub?h('span',{class:'rv'},sub):null,sel?tick():null);
 const zone=()=>{if(!(cv.ok&&cv.d.zones))return null;
  const sel=h('select',{'aria-label':S['settings.clock.zone'],style:'border:0;background:none;color:var(--fg);font:inherit;text-align:right;max-width:60%',onchange:async e=>{const old=cv.d.zone,r=await save(unitPath(id,'clock'),{zone:e.target.value});if(r.ok)cv.d.zone=e.target.value;else e.target.value=old}});
  for(const z of cv.d.zones)sel.append(h('option',{value:z.id,selected:z.id===cv.d.zone},z.label));
  return rowEl({label:S['settings.clock.zone'],icon:'gear',control:sel})};
 const draw=()=>{box.replaceChildren();
  const addr=h('input',{class:'tx',type:'text',value:custom||(d.source!=='host'&&!known(d.source))?d.source:own,maxlength:63,placeholder:'time.example.com','aria-label':T('Server address'),disabled:off,autocomplete:'off',spellcheck:false,
   oninput:e=>{own=e.target.value},onchange:async e=>{const t=e.target.value.trim();if(t)await pick(t)}});
  const mine=d.source!=='host'&&!known(d.source);
  const rows=[choice(T('This computer'),T('Default'),d.source==='host',()=>pick('host')),...(d.servers||[]).map(s=>choice(s.title,s.address,d.source===s.address,()=>pick(s.address))),
   choice(T('My own server'),mine?d.source:'',mine,()=>addr.focus()),rowEl({label:T('Server address'),control:addr})];
  const testRow=rowEl({label:T('Test the server'),icon:'check',go:off?null:async()=>{const t=(own||'').trim()||(mine?d.source:'')||d.source,r=await api(unitPath(id,'time-test'),{source:t});
   result=r.ok?r.d.message:((r.d&&r.d.error)||T('net_error'));toast(result,r.ok&&r.d.ok?'':'bad');draw()}});
  if(off)testRow.style.opacity='.5';
  add(box,off?h('p',{class:'sub',role:'status'},T('This robot\'s firmware cannot change its time server yet. Update the firmware.')):h('p',{class:'sub',role:'status'},d.line),
   grp(null,zone()),
   grp(T('Time source'),...rows),
   grp(null,testRow),result?h('p',{class:'sub',role:'status'},result):null,
   h('p',{class:'sub'},T('Choosing a public server means the robot or this computer contacts it.')),h('p',{class:'sub'},T('The default contacts nothing outside your home.')))};
 add(v,box);draw()};
"""
