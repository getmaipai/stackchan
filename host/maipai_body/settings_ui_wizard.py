# ruff: noqa: E501
"""The shared dialogs of the settings page: one wizard, one sheet, one confirm and one locked row (docs/design/dashboard-wizards.md has the audit and the spec).

``JS`` is appended after the shell and before the page modules (``settings_ui_shell.js``), so every ``settings_ui_p_*.py`` page can call ``wizard``, ``sheet``, ``confirmBox``
and ``lockedRow``. ``CSS`` is appended to the shell style (``settings_ui_shell.css``). ``ask()`` of the base page now draws through ``confirmBox``, so there is one dialog.

``wizard({title, steps, state, onDone, onCancel, from, nothing, full})``: a modal with one short screen at a time. A step is ``{id, title, body(ctx) -> Node, art(ctx) -> Node, valid(ctx) -> true | message | {error, fix}, next(ctx) async -> undefined | message | {error, fix},
needs(ctx) -> null | {needs, message, fix:{label, go}}, hidden(ctx), primary(ctx)}``. An error can carry a fix, ``{label, go}``: ``go`` is a step id or a function of ``ctx``, and the wizard draws it as one button under the message (``wzfix``).
``full: true`` is the full-screen variant (the Add a robot wizard): the dialog fills the window, a progress line replaces the dots, the Cancel button sits at the top, the type is large and a step's ``art`` is drawn above its title. ``ctx`` holds ``state`` (the caller's own object, so a closed wizard can resume), ``saved`` (what the
wizard saved, said when it closes), ``go(id)``, ``refresh()``, ``err(message)`` and ``save(text)``. A step that ``needs`` something shows a locked panel and its fix button. ``from`` is the element that gets the focus back (default: the focused one when the wizard opens) and ``nothing`` is what Cancel says when nothing was saved.
``pairStep(unit, o)`` is the one pairing step (the six digits, Approve, tap Keep, the countdown; it is the Away wizard's step 0) and ``pairWizard(unit, after, from)`` is the wizard Home and the Network pair page open around it.
``sheet({title, body | text, ok, cancel, danger, onOk, value})``: one decision or one field; resolves ``value()`` (or true) on OK and false on Cancel. ``confirmBox({text, okLabel})``: a danger
sheet whose default focus is Cancel. ``lockedRow({label, needs, message, fix:{label, go}})``: a gray row with a lock, one line and a fix button. ``lockFor(name, go)`` builds the lock of a
dependency from the one table ``DEPS`` (the same table is in the design doc; the words are in i18n_locks.py). Placement: host only."""

from __future__ import annotations

