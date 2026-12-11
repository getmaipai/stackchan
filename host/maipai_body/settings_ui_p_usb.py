# ruff: noqa: E501
# Placement: host dashboard (USB-first Home: the empty Home, the unadopted robot card, the wizard buttons and the hidden recovery page)
"""USB first: Home asks for the USB-C cable and waits for the robot (docs/design/install-wizard.md, "USB first"; slice 1).

``emptyHome()`` is the welcome of a host with no robot: the headline "Plug your robot into this computer with the USB-C cable.", the cable picture and a pulsing
dot with "Waiting for your robot...". ``usbPanel(empty)`` is the live part. It asks ``GET /api/stackchan/install/watch`` once a second while it is on the page and stops
the moment the page is left (its element is no longer connected). A robot on the cable turns into an unadopted card by itself: the robot picture, "New robot found" (or
"Found <name>" for a robot this host knows), the last five characters of the chip id and one big button (Adopt, or Rebuild for a known robot). A USB device that is not a
StackChan is one plain line. A robot that is in the bootloader or cannot be read also gets the reset-button sentence (``USBRESET``). If the watch route fails the
welcome stays and one plain line says the USB check is not available: Home is never blank.

Adopt, Rebuild and (for a known robot) Set up again from scratch open the full-screen install wizard of settings_ui_p_installwiz.py (``installWizard({mode, robot, port})``), which
pauses the watch while it is open and asks every setup question before it writes the robot.

The old hotspot Add a robot wizard and the ``/install`` page keep their code and routes. They are not in the menu; the hidden page ``#recovery`` (``recoveryPage``) lists
them (docs/dev/recovery-paths.md). The cable picture is ``assets/install/step-1-cable-and-port.svg``, embedded here as a data URI in an ``img`` because the host serves only the
brand and first-run asset folders and the picture carries its own style rules. Placement: host only."""

from __future__ import annotations

import base64
import json
from pathlib import Path

from maipai_body import settings_ui_p_installwiz

CABLE = "data:image/svg+xml;base64," + base64.b64encode((Path(__file__).parent / "assets" / "install" / "step-1-cable-and-port.svg").read_bytes()).decode("ascii")

_JS = r"""
/* ---- USB first Home (settings_ui_p_usb.py) ---- */
let USBPOLL_MS=1000; /* the watch is asked once a second while Home is shown (tests shorten it) */
const USBCABLE=__CABLE__,USBSTATES=['none','new','known','other','bootloader','unreadable'];
const USBRESET='If it does not show up: press and hold the small reset button on the robot for about 3 seconds, until its green light comes on, then let go and try again.';
const USBST={paused:false};
const usbShort=id=>id?'\u2026'+String(id).slice(-5):'';
function usbPic(){return h('span',{class:'usbart'},h('img',{src:USBCABLE,alt:T('A USB-C cable plugged into the back of the robot.'),width:480,height:360}))}
function usbWait(){return h('p',{class:'uwait',role:'status'},h('span',{class:'uw-d','aria-hidden':'true'}),h('span',{class:'uw-t'},T('Waiting for your robot...')))}
/* the unadopted robot card of a robot on the cable (the watch answer d): picture, title, last five characters of the chip id, one big button */
function usbCard(d){const known=d.state==='known'&&d.robot,name=known?(d.robot.name||'').trim():'';
  return h('div',{class:'usbcard','data-state':d.state},h('span',{class:'ucart'},artEl('robot-hero')),
    h('h3',{class:'ucn'},known?T('Found {name}').replace('{name}',name||usbShort(d.chip_id)):T('New robot found')),
    d.chip_id?h('p',{class:'ucid'},usbShort(d.chip_id)):null,
    d.state==='bootloader'||d.state==='unreadable'?h('p',{class:'ucreset'},T(USBRESET)):null,
    h('button',{type:'button',class:'btn pri ucb',onclick:()=>usbAdopt(d)},known?T('Rebuild'):T('Adopt')),
    known?h('button',{type:'button',class:'btn ucs',onclick:()=>usbAdopt(d,'scratch')},T('Set up again from scratch')):null)}
/* the live part of Home: asks the watch while it is on the page. empty: the welcome of a host with no robot (headline, picture, waiting dot, the plain line when the check fails). */
function usbPanel(empty){const box=h('div',{class:'usbp'+(empty?' uwel':'')});let sig='',tries=0,seen=false;
  const draw=async d=>{const key=d?[d.state,d.chip_id,d.port,d.robot&&d.robot.name].join('|'):'x';if(key===sig)return;sig=key;
    const card=d&&['new','known','bootloader','unreadable'].includes(d.state);if(card)await loadArt(['robot-hero']);if(!box.isConnected)return;
    const other=d&&d.state==='other'?h('p',{class:'uother',role:'status'},T('This USB device is not a @@bot@@.')):null;
    if(!empty){box.replaceChildren(...[card?usbCard(d):null,other].filter(Boolean));return}
    box.replaceChildren(...(card?[usbCard(d)]:[h('h2',{class:'hetitle'},T('Plug your robot into this computer with the USB-C cable.')),usbPic(),d?usbWait():null,other,d?null:h('p',{class:'unote',role:'status'},T('The USB check is not available. Restart the host and try again.'))].filter(Boolean)))};
  const tick=async()=>{if(!box.isConnected){if(seen||++tries>40)return;setTimeout(tick,50);return}seen=true;
    if(!USBST.paused){let d=null;try{const r=await api('/api/stackchan/install/watch');if(r&&r.ok&&r.d&&USBSTATES.includes(r.d.state))d=r.d}catch(e){}
      if(!box.isConnected)return;await draw(d)}
    if(box.isConnected)setTimeout(tick,USBPOLL_MS)};
  if(empty)box.append(h('h2',{class:'hetitle'},T('Plug your robot into this computer with the USB-C cable.')),usbPic(),usbWait());
  setTimeout(tick,0);return box}
/* the welcome of an empty Home: never blank, whatever the watch does */
async function emptyHome(){return h('div',{class:'hempty wel usbwel'},usbPanel(true),h('p',{class:'wpriv'},T('No cloud. No account.')))}
/* Adopt, Rebuild and Set up again from scratch open the full-screen install wizard (settings_ui_p_installwiz.py); it pauses the watch while it is open */
function usbAdopt(d,mode){const known=d.state==='known'&&d.robot;installWizard({mode:mode||(known?'rebuild':'new'),robot:known?d.robot:null,port:d.port,chip_id:d.chip_id})}
/* the hidden page #recovery: the old ways, for when the USB cable does not work. Not in the menu, not in the search. */
async function recoveryPage(v){
  add(v,h('div',{class:'dt'},h('button',{type:'button',class:'back',onclick:()=>nav('home')},SVG(IC.back),T('Home'))),h('h1',{class:'lt'},T('Recovery')),h('p',{class:'sub'},T('Older ways to set up a robot. Use them if USB does not work.')),
    h('div',{class:'rows recovery'},h('button',{type:'button',class:'r go rhot',onclick:()=>addRobot({fresh:true})},h('span',{class:'rl'},T("Set up with the robot's own Wi-Fi")),chev()),
      h('a',{class:'r go rinst',href:'/install'},h('span',{class:'rl'},T('Open the install page')),chev())))}
"""

