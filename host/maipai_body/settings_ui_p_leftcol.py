# ruff: noqa: E501
# Placement: host dashboard (the left column: robot selector and search field)
"""The left column of the dashboard, top to bottom: the logo, the robot selector, the search field, the six navigation items, the language dropdown and the sponsor line.

The robot selector is a dropdown button under the logo in the style of macOS System Settings. Closed it shows the selected robot: a small face thumbnail drawn by the page's own
``Face`` canvas from the robot's real style and color (``faceThumb`` of settings_ui_p_home.py, one still frame, no picture files), its name, the line "<last five characters of the
chip id> . <LAN address>" (a robot that is offline and has no address says "Not connected"; an online robot with no address shows the id tail alone) and a dot (green online, gray
offline, amber found but not adopted). Open, it lists every robot the same way, then the robots that are not adopted yet (a robot on the USB cable with its Adopt or Rebuild
label, and a unit that knocked), then the last row "Plug in another robot" (the first robot: "Plug in a robot"), which opens Home. A row calls the existing ``pick(id)``, so the
whole dashboard follows. With no robot it says "No robot yet" with a gray dot.

The unadopted rows reuse the watch the Home page already runs: ``api`` is wrapped once so any answer of ``install/watch`` and of ``pairings/found`` is remembered (``LC.watch``,
``LC.found``); the open menu asks by itself only when nobody else has asked in the last second and a half, so there is never a second poll next to Home's. Keyboard: Arrow keys, Home,
End, Escape (focus returns to the button), Tab closes, and typing a letter jumps to a robot by name.

The search field sits below the selector, full column width, with the magnifier and a Cmd+K or Ctrl+K hint. The results open as a panel that floats over the main pane
(``#hits``, fixed position, the page under it stays); keyboard Up and Down, Enter, Escape (closes and clears), a click outside closes. A locked result shows its lock and reason as before.
On a phone the whole block (selector and search) is moved into the top of the main pane, above the content; the bottom bar keeps the six nav items. One set of elements moves, so the
ids ``pick``, ``menu``, ``q`` and ``hits`` stay unique. The page code that builds it is ``shell()`` in settings_ui_shell.py, which calls ``lcBlock()``."""

from __future__ import annotations

