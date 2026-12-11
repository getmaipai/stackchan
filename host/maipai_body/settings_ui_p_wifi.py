# ruff: noqa: E501
# Placement: host dashboard (the Wi-Fi network picker of the install sheet and wizard; the scan is wifi_scan.py, scanned on this computer only)
"""``wifiPicker(input)``: a list of nearby networks (strongest first, signal bars, a lock for a secured one), "Other network..." for a hidden name, a
Refresh button, the network this computer is on preselected when the robot can join it, and a plain line on every network that is 5 GHz only
("This robot can only join 2.4 GHz networks."). ``input`` is the text field that holds the chosen name; it stays the one source of truth, so the
sheet and the wizard read it as before. When the scan does not work the page shows one plain line and the field, so typing always works."""

JS = r"""
/* ---- Wi-Fi network picker (settings_ui_p_wifi.py) ---- */
function wifiBars(n){const s=h('span',{class:'wfb','aria-hidden':'true'});for(let i=1;i<=4;i++)s.append(h('i',{class:i<=n?'on':''}));return s}
function wifiPicker(inp,opt){opt=opt||{};
 const box=h('div',{class:'wfp'}),list=h('div',{class:'wfl',role:'radiogroup','aria-label':T('Choose your Wi-Fi network')}),note=h('p',{class:'wzp wfn',role:'status'});
 let data=null,other=false,asking=false;
 const setv=v=>{inp.value=v;inp.dispatchEvent(new Event('input',{bubbles:true}))},pick=n=>{setv(n);other=false;draw()};
 function row(n){const sel=inp.value===n.ssid&&!other,b=h('button',{type:'button',class:'wfr'+(sel?' sel':'')+(n.ok?'':' off'),role:'radio','aria-checked':String(sel),'aria-disabled':n.ok?null:'true',disabled:!n.ok,onclick:()=>pick(n.ssid)},
  h('span',{class:'wfs'},n.ssid),n.ok?wifiBars(n.bars):null,n.secure?h('span',{class:'wfk','aria-label':T('Password needed')},SVG(IC.lock)):null);
  return n.ok?b:h('div',{class:'wfx'},b,h('span',{class:'wfw'},T('This robot can only join 2.4 GHz networks.')))}
 function draw(){list.replaceChildren();note.textContent='';
  if(!data){note.textContent=asking?T('Asking your robot to look for Wi-Fi networks (about 10 seconds)'):T('Looking for Wi-Fi networks near your robot...');inp.hidden=true;box.replaceChildren(h('div',{class:'wfsk','aria-hidden':'true'},h('i'),h('i'),h('i')),note,inp);return}
  const scanned=data.ok&&data.networks&&data.networks.length;
  if(scanned){for(const n of data.networks)list.append(row(n));
   list.append(h('button',{type:'button',class:'wfr wfo'+(other?' sel':''),role:'radio','aria-checked':String(other),onclick:()=>{other=true;setv('');draw();inp.focus()}},h('span',{class:'wfs'},T('Other network...'))));
   if(data.current&&data.current_ok===false)note.textContent=data.suggest?T("Your computer's network is 5 GHz only. Try {name}, its 2.4 GHz network.").replace('{name}',data.suggest):T('This robot can only join 2.4 GHz networks.')}
  else note.textContent=data.reason||T('net_error');
  inp.hidden=scanned&&!other;
  box.replaceChildren(...[scanned?list:null,note.textContent?note:null,scanned&&other?h('label',{class:'wfl2',for:inp.id},T('Wi-Fi name')):null,inp,h('button',{type:'button',class:'btn wfre',onclick:load},T('Refresh'))].filter(Boolean))}
 async function load(){data=null;asking=false;draw();const r=await api('/api/stackchan/install/wifi');data=r.ok&&r.d?r.d:{ok:false,networks:[],reason:T('net_error')};
  if(!data.ok&&opt.robot){asking=true;data=null;draw();const q=await api('/api/stackchan/install/wifi-robot',{});asking=false;  /* the computer cannot list networks: ask the robot on the cable (the install flow only, never the watch); any failure falls back to typing with the plain reason */
   data=q.ok&&q.d?(q.d.ok?q.d:q.d):{ok:false,networks:[],reason:T('net_error')}}
  if(!inp.value&&data.ok&&data.current&&data.current_ok)setv(data.current);
  else if(!inp.value&&data.ok&&data.suggest)setv(data.suggest);
  other=!!inp.value&&data.ok&&!(data.networks||[]).some(n=>n.ssid===inp.value);draw()}
 box.secureOf=name=>{const n=data&&data.ok&&(data.networks||[]).find(x=>x.ssid===name);return n?!!n.secure:null};
 load();return box}
"""

CSS = """
.wfl{display:grid;gap:6px;margin:0 0 10px}.wfr{display:flex;align-items:center;gap:10px;width:100%;min-height:44px;padding:0 14px;border:1px solid var(--sep);border-radius:12px;background:var(--grp);color:var(--fg);font:500 16px/1.2 var(--font);text-align:left;cursor:pointer}
.wfr.sel{border-color:var(--ac);box-shadow:0 0 0 2px var(--ac) inset}.wfr:focus-visible{outline:2px solid var(--ac);outline-offset:2px}.wfr.off{opacity:.55;cursor:not-allowed}.wfs{flex:1;min-width:0;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.wfb{display:inline-flex;align-items:flex-end;gap:2px;height:16px}.wfb i{display:block;width:4px;background:var(--sep);border-radius:1px}.wfb i:nth-child(1){height:5px}.wfb i:nth-child(2){height:8px}.wfb i:nth-child(3){height:12px}.wfb i:nth-child(4){height:16px}.wfb i.on{background:var(--fg)}
.wfk svg{width:16px;height:16px;stroke:var(--mut);fill:none;stroke-width:2}.wfx{display:grid;gap:2px}.wfw{padding:0 14px;color:var(--mut);font-size:13px}.wfn{margin:0 0 8px;color:var(--mut)}.wfsk{display:grid;gap:6px;margin:0 0 10px}.wfsk i{display:block;height:44px;border-radius:12px;background:linear-gradient(90deg,var(--grp2) 25%,var(--sep) 50%,var(--grp2) 75%);background-size:200% 100%;animation:wfsh 1.2s linear infinite}@keyframes wfsh{from{background-position:200% 0}to{background-position:-200% 0}}@media (prefers-reduced-motion:reduce){.wfsk i{animation:none}}.wfl2{display:block;margin:2px 0 6px;color:var(--mut);font:600 15px/1.2 var(--font);text-align:left}.wfre{width:auto;margin-top:8px}.wfp{position:relative}.wzd.full .wfre{position:absolute;right:0;top:-40px;margin:0;min-height:34px;padding:0 14px;font-size:16px}.wzd.full .wfr{min-height:40px}.wzd.full .wfl{gap:4px;margin-bottom:6px}
"""
