# ruff: noqa: E501
# Placement: host dashboard (the Home page: a dashboard of all robots)
"""Home, the first page of the dashboard: a dashboard of all robots, calm and sparse.

Which robot appears (lane homerules): Home lists the units with an approved record in the host's pairing file. A unit that connects without one is only a pending
request; it is an unadopted Found a robot card with a hint to plug it in with the USB cable and no button (the list comes from /api/stackchan/pairings/found) and never a hero or a robot card. A robot on the
USB cable is an unadopted card too (settings_ui_p_usb.py: Adopt or Rebuild). Nothing else is discovered by itself. An approved robot that is offline and was last seen over 30 days ago sits closed under Details, Previously seen. Nothing at all is the USB-first welcome (settings_ui_p_usb.py): plug in the USB-C cable and wait. The selected robot is a hero card: a live face in its current style and color (the same ``Face`` canvas the Look page draws; a still face when the robot is
offline), its name, an online dot, the battery, the version line, the Get started progress ring while a required step is open, a quiet notice (Not adopted yet) while
it holds no pairing key, and quick actions (``ACTIONS``). The other robots are small cards (a face thumbnail, the name, the dot and the battery); a tap selects that robot
and it becomes the hero. Get started lists only the required steps and goes away when they are done; then a quiet line says to plug the next robot in with the USB-C cable. The data is
what the page already reads (the robot list ``UNITS``, the overview and the face view of each robot) plus the found list. A phone gets the hero on top and the small cards
in a row that wraps, and a compact dashboard language control at the very top (maipai_bot_host/settings_ui/p_dashlang.py)."""

from __future__ import annotations

import json

# The quick actions of the hero: label (an i18n key), icon (the engine's IC table, maipai_bot_host/settings_ui/shell.py), route. Wi-Fi and Remote control are the two the owner named; the third is the
# Personalize page because the dashboard has no Talk page of its own (talking to the robot is a row of Remote control).
ACTIONS = [
    {"label": "Wi-Fi", "icon": "wifi", "to": "network/wifi"},
    {"label": "Remote control", "icon": "remote", "to": "control/remote"},
    {"label": "Personalize", "icon": "face", "to": "personalize"},
]