JS = _JS.replace("__CABLE__", json.dumps(CABLE))

CSS = """
.usbp.uwel{display:flex;flex-direction:column;align-items:center;gap:clamp(8px,2vh,18px);width:100%}
#pick[hidden]{display:none}
.hempty .usbp .hetitle{font-size:clamp(24px,3.4vw,40px);text-wrap:balance;margin:0}
.usbart{display:block;width:min(420px,88vw,48vh);margin:2px auto}.usbart img{display:block;width:100%;height:auto;border-radius:18px}
.uwait{display:flex;align-items:center;justify-content:center;gap:10px;margin:0;color:var(--mut);font:600 clamp(17px,2.4vw,20px)/1.3 var(--font)}
.uwait .uw-d{width:12px;height:12px;border-radius:50%;background:var(--ac);flex:none;animation:uwpulse 1.6s ease-in-out infinite}
@keyframes uwpulse{0%,100%{transform:scale(.7);opacity:.45}50%{transform:scale(1.15);opacity:1}}
.uother,.unote{margin:0;max-width:30em;color:var(--mut);font-size:clamp(16px,2.2vw,18px);line-height:1.45;text-align:center}
.unote{color:var(--fg);font-weight:600}
.usbcard{display:flex;flex-direction:column;align-items:center;gap:10px;box-sizing:border-box;width:min(440px,100%);margin:0 auto 24px;padding:22px 18px 20px;border-radius:22px;background:var(--grp);text-align:center}
.usbcard .ucart svg{display:block;height:clamp(110px,22vh,170px);width:auto}
.usbcard .ucn{margin:0;font:700 clamp(24px,4vw,30px)/1.15 var(--font);letter-spacing:-.02em;overflow-wrap:anywhere}
.usbcard .ucid{margin:0;color:var(--mut);font:600 16px/1.2 var(--font);font-variant-numeric:tabular-nums}
.usbcard .ucreset{margin:0;max-width:26em;color:var(--fg);font-size:16px;line-height:1.45;padding:10px 12px;border-radius:14px;background:var(--grp2)}
.usbcard .btn.ucb{width:100%;min-height:58px;font-size:20px;border-radius:18px;background:var(--ac);color:var(--on-ac);border-color:transparent}
.usbcard .btn.ucb:focus-visible{outline:2px solid var(--ac);outline-offset:3px}
.usbhint{margin:0 0 20px;color:var(--mut);font-size:15px;line-height:1.45}
.usbcard .btn.ucs{width:100%;min-height:48px;background:none;border-color:var(--sep);color:var(--fg)}
.recovery a.r{color:inherit;text-decoration:none}
@media (prefers-reduced-motion:reduce){
 .uwait .uw-d{animation:none}
}
"""
CSS += settings_ui_p_installwiz.CSS  # the install wizard's own styles (CSS is not found by file name like the page code)