JS = r"""
/* ---- shared dialogs (settings_ui_wizard.py): wizard, sheet, confirm, lockedRow ---- */
const WZ_FOC='a[href],button:not([disabled]),input:not([disabled]):not([type=hidden]),select:not([disabled]),textarea:not([disabled]),summary,[tabindex]:not([tabindex="-1"])';
const WZ_IC={lock:IC.lock,edit:'M4 20h4L19 9l-4-4L4 16zM13.5 6.5l4 4',copy:'M9 9h10v11H9zM5 15V4h10',paste:'M9 4h6v3H9zM7 6H5v14h14V6h-2M9 12h6M9 16h4'};
let WZ_N=0;
/* the one table of things a row or a step can need: the sentence says what is missing, the button goes to the place that fixes it */
const DEPS={paired:['Needs the robot paired, so your key can be sent safely.','Pair now'],online:['Needs the robot online.','Try again'],key:['Needs a key on the robot first.','Set up'],
 sealed:['Needs a firmware update that takes a sealed key.','Update firmware'],tailscale:['Needs a firmware update with Tailscale built in.','Update firmware'],
 robot:['Plug in your first robot first.','Plug in a robot'],
 hostaddr:['Needs this computer on Tailscale to fill this in.','Get Tailscale'],
 wakepkg:['Needs the wake word package switched on.','How to turn it on'],wakemodel:['Needs a trained wake model.','Make a wake word'],
 interppkg:['Needs the interpreter package switched on.','How to turn it on'],coachpkg:['Needs the language coach package switched on.','How to turn it on'],
 wifi:['Needs Wi-Fi joined on the robot.','Try again'],timesrc:['Needs a firmware update with a time source.','Update firmware'],
 brain:['Needs an AI chosen.','Choose your AI'],adopted:['Needs the robot adopted. Plug it in with the USB cable.','Show me how']};
function lockFor(name,go,over){const d=DEPS[name]||['',''];return Object.assign({needs:name,message:T(d[0]),fix:{label:T(d[1]),go}},over||{})}
function lockedRow(o){const f=o.fix,go=f&&f.go;
 return h('div',{class:'r lk','data-needs':o.needs||'','aria-disabled':'true'},
  h('span',{class:'ri lki'},SVG(WZ_IC.lock)),
  h('span',{class:'lkt'},o.label?h('span',{class:'lkl'},o.label):null,h('span',{class:'lkm'},o.message)),
  f?h('button',{type:'button',class:'btn lkfix',onclick:()=>{if(typeof go==='function')go();else if(typeof go==='string')routeTo(go)}},f.label):null)}
/* a row that shows live when its need is met and locked when it is not: gate(lock-or-null, live) */
function gate(lock,live){return lock?lockedRow(lock):(typeof live==='function'?live():live)}
/* one trap for every dialog: Tab cycles inside, Esc cancels, Enter in a field presses the primary button (or the field's own onEnter) */
function dlgTrap(dlg,cancel,enter){
 const foc=()=>[...dlg.querySelectorAll(WZ_FOC)].filter(e=>e.getClientRects().length&&!e.closest('[hidden]'));
 dlg.addEventListener('keydown',e=>{
  if(e.key==='Escape'){e.preventDefault();e.stopPropagation();cancel();return}
  if(e.key==='Tab'){const f=foc();if(!f.length){e.preventDefault();return}const i=f.indexOf(document.activeElement);
   if(e.shiftKey&&i<=0){e.preventDefault();f[f.length-1].focus()}else if(!e.shiftKey&&(i<0||i===f.length-1)){e.preventDefault();f[0].focus()}return}
  if(e.key==='Enter'&&!e.isComposing){const t=e.target;if(t.tagName==='INPUT'&&t.type!=='checkbox'&&t.type!=='radio'){e.preventDefault();if(t.onEnter)t.onEnter();else if(enter)enter()}}});
 dlg.addEventListener('cancel',e=>{e.preventDefault();cancel()});return foc}
function dlgShow(dlg,from,focusEl){document.body.append(dlg);dlg.showModal();(focusEl||dlg).focus();
 return()=>{try{dlg.close()}catch(e){}dlg.remove();if(from&&from.isConnected)from.focus()}}
/* ---- sheet: one decision, one field or one choice with a preview ---- */
function sheet(o){return new Promise(res=>{const from=document.activeElement,id='wz'+(++WZ_N);let over=false,busy=false;
 const err=h('p',{class:'wzerr',role:'alert','aria-live':'assertive'});
 const body=o.body||(o.text?h('p',{class:'wzp'},o.text):null);
 const cancel=h('button',{type:'button',class:'btn wzc',onclick:()=>fin(false)},o.cancel||T('Cancel'));
 const ok=h('button',{type:'button',class:'btn '+(o.danger?'dng':'pri'),'data-primary':'1',onclick:async()=>{if(busy)return;err.textContent='';busy=true;ok.disabled=true;
   let r=true;try{if(o.onOk)r=await o.onOk()}catch(e){r=T('net_error')}busy=false;ok.disabled=false;
   if(typeof r==='string'){err.textContent=r;return}if(r===false)return;fin(o.value?o.value():true)}},o.ok||T('Save'));
 const title=h('h2',{id:id+'t',class:'wzt',tabindex:'-1'},o.title||'');
 const dlg=h('dialog',{class:'wzd sh'+(o.danger?' danger':''),role:o.danger?'alertdialog':'dialog','aria-modal':'true','aria-labeledby':id+'t'},
  h('div',{class:'wzh'},title),h('div',{class:'wzb'},body,err),h('div',{class:'wzf'},cancel,h('span',{class:'sp'}),ok));
 let close=()=>{};const fin=v=>{if(over)return;over=true;close();res(v)};
 dlgTrap(dlg,()=>fin(false),()=>ok.click());
 const first=o.focus==='cancel'?cancel:(body&&body.querySelector&&body.querySelector('input,select,textarea'))||ok;
 close=dlgShow(dlg,from,first)})}
sheet.field=function(o){const inp=h('input',{class:'wzbig',type:o.type||'text',value:o.value||'',placeholder:o.placeholder||'',autocomplete:'off','aria-label':o.label||o.title});
 return sheet({title:o.title,body:h('div',{},o.label?h('label',{class:'wzp'},o.label):null,inp),ok:o.ok,onOk:()=>o.validate?o.validate(inp.value):true,value:()=>inp.value})};
/* confirm: one sentence of what is erased and whether it can be undone, a clearly named red button, Cancel has the focus. ask() of the base page is this dialog. */
function confirmBox(o){return sheet({title:o.title||T('Are you sure?'),text:o.text,ok:o.okLabel,danger:o.danger!==false,focus:'cancel'})}
ask=function(text,okLabel){return confirmBox({text,okLabel})};
/* ---- wizard: one short screen at a time, Back and Next, dots, a visible Cancel, a summary, plain errors ---- */
function wizard(o){const ctx={state:o.state||{},saved:[],current:null},steps=o.steps,from=o.from||document.activeElement,id='wz'+(++WZ_N),full=!!o.full;
 let busy=false,over=false,cur=(steps.find(s=>s.id===o.start)||steps.find(s=>!(s.hidden&&s.hidden(ctx)))||steps[0]).id,fin=()=>{};
 const hid=s=>!!(s.hidden&&s.hidden(ctx))&&!s.keep,vis=()=>steps.filter(s=>!hid(s)),at=()=>steps.find(s=>s.id===cur);
 const after=i=>steps.slice(steps.findIndex(s=>s.id===i)+1).find(s=>!hid(s)),before=i=>steps.slice(0,steps.findIndex(s=>s.id===i)).reverse().find(s=>!hid(s));
 const sub=h('p',{class:'wzk'}),dots=h('ol',{class:'wzdots','aria-label':o.title}),stepT=h('h3',{class:'wzs',tabindex:'-1'}),
  err=h('p',{class:'wzerr',role:'alert','aria-live':'assertive'}),bodyEl=h('div',{class:'wzbody'}),
  fixB=h('button',{type:'button',class:'btn wzfix',hidden:true}),artEl=h('div',{class:'wzart',hidden:true}),
  prog=h('div',{class:'wzprog',role:'progressbar','aria-label':o.title,'aria-valuemin':1,'aria-valuenow':1,'aria-valuemax':steps.length},h('i'));
 /* an error line, with the fix button when the message comes with one: say('text'), say('text',{label,go}) or say({error,fix}) */
 /* the message shows twice, always in view: pinned above Back and Next, and as a banner at the top of the card (the card body scrolls, these two do not) */
 const why=h('p',{class:'wzwhy',role:'status'}),ban=h('div',{class:'wzban','aria-hidden':'true',hidden:true}),banT=h('b',{}),clearBad=()=>bodyEl.querySelectorAll('.wzbad').forEach(e=>{e.classList.remove('wzbad');e.removeAttribute('aria-invalid')});
 ban.append(h('span',{class:'wzbi'},'!'),banT);
 /* a message object can name its field: {error, fix, field: selector or list of selectors}. The field the message is about gets a red border, scrolls into view and takes focus: the first empty visible field, else the first visible one, else the choice list */
 const markBad=sels=>{clearBad();const vis=e=>e.offsetParent!==null,named=[].concat(sels||[]).map(q=>[...bodyEl.querySelectorAll(q)].find(vis)).find(Boolean),ins=[...bodyEl.querySelectorAll('input:not([type=hidden]):not([type=checkbox]):not([type=radio]):not([readonly]),textarea')].filter(vis),t=named||ins.find(i=>!i.value.trim())||ins[0]||bodyEl.querySelector('[role=radiogroup],[role=group]');
  if(!t)return;t.classList.add('wzbad');if(t.matches('input,textarea'))t.setAttribute('aria-invalid','true');t.scrollIntoView({block:'center'});if(t.matches('input,textarea'))t.focus({preventScroll:true})};
 const say=(m,fix)=>{const msg=m&&typeof m==='object'?m.error:m,f=m&&typeof m==='object'?m.fix:fix;err.textContent=msg||'';banT.textContent=msg||'';ban.hidden=!msg;if(!msg)clearBad();
  if(msg&&f){fixB.textContent=f.label;fixB.onclick=()=>{fixB.hidden=true;err.textContent='';if(typeof f.go==='function')f.go(ctx);else if(typeof f.go==='string')goto(f.go)};fixB.hidden=false}else fixB.hidden=true};
 const title=h('h2',{id:id+'t',class:'wzt'},o.title);
 const cancel=h('button',{type:'button',class:'btn wzc',onclick:()=>quit()},T('Cancel')),back=h('button',{type:'button',class:'btn',onclick:()=>{if(busy)return;const p=before(cur);if(p)goto(p.id)}},T('Back')),
  nextB=h('button',{type:'button',class:'btn pri','data-primary':'1',onclick:()=>next()},T('Next'));
 const dlg=h('dialog',{class:'wzd wz'+(full?' full':''),role:'dialog','aria-modal':'true','aria-labeledby':id+'t'},
  full?h('div',{class:'wzh'},h('div',{class:'wzhr'},title,sub,cancel),prog):h('div',{class:'wzh'},title,dots,sub),
  h('div',{class:'wzb'},ban,...(full?[h('div',{class:'wzsc'},artEl,stepT,bodyEl)]:[stepT,bodyEl])),h('div',{class:'wzf'},h('div',{class:'wzer'},err,fixB,why),...(full?[]:[cancel,h('span',{class:'sp'})]),back,...(full?[h('span',{class:'sp'})]:[]),nextB));
 const lockOf=s=>{const l=s.needs&&s.needs(ctx);if(!l)return null;const f=l.fix;
  return Object.assign({},l,f&&typeof f.go==='string'?{fix:{label:f.label,go:()=>goto(f.go)}}:{})};
 /* focus the first text field of the step when it has one (the heading never shows a focus box), else the heading */
 function focusStep(){const f=full&&bodyEl.querySelector('input:not([type=hidden]):not([type=checkbox]):not([type=radio]):not([readonly]):not(:disabled)');(f||stepT).focus({preventScroll:true});if(bodyEl.parentElement)bodyEl.parentElement.scrollTop=0}
 /* a step can say why Next is not ready yet: blocked(ctx) returns one plain line or nothing; Next stays disabled and the line shows above the buttons. ctx.recheck() asks again without redrawing the step. */
 function gate(){const s=at();let r='';try{r=(!lockOf(s)&&s&&s.blocked&&s.blocked(ctx))||''}catch(e){console.error(e)}why.textContent=r;nextB.disabled=!!lockOf(s)||busy||!!r}
 function draw(focusTitle){const s=at(),v=vis();if(!s)return;s.keep=true;ctx.current=s.id;const i=v.indexOf(s),last=i===v.length-1;const lock=lockOf(s);
  if(full){prog.setAttribute('aria-valuenow',i+1);prog.setAttribute('aria-valuemax',v.length);prog.firstChild.style.width=((i+1)/v.length*100)+'%';
   let a=null;try{a=s.art?s.art(ctx):null}catch(e){console.error(e)}artEl.replaceChildren(...(a?[a]:[]));artEl.hidden=!a}
  dots.replaceChildren(...v.map((x,k)=>h('li',{},h('button',{type:'button',class:'wzdot'+(k<i?' done':''),'aria-label':T('Step')+' '+(k+1)+'/'+v.length+': '+x.title,'aria-current':k===i?'step':null,disabled:k>=i,onclick:()=>{if(!busy&&k<i)goto(x.id)}}))));
  sub.textContent=T('Step')+' '+(i+1)+'/'+v.length;stepT.textContent=s.title;
  let node;try{node=lock?grp(null,lockedRow(lock)):s.body(ctx)}catch(e){console.error(e);node=h('p',{class:'wzp'},T('net_error'))}
  bodyEl.replaceChildren(...[node,last&&ctx.saved.length&&!full?h('div',{class:'wzsum'},h('p',{class:'wzp'},T('Saved so far:')),h('ul',{},...ctx.saved.map(t=>h('li',{},t)))):null].filter(Boolean));
  back.hidden=i<=0;nextB.textContent=(s.primary&&s.primary(ctx))||(last?T('Done'):T('Next'));gate();
  if(focusTitle||!dlg.contains(document.activeElement))focusStep()}
 function goto(sid){const s=steps.find(x=>x.id===sid);if(!s)return;s.keep=true;cur=sid;say('');draw(true)}
 async function next(){if(busy||over)return;const s=at();say('');if(lockOf(s)){say(lockOf(s).message);return}
  const ok=s.valid?s.valid(ctx):true;if(ok!==true&&ok!=null){say(typeof ok==='string'||typeof ok==='object'?ok:T('Check this screen, then try again.'));markBad(ok&&ok.field);return}
  busy=true;nextB.disabled=true;dlg.setAttribute('aria-busy','true');let r;try{r=s.next?await s.next(ctx):undefined}catch(e){console.error(e);r=T('net_error')}
  busy=false;dlg.removeAttribute('aria-busy');gate();if(over)return;if(typeof r==='string'||(r&&typeof r==='object')){say(r);return}if(r===false)return;
  const n=after(cur);if(n){goto(n.id);return}
  try{if(o.onDone)await o.onDone(ctx)}catch(e){console.error(e)}
  over=true;fin();toast(ctx.saved.length?T('Saved:')+' '+ctx.saved.join(', ')+'.':T('Nothing changed.'))}
 function quit(){if(over)return;over=true;if(o.onCancel)o.onCancel(ctx);fin();toast(ctx.saved.length?T('Canceled. Saved so far:')+' '+ctx.saved.join(', ')+'.':o.nothing||T('Canceled. Nothing was saved.'))}
 Object.assign(ctx,{recheck:()=>{if(!over)gate()},go:goto,refresh:()=>{if(!over)draw(false)},err:say,next,save:t=>{if(t&&!ctx.saved.includes(t))ctx.saved.push(t)},close:()=>{if(!over){over=true;fin()}}});
 dlgTrap(dlg,()=>quit(),()=>{if(!nextB.disabled)nextB.click()});
 draw(false);fin=dlgShow(dlg,from,stepT);if(full)focusStep();return{ctx,go:goto,close:ctx.close}}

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
"""