CSS = """
.hero{display:grid;grid-template-columns:minmax(0,220px) minmax(0,1fr);gap:20px;align-items:center;padding:18px;margin:0 0 24px;border-radius:20px;background:var(--grp)}
.hero .hf{border-radius:14px;overflow:hidden;background:#000;line-height:0}
.hero .hf canvas{width:100%;height:auto;aspect-ratio:4/3;display:block}
.hero .hh{display:flex;align-items:center;justify-content:space-between;gap:14px}
.hero .hi{min-width:0}.hero .hn{font:700 28px/1.15 var(--font);letter-spacing:-.02em;overflow-wrap:anywhere}
.hero .hs{display:flex;align-items:center;flex-wrap:wrap;gap:6px;color:var(--mut);font-size:15px;line-height:1.5}
.hero .hs .dotl,.rc .rs .dotl{width:10px;height:10px;border-radius:50%;background:var(--mut);flex:none}.hero .hs .dotl.on,.rc .rs .dotl.on{background:var(--ok)}
.hero .hm{margin-top:8px}
.mchip{display:inline-flex;align-items:center;gap:8px;min-height:40px;padding:0 14px 0 12px;border:0;border-radius:99px;background:var(--hover);color:var(--fg);font:500 14px/1 var(--font);cursor:pointer;transition:background .15s;max-width:100%}
.mchip:hover{background:color-mix(in srgb,var(--hover) 70%,var(--ac))}.mchip:focus-visible{outline:2px solid var(--ac);outline-offset:2px}
.mchip .dotl{width:10px;height:10px;border-radius:50%;flex:none;background:var(--ok)}.mchip.update_available .dotl{background:var(--warn)}.mchip.downloading .dotl{background:var(--ac)}.mchip.failed .dotl{background:var(--bad)}
.mchip .mct{color:var(--mut)}
.hero .ring{width:60px;height:60px;flex:none}
.hero .qas{display:flex;flex-wrap:wrap;gap:8px;margin-top:16px}
.qa{display:inline-flex;align-items:center;gap:8px;min-height:44px;padding:0 14px 0 8px;border:0;border-radius:12px;background:var(--hover);color:var(--fg);font:500 15px/1 var(--font);cursor:pointer;transition:background .15s}
.qa:hover{background:color-mix(in srgb,var(--hover) 70%,var(--ac))}.qa:focus-visible,.rc:focus-visible{outline:2px solid var(--ac);outline-offset:2px}
.qa .ri{width:28px;height:28px;border-radius:8px;background:var(--ac);color:var(--on-ac);display:grid;place-items:center}
.qa .ri svg{width:16px;height:16px;stroke:currentColor;fill:none;stroke-width:1.9;stroke-linecap:round;stroke-linejoin:round}
.rcs{display:flex;flex-wrap:wrap;gap:12px;margin:0 0 28px}
.rcwrap{display:flex;flex-direction:column;gap:8px;flex:0 1 170px;min-width:130px;box-sizing:border-box;padding:10px;border-radius:16px;background:var(--grp)}
.rc{display:flex;flex-direction:column;gap:8px;width:100%;min-width:0;min-height:44px;box-sizing:border-box;padding:0;border:0;background:transparent;color:var(--fg);font:400 15px/1.3 var(--font);text-align:left;cursor:pointer;transition:transform .15s}
.rc:hover{background:color-mix(in srgb,var(--grp) 92%,var(--ac))}.rc:active{transform:scale(.98)}
.rcwrap:hover{background:color-mix(in srgb,var(--grp) 92%,var(--ac))}
.rc .rf{border-radius:10px;overflow:hidden;background:#000;line-height:0}.rc .rf canvas{width:100%;height:auto;aspect-ratio:4/3;display:block}
.rc .rn{font:600 16px/1.2 var(--font);overflow-wrap:anywhere}
.rc .rs{display:flex;align-items:center;gap:6px;color:var(--mut);font-size:13px}
.hero .cardnotice,.rcwrap .cardnotice{margin:0;color:var(--mut);font-size:13px;line-height:1.4}
.hero .cardaction,.rcwrap .cardaction{align-self:flex-start;min-height:36px;padding:0 12px;border:1px solid var(--sep);border-radius:10px;background:var(--grp2);color:var(--fg);font:500 14px/1 var(--font);cursor:pointer}
.hero .cardaction:focus-visible,.rcwrap .cardaction:focus-visible{outline:2px solid var(--ac);outline-offset:2px}
.rc.add{align-items:center;justify-content:center;border:1.5px dashed var(--sep);background:none;color:var(--mut);text-align:center}
.rc.add svg{width:26px;height:26px;stroke:currentColor;fill:none;stroke-width:1.8;stroke-linecap:round}
.rc.fc{cursor:default;flex-basis:260px;gap:10px}.rc.fc .fch{margin:0;color:var(--mut);font-size:14px;line-height:1.45}.rc.fc:hover{background:var(--grp)}.rc.fc:active{transform:none}
.hero .pnote{margin-top:12px;color:var(--mut);font-size:14px;line-height:1.45}.hero .pnote .pnl{margin:0 0 8px}.hero .pnote .pnb{margin:0}
.hempty{display:flex;flex-direction:column;align-items:center;gap:clamp(8px,2vh,18px);text-align:center;padding:clamp(4px,2vh,20px) 0 20px;margin:0 0 24px}
.srh{position:absolute;width:1px;height:1px;margin:-1px;padding:0;overflow:hidden;clip:rect(0 0 0 0);white-space:nowrap;border:0}
.hempty .hetitle{font:700 clamp(32px,6vw,48px)/1.1 var(--font);letter-spacing:-.03em;margin:4px 0 0}
.hempty .hesub{margin:0;color:var(--mut);font-size:clamp(18px,2.4vw,21px);line-height:1.45;max-width:28em}
.whero{width:min(270px,68vw,32vh);margin:2px auto}.whero .art svg{display:block;width:100%;height:auto}
.rbt .blink{transform-box:fill-box;transform-origin:center;animation:rblink 5.5s ease-in-out infinite}
@keyframes rblink{0%,93%,100%{transform:scaleY(1)}96%{transform:scaleY(.08)}}
.wcta{display:flex;flex-direction:column;align-items:center;gap:4px}
.hempty .btn.pri{background:var(--ac);color:var(--on-ac);min-height:58px;padding:0 38px;font-size:20px;border-radius:18px;border-color:transparent}
.hempty .btn.pri:focus-visible,.wlink:focus-visible{outline:2px solid var(--ac);outline-offset:3px}
.wlink{min-height:48px;padding:0 14px;border:0;background:none;color:var(--ac);font:500 17px/1 var(--font);cursor:pointer;border-radius:12px}.wlink:hover{text-decoration:underline}
.wcards{list-style:none;margin:8px 0 0;padding:0;display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:14px;width:100%;max-width:720px}
.wcard{position:relative;display:flex;flex-direction:column;align-items:center;gap:10px;padding:26px 16px 20px;border-radius:20px;background:var(--grp);text-align:center}
.wnum{position:absolute;top:12px;left:14px;width:26px;height:26px;border-radius:50%;background:var(--ac);color:var(--on-ac);font:700 14px/26px var(--font);text-align:center}
.wcard .art svg{display:block;width:44px;height:44px;color:var(--ac)}
.wct h3{font:600 18px/1.25 var(--font);margin:0}.wct p{margin:4px 0 0;color:var(--mut);font-size:15px;line-height:1.35}
.wadr{width:100%;max-width:560px;text-align:left}.wadr .addr{background:var(--grp)}.wadr .addr .addrv{background:var(--grp2)}
.wpriv{margin:4px 0 0;color:var(--mut);font-size:15px}
.addr{padding:14px 16px;border-radius:14px;background:var(--grp2)}.addr .addrt{margin:0 0 8px;font:600 15px/1.3 var(--font)}.addr .addro{margin:6px 0;color:var(--mut);text-transform:lowercase}
.addr .addrl{display:flex;gap:8px;align-items:center}.addr .addrv{flex:1 1 auto;min-width:0;box-sizing:border-box;min-height:48px;padding:0 12px;border-radius:10px;border:2px solid var(--sep);background:var(--grp);color:var(--fg);font:600 20px/1.2 var(--font);font-variant-numeric:tabular-nums}
.addr .addrv:focus{outline:0;border-color:var(--ac)}.addr .addrh{margin:8px 0 0;color:var(--mut);font-size:14px}.addr .addrh:empty{display:none}.addr.none .addrn{margin:0;color:var(--bad);font-weight:600}
.wzd .addr{margin:0 0 14px;background:var(--grp2)}.wzd .addr .addrv{background:var(--grp)}
.wzsteps{margin:0 0 12px;padding-left:22px}.wzsteps li{margin:0 0 8px}.wzsteps ul{margin:6px 0 0;padding-left:18px}
.more1{display:block;width:100%;min-height:44px;margin:0 0 20px;padding:0 4px;border:0;background:none;color:var(--mut);font:500 15px/1 var(--font);text-align:left;cursor:pointer}.more1:hover{color:var(--fg)}
details.prev{margin:0 0 24px;color:var(--mut);font-size:15px}details.prev summary{min-height:44px;display:flex;align-items:center;cursor:pointer}
details.prev .pvh{font:600 15px/1.4 var(--font);color:var(--fg);margin:4px 0}details.prev .pvr{display:flex;justify-content:space-between;gap:12px;padding:6px 0}
@media(max-width:760px){
 .hero{grid-template-columns:minmax(0,1fr);gap:16px;padding:14px}
 .hero .hf{max-width:320px;width:100%;margin:0 auto}
 .hero .hn{font-size:24px}
 .rcwrap{flex:1 1 140px;max-width:220px}
 .wcards{grid-template-columns:minmax(0,1fr);gap:10px}
 .wcard{flex-direction:row;text-align:left;padding:14px 16px 14px 56px;gap:14px}.wnum{top:50%;transform:translateY(-50%)}.wcard .art svg{width:36px;height:36px}
}
@media (prefers-reduced-motion:reduce){
 .rbt .blink{animation:none}
}
"""

