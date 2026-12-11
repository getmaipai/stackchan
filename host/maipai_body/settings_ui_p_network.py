# ruff: noqa: E501
"""The Network pages in the new dashboard look (api38): the network check, the guided steps for using the robot away from home,
and the paired robots (the Network front page is in settings_ui_shell.py). The Away steps are the second tab of the Wi-Fi page (DETAIL['network/wifi'] in the shell calls ``NETTAB.away``). The calls are the ones the old builder (``BUILDERS.network`` and ``tsCard`` in settings_ui.py) makes."""

from __future__ import annotations

JS = r"""
/* ---- Network (settings_ui_p_network.py) ---- */
(()=>{
const TS_LINK='https://login.tailscale.com/admin/settings/keys';
const GUIDE='https://github.com/getmaipai/stackchan/blob/main/docs/user/use-it-anywhere.md';
const MARK={ok:['M5 12l5 5 9-10','var(--ok)'],warn:['M12 4l9 16H3zM12 10v4M12 17h.01','var(--warn)'],fail:['M6 6l12 12M18 6L6 18','var(--bad)']};
const mark=s=>MARK[s==='ok'?'ok':s==='warn'?'warn':'fail'];
function stepRow(s){const m=mark(s.state);return h('div',{class:'r'},h('span',{class:'ri',style:'background:'+m[1]},SVG(m[0])),h('span',{class:'rl'},s.line||''))}
function plainRow(label,value,help){return rowEl({label,value,help})}
let busy=false;
async function runCheck(out){if(busy)return;const id=UNIT.device_id;busy=true;out.replaceChildren(h('p',{class:'empty2'},T('Checking')+'...'));
 const r=await api(unitPath(id,'network-test'),{});busy=false;const d=r.d||{};
 if(!r.ok){out.replaceChildren(h('div',{class:'ok2',style:'background:color-mix(in srgb,var(--bad) 14%,var(--grp))'},d.error||T('net_error')));toast(d.error||T('net_error'),'bad');return}
 const steps=Array.isArray(d.steps)?d.steps:[];
 out.replaceChildren(...[steps.length?grp(T('Each step'),...steps.map(stepRow)):null,d.summary?h('p',{class:'sub'},d.summary):null,d.fix?h('p',{class:'sub'},d.fix):null].filter(Boolean));
 toast(d.summary||T('Check finished'),steps.some(s=>s.state!=='ok'&&s.state!=='warn')?'bad':null)}
/* Run a check: the row on the Network page opens this view, which runs the check at once and lists each step */
DETAIL['network/check']=async v=>{add(v,...detailHead(T('Run a check'),'network'));
 if(!UNIT){add(v,need());return}
 const out=h('div',{});add(v,out);await runCheck(out)};
DETAIL['network/robots']=async v=>{add(v,...detailHead(T('Paired robots'),'network'));
 const list=(typeof UNITS!=='undefined'&&UNITS)||[];
 add(v,list.length?grp(null,...list.map(u=>rowEl({label:u.name||u.device_id,value:u.online?T('Online'):T('Offline'),icon:'face'}))):h('p',{class:'empty2'},T('Add your first robot to begin.')),
  grp(T('This computer'),plainRow(T('Address'),HOST||''),plainRow(T('Robot ID'),UNIT?UNIT.device_id:'')),
  h('p',{class:'sub'},T('net.pair_help')))};
const prose=t=>h('div',{class:'r'},h('span',{class:'rl',style:'white-space:normal;line-height:1.4'},t));
/* A small drawing of the robot's setup page: two labeled fields and a Save button (inline SVG, no file). */
function setupPic(label){const NS='http://www.w3.org/2000/svg';
 const el=(tag,a,txt)=>{const n=document.createElementNS(NS,tag);for(const k in a)n.setAttribute(k,a[k]);if(txt!=null)n.textContent=txt;return n};
 const s=el('svg',{viewBox:'0 0 260 150',role:'img','aria-label':label,style:'display:block;width:100%;max-width:320px;height:auto;margin:6px auto'});
 const box=(y,w)=>el('rect',{x:'14',y:String(y),width:String(w),height:'20',rx:'4',style:'fill:var(--grp2);stroke:var(--sep)'});
 const say=(x,y,t,w)=>el('text',{x:String(x),y:String(y),style:'fill:var(--fg);font:'+(w||'400')+' 9px sans-serif'},t);
 s.append(el('title',{},label),el('rect',{x:'1',y:'1',width:'258',height:'148',rx:'10',style:'fill:var(--grp);stroke:var(--sep)'}),
  say(14,22,'Travel key (optional)'),box(27,232),say(20,41,'tskey-...','400'),
  say(14,70,"Home hub's private address (optional)"),box(75,232),say(20,89,'100.x.x.x','400'),
  el('rect',{x:'14',y:'110',width:'64',height:'24',rx:'6',style:'fill:var(--ac)'}),el('text',{x:'46',y:'126','text-anchor':'middle',style:'fill:var(--on-ac);font:600 10px sans-serif'},'Save'));
 return s}
/* The Away from home tab of the Network page (a tab of DETAIL['network/wifi'] in the shell): one status card, one button, the rest behind Details, and a wizard for the setup.
   It is drawn for the robot it is given: every call and every control uses that robot's id, so a switch of robot in the middle of a read cannot mix two robots. */
const AWAYST={}; /* per robot, held here so a closed wizard resumes: the typed address, whether the key went, the step. Never the key. */
const TS_DL='https://tailscale.com/download';
const setUp=d=>!!(d.key_saved||d.joined);
const awayWord=d=>!setUp(d)?'Not set up':d.phase==='connected'?'On':(d.enabled===false||d.phase==='off')?'Off':'Joining';
const awayErr=d=>({refusal:T('ts.err.refusal'),key:T('ts.err.bad_key'),error:T('ts.err.bad_key')}[d.last_error]||'');
function awayLine(d,w){return w==='Not set up'?T('Send a Tailscale key to the robot so it can reach you away from home.'):w==='On'?T('The robot is on your private network.'):w==='Off'?T('Your key is saved. Turn it on to use the robot away from home.'):(awayErr(d)||T('The robot is joining your private network. This can take a minute.'))}
async function awayTest(id){const r=await api(unitPath(id,'travel')),x=r.d||{};
 if(!r.ok||!x.available)return{t:x.error||T('net_error'),bad:true};
 if(x.phase==='connected')return{t:T('ts.test.ok')};
 if(!x.ready_to_use)return{t:T('ts.test.nokey'),bad:true};
 const e=awayErr(x);return e?{t:e,bad:true}:{t:T('ts.test.ready')}}
async function copyText(t){try{await navigator.clipboard.writeText(t);return true}catch(e){try{const x=h('textarea',{style:'position:fixed;opacity:0','aria-hidden':'true'},t);(document.activeElement.closest('dialog')||document.body).append(x);x.select();const ok=document.execCommand('copy');x.remove();return ok}catch(e2){return false}}}
const needsPair=d=>!!(d.sealed_key&&!d.sealed_paired);
/* the setup wizard: adopt (only when the robot is not adopted: plug it in with the USB cable, the fix goes to Home), get a key, paste it, the computer's address, done. The caller (awayTab) holds the state in AWAYST. */
function awayWizard(u,d0,after){const id=u.device_id,S0=AWAYST[id]=AWAYST[id]||{addr:null,editing:false,sent:false,res:null},st=S0;st.d=d0;
 const reload=async()=>{const r=await api(unitPath(id,'travel'));if(r.ok&&r.d.available)st.d=r.d};
 const wp=t=>h('p',{class:'wzp'},t),canSend=d=>!!((d.sealed_key&&d.sealed_paired)||d.key_ok);
 let wz=null;const toHome=()=>{if(wz)wz.close();routeTo('home')};
 const ADOPT={message:T('Needs the robot adopted. Plug it in with the USB cable.'),fix:{label:T('Show me how'),go:toHome}},adoptLock=()=>needsPair(st.d)?lockFor('paired',toHome,ADOPT):null;
 const adoptS={id:'adopt',title:T('First, adopt the robot'),hidden:()=>!needsPair(st.d),needs:adoptLock,
  body:()=>h('div',{},h('div',{class:'ok2'},SVG(IC.check),T('The robot is adopted.')),wp(T('Press Next to get your key.')))};
 const opt=(label,val,why)=>h('li',{},h('span',{class:'tk'},SVG(IC.check)),h('span',{class:'tx2'},h('b',{},label),h('span',{class:'why'},why)),
  h('button',{type:'button',class:'btn','aria-label':T('Copy')+' '+val,onclick:async e=>{const b=e.currentTarget,ok=await copyText(val);b.textContent=ok?T('Copied'):T('Copy failed');setTimeout(()=>{b.textContent=T('Copy')},2200)}},T('Copy')));
 const getBody=()=>h('div',{},wp(T('Open the Tailscale keys page and make one key with these three choices.')),
  h('p',{},h('button',{type:'button',class:'btn pri',onclick:()=>window.open(TS_LINK,'_blank','noopener,noreferrer')},T('Open Tailscale keys'))),
  h('ul',{class:'wzlist'},opt(T('One-time'),'One-time',T('The key works once, so nobody can reuse a copy.')),opt(T('Ephemeral'),'Ephemeral',T('The robot leaves your Tailscale list when it goes offline.')),opt(T('Tag: robot'),'tag:robot',T('The tag keeps the robot\u2019s access small.'))));
 const keyBody=c=>{const d=st.d,a=d.away||{steps:[],key_off:[]},sealed=!!(d.sealed_key&&d.sealed_paired);
  if(!canSend(d)){const lines=((a.steps[2]||{}).lines)||[];
   return h('div',{},wp(T('This robot cannot take the key from this page. Send it on the robot instead.')),...lines.map(wp),setupPic(((a.steps[2]||{}).picture)||''),
    grp(null,lockedRow(lockFor('sealed',()=>{c.close();nav('system','updates')}))))}
  const inp=h('input',{class:'wzbig',type:'password',autocomplete:'off',spellcheck:'false',placeholder:'tskey-auth-...','aria-label':T('Tailscale key'),name:'ts-'+Math.random().toString(36).slice(2)});
  const res=h('p',{class:'wzres',role:'status','aria-live':'polite'}),say=(t,bad)=>{res.textContent=t||'';res.className='wzres'+(bad?' bad':'')};
  if(st.res)say(st.res.t,st.res.bad);
  const send=async()=>{let k=inp.value;if(!k.trim()){say(a.key_first,true);return}
   /* the key leaves the field before the request goes out, so the page never keeps it, whether the send works or not */
   inp.value='';inp.removeAttribute('value');sendB.disabled=true;say(T('Sending')+'...');
   const r=await api(unitPath(id,sealed?'travel-seal':'travel'),{key:k});k='';sendB.disabled=false;
   if(!r.ok){st.res={t:((r.d&&r.d.error)||T('net_error'))+' '+T('Paste the key again, then press Send to robot.'),bad:true};say(st.res.t,true);inp.focus();return}
   st.sent=true;st.res={t:r.d.message||T('Key sent to the robot.')};c.save(T('Key sent to the robot'));await reload();c.refresh()};
  inp.onEnter=send;
  const sendB=h('button',{type:'button',class:'btn pri',onclick:send},sealed?a.send_sealed:a.send);
  const pasteB=h('button',{type:'button',class:'btn',onclick:async()=>{try{const t=await navigator.clipboard.readText();inp.value=(t||'').trim();inp.focus()}catch(e){say(T('Paste is blocked here. Click the field, then press Ctrl+V or Command+V.'),true);inp.focus()}}},T('Paste'));
  return h('div',{},wp(T('Paste the key from Tailscale. It goes to the robot sealed and is not kept here.')),setUp(d)?wp(T('The robot already has a key. Paste a new one only to replace it.')):null,
   h('div',{class:'wzline'},inp,pasteB),h('div',{class:'wzline'},sendB),res)};
 const keyValid=()=>{const d=st.d;if(st.sent||setUp(d)||!canSend(d))return true;return T('Send the key to the robot first, then press Next.')};
 const savedAddr=()=>{const d=st.d;return d.peer_saved!==false&&d.peer?String(d.peer).trim():''};
 const addrNow=()=>{const d=st.d;return(st.addr!=null?st.addr:(savedAddr()||d.host_tailnet_address||'')).trim()};
 const addrBody=c=>{const d=st.d,none=!d.host_tailnet_address,edit=st.editing||none,inp=h('input',{class:'wzbig',type:'text',inputmode:'decimal',autocomplete:'off',spellcheck:'false',value:addrNow(),readOnly:!edit,placeholder:'100.x.x.x','aria-label':T('Your computer\u2019s address'),oninput:e=>{st.addr=e.target.value}});
  const pen=none?null:h('button',{type:'button',class:'btn','aria-label':T('Edit address'),onclick:()=>{st.editing=true;c.refresh();setTimeout(()=>{const f=document.querySelector('.wzd input.wzbig');if(f)f.focus()},0)}},SVG(WZ_IC.edit));
  if(pen){pen.style.width='56px';pen.style.padding='0'}
  inp.readOnly=!edit;
  return h('div',{},wp(T('This is how the robot finds this computer when away.')),h('div',{class:'wzline'},inp,pen),
   (!none&&addrNow()!==d.host_tailnet_address)?h('div',{class:'wzline'},h('span',{class:'sub'},d.host_tailnet_address),h('button',{type:'button',class:'btn',onclick:()=>{st.addr=d.host_tailnet_address;c.refresh()}},T('Use this one'))):null,
   none?grp(null,lockedRow(lockFor('hostaddr',()=>window.open(TS_DL,'_blank','noopener,noreferrer')))):null,none?wp(T('Or type the address of the computer the robot should call.')):null)};
 const addrValid=()=>/^100\.\d{1,3}\.\d{1,3}\.\d{1,3}$/.test(addrNow())?true:T('Type an address that starts with 100, like 100.101.102.103.');
 const addrSave=async c=>{const d=st.d,addr=addrNow(),had=d.peer_saved!==false&&d.peer?String(d.peer).trim():'';if(addr===had)return;
  const r=await api(unitPath(id,'travel'),{peer:addr});if(!r.ok)return(r.d&&r.d.error)||T('net_error');
  c.save(T('Address')+' '+addr);await reload()};
 const doneBody=c=>{const box=h('div',{}),out=h('p',{class:'wzres',role:'status','aria-live':'polite'});
  const live=()=>{const d=st.d,a=d.away||{live:[]},test=setUp(d)?h('button',{type:'button',class:'btn',onclick:async e=>{const b=e.currentTarget;b.disabled=true;out.textContent=T('Checking')+'...';const r=await awayTest(id);b.disabled=false;out.textContent=r.t;out.className='wzres'+(r.bad?' bad':'')}},T('Test')):null;
   box.replaceChildren(...[wp(T('The robot joins your private network. This can take a minute.')),grp(null,...(a.live||[]).map(r=>rowEl({label:r.label,value:r.value}))),
    test||grp(null,lockedRow(lockFor('key',()=>c.go('key')))),out,awayErr(d)?h('p',{class:'wzres bad'},awayErr(d)):null].filter(Boolean))};
  live();const t=setInterval(async()=>{if(!box.isConnected){clearInterval(t);return}await reload();if(box.isConnected&&!out.textContent)live()},4000);return box};
 const steps=[
  adoptS,
  {id:'get',title:T('Get a key from Tailscale'),body:getBody},
  {id:'key',title:T('Paste the key here'),needs:adoptLock,body:keyBody,valid:keyValid},
  {id:'addr',title:T('Your computer\u2019s address'),body:addrBody,valid:addrValid,next:addrSave},
  {id:'done',title:T('Done'),body:doneBody}];
 wz=wizard({title:T('Away from home'),steps,state:st,start:st.at,onCancel:c=>{st.at=c.current;after()},onDone:()=>{delete AWAYST[id];return after()}});return wz}
async function awayTab(v,u,gen){const id=u.device_id,tv=await api(unitPath(id,'travel'));if(gen!==RG)return;
   const about=rowEl({label:T('About this'),icon:'info',go:()=>window.open(GUIDE,'_blank','noopener,noreferrer')});
   if(!(tv.ok&&tv.d.available)){const gone=!tv.ok||tv.d.available==null,msg=tv.ok?(tv.d.error||T('ts.err.not_compiled')):(tv.d.error||T('net_error'));
    add(v,statLine(u),grp(null,lockedRow(gone?lockFor('online',()=>render(),{label:T('Away from home')}):lockFor('tailscale',()=>nav('system','updates'),{label:T('Away from home')}))),h('p',{class:'sub'},msg),grp(null,about));return}
   let d=tv.d;const box=h('div',{});
   const open=async()=>{const r=await api(unitPath(id,'travel'));if(r.ok&&r.d.available)d=r.d;awayWizard(u,d,()=>refetch(false,true))};
   const draw=()=>{const w=awayWord(d),set=setUp(d);
    box.replaceChildren(
     h('section',{class:'awc'+(w==='On'?' on':w==='Joining'?' join':''),'aria-label':T('Away from home')},h('p',{class:'awk'},h('i',{'aria-hidden':'true'}),T(w)),h('p',{class:'awl'},awayLine(d,w)),d.ip&&w==='On'?h('p',{class:'awip'},d.ip):null,
      h('div',{class:'awb'},h('button',{type:'button',class:'btn pri',onclick:open},T(set?'Edit':'Set up')))),
     grp(null,...(set?[rowEl({label:T(w==='Off'?'Turn on':'Turn off'),icon:'remote',go:async()=>{const r=await save(unitPath(id,'travel'),{enabled:w==='Off'});if(r.ok)refetch(false,true)}}),
        rowEl({label:T('Forget key'),icon:'lock',go:async()=>{if(await confirmBox({text:T('This erases the Tailscale key on the robot. You can send a new one later.'),okLabel:T('Forget key')})){const r=await save(unitPath(id,'travel'),{forget:true});if(r.ok){delete AWAYST[id];refetch(false,true)}}}})]
       :[lockedRow(lockFor('key',open,{label:T('Turn on')})),lockedRow(lockFor('key',open,{label:T('Forget key')}))])),
     h('details',{class:'dt2'},h('summary',{},T('Details')),grp(null,
      rowEl({label:T('Status'),value:T('ts.state.'+d.phase)}),...((d.away||{}).live||[]).map(r=>rowEl({label:r.label,value:r.value})),
      d.host_tailnet_address?rowEl({label:T('This computer'),value:d.host_tailnet_address}):null,d.peer?rowEl({label:T('Home address'),value:d.peer}):null,
      gate((d.away||{}).can_switch?null:lockFor('key',open,{label:T('Use it away')}),()=>swRow(T('Use it away'),!!d.enabled,async on=>{const r=await save(unitPath(id,'travel'),{enabled:on});if(r.ok)refetch(false,true);return r.ok},{icon:'remote',help:T('ts.about_body')})),
      rowEl({label:T('Test the connection'),icon:'check',go:async()=>{const r=await awayTest(id);toast(r.t,r.bad?'bad':null)}}),
      rowEl({label:T('ra.refresh'),icon:'check',go:()=>refetch(true,true)}),about),
      d.sealed_key&&(d.away||{}).sealed_note?h('p',{class:'wzp mut'},d.away.sealed_note):null,...(((d.away||{}).key_off)||[]).map(t=>h('p',{class:'wzp mut'},t))))};
   let polling=false;
   const refetch=async(manual,force)=>{if(polling)return;polling=true;const r=await api(unitPath(id,'travel'));polling=false;if(!box.isConnected||gen!==RG)return;
     if(!(r.ok&&r.d.available)){if(manual===true)toast((r.d&&r.d.error)||T('net_error'),'bad');return}
     const changed=JSON.stringify(r.d)!==JSON.stringify(d);d=r.d;if(force||(changed&&!document.querySelector('dialog[open]')))draw()};
   draw();add(v,statLine(u),box);
   const timer=setInterval(()=>{if(!box.isConnected){clearInterval(timer);return}refetch(false)},10000)}
NETTAB.away=awayTab;
/* the old page address (#more/network-away) still works: ROUTES in settings_ui_shell.py sends it to the Away tab of the Network page */

})();
"""