CSS = """
.lc{display:flex;flex-direction:column;gap:10px;min-width:0;font-family:var(--font)}
.lc .rsw{position:relative}
.rsb{display:flex;align-items:center;gap:10px;width:100%;box-sizing:border-box;min-height:56px;padding:8px 10px;border:0;border-radius:12px;background:var(--grp);color:var(--fg);font:500 15px/1.2 var(--font);text-align:left;cursor:pointer;box-shadow:0 0 0 1px var(--sep) inset}
.rsb:hover{background:var(--hover)}.rsb:focus-visible,.rso:focus-visible{outline:2px solid var(--ac);outline-offset:2px}.rsb[aria-expanded=true]{box-shadow:0 0 0 2px var(--ac) inset}
.rsf{flex:none;display:grid;place-items:center;width:40px;height:30px;border-radius:7px;overflow:hidden;background:#000;line-height:0}
.rsf canvas{display:block;width:100%;height:100%}
.rsf.none{background:var(--grp2);color:var(--mut)}.rsf.none svg{width:18px;height:18px;stroke:currentColor;fill:none;stroke-width:1.8;stroke-linecap:round;stroke-linejoin:round}
.rst{flex:1 1 auto;min-width:0;display:flex;flex-direction:column;gap:3px}
.rsh{display:flex;align-items:center;gap:8px;min-width:0}
.rsn{flex:1 1 auto;min-width:0;overflow:hidden;text-overflow:ellipsis;white-space:nowrap;font:600 15px/1.2 var(--font)}
.rss{overflow:hidden;text-overflow:ellipsis;white-space:nowrap;color:var(--mut);font:400 12px/1.2 var(--font);font-variant-numeric:tabular-nums}
.rsd{flex:none;width:10px;height:10px;border-radius:50%;background:var(--mut)}.rsd.on{background:var(--ok)}.rsd.new{background:var(--warn)}
.rsb .rsc{flex:none;width:14px;height:14px;stroke:var(--mut);fill:none;stroke-width:2;stroke-linecap:round;stroke-linejoin:round}
.rsl{position:fixed;z-index:70;box-sizing:border-box;overflow-y:auto;overscroll-behavior:contain;max-height:min(520px,calc(100vh - var(--my,64px) - 16px));max-height:min(520px,calc(100dvh - var(--my,64px) - 16px));padding:6px;background:var(--grp);border-radius:14px;box-shadow:0 12px 40px rgba(0,0,0,.28),0 0 0 1px var(--sep);font-family:var(--font)}
.rsl[hidden]{display:none}
.rso{display:flex;align-items:center;gap:10px;width:100%;box-sizing:border-box;min-height:48px;padding:6px 8px;border:0;border-radius:10px;background:none;color:var(--fg);font:500 15px/1.2 var(--font);text-align:left;cursor:pointer}
.rso:hover{background:var(--hover)}.rso:focus-visible{outline-offset:-2px;background:var(--hover)}
.rso .rsk{flex:none;width:16px;height:16px;stroke:var(--ac);fill:none;stroke-width:2.4;stroke-linecap:round;stroke-linejoin:round}
.rso .rsa{flex:none;padding:5px 9px;border-radius:8px;background:var(--ac);color:var(--on-ac);font:600 12px/1 var(--font)}
.rso.plug{margin-top:4px;box-shadow:0 -1px 0 var(--sep);border-radius:0 0 10px 10px}.rso.plug .rsn{font-weight:500}
.lc .find{flex:none;max-width:none}
.a2 .lc .find input{min-height:36px;border-radius:10px;font:400 15px/1.2 var(--font);padding:0 40px 0 32px}
.lc .find svg{left:10px;top:9px;width:18px;height:18px}
.lc .find .kbd{position:absolute;right:8px;top:50%;transform:translateY(-50%);padding:3px 5px;border-radius:5px;background:var(--hover);color:var(--mut);font:500 11px/1 var(--font);pointer-events:none}
.lc .find input:focus~.kbd,.lc .find input:not(:placeholder-shown)~.kbd{display:none}
.hits{position:fixed;z-index:70;box-sizing:border-box;overflow-y:auto;overscroll-behavior:contain;max-height:calc(100vh - var(--hy,64px) - 16px);max-height:calc(100dvh - var(--hy,64px) - 16px);padding:6px 12px;background:var(--bg);border-radius:16px;box-shadow:0 18px 50px rgba(0,0,0,.3),0 0 0 1px var(--sep);font-family:var(--font)}
.hits[hidden]{display:none}.hits .grp{margin-bottom:12px}.hits .empty2{padding:20px 16px}
@media (max-width:760px){
 .pane .lc{padding:14px 0 4px}
 .lc .find .kbd{display:none}
}
"""

