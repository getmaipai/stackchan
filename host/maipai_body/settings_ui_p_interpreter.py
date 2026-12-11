# ruff: noqa: E501
# Placement: host dashboard (AI > Interpreter; the package is maipai_packages/interpreter)
"""The Interpreter page: one switch and one language, and behind the fold "Speak it" (on is spoken and captioned, off is captions only). With the package off, the AI row and the page show the lock "Needs the interpreter package switched on." and a button that says how to turn it on.
On the stock route, and on the Home route, the host sends no controls and the page says why."""

JS = r"""
/* ---- AI > Interpreter (settings_ui_p_interpreter.py) ---- */
const INTERP='/api/stackchan/interpreter';
/* the AI page gets one row while the package is on: its value is On or Off when the host sends controls; the row opens the page, which says why when there are none */
SET.push({id:'interpreter',page:'ai',label:'Interpreter',words:'translate translation language speak captions interpreter',x:['ia'],row:c=>{const d=c.x.ia;if(!d)return null;if(!d.enabled)return lockedRow(pkgLock('interppkg','interpreter',T('Interpreter')));
 return vrow(T('Interpreter'),'talk',d.controls?onOff(d.active===true):'',()=>nav('ai','interpreter'),T('Off'))}});
DETAIL['ai/interpreter']=async v=>{add(v,...detailHead(T('Interpreter'),'ai'));
 const r=await api(INTERP),d=r.ok?r.d:null;
 if(!d){add(v,h('p',{class:'empty2'},(r.d&&r.d.error)||T('net_error')));return}
 if(!d.enabled){add(v,grp(null,lockedRow(pkgLock('interppkg','interpreter',T('Interpreter')))));return}
 if(!d.controls){add(v,h('p',{class:'empty2'},d.message));return}
 const lang=h('select',{'aria-label':T('Translate into'),style:'border:0;background:none;color:var(--fg);font:inherit;text-align:right;max-width:60%',onchange:async e=>{const old=d.target,x=await save(INTERP+'/set',{target:e.target.value});if(x.ok)d.target=e.target.value;else e.target.value=old}});
 for(const l of d.languages)lang.append(h('option',{value:l.code,selected:l.code===d.target},l.name));
 add(v,grp(null,
  swRow(T('Translate what I say'),d.active,async on=>(await save(INTERP+'/set',{active:on})).ok,{icon:'talk',help:T('Each sentence goes to your own model and is not saved.')}),
  rowEl({label:T('Translate into'),icon:'talk',control:lang})),
  moreFold(swRow(T('Speak it'),d.speak,async on=>(await save(INTERP+'/set',{speak:on})).ok,{icon:'talk',help:T('Off shows captions only and the robot stays quiet.')})),
  d.message?h('p',{class:'sub',role:'status'},d.message):null)};
"""
