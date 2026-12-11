# ruff: noqa: E501
"""The System page in the dashboard look (owner request 2026-11-19). Replaces ``more/system`` (old builder: ``BUILDERS.system``); the page is ``system/advanced`` now. Placement: host dashboard.

Advanced holds three short groups (Packs library, Behavior, Diagnostics; Safety policy: Remote access, Encrypted link, Family; Reset) and, behind More settings, the words on the screen, time zone, clock and host address.
Updates, About and Support are rows on the System front page (settings_ui_shell.py); the Updates, Reset and Diagnostics pages are below.
The old Restart row was a disabled "soon" button (the host has no restart call for a unit), so it is hidden until that call exists
(docs/dev/settings-justification.md: hide a row that does nothing)."""

JS = r"""
/* ---- locks the pages share (lane locks): the robot offline, a package off, a brain not chosen; each page calls these and draws lockedRow/gate (settings_ui_wizard.py) ---- */
/* Try again: read the robot list again, copy the fresh state onto the open unit, and draw the page again */
async function rereadUnits(){const r=await api('/api/stackchan/settings');if(r.ok){UNITS=r.d.units||UNITS;const f=UNIT&&UNITS.find(u=>u.device_id===UNIT.device_id);if(f)Object.assign(UNIT,f)}CXD.t=0;render()}
/* the robot is not online (and, with {wifi:true}, no Wi-Fi was joined); {down:true} adds a robot the host reached but that did not answer. null when the need is met. label is already translated */
function robotLock(label,o){o=o||{};if(!UNIT)return null;if(UNIT.online&&!o.down)return null;return lockFor(o.wifi&&UNIT.wifi!=='set'&&!UNIT.online?'wifi':'online',rereadUnits,{label})}
/* a package that is switched off in robot.toml: the fix opens a short how-to */
function pkgHow(pkg){return sheet({title:T('How to turn it on'),text:T('In robot.toml, set enabled = true under [packages.{name}]. Then restart the host.').replace('{name}',pkg),ok:T('Done'),cancel:T('Cancel')})}
function pkgLock(need,pkg,label){return lockFor(need,()=>pkgHow(pkg),{label})}
/* a brain that is not chosen: the fix opens the brain wizard (the Brain page when the wizard is not on this page) */
function brainGo(){if(typeof brainWizard==='function')brainWizard({after:()=>render()});else location.href='/brain'}
{
const sysSelect=(label,opts,val,fn)=>{const sel=h('select',{'aria-label':label,style:'border:0;background:none;color:var(--fg);font:inherit;text-align:right;max-width:60%',onchange:async e=>{const old=val;const ok=await fn(e.target.value);if(ok===false)e.target.value=old;else val=e.target.value}});
 for(const o of opts)sel.append(h('option',{value:o.v,selected:o.v===val},o.t));return sel};
/* Advanced: the rarer settings in three short groups. The front page of System (settings_ui_shell.py) has Updates, Status, On my robot, About, Support and this row. */
DETAIL['system/advanced']=async v=>{add(v,...detailHead(T('Advanced'),'system'));if(!UNIT){add(v,need());return}
 const id=UNIT.device_id;
 const [cv,fv,tm]=await Promise.all([api(unitPath(id,'clock')),faceView(id),api(unitPath(id,'time'))]);
 const fold=[];
 if(fv.values&&fv.choices)fold.push(rowEl({label:S['settings.face.lang'],control:sysSelect(S['settings.face.lang'],fv.choices.lang.map(l=>({v:l,t:S['settings.lang.'+l]||l})),fv.values.lang,async l=>{const r=await save(facePath(id),{screen_lang:l});return r.ok}),icon:'talk'}));
 if(cv.ok&&cv.d.zones)fold.push(rowEl({label:S['settings.clock.zone'],control:sysSelect(S['settings.clock.zone'],cv.d.zones.map(z=>({v:z.id,t:z.label})),cv.d.zone,async z=>(await save(unitPath(id,'clock'),{zone:z})).ok),icon:'gear'}),
  rowEl({label:T('Set the clock'),icon:'gear',go:async()=>{await save(unitPath(id,'clock'),{sync:true})}}));
 if(tm.ok)fold.push(gate(tm.d.supported===false?lockFor('timesrc',()=>nav('system','updates'),{label:T('Time source')}):null,()=>rowEl({label:T('Time source'),icon:'gear',value:tm.d.source==='host'?T('This computer'):tm.d.source,go:()=>nav('system','time')})));
 fold.push(rowEl({label:T('Host address'),value:HOST||'',icon:'gear'}));
 const c=await cx(false,needs(['family']));
 add(v,grp(null,...['packs','behavior','details'].map(i=>rowOf(i,c))),
  grp(T('Safety policy'),...['access','link','family'].map(i=>rowOf(i,c))),
  grp(null,rowOf('reset',c)),
  moreFold(...fold))};
/* the encrypted link: one switch and the state of this connection (the host asks the robot first, then follows) */
DETAIL['system/link']=async v=>{add(v,...detailHead(T('Encrypted link'),'system'));if(!UNIT){add(v,need());return}
 const id=UNIT.device_id,ps=await api(unitPath(id,'pairing')),pst=ps.ok?ps.d.state:'';
 if(pst==='host_unpaired'||pst==='unit_unpaired'){add(v,grp(null,lockedRow(lockFor('adopted',()=>nav('home'),{label:T('Encrypted link')}))));return}
 const r=await api(unitPath(id,'link')),d=r.ok?r.d:null;
 if(!d){add(v,h('p',{class:'empty2'},(r.d&&r.d.error)||T('ln.unknown')));return}
 const now=!d.connected?T('ln.not_connected'):d.connected_encrypted?T('ln.state.encrypted'):T('ln.state.plain');
 add(v,grp(null,swRow(T('Encrypted link'),d.unit_encrypted==='on',async on=>{const x=await api(unitPath(id,'link'),{encrypted:on});if(x.ok&&x.d.ok!==false){toast(x.d.message||S['settings.saved']);return true}toast((x.d&&x.d.error)||T('net_error'),'bad');return false},{icon:'lock',help:T('ln.switch_help')}),rowEl({label:T('ln.state'),value:now})),d.proof==='missing'?h('p',{class:'sub',role:'status'},T('ln.no_proof')):null,d.downgrade_line?h('p',{class:'sub',role:'status'},d.downgrade_line):null)};
DETAIL['system/updates']=async v=>{add(v,...detailHead(T('Updates'),'system'));if(!UNIT){add(v,need());return}
 const lock=robotLock(T('Updates'),{wifi:true});if(lock){add(v,grp(null,lockedRow(lock)));return}
 const id=UNIT.device_id;const out=h('div',{class:'ok2',role:'status',hidden:true});
 const show=r=>{const m=r.ok?(r.d.message||''):(r.d.error||'');out.textContent=m;out.hidden=!m};
 add(v,h('p',{class:'sub'},T('Nothing installs until you choose Install update.')),out,
  grp(null,rowEl({label:S['settings.firmware'],value:UNIT.firmware_version||S['settings.firmware.unknown'],icon:'info'}),
   rowEl({label:T('system.check'),icon:'check',go:async()=>{const r=await api(setPath(id)+'/update',{});show(r);toast(r.ok?(r.d.message||T('Checked')):(r.d.error||T('net_error')),r.ok?'':'bad')}}),
   rowEl({label:S['settings.update_confirm'],icon:'plus',go:async()=>{if(!await ask(S['settings.update_confirm_ask'],S['settings.update_confirm']))return;const r=await api(setPath(id)+'/update',{confirm:true});show(r);toast(r.ok?(r.d.message||T('Update started')):(r.d.error||T('net_error')),r.ok?'':'bad')}})))};
DETAIL['system/reset']=async v=>{add(v,...detailHead(T('Reset'),'system'));if(!UNIT){add(v,need());return}
 const id=UNIT.device_id;const word=h('input',{class:'tx',type:'text',autocomplete:'off',placeholder:'RESET','aria-label':T('sys.reset_type')});
 add(v,grp(null,rowEl({label:T('sys.reset_type'),control:word,help:T('sys.reset_help')}),
  rowEl({label:T('sys.reset_go'),icon:'lock',go:async()=>{if(word.value!=='RESET'){toast(T('sys.reset_type'),'bad');return}
   if(await ask(T('sys.reset_help'),T('sys.reset_go'))){const r=await save(unitPath(id,'reset'),{confirm_word:word.value});if(r.ok)word.value=''}}})))};
DETAIL['system/details']=async v=>{add(v,...detailHead(S['settings.details'],'system'));if(!UNIT){add(v,need());return}
 const id=UNIT.device_id;const dd=await api(unitPath(id,'details'));const rows=[];
 if(dd.ok&&dd.d.version){const d=dd.d,free=d.internal_free||0,low=d.internal_min||0;
  rows.push(rowEl({label:S['settings.firmware'],value:d.version}),rowEl({label:'Tag',value:d.tag}),rowEl({label:T('sys.storage'),value:d.image+', '+d.slot}),rowEl({label:T('sys.memory'),value:bytesWord(free)+' '+T('sys.free')+', '+bytesWord(low)+' '+T('sys.lowest')}))}
 else add(v,h('p',{class:'empty2'},(dd.d&&dd.d.error)||T('net_error')));
 rows.push(rowEl({label:T('sys.host_version'),value:HOSTV}),rowEl({label:T('sys.license'),value:'GNU AGPL-3.0'}));
 add(v,grp(null,...rows.filter(r=>r)))};
}
"""