_JS = r"""
/* ---- the left column: the robot selector and the search field (settings_ui_p_leftcol.py) ---- */
const LC={ready:false,open:false,face:{},look:{},faceT:{},watch:null,found:[],seen:0,foundAt:0,own:0,ownFound:0,sig:'',menuSig:'',type:'',typeAt:0,timer:0,faceBusy:false};
const LCUSB='/api/stackchan/install/watch',LCFOUND='/api/stackchan/pairings/found';
const LCIC={ud:'M8 9l4-4 4 4M8 15l4 4 4-4',tick:'M5 12l5 5 9-10',plus:'M12 5v14M5 12h14'};
const lcPhone=()=>matchMedia('(max-width:760px)').matches;
const lcTail=id=>id?'\u2026'+String(id).slice(-5):'';
const lcIp=u=>String(u.ip||u.address||u.lan_address||'');
/* "<id tail> . <address>"; no address: an offline robot says Not connected, an online one shows the tail alone */
const lcSub=u=>{const ip=lcIp(u),t=lcTail(u.device_id);return ip?t+' \u00b7 '+ip:(u.online?t:t+' \u00b7 '+T('Not connected'))};
const lcSay=u=>u.name+', '+(u.online?T('Online'):T('Offline'));
/* every answer of the USB watch and of the found list is remembered, whoever asked (Home polls the watch once a second while it is shown) */
(()=>{const orig=api;api=async function(path,body){const r=await orig.apply(this,arguments);
 try{if(body===undefined&&typeof path==='string'){const p=path.split('?')[0];
  if(p===LCUSB&&r&&r.ok&&r.d&&typeof r.d.state==='string'){LC.watch=r.d;LC.seen=Date.now();if(LC.open)lcList()}
  else if(p===LCFOUND&&r&&r.ok&&r.d&&Array.isArray(r.d.found)){LC.found=r.d.found;LC.foundAt=Date.now();if(LC.open)lcList()}}}catch(e){}return r}})();
/* the robots that are not adopted yet: the one on the USB cable (Adopt, or Rebuild for a robot this host knows) and the units that knocked */
function lcNew(){const have=new Set(UNITS.map(u=>String(u.device_id).toLowerCase())),out=[],d=LC.watch;
 if(d&&['new','known','bootloader','unreadable'].includes(d.state)){const rid=d.robot&&d.robot.device_id?String(d.robot.device_id).toLowerCase():'',cid=d.chip_id?String(d.chip_id).toLowerCase():'';
  if(!(rid&&have.has(rid))&&!(cid&&have.has(cid)))out.push({kind:'usb',d,id:d.chip_id||'',name:d.state==='known'&&d.robot&&(d.robot.name||'').trim()?T('Found {name}').replace('{name}',d.robot.name.trim()):T('New robot found'),act:d.state==='known'?T('Rebuild'):T('Adopt')})}
 for(const f of LC.found||[]){const id=String(f.device_id||'').toLowerCase();if(!id||have.has(id)||out.some(o=>String(o.id).toLowerCase()===id))continue;out.push({kind:'found',id:f.device_id,name:(f.name||'').trim()||T('Found a robot')})}
 return out}
/* the face of every robot: its saved style, color and background (the face view the Home cards read), kept a few seconds */
const lcVals=u=>Object.assign({},LC.face[u.device_id]||{});
async function lcFaces(force){if(LC.faceBusy||!UNITS.length)return;const now=Date.now(),stale=UNITS.filter(u=>force||now-(LC.faceT[u.device_id]||0)>3000);if(!stale.length)return;LC.faceBusy=true;
 try{await Promise.all(stale.map(async u=>{LC.faceT[u.device_id]=now;try{const fv=await faceView(u.device_id);if(fv&&fv.values){LC.face[u.device_id]=fv.values;LC.look[u.device_id]=fv.look}}catch(e){}}))}finally{LC.faceBusy=false}
 lcDraw(true)}
function lcFaceBox(u,icon){const b=h('span',{class:'rsf'+(u?'':' none'),'aria-hidden':'true'});if(!u){b.append(SVG(icon||IC.face));return b}
 const cv=faceThumb(u,lcVals(u),96,false,LC.look[u.device_id]);cv.removeAttribute('role');cv.removeAttribute('aria-label');cv.setAttribute('aria-hidden','true');b.append(cv);return b}
const lcDot=cls=>h('span',{class:'rsd '+cls,'aria-hidden':'true'});
/* the closed selector: the selected robot, or No robot yet */
function lcDraw(force){const b=document.getElementById('pick');if(!b)return;const u=LC.ready?UNIT:null,
 sig=[LC.ready,u&&u.device_id,u&&u.name,u&&u.online,u&&u.color,u&&lcIp(u),u&&JSON.stringify(LC.face[u.device_id]||0),UNITS.length,LANG].join('|');
 if(LC.ready&&UNITS.length)lcFaces(false);
 if(!force&&sig===LC.sig)return;LC.sig=sig;
 b.dataset.ready=LC.ready?'1':'';
 b.setAttribute('aria-label',T('Pick your robot')+(LC.ready?': '+(u?lcSay(u):T('No robot yet')):''));
 b.replaceChildren(lcFaceBox(LC.ready?u:null),h('span',{class:'rst'},h('span',{class:'rsh'},h('span',{class:'rsn'},LC.ready?(u?u.name:T('No robot yet')):''),lcDot(u?(u.online?'on':'off'):'off'),SVG(LCIC.ud,'rsc')),h('span',{class:'rss'},u?lcSub(u):'')));
 if(LC.open)lcList()}
function lcRow(o){let el;
 if(o.kind==='robot'){const u=o.u;el=h('button',{type:'button',role:'option',class:'rso','data-kind':'robot','data-id':u.device_id,'aria-selected':String(!!o.sel),'aria-label':lcSay(u)+', '+lcSub(u),tabindex:'-1'},
  lcFaceBox(u),h('span',{class:'rst'},h('span',{class:'rsn'},u.name),h('span',{class:'rss'},lcSub(u))),o.sel?SVG(LCIC.tick,'rsk'):null,lcDot(u.online?'on':'off'))}
 else if(o.kind==='usb'||o.kind==='found'){el=h('button',{type:'button',role:'option',class:'rso new','data-kind':'new','aria-selected':'false','aria-label':o.name+', '+lcTail(o.id)+(o.act?', '+o.act:''),tabindex:'-1'},
  lcFaceBox(null),h('span',{class:'rst'},h('span',{class:'rsn'},o.name),h('span',{class:'rss'},lcTail(o.id))),o.act?h('span',{class:'rsa'},o.act):null,lcDot('new'))}
 else{const t=UNITS.length?T('Plug in another robot'):T('Plug in a robot');el=h('button',{type:'button',role:'option',class:'rso plug','data-kind':'plug','aria-selected':'false',tabindex:'-1'},lcFaceBox(null,LCIC.plus),h('span',{class:'rst'},h('span',{class:'rsn'},t)))}
 el.addEventListener('click',()=>lcPick(el));el._lc=o;return el}
function lcList(){const m=document.getElementById('menu');if(!m)return;const sel=UNIT&&UNIT.device_id,rows=UNITS.map(u=>({kind:'robot',u,sel:u.device_id===sel})).concat(lcNew(),[{kind:'plug'}]),
 sig=JSON.stringify(rows.map(r=>[r.kind,r.u&&[r.u.device_id,r.u.name,r.u.online,r.u.color,lcIp(r.u),LC.face[r.u.device_id]],r.sel,r.id,r.name,r.act])),cur=document.activeElement;
 if(sig===LC.menuSig&&m.children.length)return;LC.menuSig=sig;
 const had=cur&&m.contains(cur)?[...m.children].indexOf(cur):-1;m.replaceChildren(...rows.map(lcRow));if(had>=0&&m.children[had])m.children[had].focus()}
const lcOpts=()=>[...document.querySelectorAll('#menu [role=option]')];
function lcPlaceMenu(){const b=document.getElementById('pick'),m=document.getElementById('menu');if(!b||!m)return;const r=b.getBoundingClientRect(),w=lcPhone()?r.width:Math.min(Math.max(r.width,300),innerWidth-r.left-12);
 m.style.left=r.left+'px';m.style.top=(r.bottom+6)+'px';m.style.width=w+'px';m.style.setProperty('--my',(r.bottom+6)+'px')}
function lcOpen(){const b=document.getElementById('pick'),m=document.getElementById('menu');if(!b||!m||LC.open||!LC.ready)return;LC.open=true;lcHitsClose(false);LC.menuSig='';lcList();lcPlaceMenu();m.hidden=false;b.setAttribute('aria-expanded','true');
 lcAsk();lcFaces(true);const o=lcOpts(),cur=o.find(x=>x.getAttribute('aria-selected')==='true')||o[0];if(cur)cur.focus();LC.timer=setInterval(lcAsk,2000)}
function lcClose(back){const b=document.getElementById('pick'),m=document.getElementById('menu');if(!LC.open)return;LC.open=false;clearInterval(LC.timer);if(m)m.hidden=true;if(b){b.setAttribute('aria-expanded','false');if(back)b.focus()}}
function lcToggle(){if(LC.open)lcClose(true);else lcOpen()}
/* ask the watch and the found list only when nobody else did lately (Home polls the watch while it is shown) */
async function lcAsk(){if(!LC.open)return;const now=Date.now(),gap=(typeof USBPOLL_MS==='number'?USBPOLL_MS:1000)*1.5;
 if(now-LC.seen>gap){LC.own++;LC.seen=now;try{await api(LCUSB)}catch(e){}}
 if(now-LC.foundAt>4000){LC.ownFound++;LC.foundAt=now;try{await api(LCFOUND)}catch(e){}}}
function lcPick(el){const o=el._lc;if(!o)return;
 if(o.kind==='robot'){lcClose(true);if(!UNIT||UNIT.device_id!==o.u.device_id)pick(o.u.device_id);return}
 lcClose(o.kind==='plug');nav('home','');
 if(o.kind==='usb'&&typeof usbAdopt==='function')usbAdopt(o.d);
 else if(o.kind==='plug'&&UNITS.length)toast(T('To add another robot, plug it in with the USB-C cable.'))}
function lcType(ch){const now=Date.now();LC.type=(now-LC.typeAt<700?LC.type:'')+ch.toLowerCase();LC.typeAt=now;
 const o=lcOpts(),cur=o.indexOf(document.activeElement),name=x=>((x.querySelector('.rsn')||{}).textContent||'').trim().toLowerCase();
 const find=(s,from)=>{for(let k=1;k<=o.length;k++){const x=o[((from+k)%o.length+o.length)%o.length];if(name(x).startsWith(s))return x}return null};
 const same=LC.type.split('').every(c=>c===LC.type[0]),hit=(same?find(LC.type[0],cur):find(LC.type,cur-1))||find(ch.toLowerCase(),cur);if(hit)hit.focus()}
const lcChar=e=>e.key&&e.key.length===1&&e.key!==' '&&!e.ctrlKey&&!e.metaKey&&!e.altKey;
function lcMenuKey(e){const o=lcOpts(),i=o.indexOf(document.activeElement);
 if(e.key==='ArrowDown'){e.preventDefault();(o[Math.min(o.length-1,i+1)]||o[0]).focus()}
 else if(e.key==='ArrowUp'){e.preventDefault();(o[Math.max(0,i-1)]||o[0]).focus()}
 else if(e.key==='Home'){e.preventDefault();o[0].focus()}
 else if(e.key==='End'){e.preventDefault();o[o.length-1].focus()}
 else if(e.key==='Escape'){e.preventDefault();e.stopPropagation();lcClose(true)}
 else if(e.key==='Tab')lcClose(false)
 else if(lcChar(e)){e.preventDefault();lcType(e.key)}}
function lcButtonKey(e){if(e.key==='ArrowDown'||e.key==='ArrowUp'){e.preventDefault();lcOpen()}else if(lcChar(e)){e.preventDefault();lcOpen();lcType(e.key)}}
/* search: the results are a panel over the main pane; the page under it stays */
function lcPlaceHits(){const f=document.querySelector('#lc .find'),p=document.getElementById('hits');if(!f||!p)return;const r=f.getBoundingClientRect(),side=document.querySelector('.side');
 if(lcPhone()||!side||side.offsetParent===null){p.style.left='16px';p.style.width=(innerWidth-32)+'px';p.style.top=(r.bottom+8)+'px';p.style.setProperty('--hy',(r.bottom+8)+'px')}
 else{const l=side.getBoundingClientRect().right+12;p.style.left=l+'px';p.style.width=Math.min(620,innerWidth-l-16)+'px';p.style.top=r.top+'px';p.style.setProperty('--hy',r.top+'px')}}
function lcHitsOpen(){const p=document.getElementById('hits');if(!p)return;lcClose(false);p.hidden=false;lcPlaceHits()}
function lcHitsClose(clear){const p=document.getElementById('hits');if(!p)return;SQ='';if(!p.hidden){p.hidden=true;p.replaceChildren()}if(clear){const q=document.getElementById('q');if(q)q.value=''}}
const lcHitRows=()=>[...document.querySelectorAll('#hits .rw')].map(r=>r.querySelector('button,input,select,[tabindex="0"]')).filter(Boolean);
function lcSearchKey(e){const p=document.getElementById('hits');
 if(e.key==='Escape'){e.preventDefault();lcHitsClose(true)}
 else if(e.key==='ArrowDown'&&p&&!p.hidden){e.preventDefault();const r=lcHitRows();if(r[0])r[0].focus()}
 else if(e.key==='Enter'&&e.target.value.trim().length>=2){e.preventDefault();const g=document.querySelector('#hits .rw .r.go');if(g)g.click();else{const r=lcHitRows();if(r[0])r[0].focus()}}}
function lcHitsKey(e){if(e.key==='Escape'){e.preventDefault();lcHitsClose(true);const q=document.getElementById('q');if(q)q.focus();return}
 if((e.key!=='ArrowDown'&&e.key!=='ArrowUp')||/^(INPUT|SELECT|TEXTAREA)$/.test(e.target.tagName))return;
 const r=lcHitRows(),i=r.findIndex(x=>x===e.target||x.closest('.rw').contains(e.target));e.preventDefault();
 if(e.key==='ArrowDown'){if(r[i+1])r[i+1].focus()}else if(i>0)r[i-1].focus();else{const q=document.getElementById('q');if(q)q.focus()}}
function lcFocusSearch(){const q=document.getElementById('q');if(!q||document.querySelector('dialog[open]'))return;const m=document.getElementById('main');if(lcPhone()&&m)m.scrollTo({top:0});lcClose(false);q.focus();q.select()}
/* the whole block: selector and search; on a phone it moves into the top of the main pane (one set of elements, so the ids stay unique) */
function lcBlock(){LC.sig='';LC.menuSig='';LC.open=false;clearInterval(LC.timer);
 const btn=h('button',{type:'button',id:'pick',class:'rsb','aria-haspopup':'listbox','aria-expanded':'false','aria-controls':'menu','aria-label':T('Pick your robot'),onclick:lcToggle,onkeydown:lcButtonKey}),
  menu=h('div',{id:'menu',class:'rsl',role:'listbox','aria-label':T('Pick your robot'),hidden:true,onkeydown:lcMenuKey}),
  hits=h('div',{id:'hits',class:'hits',role:'region','aria-label':T('Search settings'),hidden:true,onkeydown:lcHitsKey,onclick:e=>{if(e.target.closest('.r.go'))setTimeout(()=>lcHitsClose(true),0)}}),
  input=h('input',{type:'search',id:'q',name:'q','aria-label':T('Search settings'),'aria-controls':'hits',placeholder:T('Search'),autocomplete:'off',spellcheck:'false',oninput:e=>showHits(e.target.value.trim()),onkeydown:lcSearchKey,onfocus:e=>{const v=e.target.value.trim();if(v.length>=2&&hits.hidden)showHits(v)}});
 return h('div',{class:'lc',id:'lc'},h('div',{class:'rsw'},btn,menu),h('div',{class:'find',role:'search'},SVG(IC.search),input,h('span',{class:'kbd','aria-hidden':'true'},/Mac|iPhone|iPad/.test(navigator.platform||'')?'\u2318K':'Ctrl K')),hits)}
function lcPlace(){const b=document.getElementById('lc');if(!b)return;let moved=false;
 if(lcPhone()){const col=document.querySelector('#main .col');if(col&&b.parentElement!==col){col.prepend(b);moved=true}}
 else{const side=document.querySelector('.side');if(side&&b.parentElement!==side){const br=side.querySelector('.brand');if(br)br.after(b);else side.prepend(b);moved=true}}
 if(moved){lcClose(false);lcHitsClose(false)}}
if(!window.__lcInit){window.__lcInit=1;
 document.addEventListener('click',e=>{const t=e.target;if(LC.open&&!t.closest('#menu,#pick'))lcClose(false);const p=document.getElementById('hits');if(p&&!p.hidden&&!t.closest('#hits,#lc .find'))lcHitsClose(false)});
 document.addEventListener('keydown',e=>{if((e.metaKey||e.ctrlKey)&&!e.altKey&&String(e.key).toLowerCase()==='k'){e.preventDefault();lcFocusSearch()}});
 document.addEventListener('scroll',e=>{if(e.target&&e.target.id==='main'){lcClose(false);const p=document.getElementById('hits');if(p&&!p.hidden)lcPlaceHits()}},true);
 addEventListener('resize',()=>{lcClose(false);const p=document.getElementById('hits');if(p&&!p.hidden)lcPlaceHits()});
 const mq=matchMedia('(max-width:760px)');if(mq.addEventListener)mq.addEventListener('change',lcPlace)}
"""

JS = _JS