CSS = r"""
.wzd{border:0;border-radius:20px;background:var(--grp);color:var(--fg);padding:0;width:min(560px,94vw);max-width:none;max-height:min(88vh,780px);box-shadow:0 24px 70px rgba(0,0,0,.4);font:400 17px/1.4 var(--font);overflow:hidden;--on-bad:#fff}
@media (prefers-color-scheme:dark){:root:not([data-theme=light]) .wzd{--on-bad:#2a0504}}
:root[data-theme=dark] .wzd{--on-bad:#2a0504}
.wzd[open]{display:flex;flex-direction:column}
.wzd [hidden]{display:none!important}
.wzd .btn svg{width:22px;height:22px;stroke:currentColor;fill:none;stroke-width:2;stroke-linecap:round;stroke-linejoin:round}
.wzd::backdrop{background:rgba(0,0,0,.5)}
.wzh{padding:20px 24px 4px}.wzt{font:700 22px/1.2 var(--font);margin:0 0 10px}
.wzk{margin:8px 0 0;color:var(--mut);font-size:14px}
.wzdots{display:flex;gap:2px;list-style:none;margin:0;padding:0}
.wzdot{width:28px;height:24px;padding:0;border:0;background:none;cursor:pointer;position:relative}
.wzdot::after{content:"";position:absolute;left:5px;right:5px;top:9px;height:6px;border-radius:99px;background:var(--sep)}
.wzdot.done::after{background:color-mix(in srgb,var(--ac) 55%,var(--sep))}.wzdot[aria-current=step]::after{background:var(--ac);left:0;right:0}
.wzdot:disabled{cursor:default}.wzdot:focus-visible{outline:2px solid var(--ac);outline-offset:1px;border-radius:6px}
.wzb{padding:8px 24px 12px;overflow:auto;flex:1 1 auto}
.wzs{font:600 19px/1.3 var(--font);margin:12px 0 10px;outline:0}
.wzp{margin:0 0 12px}.wzp.mut{color:var(--mut)}
.wzerr{margin:0;padding:0;color:var(--bad);font-weight:600}.wzerr:empty{margin:0}
.wzf{flex-wrap:wrap}.wzer{flex:0 0 100%;display:flex;flex-direction:column;gap:8px;align-items:flex-start}.wzer:has(.wzerr:empty):not(:has(.wzfix:not([hidden]))):not(:has(.wzwhy:not(:empty))){display:none}.wzer .wzfix{margin:0}.wzwhy{margin:0;color:var(--mut);font-size:16px}.wzwhy:empty{display:none}
.wzban{display:flex;gap:10px;align-items:center;margin:0 0 12px;padding:10px 14px;border-radius:12px;background:color-mix(in srgb,var(--bad) 14%,var(--bg));color:var(--bad);text-align:left;font-size:17px;line-height:1.3;flex:none}
.wzban b{font-weight:700}.wzbi{flex:none;width:24px;height:24px;border-radius:50%;background:var(--bad);color:var(--on-bad);display:grid;place-items:center;font:700 16px/1 var(--font)}
.wzd .wzbad{border-color:var(--bad)!important;box-shadow:0 0 0 3px color-mix(in srgb,var(--bad) 30%,transparent)}.wzd [role=radiogroup].wzbad,.wzd [role=group].wzbad{border-radius:12px}
.wzf{display:flex;gap:10px;align-items:center;padding:12px 24px 20px;border-top:1px solid var(--sep)}.wzf .sp{flex:1 1 auto}
.wzd .btn.pri{background:var(--ac);color:var(--on-ac)}
.wzd .btn.dng{background:var(--bad);color:var(--on-bad);border-color:transparent}
.wzd .btn:focus-visible,.wzd input:focus-visible,.wzd [tabindex]:not(h2):not(h3):focus-visible{outline:2px solid var(--ac);outline-offset:2px}
.wzs:focus,.wzs:focus-visible,.wzt:focus,.wzt:focus-visible{outline:0}
.wzd input.wzbig{width:100%;box-sizing:border-box;min-height:56px;padding:0 16px;border-radius:12px;border:2px solid var(--sep);background:var(--grp2);color:var(--fg);font:500 20px/1.2 var(--font);text-align:left}
.wzd input.wzbig[readonly]{background:var(--grp2);color:var(--fg);border-color:transparent}
.wzd input.wzbig:focus{outline:0;border-color:var(--ac)}
.wzsum{margin-top:14px;padding:12px 16px;border-radius:12px;background:var(--grp2)}.wzsum ul{margin:0;padding-left:20px}
.wzlist{list-style:none;margin:0 0 12px;padding:0;display:grid;gap:10px}
.wzlist li{display:flex;gap:12px;align-items:flex-start}
.wzlist .tk{width:26px;height:26px;border-radius:50%;background:var(--ok);display:grid;place-items:center;flex:none;color:#fff}
.wzlist .tk svg{width:16px;height:16px;stroke:currentColor;fill:none;stroke-width:3;stroke-linecap:round;stroke-linejoin:round}
.wzlist .tx2{flex:1 1 auto;min-width:0}.wzlist b{display:block}.wzlist span.why{color:var(--mut);font-size:15px}
.wzline{display:flex;gap:8px;align-items:center;margin:0 0 12px}.wzd .wzline input.wzbig{flex:1 1 auto;width:auto;min-width:0}
.wzd .pnb{display:flex;flex-direction:column;gap:10px;align-items:stretch}.wzd .pnb .r{display:flex;gap:10px;padding:0;min-height:0;background:none}.wzd .pnb .sub{margin:0}
.wzd .pnb input.tx{flex:1 1 auto;width:auto;min-width:0;box-sizing:border-box;min-height:56px;padding:0 16px;border-radius:12px;border:2px solid var(--sep);background:var(--grp2);color:var(--fg);font:500 22px/1.2 var(--font);letter-spacing:.2em;text-align:left}
.wzd .pnb input.tx:focus{outline:0;border-color:var(--ac)}.wzd .pnb .btn{align-self:flex-start}.wzd .pnb .r .btn{align-self:auto}
.wzres{margin:10px 0 0;font-weight:600}.wzres.bad{color:var(--bad)}
.wzd .rows{background:var(--grp2)}
.r.lk{align-items:flex-start;color:var(--mut)}.r.lk .lki{background:var(--hover);color:var(--mut)}
.r.lk .lkt{flex:1 1 auto;min-width:0;display:flex;flex-direction:column;gap:2px}.r.lk .lkl{color:var(--mut);font-weight:600}.r.lk .lkm{color:var(--mut);font-size:15px;line-height:1.35}
.r.lk .lkfix{flex:none;align-self:center}
@media (max-width:760px){
 .wzd{position:fixed;left:0;right:0;bottom:0;top:auto;margin:0;width:100%;max-width:100%;border-radius:20px 20px 0 0;max-height:92vh;max-height:92dvh;animation:wzup .22s ease-out}
 .wzh,.wzb,.wzf{padding-left:18px;padding-right:18px}.wzf{padding-bottom:calc(16px + env(safe-area-inset-bottom))}
}
@keyframes wzup{from{transform:translateY(40px);opacity:0}}
.awc{background:var(--grp);border-radius:18px;padding:22px 20px;margin:0 0 16px;display:flex;flex-direction:column;gap:6px;align-items:flex-start}
.awc .awk{font:700 40px/1.1 var(--font);letter-spacing:-.02em;margin:0;display:flex;align-items:center;gap:12px}
.awc .awk i{width:14px;height:14px;border-radius:50%;background:var(--mut);flex:none}.awc.on .awk i{background:var(--ok)}.awc.join .awk i{background:var(--warn)}
.awc .awl{margin:0;color:var(--mut)}.awc .awip{margin:0;font:600 20px/1.3 var(--font);font-variant-numeric:tabular-nums}
.awc .awb{margin-top:10px;display:flex;gap:10px;flex-wrap:wrap}
details.dt2{margin:0 0 28px}.dt2>summary{list-style:none;cursor:pointer;min-height:44px;display:flex;align-items:center;gap:8px;color:var(--ac);font:500 17px/1 var(--font);padding:0 16px}
.dt2>summary::-webkit-details-marker{display:none}.dt2[open]>summary{margin-bottom:12px}
.wzp.big2{font-size:15px;color:var(--mut)}
.wzd .wzfix{margin:10px 0 0}.wzfix[hidden]{display:none}
/* a big card over the blurred, dimmed dashboard: the app shows through behind it, so it reads as a window on top of the app */
.wzd.full{position:fixed;inset:0;margin:auto;width:min(1000px,calc(100vw - 32px));max-width:none;height:fit-content;max-height:calc(100vh - 32px);max-height:calc(100dvh - 32px);border-radius:28px;box-shadow:0 30px 90px rgba(0,0,0,.45);background:var(--grp);animation:none;font-size:19px}
.wzd.full::backdrop{background:rgba(12,14,22,.45);-webkit-backdrop-filter:blur(16px) saturate(1.1);backdrop-filter:blur(16px) saturate(1.1)}
@media (max-width:720px){.wzd.full{inset:0;width:100vw;height:100vh;height:100dvh;max-height:none;border-radius:0}}
.wzd.full[open]{display:flex;flex-direction:column}
.wzd.full .wzh{padding:22px clamp(18px,4vw,40px) 0;width:100%;box-sizing:border-box;margin:0}
.wzd.full .wzhr{display:flex;align-items:center;justify-content:space-between;gap:12px;margin:0 0 12px}.wzd.full .wzt{margin:0;font:600 15px/1.2 var(--font);color:var(--mut)}
.wzd.full .wzc{min-height:44px;background:none;border-color:transparent;color:var(--mut)}.wzd.full .wzc:hover{color:var(--fg)}
.wzprog{height:6px;border-radius:99px;background:var(--sep);overflow:hidden}.wzprog i{display:block;height:100%;width:0;border-radius:99px;background:var(--ac);transition:width .3s ease}
.wzd.full .wzh{padding-bottom:14px;position:relative;z-index:1}
.wzd.full .wzb{overflow:hidden}.wzd.full .wzsc{overflow:auto;overflow-anchor:none;flex:1 1 auto;min-height:0;display:flex;flex-direction:column;scroll-padding:12px;padding:2px 4px}
.wzd.full .wzk{margin:0;font:700 20px/1.2 var(--font);color:var(--fg);flex:1 1 auto;text-align:center}
.wzd.full .wzb{margin:0;flex:1 1 auto;min-height:0;padding:8px clamp(18px,4vw,40px) 8px;width:100%;box-sizing:border-box;text-align:center;display:flex;flex-direction:column;background:none}
.wzart{display:flex;justify-content:center;margin:4px 0 8px}.wzart[hidden]{display:none}
.wzart .art svg{display:block;width:auto;height:clamp(120px,24vh,260px);max-width:100%}
.wzd.full .wzs{font:700 clamp(28px,4vw,40px)/1.12 var(--font);letter-spacing:-.025em;margin:6px 0 12px}
.wzd.full .wzp{font-size:clamp(18px,2.4vw,21px);line-height:1.5;margin:0 auto 14px;max-width:34em}.wzd.full .wzp.mut{color:var(--mut)}
.wzd.full .wzerr{margin:14px 0 0;font-size:18px}
.wzd.full .wzf{border-top:0;width:100%;box-sizing:border-box;margin:0;padding:10px clamp(18px,4vw,40px) calc(24px + env(safe-area-inset-bottom));background:none;flex:none}
.wzd.full .wzf .btn{min-height:56px;padding:0 26px;border-radius:16px;font-size:19px}.wzd.full .wzf .btn.pri{min-width:min(220px,48vw)}
.wzd.full input.wzbig{min-height:64px;font-size:26px;text-align:center;border-radius:16px;border:2px solid color-mix(in srgb,var(--fg) 40%,transparent);background:var(--bg);color:var(--fg)}
.wzd.full input.wzbig::placeholder{color:var(--mut);opacity:.8}.wzd.full input.wzbig:focus{border-color:var(--ac);box-shadow:0 0 0 3px color-mix(in srgb,var(--ac) 28%,transparent)}
@media (prefers-reduced-motion:reduce){
 .wzd,.wzd.full{animation:none}
 .wzprog i{transition:none}
}
"""