_JS = r"""
/* ---- Home: the robots dashboard (settings_ui_p_home.py) ---- */
const HOMEACT=__ACTIONS__;
/* the robot's face on a canvas, in its current style and color: live (it moves) for the hero of an online robot, a still picture for a thumbnail or an offline robot */
function faceThumb(u,v,w,live,look){v=v||{};const cv=h('canvas',{width:w,height:Math.round(w*3/4),role:'img','aria-label':T('preview')+': '+u.name});
  const f=new Face(cv,{recipe:(look&&look.recipe)||'bigeyes',captions:false,lang:v.lang||LANG,live:!!live});
  if(!live)f.drawOnce();return cv}
/* the Mini AI chip (maipai_bot_host/settings_ui/p_aipaths.py has the Updates block it opens): the tier name and one dot; green is current, amber an update, blue with the percent while it downloads, red a failed update. It shows only while MaiPai Mini AI is installed on this computer. */
function miniChipEl(k){const txt=k.state==='downloading'?T('Updating')+' '+(k.percent||0)+'%':T(k.text);
  const el=h('button',{type:'button',class:'mchip '+k.state,'data-state':k.state,'aria-label':T('Mini AI')+': '+T(k.label)+', '+txt,onclick:()=>{AIP.sel='setup';AIP.focus='updates';nav('ai','')}},h('span',{class:'dotl'}),h('span',{class:'mcl'},T('Mini AI')+' \u00b7 '+T(k.label)),h('span',{class:'mct'},txt));
  if(k.state==='downloading')setTimeout(async()=>{if(!el.isConnected)return;const r=await api('/api/stackchan/brain/mini-ai'),n=r.ok&&r.d&&r.d.chip;if(n&&n.show&&el.isConnected)el.replaceWith(miniChipEl(n))},2000);
  return el}
function miniChip(b){const k=b&&b.chip;return k&&k.show?h('div',{class:'hm'},miniChipEl(k)):null}
function statusLine(u,bat,ch){const on=!!u.online;return h('div',{class:'hs'},h('span',{class:'dotl'+(on?' on':'')}),on?T('Online'):T('Offline'),bat!=null?' \u00b7 '+T('Battery')+' '+bat+'%'+(ch?' \u26a1':''):'')}
/* the selected robot: face, name, status, battery, version, the Get started ring while it is incomplete, and the quick actions */
function heroCard(c,st){const u=UNIT,o=c.o,fw=c.x.fw,bat=o.battery?o.battery.percent:null;
  return h('div',{class:'hero'},h('div',{class:'hf'},faceThumb(u,c.v,480,!!u.online,c.fv&&c.fv.look)),
    h('div',{class:'hb'},h('div',{class:'hh'},h('div',{class:'hi'},h('div',{class:'hn'},u.name),statusLine(u,bat,o.battery&&o.battery.charging),h('div',{class:'hs'},lookLine(c.fv&&c.fv.look)),
      h('div',{class:'hs'},T('Version')+' '+((fw&&fw.version)||u.firmware_version||S['settings.firmware.unknown'])+(fw&&fw.build!=null?', '+T('build {n}').replace('{n}',fw.build):'')),miniChip(c.x.b)),
      st.left.length?ringEl(st.got,st.total):null),pairNote(c),...(u.online?cardNotices(u,o.saved,o.privacy):[]),
     h('div',{class:'qas'},HOMEACT.map(a=>h('button',{type:'button',class:'qa',onclick:tapTo(a.to)},h('span',{class:'ri'},SVG(IC[a.icon])),T(a.label))))))}
function cardNotices(u,saved,privacy){if(!u.online)return[];saved=saved||{};privacy=privacy||{};const nodes=[];
  if(privacy.mute===true){const src=privacy.mute_source,detail=src==='face'?T('(muted on the robot\'s face)'):T('(muted from the dashboard)');
    nodes.push(h('p',{class:'cardnotice',role:'status'},T('Muted: the robot does not listen.'),' ',detail),h('button',{type:'button',class:'cardaction',onclick:e=>{e.stopPropagation();unmuteRobot(u.device_id)}},T('Unmute')))}
  if(saved.volume===0)nodes.push(h('p',{class:'cardnotice',role:'status'},T('Volume is 0: the robot will not be heard.')),h('button',{type:'button',class:'cardaction',onclick:e=>{e.stopPropagation();raiseVolume(u.device_id)}},T('Raise')));
  nodes.push(h('p',{class:'cardnotice'},T('Tap the robot\'s face to mute or unmute.')));return nodes}
async function unmuteRobot(id){if(!await confirmBox({text:T('Turn the microphone on? The robot will listen again.'),okLabel:T('Unmute')}))return;
  const r=await save(unitPath(id,'device'),{mute:false},true);if(!r.ok)return;CXD.t=0;render()}
async function raiseVolume(id){const r=await save(unitPath(id,'device'),{volume:40},true);if(!r.ok)return;CXD.t=0;render()}
/* the quiet notice under the name while a connected robot holds no pairing key: one line and no button (the one primary Pair now is the Get started step, which stays open until the key exists; a robot that cannot be asked, such as an offline one, says nothing) */
function pairNote(c){const ps=c.x.ps;if(!UNIT||!ps||!ps.button||(ps.state!=='unit_unpaired'&&ps.state!=='host_unpaired'))return null;
  return h('div',{class:'pnote'},h('p',{class:'pnl'},T('Not adopted yet. Plug it in with the USB cable.')))}
function lookLine(look){return look&&look.message||T('Look: {look} {label}').replace('{look}',T(look&&look.mode||'character')).replace('{label}',(look&&look.label)||'')}
function robotCard(u,info){info=info||{};
  return h('div',{class:'rcwrap'},h('button',{type:'button',class:'rc','aria-label':u.name+', '+(u.online?T('Online'):T('Offline')),onclick:()=>pick(u.device_id)},
   h('span',{class:'rf'},faceThumb(u,info.vals,240,false,info.look)),h('span',{class:'rn'},u.name),
   h('span',{class:'rs'},h('span',{class:'dotl'+(u.online?' on':'')}),u.online?T('Online'):T('Offline'),info.bat!=null?' \u00b7 '+info.bat+'%':''),h('span',{class:'rs'},lookLine(info.look))),...cardNotices(u,info.saved,info.privacy))}
/* battery and face of a robot that is not selected: the overview (online robots only) and the face view the page already reads */
async function cardInfo(u){const[ov,fv]=await Promise.all([u.online?api(unitPath(u.device_id,'overview')):null,faceView(u.device_id)]);
  return{bat:ov&&ov.ok&&ov.d.battery?ov.d.battery.percent:null,vals:fv&&fv.values?fv.values:{},look:fv&&fv.look,saved:ov&&ov.ok?ov.d.saved:{},privacy:ov&&ov.ok?ov.d.privacy:{}}}
/* a unit that knocked and is not adopted: an unadopted card with a hint and no button (no digits: the way to set it up fully is the USB cable); the name comes from its hello when the host has it, the rest is the last five characters of its id */
function foundCard(f){return h('div',{class:'rc fc'},h('span',{class:'rn'},T('Found a robot')),h('span',{class:'rs'},(f.name?f.name+' ':'')+'\u2026'+f.short),h('p',{class:'fch'},T('This robot already has software. To set it up fully, plug it in with the USB cable.')))}
/* emptyHome() and usbPanel() are in settings_ui_p_usb.py: the USB-first welcome and the unadopted USB robot card */
/* an offline robot not seen for over 30 days is no card and never a hero: it waits closed under Details */
function isOld(u){return !u.online&&u.last_seen>0&&Date.now()/1000-u.last_seen>30*86400}
function previouslySeen(list){return h('details',{class:'prev'},h('summary',{},T('Details')),h('div',{class:'pvb'},h('div',{class:'pvh'},T('Previously seen')),
  ...list.map(u=>h('div',{class:'pvr'},h('span',{class:'rn'},u.name),h('span',{class:'rs'},new Date(u.last_seen*1000).toLocaleDateString())))))}
async function homePage(v){const f=FRONT.home;v.dataset.home='';add(v,h('div',{class:'dltop'},dashLangPicker('top')),h('h1',{class:'srh'},T(f.title)));
  const old=UNITS.filter(isOld),live=UNITS.filter(u=>!isOld(u));
  if(UNIT&&isOld(UNIT)&&live.length){pick(live[0].device_id);return}
  const fr=await api('/api/stackchan/pairings/found'),found=fr&&fr.ok&&fr.d&&fr.d.found?fr.d.found:[];
  if(!live.length){add(v,await emptyHome(),...(found.length?[h('div',{class:'rcs'},found.map(foundCard))]:[]),...(old.length?[previouslySeen(old)]:[]));v.dataset.home='ready';return}
  const c=await cx(false,['b','tv','fw','ps']),st=startState(c),others=live.filter(u=>u.device_id!==UNIT.device_id);
  add(v,heroCard(c,st),fwLine(c.x.fw),usbPanel(false));
  if(found.length)add(v,h('div',{class:'rcs'},found.map(foundCard)));
  if(others.length){const infos=await Promise.all(others.map(cardInfo));
    add(v,h('div',{class:'rcs'},others.map((u,i)=>robotCard(u,infos[i]))))}
  if(st.left.length)add(v,startCard(st));
  else if(!others.length)add(v,h('p',{class:'usbhint'},T('To add another robot, plug it in with the USB-C cable.')));
  if(old.length)add(v,previouslySeen(old));
  v.dataset.home='ready'}
"""

JS = _JS.replace("__ACTIONS__", json.dumps(ACTIONS))
