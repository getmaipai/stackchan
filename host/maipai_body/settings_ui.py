# ruff: noqa: E501
"""The look and the behavior of the settings page: styles, the live face drawing and every panel.

``render_page`` in ``settings_page`` fills ``__STRINGS__`` and ``__LANG__`` and adds the picture-face panel. The page
is plain HTML, CSS and JavaScript with no outside file, no font download and no network call except to this host.
Colors are tokens (CSS variables) that follow the browser's light or dark setting or the page's own switch.
"""

from __future__ import annotations

from pathlib import Path

from maipai_body.banner_shapes import banner_js
from maipai_body.overlay_shapes import overlay_js
from maipai_body.settings_ui_lock import JS_LOCK
from maipai_body.settings_ui_character import JS_CHARACTER
from maipai_body.settings_ui_family import JS_FAMILY
from maipai_body.settings_ui_link import JS_LINK
from maipai_body.settings_ui_wakemaker import JS_WAKEMAKER
from maipai_body.settings_ui_pages import JS_PAGES_FULL
from maipai_body.settings_ui_polish import JS_POLISH
from maipai_body.settings_ui_facewait import JS_FACEWAIT

CSS = r"""
:root{color-scheme:light dark;--bg:#f3f4f7;--rail:#ffffff;--card:#ffffff;--card2:#f1f2f6;--line:#dcdfe6;--fg:#15171c;--muted:#5b616e;--accent:#35c79a;--on-accent:#06130e;--ok:#14855f;--warn:#9a6200;--bad:#b3261e;--shadow:0 1px 2px rgba(20,24,40,.06),0 12px 32px -16px rgba(20,24,40,.18);--screen:#000;--r:20px}
@media (prefers-color-scheme:dark){:root:not([data-theme=light]){--bg:#0b0c0f;--rail:#101216;--card:#15171c;--card2:#1c1f26;--line:#262a32;--fg:#eceef2;--muted:#9aa1ad;--ok:#5fe0b5;--warn:#f0b64a;--bad:#ff8f86;--shadow:0 1px 2px rgba(0,0,0,.4),0 16px 40px -18px rgba(0,0,0,.7)}}
:root[data-theme=dark]{color-scheme:dark;--bg:#0b0c0f;--rail:#101216;--card:#15171c;--card2:#1c1f26;--line:#262a32;--fg:#eceef2;--muted:#9aa1ad;--ok:#5fe0b5;--warn:#f0b64a;--bad:#ff8f86;--shadow:0 1px 2px rgba(0,0,0,.4),0 16px 40px -18px rgba(0,0,0,.7)}
:root[data-theme=light]{color-scheme:light}
*{box-sizing:border-box}
html{-webkit-text-size-adjust:100%}
body{margin:0;background:var(--bg);color:var(--fg);font:16px/1.5 system-ui,-apple-system,"Segoe UI",Roboto,sans-serif;min-height:100vh}
h1,h2,h3,p{margin:0}
button,input,select,textarea{font:inherit;color:inherit}
:focus-visible{outline:3px solid var(--accent);outline-offset:2px}
.skip{position:absolute;left:-999px;top:8px;background:var(--accent);color:var(--on-accent);padding:8px 14px;border-radius:12px;z-index:50}
.skip:focus{left:8px}
.app{display:grid;grid-template-columns:240px minmax(0,1fr);min-height:100vh}
.rail{position:sticky;top:0;height:100vh;background:var(--rail);border-right:1px solid var(--line);padding:24px 14px;display:flex;flex-direction:column;gap:20px}
.brand{display:flex;align-items:center;gap:12px;padding:0 10px;font-weight:700;font-size:1.05rem;letter-spacing:-.01em}
.logo{width:36px;height:36px;border-radius:12px;background:#000;display:grid;place-items:center;box-shadow:0 0 22px -4px var(--accent)}
.logo i{display:block;width:6px;height:10px;border-radius:3px;background:var(--accent);margin:0 3px;box-shadow:0 0 8px var(--accent)}
.logo{display:flex;align-items:center;justify-content:center}
.nav{display:flex;flex-direction:column;gap:4px}
.nav button{display:flex;align-items:center;gap:12px;min-height:46px;padding:0 14px;border:0;border-radius:14px;background:none;cursor:pointer;color:var(--muted);text-align:left;font-weight:600}
.nav button:hover{background:var(--card2);color:var(--fg)}
.nav button[aria-current=page]{background:color-mix(in srgb,var(--accent) 18%,transparent);color:var(--fg);box-shadow:inset 0 0 0 1.5px color-mix(in srgb,var(--accent) 60%,transparent)}
.nav svg{width:22px;height:22px;flex:none;stroke:currentColor;fill:none;stroke-width:1.8;stroke-linecap:round;stroke-linejoin:round}
.railfoot{margin-top:auto;display:flex;flex-direction:column;gap:12px;padding:0 6px}
.main{min-width:0;padding:0 clamp(16px,3vw,40px) 64px;max-width:1240px;width:100%}
.top{position:sticky;top:0;z-index:20;background:color-mix(in srgb,var(--bg) 88%,transparent);backdrop-filter:blur(14px);padding:16px 0 12px;display:flex;flex-wrap:wrap;gap:12px;align-items:center;justify-content:space-between}
.chips{display:flex;gap:8px;overflow-x:auto;padding:4px 2px;scrollbar-width:none}
.chip{display:inline-flex;align-items:center;gap:10px;min-height:44px;padding:0 16px 0 12px;border-radius:999px;border:1.5px solid var(--line);background:var(--card);cursor:pointer;font-weight:600;white-space:nowrap}
.chip[aria-selected=true]{border-color:var(--chipc,var(--accent));box-shadow:0 0 0 3px color-mix(in srgb,var(--chipc,var(--accent)) 24%,transparent)}
.dot{width:12px;height:12px;border-radius:50%;background:var(--chipc,var(--accent));flex:none}
.state{font-size:.78rem;font-weight:600;color:var(--muted);display:inline-flex;align-items:center;gap:6px}
.state::before{content:"";width:8px;height:8px;border-radius:50%;background:var(--muted)}
.state.on{color:var(--ok)}.state.on::before{background:var(--ok);box-shadow:0 0 8px var(--ok)}
h1.title{font-size:clamp(1.5rem,3vw,2rem);letter-spacing:-.02em;margin:20px 0 4px}
.sub{color:var(--muted);max-width:68ch}
.panel{display:none;animation:rise .25s ease both}.panel.on{display:block}
@keyframes rise{from{transform:translateY(6px)}to{transform:none}}
.grid{display:grid;gap:18px;margin-top:18px;grid-template-columns:repeat(auto-fit,minmax(min(100%,340px),1fr));align-items:start}
.two{display:grid;gap:18px;margin-top:18px;grid-template-columns:minmax(0,1fr)}
@media(min-width:1100px){.two{grid-template-columns:minmax(380px,460px) minmax(0,1fr);align-items:start}.two>.sticky{position:sticky;top:84px}}
.stack{display:grid;gap:18px;align-content:start}
.card{background:var(--card);border:1px solid var(--line);border-radius:var(--r);padding:22px;box-shadow:var(--shadow);display:grid;gap:16px;align-content:start;min-width:0}
.card h3{font-size:1.05rem;letter-spacing:-.01em;display:flex;align-items:center;gap:10px;flex-wrap:wrap}
.hint{color:var(--muted);font-size:.9rem}
.badge{font-size:.72rem;font-weight:700;padding:3px 10px;border-radius:999px;background:var(--card2);color:var(--muted);border:1px solid var(--line)}
.banner{border-radius:14px;padding:12px 16px;background:color-mix(in srgb,var(--warn) 14%,var(--card));border:1px solid color-mix(in srgb,var(--warn) 40%,transparent);font-size:.92rem}
.banner.bad{background:color-mix(in srgb,var(--bad) 12%,var(--card));border-color:color-mix(in srgb,var(--bad) 40%,transparent)}
.screen{background:var(--screen);border-radius:22px;border:8px solid #23252b;overflow:hidden;line-height:0;box-shadow:0 0 90px -24px color-mix(in srgb,var(--accent) 60%,transparent),0 0 0 1px var(--line)}
.screen canvas{width:100%;height:auto;aspect-ratio:4/3;display:block}
.pv{display:grid;gap:14px}
.seg{display:flex;flex-wrap:wrap;gap:6px;background:var(--card2);padding:5px;border-radius:16px;border:1px solid var(--line)}
.seg button{flex:1 1 auto;min-height:40px;padding:0 14px;border:0;border-radius:12px;background:none;cursor:pointer;font-weight:600;color:var(--muted)}
.seg button[aria-checked=true]{background:var(--card);color:var(--fg);box-shadow:0 1px 3px rgba(0,0,0,.25),inset 0 0 0 1.5px var(--accent)}
.seg button:disabled{opacity:.5;cursor:not-allowed}
.row{display:flex;align-items:center;justify-content:space-between;gap:16px;min-height:48px}
.row .lbl{display:grid;gap:2px;min-width:0}
.row .lbl b{font-weight:600}
.row .lbl span{color:var(--muted);font-size:.86rem}
.sw{width:54px;height:32px;border-radius:999px;border:0;background:var(--line);position:relative;cursor:pointer;flex:none;transition:background .2s}
.sw::after{content:"";position:absolute;top:4px;left:4px;width:24px;height:24px;border-radius:50%;background:#fff;box-shadow:0 1px 3px rgba(0,0,0,.4);transition:transform .2s}
.sw[aria-checked=true]{background:var(--accent)}.sw[aria-checked=true]::after{transform:translateX(22px)}
.sw:disabled,.off{opacity:.5;cursor:not-allowed}
.slide{display:grid;gap:8px}
.slide .head{display:flex;justify-content:space-between;align-items:baseline;gap:12px}
.slide output{font-variant-numeric:tabular-nums;font-weight:700}
.slide .ends{display:flex;justify-content:space-between;color:var(--muted);font-size:.78rem}
input[type=color]{width:56px;height:46px;padding:3px;border-radius:14px;border:1.5px solid var(--line);background:var(--card2);cursor:pointer}
input[type=range]{width:100%;height:32px;accent-color:var(--accent);background:none;margin:0}
input[type=text],input[type=password],input[type=number],input[type=time],select,textarea{width:100%;min-height:46px;padding:10px 14px;border-radius:14px;border:1.5px solid var(--line);background:var(--card2);outline-offset:0}
textarea{resize:vertical;min-height:96px}
input:focus,select:focus,textarea:focus{border-color:var(--accent)}
label.f{display:grid;gap:6px;font-size:.88rem;color:var(--muted);font-weight:600}
.btn{min-height:46px;padding:0 20px;border-radius:14px;border:1.5px solid var(--line);background:var(--card2);cursor:pointer;font-weight:600;display:inline-flex;align-items:center;justify-content:center;gap:8px}
.btn:hover:not(:disabled){border-color:var(--accent)}
.btn.pri{background:var(--accent);color:var(--on-accent);border-color:transparent}
.btn.bad{border-color:color-mix(in srgb,var(--bad) 60%,transparent);color:var(--bad)}
.btn:disabled{opacity:.5;cursor:not-allowed}
.btns{display:flex;flex-wrap:wrap;gap:10px}
.a2 .col:has(.facecols){max-width:1240px}.facecols .tiles,.facecols .tiles4{grid-template-columns:repeat(auto-fill,minmax(120px,1fr))}.facecols{display:grid;grid-template-columns:minmax(0,1fr) minmax(240px,320px);gap:20px;align-items:start}@media(max-width:900px){.facecols{grid-template-columns:1fr}}.lvpanel{border:1px solid var(--sep,var(--line));border-radius:14px;padding:14px;position:sticky;top:12px}.lvpanel h3{margin:0 0 4px;font-size:1rem}.lvhelp,.lvnote{margin:0 0 10px;font-size:.85rem;opacity:.75}.lvrow{display:flex;gap:10px;align-items:flex-start;padding:8px;border-radius:10px;cursor:pointer}.lvrow.on{background:color-mix(in srgb,var(--ac,#4aa3ff) 16%,transparent)}.lvrow small{display:block;opacity:.75;margin-top:2px}.lvtx b{font-weight:600}.lvbadge{display:block;font-size:.72rem;opacity:.75;margin-top:2px}
.tiles{display:grid;gap:12px;grid-template-columns:repeat(auto-fill,minmax(112px,1fr))}
.tile{background:var(--card2);border:1.5px solid var(--line);border-radius:16px;padding:8px 8px 10px;cursor:pointer;display:grid;gap:6px;text-align:center;font-weight:600;font-size:.84rem}
.tile .screen{border-width:3px;border-radius:10px;box-shadow:none}
.tile[aria-checked=true]{border-color:var(--accent);box-shadow:0 0 0 3px color-mix(in srgb,var(--accent) 25%,transparent)}
.tile:disabled{opacity:.45;cursor:not-allowed}
.sws{display:flex;flex-wrap:wrap;gap:10px}
.swatch{width:44px;height:44px;border-radius:50%;border:3px solid var(--card);box-shadow:0 0 0 1.5px var(--line);cursor:pointer;padding:0;position:relative}
.swatch[aria-checked=true]{box-shadow:0 0 0 3px var(--fg)}
.swatch.none{background:repeating-conic-gradient(#f4f4f4 0 25%,#9a9a9a 0 50%) 0 0/12px 12px}
.pills{display:flex;flex-wrap:wrap;gap:8px}
.grid2{display:grid;grid-template-columns:1fr 1fr;gap:12px;margin:10px 0}
.pill{min-height:40px;padding:0 14px;border-radius:999px;border:1.5px solid var(--line);background:var(--card2);cursor:pointer;font-weight:600}
.pill[aria-pressed=true]{background:var(--accent);color:var(--on-accent);border-color:transparent}
.pill.ovp{display:inline-flex;flex-direction:column;align-items:center;gap:4px;padding:6px 6px 8px;border-radius:14px;min-width:108px}
.ovthumb{width:96px;height:72px;border-radius:8px;background:#000;display:block}
.kv{display:grid;grid-template-columns:minmax(110px,40%) 1fr;gap:8px 16px;font-size:.95rem}
.kv dt{color:var(--muted)}.kv dd{margin:0;overflow-wrap:anywhere;font-weight:600}
.stat{display:grid;gap:4px;padding:16px;border-radius:16px;background:var(--card2);border:1px solid var(--line)}
.stat b{font-size:1.5rem;letter-spacing:-.02em}.stat span{color:var(--muted);font-size:.84rem}
.stats{display:grid;gap:12px;grid-template-columns:repeat(auto-fit,minmax(150px,1fr))}
.meter{height:10px;border-radius:99px;background:var(--card2);overflow:hidden;border:1px solid var(--line)}.meter i{display:block;height:100%;background:var(--accent);border-radius:99px}
.list{display:grid;gap:10px}
.item{display:flex;gap:12px;align-items:center;flex-wrap:wrap;padding:12px;border-radius:16px;background:var(--card2);border:1px solid var(--line)}
.item>.grow{flex:1 1 160px;min-width:0}
.steps{display:grid;gap:8px;margin:0;padding:0;list-style:none}
.steps li{display:flex;gap:10px;align-items:center}
.steps li::before{content:"";width:10px;height:10px;border-radius:50%;background:var(--ok);flex:none}
.steps li.warn::before{background:var(--warn)}.steps li.fail::before{background:var(--bad)}
.empty{border:1.5px dashed var(--line);border-radius:16px;padding:22px;text-align:center;color:var(--muted)}
.hrs{display:grid;gap:10px;grid-template-columns:repeat(auto-fit,minmax(110px,1fr))}
.rx{display:grid;gap:8px;grid-template-columns:minmax(120px,1.4fr) repeat(4,minmax(86px,1fr)) auto;align-items:end}
.rx.h{align-items:center;color:var(--muted);font-size:.8rem;font-weight:700}
@media(max-width:860px){.rx{grid-template-columns:1fr 1fr}.rx.h{display:none}.rx>:first-child{grid-column:1/-1}}
.days{display:flex;gap:4px;flex-wrap:wrap}
.days button{min-width:44px;min-height:40px;border-radius:12px}
.toasts{position:fixed;left:50%;bottom:24px;transform:translateX(-50%);display:grid;gap:8px;z-index:60;width:min(92vw,460px);pointer-events:none}
.toast{pointer-events:auto;background:var(--fg);color:var(--bg);border-radius:16px;padding:12px 18px;box-shadow:var(--shadow);font-weight:600;animation:rise .2s ease both}
.toast.bad{background:var(--bad);color:#fff}.toast.warn{background:var(--warn);color:#fff}
dialog{border:1px solid var(--line);border-radius:22px;background:var(--card);color:var(--fg);padding:24px;max-width:min(92vw,440px);box-shadow:var(--shadow)}
dialog::backdrop{background:rgba(0,0,0,.55)}
dialog p{margin-bottom:18px}
.face-send{width:min(92vw,420px);text-align:center}.face-send img{display:block;width:min(100%,240px);height:auto;margin:0 auto 16px;border-radius:14px;background:#000}.face-send h2{font-size:1.2rem;margin:0 0 10px}.face-send p{color:var(--muted);margin:0 0 18px}.face-send .btns{justify-content:center}.face-send-spin{width:22px;height:22px;border:3px solid var(--line);border-top-color:var(--accent);border-radius:50%;animation:face-send-spin .8s linear infinite;margin:0 auto 12px}@keyframes face-send-spin{to{transform:rotate(360deg)}}.face-send{height:min(440px,90vh);box-sizing:border-box;overflow:hidden;overscroll-behavior:contain}.face-send[open]{display:flex;flex-direction:column;align-items:center}.face-send img{flex:none;width:240px;max-width:100%;aspect-ratio:4/3;object-fit:cover}.face-send h2{flex:none;width:100%;height:2.7em;overflow:hidden;display:flex;align-items:center;justify-content:center}.face-send p{flex:1 1 auto;width:100%;min-height:0;overflow:hidden}.face-send-spin{flex:none}html:has(dialog.face-send[open]),body:has(dialog.face-send[open]),body:has(dialog.face-send[open]) .pane{overflow:hidden}
.big{display:grid;gap:12px;grid-template-columns:repeat(auto-fill,minmax(150px,1fr))}
.bigb{min-height:96px;border-radius:20px;border:1.5px solid var(--line);background:var(--card2);cursor:pointer;display:grid;place-items:center;gap:6px;padding:14px 10px;font-weight:700;text-align:center;position:relative}
.bigb svg{width:28px;height:28px;stroke:var(--accent);fill:none;stroke-width:1.8;stroke-linecap:round;stroke-linejoin:round}
.bigb:hover:not(:disabled){border-color:var(--accent)}
.bigb:active:not(:disabled),.bigb[aria-pressed=true]{background:color-mix(in srgb,var(--accent) 22%,var(--card2));border-color:var(--accent)}
.bigb:disabled{opacity:.5;cursor:not-allowed}
.busy{pointer-events:none}
.busy::after{content:"";position:absolute;top:10px;right:10px;width:16px;height:16px;border-radius:50%;border:3px solid var(--line);border-top-color:var(--accent);animation:spin .7s linear infinite}
@keyframes spin{to{transform:rotate(360deg)}}
.pad{position:relative;width:min(100%,300px);aspect-ratio:4/3;margin:0 auto;border-radius:20px;background:var(--card2);border:1.5px solid var(--line);touch-action:none;cursor:crosshair;background-image:linear-gradient(var(--line) 1px,transparent 1px),linear-gradient(90deg,var(--line) 1px,transparent 1px);background-size:50% 50%;background-position:center}
.pad i{position:absolute;width:28px;height:28px;margin:-14px;border-radius:50%;background:var(--accent);box-shadow:0 0 18px var(--accent);pointer-events:none}
.arrows{display:grid;grid-template-columns:repeat(3,56px);grid-template-rows:repeat(3,48px);gap:6px;justify-content:center}
.arrows .btn{padding:0}
.photo{width:100%;border-radius:16px;border:1px solid var(--line);display:block}
a.lnk{color:var(--fg);font-weight:600;text-underline-offset:3px;text-decoration-color:var(--accent)}
ol.how{margin:0;padding-left:22px;display:grid;gap:8px}
.tabs{display:none}
@media(max-width:959px){
 .app{display:block}
 .rail{position:fixed;inset:auto 0 0 0;top:auto;height:auto;z-index:40;flex-direction:row;padding:6px 8px calc(6px + env(safe-area-inset-bottom));border-right:0;border-top:1px solid var(--line);gap:0}
 .rail .brand,.rail .railfoot{display:none}
 .nav{flex-direction:row;gap:2px;width:100%;overflow-x:auto;scrollbar-width:none;justify-content:space-between}
 .nav button{flex-direction:column;gap:2px;min-height:56px;padding:6px 2px;font-size:.6rem;line-height:1.15;min-width:0;flex:1 1 0;justify-content:center;text-align:center}
 .main{padding-bottom:120px}
 .toasts{bottom:92px}
 .tabs{display:flex;gap:8px;align-items:center}
 .card{padding:18px}
 .big{grid-template-columns:repeat(2,minmax(0,1fr))}
 .bigb{min-height:84px}
 .nav button{overflow:hidden;font-size:.56rem;letter-spacing:-.02em}
}
@media(max-width:430px){.nav button{font-size:.5rem;letter-spacing:-.03em}}
@media(prefers-reduced-motion:reduce){*{animation:none!important;transition:none!important}}
"""

JS = r"""
const BASE={lang:'__LANG__'};let LANG='__LANG__';
try{const th=localStorage.getItem('theme');if(th&&th!=='auto')document.documentElement.setAttribute('data-theme',th)}catch(e){}
const T=k=>S['settings.ui.'+k]||S[k]||k;
const $=(s,r)=>(r||document).querySelector(s);
const ICO={packs:'M4 7l8-4 8 4v10l-8 4-8-4zM4 7l8 4 8-4M12 11v10',home:'M3 11l9-8 9 8M5 10v10h5v-6h4v6h5V10',remote:'M12 2v4M12 18v4M2 12h4M18 12h4M12 8l-3 3 3 3 3-3z',look:'M12 3a9 9 0 100 18 9 9 0 000-18zM9 10v2M15 10v2M9 15c1.5 1.4 4.5 1.4 6 0',voice:'M12 3a3 3 0 013 3v6a3 3 0 01-6 0V6a3 3 0 013-3zM5 11a7 7 0 0014 0M12 18v3',network:'M2 9a15 15 0 0120 0M5 12.5a10 10 0 0114 0M8.5 16a5 5 0 017 0M12 19.5h.01',behavior:'M4 6h16M4 12h16M4 18h16M8 4v4M16 10v4M10 16v4',play:'M6 12h4M8 10v4M15 11h.01M18 13h.01M17 7H7a5 5 0 00-4.9 6l.7 3.6A2.5 2.5 0 007.3 17.8l.9-1.3h7.6l.9 1.3a2.5 2.5 0 004.5-1.2l.7-3.6A5 5 0 0017 7z',system:'M12 8a4 4 0 100 8 4 4 0 000-8zM12 2v3M12 19v3M2 12h3M19 12h3M4.9 4.9l2.1 2.1M17 17l2.1 2.1M4.9 19.1L7 17M17 7l2.1-2.1'};
function h(tag,props,...kids){const el=document.createElement(tag);
 for(const k in props||{}){const v=props[k];if(v==null||v===false)continue;
  if(k==='class')el.className=v;else if(k.startsWith('on'))el.addEventListener(k.slice(2),v);
  else if(k==='value'||k==='checked'||k==='disabled'||k==='selected'||k==='textContent')el[k]=v;
  else el.setAttribute(k,v===true?'':v)}
 const add=c=>{if(c==null||c===false)return;if(Array.isArray(c))c.forEach(add);else el.append(c instanceof Node?c:document.createTextNode(String(c)))};
 kids.forEach(add);return el}
function ico(name){const s=document.createElementNS('http://www.w3.org/2000/svg','svg');s.setAttribute('viewBox','0 0 24 24');s.setAttribute('aria-hidden','true');
 const p=document.createElementNS('http://www.w3.org/2000/svg','path');p.setAttribute('d',ICO[name]);s.append(p);return s}
function toast(msg,kind){if(!msg)return;const box=$('#toasts');const t=h('div',{class:'toast'+(kind?' '+kind:'')},msg);box.append(t);setTimeout(()=>t.remove(),kind==='bad'?7000:3200)}
async function api(path,body){try{
 const url=body===undefined?path+(path.includes('?')?'&':'?')+'lang='+LANG:path;
 const r=await fetch(url,body===undefined?{}:{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(Object.assign({},BASE,body))});
 let d={};try{d=await r.json()}catch(e){}return{ok:r.ok,d,status:r.status}}
 catch(e){return{ok:false,d:{error:T('net_error')}}}}
async function save(path,body,quiet){const r=await api(path,body);
 if(r.ok){if(r.d.pushed===false)toast(r.d.message,'warn');else if(!quiet)toast(r.d.message||S['settings.saved'])}
 else toast(r.d.error||T('net_error'),'bad');return r}
const unitPath=(id,w)=>'/api/stackchan/unit/'+encodeURIComponent(id)+'/'+w;
const facePath=id=>'/api/stackchan/faces/'+encodeURIComponent(id);
const setPath=id=>'/api/stackchan/settings/'+encodeURIComponent(id);
const pretty=v=>v==='none'?T('react.none'):String(v).replace(/_/g,' ').replace(/^./,c=>c.toUpperCase());
let seq=0;const uid=()=>'f'+(++seq);
function card(title,desc,...kids){return h('section',{class:'card'},title?h('h3',{},title):null,desc?h('p',{class:'hint'},desc):null,...kids)}
function soonBadge(){return h('span',{class:'badge'},T('soon'))}
function toggle(label,help,on,fn,off){const id=uid();let v=!!on;
 const b=h('button',{type:'button',role:'switch',class:'sw','aria-checked':String(v),'aria-labelledby':id,disabled:!!off,onclick:async()=>{if(off)return;const nv=!v;b.setAttribute('aria-checked',String(nv));const ok=await fn(nv);if(ok===false)b.setAttribute('aria-checked',String(v));else v=nv}});
 return h('div',{class:'row'+(off?' off':'')},h('div',{class:'lbl'},h('b',{id},label,off?[' ',soonBadge()]:null),help?h('span',{},help):null),b)}
function seg(label,items,val,fn,off){const g=h('div',{class:'seg',role:'radiogroup','aria-label':label});
 const draw=()=>g.querySelectorAll('button').forEach(b=>b.setAttribute('aria-checked',String(b.dataset.v===String(val))));
 for(const it of items)g.append(h('button',{type:'button',role:'radio','data-v':it.v,disabled:!!off||!!it.off,title:it.off?T('soon'):null,onclick:async()=>{const old=val;val=it.v;draw();const ok=await fn(it.v);if(ok===false){val=old;draw()}},
  onkeydown:e=>{const bs=[...g.querySelectorAll('button:not(:disabled)')],i=bs.indexOf(e.target);if(e.key==='ArrowRight'||e.key==='ArrowDown'){e.preventDefault();bs[(i+1)%bs.length].focus();bs[(i+1)%bs.length].click()}if(e.key==='ArrowLeft'||e.key==='ArrowUp'){e.preventDefault();bs[(i+bs.length-1)%bs.length].focus();bs[(i+bs.length-1)%bs.length].click()}}},it.t));
 draw();return g}
function slider(label,min,max,step,val,fmt,live,done,ends,off){const id=uid();const out=h('output',{for:id},fmt(val));
 const inp=h('input',{id,type:'range',min,max,step,value:val,disabled:!!off,'aria-valuetext':fmt(val)});
 inp.addEventListener('input',()=>{const v=Number(inp.value);out.textContent=fmt(v);inp.setAttribute('aria-valuetext',fmt(v));if(live)live(v)});
 inp.addEventListener('change',()=>done&&done(Number(inp.value)));
 return h('div',{class:'slide'+(off?' off':'')},h('div',{class:'head'},h('label',{for:id,class:'f'},label,off?[' ',soonBadge()]:null),out),inp,ends?h('div',{class:'ends'},h('span',{},ends[0]),h('span',{},ends[1])):null)}
function swatches(label,vals,val,fn,withNone){const g=h('div',{class:'sws',role:'radiogroup','aria-label':label});
 const draw=()=>g.querySelectorAll('button').forEach(b=>b.setAttribute('aria-checked',String(b.dataset.v===val)));
 for(const c of vals)g.append(h('button',{type:'button',role:'radio','data-v':c,class:'swatch'+(c==='none'?' none':''),style:c==='none'?null:'background:'+PAL[c],title:c,'aria-label':c,onclick:async()=>{const old=val;val=c;draw();const ok=await fn(c);if(ok===false){val=old;draw()}}}));
 draw();g.redraw=v=>{val=v;draw()};return g}
function field(label,el){return h('label',{class:'f'},label,el)}
function ask(text,okLabel){return new Promise(res=>{const d=h('dialog',{},h('p',{},text),h('div',{class:'btns'},
 h('button',{class:'btn bad',type:'button',onclick:()=>{d.close('ok')}},okLabel),h('button',{class:'btn',type:'button',onclick:()=>d.close('no')},T('cancel'))));
 d.addEventListener('close',()=>{res(d.returnValue==='ok');d.remove()});document.body.append(d);d.showModal()})}
function loading(el){el.append(h('div',{class:'empty'},'...'))}

/* ---- the face preview: the kit's own picture of the face, through the host (320 by 240 screen) ---- */
const PAL={none:'#f4f4f4',mint:'#5fe0b5',sky:'#6cc3ff',amber:'#ffbf47',rose:'#ff8fa3',lilac:'#b48cff',lime:'#b9e65c',coral:'#ff7a5c'};
const ledName=v=>Object.keys(PAL).find(k=>k!=='none'&&PAL[k]===String(v).toLowerCase())||'off';
const colorOf=c=>PAL[c]||(/^#[0-9a-f]{6}$/i.test(c)?c:PAL.none);
/*__FACE_SHAPES__*/
const HELLO={en:'Hello!',es:'Hola!',fr:'Bonjour!',de:'Hallo!',pt:'Ola!',it:'Ciao!'};
const clamp=(x,a,b)=>Math.max(a,Math.min(b,x));
const ease01=x=>{x=clamp(x,0,1);return x*x*(3-2*x)};
const rnd=(a,b)=>a+Math.random()*(b-a);
const REDUCED=(()=>{try{return matchMedia('(prefers-reduced-motion: reduce)').matches}catch(e){return false}})();
function rr(c,x,y,w,hh,r){r=Math.min(r,w/2,hh/2);c.beginPath();c.moveTo(x+r,y);c.arcTo(x+w,y,x+w,y+hh,r);c.arcTo(x+w,y+hh,x,y+hh,r);c.arcTo(x,y+hh,x,y,r);c.arcTo(x,y,x+w,y,r);c.closePath()}
function rr2(c,x,y,w,hh,r){rr(c,x,y,w,hh,Math.max(0,r))}
function heartP(c,x,y,s){c.beginPath();c.moveTo(x,y+s*.48);c.bezierCurveTo(x-s*.95,y-s*.05,x-s*.52,y-s*.72,x,y-s*.22);c.bezierCurveTo(x+s*.52,y-s*.72,x+s*.95,y-s*.05,x,y+s*.48);c.closePath()}
function star(c,x,y,r){const k=.16;c.beginPath();c.moveTo(x,y-r);c.quadraticCurveTo(x+r*k,y-r*k,x+r,y);c.quadraticCurveTo(x+r*k,y+r*k,x,y+r);c.quadraticCurveTo(x-r*k,y+r*k,x-r,y);c.quadraticCurveTo(x-r*k,y-r*k,x,y-r);c.fill()}
const views=new Set();
const kitSrc=(r,e)=>'/api/stackchan/kitface.png?recipe='+encodeURIComponent(r||'bigeyes')+'&pose=neutral&emotion='+encodeURIComponent(e||'neutral');
const CLK_LAY=/*__CLK_LAY__*/{};const CLK_STY={digits:0,ring:1,desk:2,flip:3},CLK_FNT={segments:0,round:1,slim:2},CLK_COL=['white','amber','green','cyan','blue','pink','red','violet'],CLK_RGB=['#ffffff','#FFB000','#4CD964','#30D5E8','#5B8CFF','#FF6FB5','#FF5A4F','#B28DFF'];
class Face{constructor(cv,o){this.cv=cv;this.d=cv.getContext('2d');this.w=cv.width;this.hh=cv.height;
 this.o=Object.assign({recipe:'',state:'neutral',mode:'face',captions:false,size:'medium',lang:'en',dim:0,c24:false,cstyle:'digits',live:true},o||{});
 this.st=document.createElement('canvas');this.st.width=640;this.st.height=480;this.sc=this.st.getContext('2d');
 this.t=rnd(0,5);this.img=null;this.want='';this.bo=0;this.so=0;
 if(this.o.live){views.add(this);if('IntersectionObserver' in window)new IntersectionObserver(e=>{this.vis=e[0].isIntersecting}).observe(cv)}this.draw()}
 set(o){Object.assign(this.o,o);if(!this.o.live)this.drawOnce()}
 emoOf(){const s=this.o.state;return!s||s==='speaking'||s==='listening'?'neutral':s}
 /* the kit's picture of this face (the host proxies the face server); the last picture stays on screen while the next one loads */
 kit(){const r=this.o.recipe;if(!r)return;const e=this.emoOf(),key=r+'|'+e;if(key===this.want)return;this.want=key;
  const im=new Image();im.onload=()=>{if(this.want===key){this.img=im;this.draw()}};im.src=kitSrc(r,e)}
 bannerNow(o){const strip=[];if(o.topbar==='always')strip.push('battery','wifi');let b=o.banner;if(!b&&o.capmode==='banner'&&o.state==='speaking')b={text:HELLO[o.lang]||HELLO.en,icon:'speech',kind:'msg'};
  return Object.assign({text:'',icon:'none',kind:'msg',fg:colorOf('none'),fade:this.bo==null?1:this.bo},b||{},{strip:strip.concat((b&&b.strip)||[])})}
 subNow(o){const on=(o.capmode||'off')==='subtitles'&&o.state==='speaking';return{text:HELLO[o.lang]||HELLO.en,opa:on?1:(this.so||0)}}
 step(dt){this.t+=dt;const o=this.o,want=o.mode==='face'&&!!(o.banner||(o.capmode==='banner'&&o.state==='speaking'));this.bo=mbFadeStep(Math.round((this.bo||0)*255),want,Math.round(dt*1000))/255;const sub=(o.capmode||'subtitles')==='subtitles'&&o.state==='speaking'&&o.mode==='face';this.so=mbFadeStep(Math.round((this.so||0)*255),sub,Math.round(dt*1000))/255}
 paint(c){this.kit();if(this.img){c.imageSmoothingEnabled=true;c.drawImage(this.img,0,0,320,240)}}
 clock(c,col){/* the unit's own clock page (firmware patches SF309, SF310, SF313): same layout table, same bars, drawn at 320 by 240 */
  const L=CLK_LAY[(CLK_STY[this.o.cstyle]||0)+'_'+(CLK_FNT[this.o.cfont]||0)],d=new Date(),c24=!!this.o.c24;let hr=d.getHours();const pm=hr>=12,mn=d.getMinutes();if(!c24)hr=hr%12||12;
  const ci=Math.max(0,CLK_COL.indexOf(this.o.ccolor)),dc=ci>0?CLK_RGB[ci]:col,dg=[(!c24&&hr<10)?10:Math.floor(hr/10),hr%10,Math.floor(mn/10),mn%10];
  const rr=(x,y,w,h,r,f)=>{c.fillStyle=f;c.beginPath();if(c.roundRect)c.roundRect(x,y,w,h,Math.min(r,w/2,h/2));else c.rect(x,y,w,h);c.fill()};
  const bw=g=>g===10?0:(g===1?L.bar:L.dw),w=dg.map(bw),X=[],W=w.slice();let colonX=0;
  if(L.cards){const step=L.dw+L.gap;for(let k=0;k<2;k++){const t=2*k,o=t+1,ct=L.gcx[k]-Math.floor(step/2),co=w[t]>0?L.gcx[k]+Math.floor(step/2):L.gcx[k];X[t]=ct-Math.floor(w[t]/2);X[o]=co-Math.floor(w[o]/2)}}
  else{const total=w[0]+(w[0]>0?L.gap:0)+w[1]+L.cw+w[2]+L.gap+w[3];let x=160-Math.floor(total/2);X[0]=x;x+=w[0]+(w[0]>0?L.gap:0);X[1]=x;x+=w[1];colonX=x;x+=L.cw;X[2]=x;x+=w[2]+L.gap;X[3]=x}
  c.save();c.textBaseline='top';c.textAlign='left';
  if(L.cards)for(let k=0;k<2;k++){c.globalAlpha=.16;rr(L.cx[k],L.cy,L.cwd,L.ch,14,col);c.globalAlpha=1}
  if(L.ring){c.lineWidth=6;c.strokeStyle=dc;c.globalAlpha=.25;c.beginPath();c.arc(L.rcx,L.rcy,L.ring/2-3,0,6.2832);c.stroke();c.globalAlpha=1;c.beginPath();c.arc(L.rcx,L.rcy,L.ring/2-3,-1.5708,-1.5708+6.2832*(d.getSeconds()+d.getMilliseconds()/1000)/60);c.stroke()}
  if(L.frame[2]){const[fx,fy,fw,fh,a,t]=L.frame;c.globalAlpha=.55;for(const[x,y,ww,hh]of[[fx,fy,a,t],[fx,fy,t,a],[fx+fw-a,fy,a,t],[fx+fw-t,fy,t,a],[fx,fy+fh-t,a,t],[fx,fy+fh-a,t,a],[fx+fw-a,fy+fh-t,a,t],[fx+fw-t,fy+fh-a,t,a]])rr(x,y,ww,hh,1,dc);c.globalAlpha=1}
  const len=g=>Math.floor((L.dh-3*L.bar)/2),M=[0x3f,0x06,0x5b,0x4f,0x66,0x6d,0x7d,0x07,0x7f,0x6f];
  for(let i=0;i<4;i++){if(dg[i]===10)continue;const x=X[i],ww=W[i],t=L.bar,ln=len(),y=L.y0,R=[[x+t,y,ww-2*t,t],[x+ww-t,y+t,t,ln],[x+ww-t,y+2*t+ln,t,ln],[x+t,y+2*t+2*ln,ww-2*t,t],[x,y+2*t+ln,t,ln],[x,y+t,t,ln],[x+t,y+t+ln,ww-2*t,t]];
   for(let s=0;s<7;s++)if(M[dg[i]]&(1<<s))rr(R[s][0],R[s][1],Math.max(R[s][2],1),R[s][3],L.r,dc)}
  if(!L.cards){if(d.getSeconds()%2===0){const cx=colonX+Math.floor((L.cw-L.bar)/2);rr(cx,L.y0+Math.floor(L.dh/3)-Math.floor(L.bar/2),L.bar,L.bar,L.r,dc);rr(cx,L.y0+Math.floor(2*L.dh/3)-Math.floor(L.bar/2),L.bar,L.bar,L.r,dc)}}
  else for(let k=0;k<2;k++){c.fillStyle='#000';c.fillRect(L.cx[k],L.cy+Math.floor(L.ch/2)-1,L.cwd,2)}
  c.fillStyle=col;c.globalAlpha=.8;c.font=(L.big?'20px':'16px')+' system-ui,sans-serif';
  const wd=['Sun','Mon','Tue','Wed','Thu','Fri','Sat'][d.getDay()],mo=['Jan','Feb','Mar','Apr','May','Jun','Jul','Aug','Sep','Oct','Nov','Dec'][d.getMonth()];
  if(L.widget){const tx=d.getFullYear()+'/'+String(d.getMonth()+1).padStart(2,'0')+'/'+String(d.getDate()).padStart(2,'0');c.textAlign='right';c.fillText(tx,L.wr,L.dy+3);c.textAlign='left';c.globalAlpha=.7;rr(L.wr-c.measureText(tx).width-26,L.dy+2,18,18,4,col);rr(L.wr-c.measureText(tx).width-24,L.dy+8,14,10,2,'#000')}
  else{c.textAlign='center';c.fillText(wd+' '+mo+' '+d.getDate(),160,L.dy+2)}
  if(!c24){c.globalAlpha=.7;c.textAlign='left';c.fillText(pm?'PM':'AM',L.ax,L.ay)}
  c.restore()}
 ov(name,level,secs){this.o.overlay={name,intensity:level,t0:this.t,until:this.t+secs}}
 ovClear(){this.o.overlay=null}
 draw(){const o=this.o,d=this.d;d.setTransform(1,0,0,1,0,0);d.fillStyle='#000';d.fillRect(0,0,this.w,this.hh);
  const sc=this.sc;sc.setTransform(1,0,0,1,0,0);sc.fillStyle='#000';sc.fillRect(0,0,640,480);sc.setTransform(2,0,0,2,0,0);
  const bn=o.mode==='face'?this.bannerNow(o):null,sub=o.mode==='face'?this.subNow(o):null;
  if(o.mode==='face'&&o.overlay&&this.t<o.overlay.until){const y0=bn&&(bn.text||bn.strip.length)&&bn.fade>0?BT.zones.face[0]:0,y1=sub&&sub.opa>0?BT.zones.subtitles[0]:BT.screen_h;sc.save();sc.beginPath();sc.rect(0,y0,BT.screen_w,y1-y0);sc.clip();drawOv(sc,o.overlay,this.t);sc.restore()} /* the overlay is behind the face and leaves the banner row and the subtitle strip alone while they show, as on the unit */
  if(o.mode==='clock')this.clock(sc,colorOf('none'));
  else this.paint(sc);
  if(bn&&(bn.text||bn.strip.length)&&bn.fade>0)paintBanner(sc,bn,this.t,bn.fade);
  if(sub&&sub.opa>0)paintSubtitles(sc,sub.text,colorOf('none'),sub.opa);
  d.imageSmoothingEnabled=true;const fx=o.fx||{};
  if(fx.glow){d.save();d.filter='blur(9px) brightness(1.5)';d.globalAlpha=.55;d.drawImage(this.st,0,0,this.w,this.hh);d.restore()}
  d.save();if(fx.mode&&FXM[fx.mode])d.filter=FXM[fx.mode];d.drawImage(this.st,0,0,this.w,this.hh);d.restore();
  if(fx.crt){d.fillStyle='rgba(0,0,0,.34)';for(let y=1;y<this.hh;y+=3)d.fillRect(0,y,this.w,1);const g=d.createRadialGradient(this.w/2,this.hh/2,this.hh*.35,this.w/2,this.hh/2,this.hh*.85);g.addColorStop(0,'rgba(0,0,0,0)');g.addColorStop(1,'rgba(0,0,0,.45)');d.fillStyle=g;d.fillRect(0,0,this.w,this.hh)}
  if(fx.night){d.fillStyle='rgba(40,16,0,.36)';d.fillRect(0,0,this.w,this.hh)}
  if(o.dim>0){d.fillStyle='rgba(0,0,0,'+(o.dim*.45)+')';d.fillRect(0,0,this.w,this.hh)}}
 drawOnce(){this.draw()}}
let last=performance.now(),acc=0;
function loop(now){const dt=Math.min(.05,(now-last)/1000);last=now;acc+=dt;
 if(acc>=1/30&&!document.hidden){const s=acc;acc=0;for(const v of views){if(!v.cv.isConnected){views.delete(v);continue}if(!v.vis)continue;v.step(s);v.draw()}}
 requestAnimationFrame(loop)}
requestAnimationFrame(loop);
function bandNow(hours){const hr=new Date().getHours();return hr>=hours[3]||hr<hours[0]?'night':hr>=hours[2]?'evening':hr>=hours[1]?'day':'morning'}

/* ---- the page frame: units, groups, theme, language ---- */
const GROUPS=['home','remote','look','voice','packs','network','behavior','security','play','system'];
const NAMEKEY={home:'g.home',remote:'g.remote',look:'g.look',voice:'g.voice',packs:'g.packs',network:'g.network',behavior:'g.behavior',security:'g.security',play:'g.play',system:'g.system'};
let UNITS=[],UNIT=null,CUR='home',BUILT={};
const panels={};
const lsGet=k=>{try{return localStorage.getItem(k)}catch(e){return null}};
const lsSet=(k,v)=>{try{localStorage.setItem(k,v)}catch(e){}};
function setTheme(v){const r=document.documentElement;if(v==='auto')r.removeAttribute('data-theme');else r.setAttribute('data-theme',v);lsSet('theme',v)}
function accentFor(u){const k=u&&u.color;return !k||k==='none'?'#35c79a':colorOf(k)}
function applyAccent(){document.documentElement.style.setProperty('--accent',accentFor(UNIT))}
function shell(){
 const nav=h('nav',{class:'nav','aria-label':T('nav.label')});
 for(const g of GROUPS)nav.append(h('button',{type:'button','data-g':g,onclick:()=>go(g)},ico(g),S['settings.ui.'+NAMEKEY[g]]));
 const mkLang=()=>{const l=h('select',{'aria-label':S['settings.language'],onchange:e=>{location.href='/settings?lang='+e.target.value}});for(const c of LANGS_ALL)l.append(h('option',{value:c,selected:c===LANG},S['settings.lang.'+c]||c));return l};
 const lang=mkLang();
 const theme=seg(T('theme.label'),[{v:'auto',t:T('theme.auto')},{v:'light',t:T('theme.light')},{v:'dark',t:T('theme.dark')}],lsGet('theme')||'auto',v=>{setTheme(v)});
 const rail=h('aside',{class:'rail'},h('div',{class:'brand'},h('span',{class:'logo','aria-hidden':'true'},h('i'),h('i')),S['settings.title']),nav,h('div',{class:'railfoot'},field(S['settings.language'],lang),theme));
 const main=h('main',{class:'main',id:'main'},h('div',{class:'top'},h('div',{class:'chips',role:'tablist','aria-label':T('units_label'),id:'chips'}),searchBox(),h('div',{class:'tabs'},field('',mkLang()))),h('div',{id:'panels'}),h('div',{id:'toasts',class:'toasts',role:'status','aria-live':'polite'}));
 const sk=h('a',{class:'skip',href:'#main'},T('skip'));
 document.body.append(sk,h('div',{class:'app'},rail,main));
 for(const g of GROUPS){const p=h('section',{class:'panel',id:'p-'+g,'aria-labelledby':'t-'+g},h('h1',{class:'title',id:'t-'+g},S['settings.ui.'+NAMEKEY[g]]));main.querySelector('#panels').append(p);panels[g]=p}}
const LANGS_ALL=['en','es','fr','de','pt','it'];
function drawChips(){const box=$('#chips');box.replaceChildren();
 for(const u of UNITS)box.append(h('button',{type:'button',role:'tab',class:'chip','aria-selected':String(UNIT&&u.device_id===UNIT.device_id),style:'--chipc:'+accentFor(u),onclick:()=>pick(u.device_id)},h('span',{class:'dot'}),u.name,h('span',{class:'state'+(u.online?' on':'')},S[u.online?'settings.online.yes':'settings.online.no'])))}
function pick(id){UNIT=UNITS.find(u=>u.device_id===id)||UNITS[0];try{sessionStorage.setItem('unit',UNIT.device_id)}catch(e){}applyAccent();drawChips();BUILT={};BUILDP={};FIND=null;for(const g of GROUPS)panels[g].querySelectorAll(':scope>:not(h1)').forEach(n=>n.remove());go(CUR,true)}
function go(g,force){if(!GROUPS.includes(g))g='home';CUR=g;if(location.hash!=='#'+g)history.replaceState(null,'','#'+g);
 document.querySelectorAll('.nav button').forEach(b=>{if(b.dataset.g===g)b.setAttribute('aria-current','page');else b.removeAttribute('aria-current')});
 for(const k of GROUPS)panels[k].classList.toggle('on',k===g);
 if(!BUILT[g]&&UNIT){BUILT[g]=true;BUILDP[g]=Promise.resolve(BUILDERS[g](panels[g],UNIT)).then(()=>layoutPanel(g)).catch(e=>{toast(T('net_error'),'bad');console.error(e)})}window.scrollTo({top:0})}
function whenUnits(p){p.append(h('div',{class:'empty'},S['settings.no_units']),h('div',{class:'btns'},h('a',{href:'/brain?first=1',class:'btn pri',style:'text-decoration:none;display:inline-block'},T('Choose your AI'))))}
const BUILDERS={};let BUILDP={};
async function main(){shell();const initial=(location.hash||'#home').slice(1),page=initial.split('/')[0];go(page);if(FRONT[page])frontLoading(panels[page],page);const r=await api('/api/stackchan/settings');
 if(!r.ok){const p=panels[page]||panels.home;add(p,h('p',{class:'sub',role:'alert'},T('Your robot did not answer. Showing what was last known. Try again.'),h('button',{class:'btn',type:'button',onclick:()=>location.reload()},T('Try again'))));return}
 UNITS=r.d.units;HOST=r.d.host_address;HOSTV=r.d.host_version||'';if(!UNITS.length){for(const g of GROUPS)whenUnits(panels[g]);go('home');return}
 let keep=null;try{keep=sessionStorage.getItem('unit')}catch(e){}
 UNIT=UNITS.find(u=>u.device_id===keep)||UNITS.find(u=>u.device_id===r.d.default_unit)||UNITS[0];
 applyAccent();drawChips();go((location.hash||'#home').slice(1))}
let HOST='',HOSTV='';
addEventListener('hashchange',()=>{const g=(location.hash||'#home').slice(1);if(g!==CUR)go(g)});

/* ---- shared helpers for panels ---- */
async function faceView(id){const r=await api(facePath(id));return r.ok?r.d:{error:r.d.error}}
function unitSet(id,body,quiet){return save(setPath(id),body,quiet)}
function simpleList(items){return h('ul',{class:'steps'},items.map(([cls,t])=>h('li',{class:cls},t)))}
function kv(rows){const d=h('dl',{class:'kv'});for(const[k,v]of rows){if(v==null||v==='')continue;d.append(h('dt',{},k),h('dd',{},v))}return d}
function soonCard(title,help,...kids){return card(h('span',{},title),help,...kids)}
const bytesWord=n=>n>=1048576?(n/1048576).toFixed(1)+' MB':Math.round(n/1024)+' KB';


/* ---- Remote: buttons that act on the selected unit now ---- */
async function press(btn,fn,quiet){if(btn.classList.contains('busy'))return;btn.classList.add('busy');btn.setAttribute('aria-pressed','true');btn.setAttribute('aria-busy','true');
 try{const r=await fn();if(r&&r.ok&&!quiet)toast(r.d.message||T('rem.done'));return r}finally{btn.classList.remove('busy');btn.removeAttribute('aria-busy');btn.setAttribute('aria-pressed','false')}}
function bigBtn(icon,label,fn,off,why){const b=h('button',{type:'button',class:'bigb','aria-pressed':'false',disabled:!!off,title:off?why:null},ico(icon),label);b.addEventListener('click',()=>press(b,fn));return b}
const remote=async(id,body)=>{const r=await save(unitPath(id,'remote'),body,true);document.dispatchEvent(new Event('remote-acted'));return r};
ICO.beep='M11 5L6 9H3v6h3l5 4zM15.5 8.5a5 5 0 010 7M18.5 6a9 9 0 010 12';ICO.flash='M13 2L4 14h7l-1 8 9-12h-7z';ICO.find='M11 4a7 7 0 100 14 7 7 0 000-14zM21 21l-5-5';ICO.say='M21 12a8 8 0 01-11.6 7.1L3 21l1.9-6.4A8 8 0 1121 12z';ICO.dance='M9 18V5l12-2v13M9 18a3 3 0 11-6 0 3 3 0 016 0zM21 16a3 3 0 11-6 0 3 3 0 016 0z';ICO.game=ICO.play;ICO.photo='M4 8h3l2-3h6l2 3h3v11H4zM12 11a3.5 3.5 0 100 7 3.5 3.5 0 000-7z';ICO.mute='M11 5L6 9H3v6h3l5 4zM22 9l-6 6M16 9l6 6';ICO.restart='M4 12a8 8 0 108-8M4 4v5h5';ICO.lookaround='M2 12s4-7 10-7 10 7 10 7-4 7-10 7S2 12 2 12zM12 9a3 3 0 100 6 3 3 0 000-6z';ICO.nod='M12 3v14M6 11l6 6 6-6';ICO.shake='M3 12h18M7 7l-5 5 5 5M17 7l5 5-5 5';
async function quickActions(id,reach,muted,onMute){const off=!reach,why=T('rem.offline');let finding=false;
 const fb=bigBtn('find',T('rem.find'),async()=>{const r=await remote(id,{do:'find',on:!finding});if(r.ok){finding=!finding;fb.lastChild.textContent=finding?T('rem.find_stop'):T('rem.find')}else toast(r.d.error,'bad');return r},off,why);
 return [bigBtn('beep',T('rem.beep'),async()=>{const r=await remote(id,{do:'beep'});if(!r.ok)toast(r.d.error,'bad');return r},off,why),
  bigBtn('flash',T('rem.flash'),async()=>{const r=await remote(id,{do:'flash'});if(!r.ok)toast(r.d.error,'bad');return r},off,why),fb]}
BUILDERS.remote=async(p,u)=>{const id=u.device_id,rv=await api(unitPath(id,'remote')),ov=await api(unitPath(id,'overview')),d=rv.ok?rv.d:{reachable:false,dances:[],games:[],limits:{yaw:128,pitch:[5,85]}};
 const reach=!!u.online&&d.reachable!==false,off=!reach,why=T('rem.offline');
 const run=name=>async()=>{const r=await remote(id,Object.assign({do:name}));if(!r.ok)toast(r.d.error,'bad');return r};
 const banner=off?h('div',{class:'banner'},why):(d.cue===false?h('div',{class:'banner'},T('ra.cue_none')):null);
 const mb=bigBtn('mute',(ov.ok&&ov.d.privacy&&ov.d.privacy.mute)?T('rem.unmute'):T('rem.mute'),async()=>{const cur=ov.ok&&ov.d.privacy?!!ov.d.privacy.mute:false;const r=await remote(id,{do:'mute',on:!cur});if(r.ok){ov.d.privacy=ov.d.privacy||{};ov.d.privacy.mute=!!r.d.muted;mb.lastChild.textContent=r.d.muted?T('rem.unmute'):T('rem.mute')}else toast(r.d.error,'bad');return r},off,why);
 const quick=card(T('rem.quick'),null,banner,h('div',{class:'big'},...(await quickActions(id,reach)),
  bigBtn('lookaround',T('rem.look'),run('look'),off,why),bigBtn('nod',T('rem.nod'),run('nod'),off,why),bigBtn('shake',T('rem.shake'),run('shake'),off,why),
  mb,
  bigBtn('restart',T('rem.restart'),()=>{},true,T('soon'))));
 /* say something */
 const txt=h('textarea',{maxlength:200,rows:3,'aria-label':T('rem.say_label'),disabled:off});
 const sayB=h('button',{type:'button',class:'btn pri',disabled:off,title:off?why:null,'aria-pressed':'false'},T('rem.say_go'));sayB.addEventListener('click',()=>press(sayB,async()=>{const r=await remote(id,{do:'say',text:txt.value});if(!r.ok)toast(r.d.error,'bad');return r}));
 const say=card(T('rem.say'),null,field(T('rem.say_label'),txt),h('div',{class:'btns'},sayB));
 /* head pad */
 const L=d.limits,yawMax=L.yaw,pMin=L.pitch[0],pMax=L.pitch[1];let yaw=0,pitch=pMin+10;
 const dot=h('i'),pad=h('div',{class:'pad',tabindex:off?-1:0,role:'group','aria-label':T('rem.pad')+'. '+T('rem.limits')},dot);
 const place=()=>{dot.style.left=((yaw+yawMax)/(2*yawMax)*100)+'%';dot.style.top=((pMax-pitch)/(pMax-pMin)*100)+'%'};place();
 let sending=false,again=false;const send=async()=>{if(off)return;if(sending){again=true;return}sending=true;const r=await remote(id,{do:'head',yaw:Math.round(yaw),pitch:Math.round(pitch)});sending=false;if(!r.ok){toast(r.d.error,'bad');return}if(again){again=false;send()}};
 const fromEvent=e=>{const b=pad.getBoundingClientRect();const x=clamp((e.clientX-b.left)/b.width,0,1),y=clamp((e.clientY-b.top)/b.height,0,1);yaw=Math.round(-yawMax+x*2*yawMax);pitch=Math.round(pMax-y*(pMax-pMin));place()};
 let drag=false,tick=0;pad.addEventListener('pointerdown',e=>{if(off)return;drag=true;pad.setPointerCapture(e.pointerId);fromEvent(e);send()});
 pad.addEventListener('pointermove',e=>{if(!drag)return;fromEvent(e);const n=Date.now();if(n-tick>250){tick=n;send()}});
 pad.addEventListener('pointerup',()=>{if(drag){drag=false;send()}});
 const step=(dy,dp)=>{yaw=clamp(yaw+dy,-yawMax,yawMax);pitch=clamp(pitch+dp,pMin,pMax);place();send()};
 pad.addEventListener('keydown',e=>{const m={ArrowLeft:[-10,0],ArrowRight:[10,0],ArrowUp:[0,10],ArrowDown:[0,-10]}[e.key];if(m){e.preventDefault();step(m[0],m[1])}});
 const ab=(t,a,dy,dp)=>h('button',{type:'button',class:'btn','aria-label':a,disabled:off,onclick:()=>step(dy,dp)},t);
 const cen=h('button',{type:'button',class:'btn',disabled:off,onclick:async()=>{yaw=0;pitch=pMin;place();const r=await remote(id,{do:'center'});if(!r.ok)toast(r.d.error,'bad');else toast(T('rem.done'))}},T('rem.center'));
 const arrows=h('div',{class:'arrows'},h('span'),ab('▲','Up',0,10),h('span'),ab('◀','Left',-10,0),cen,ab('▶','Right',10,0),h('span'),ab('▼','Down',0,-10),h('span'));
 const headc=card(T('rem.pad'),T('rem.limits'),pad,arrows);
 /* dance and game */
 const dsel=h('select',{'aria-label':T('rem.dance'),disabled:off||!d.dances.length});for(const x of d.dances)dsel.append(h('option',{value:x.name},pretty(x.name)+(x.seconds?' ('+x.seconds+' s)':'')));
 const dgo=h('button',{type:'button',class:'btn pri',disabled:off||!d.dances.length},T('rem.dance_go'));dgo.addEventListener('click',()=>press(dgo,async()=>{const r=await remote(id,{do:'dance',name:dsel.value});if(!r.ok)toast(r.d.error,'bad');return r}));
 const dstop=h('button',{type:'button',class:'btn',disabled:off},T('rem.dance_stop'));dstop.addEventListener('click',()=>press(dstop,async()=>{const r=await remote(id,{do:'stop_dance'});if(!r.ok)toast(r.d.error,'bad');return r}));
 const dance=card(T('rem.dance'),null,dsel,h('div',{class:'btns'},dgo,dstop));
 const gsel=h('select',{'aria-label':T('rem.game'),disabled:off});for(const x of d.games)gsel.append(h('option',{value:x.id},x.title));
 const ggo=h('button',{type:'button',class:'btn pri',disabled:off},T('rem.game_go'));ggo.addEventListener('click',()=>press(ggo,async()=>{const r=await remote(id,{do:'game',name:gsel.value});if(!r.ok)toast(r.d.error,'bad');return r}));
 const game=card(T('rem.game'),null,gsel,h('div',{class:'btns'},ggo));
 /* picture */
 const shot=h('div',{});const cam=!off&&d.photo;
 const pb=h('button',{type:'button',class:'btn pri',disabled:!cam,title:!d.photo?T('rem.photo_need'):(off?why:null)},T('rem.photo'),!d.photo?[' ',h('span',{class:'badge'},T('rem.photo_need'))]:null);
 pb.addEventListener('click',()=>press(pb,async()=>{const r=await remote(id,{do:'photo'});if(r.ok&&r.d.image)shot.replaceChildren(h('img',{class:'photo',src:r.d.image,alt:T('rem.photo_alt')}));else toast(r.d.error,'bad');return r},true));
 const pic=card(T('rem.photo'),null,h('div',{class:'btns'},pb),shot);
 p.append(h('div',{class:'grid'},quick,say,headc,dance,game,overlayCard(id,off,why,null,'pol.ov.title'),pic,...(await accessCards())))};

/* ---- Remote access and Remote activity ---- */
const RA='/api/stackchan/remote-access';
async function accessCards(){
 const r=await api(RA);if(!r.ok)return[card(T('ra.title'),null,h('div',{class:'banner bad'},r.d.error||T('net_error')))];
 const a=r.d;let last10=true,who='',what='';
 const put=async patch=>{const x=await save(RA,patch,true);if(x.ok)Object.assign(a,x.d);return x.ok};
 const list=h('div',{class:'list'});const kindWord=k=>{const w=T('ra.k.'+k);return w==='ra.k.'+k?pretty(k):w};
 const drawC=()=>list.replaceChildren(...(a.controllers.length?a.controllers.map(c=>h('div',{class:'item'},
  h('div',{class:'grow'},h('b',{},c.label),h('div',{class:'hint'},T(c.status==='paired'?'ra.paired':'ra.waiting')+' · '+String(c.paired||c.asked||'').slice(0,16).replace('T',' '))),
  c.status==='paired'?null:h('button',{class:'btn pri',type:'button',onclick:async()=>{const x=await save(RA+'/allow',{id:c.id},true);if(x.ok){a.controllers=x.d.controllers;drawC()}}},T('ra.allow')),
  h('button',{class:'btn bad',type:'button',onclick:async()=>{const x=await save(RA+'/revoke',{id:c.id},true);if(x.ok){a.controllers=x.d.controllers;drawC()}}},T('ra.revoke')))):[h('p',{class:'hint'},T('ra.none'))]));
 drawC();
 const sets=card(T('ra.title'),T('ra.help'),
  toggle(T('ra.enabled'),T('ra.enabled_help'),a.enabled,async on=>put({enabled:on})),
  h('div',{class:'f'},h('b',{},T('ra.speaking')),h('p',{class:'hint'},T('ra.speaking_help')),
   seg(T('ra.speaking'),[{v:'off',t:T('ra.sp_off')},{v:'ask',t:T('ra.sp_ask')},{v:'on',t:T('ra.sp_on')}],a.speaking,v=>put({speaking:v}))),
  toggle(T('ra.nocue'),T('ra.nocue_help'),a.allow_without_cue,async on=>put({allow_without_cue:on})),
  h('h3',{},T('ra.controllers')),list);
 const rows=h('div',{class:'list'}),whoSel=h('select',{'aria-label':T('ra.f_who'),onchange:()=>{who=whoSel.value;drawA()}}),whatSel=h('select',{'aria-label':T('ra.f_what'),onchange:()=>{what=whatSel.value;drawA()}});
 const modeBtn=h('button',{class:'btn',type:'button',onclick:()=>{last10=!last10;drawA()}},T('ra.last10'));
 const fill=(sel,any,vals,cur)=>{sel.replaceChildren(h('option',{value:''},any),...vals.map(v=>h('option',{value:v[0]},v[1])));sel.value=cur};
 function drawA(){
  fill(whoSel,T('ra.f_any'),[...new Set(a.activity.map(x=>x.controller))].map(v=>[v,v]),who);
  fill(whatSel,T('ra.f_anything'),[...new Set(a.activity.map(x=>x.action))].map(v=>[v,kindWord(v)]),what);
  let xs=a.activity.filter(x=>(!who||x.controller===who)&&(!what||x.action===what));if(last10)xs=xs.slice(0,10);
  modeBtn.textContent=last10?T('ra.last10'):T('ra.all');modeBtn.setAttribute('aria-pressed',String(last10));
  rows.replaceChildren(...(xs.length?xs.map(x=>h('div',{class:'item'},
   h('div',{class:'grow'},h('b',{},(kindWord(x.action))+' · '+x.controller),
    x.text?h('div',{style:'overflow-wrap:anywhere'},'“'+x.text+'”'):null,h('div',{class:'hint'},String(x.time).slice(0,19).replace('T',' ')+(x.note?' · '+x.note:''))),
   h('span',{class:'badge'},T('ra.r.'+x.result)))):[h('p',{class:'hint'},T('ra.empty'))]))}
 const reload=async()=>{const x=await api(RA);if(x.ok){Object.assign(a,x.d);drawC();drawA()}};
 document.addEventListener('remote-acted',reload);
 drawA();
 const act=card(T('ra.act'),T('ra.act_help'),h('div',{class:'btns'},whoSel,whatSel,modeBtn,h('button',{class:'btn',type:'button',onclick:reload},T('ra.refresh'))),rows);
 return[sets,act]}

/* ---- HOME ---- */
BUILDERS.home=async(p,u)=>{
 const ov=await api(unitPath(u.device_id,'overview')),fv=await faceView(u.device_id);
 const o=ov.ok?ov.d:{reachable:false};const v=fv.values||{};
 const cv=h('canvas',{width:640,height:480,role:'img','aria-label':T('preview')});
 const face=new Face(cv,{recipe:(fv.look&&fv.look.recipe)||'bigeyes',captions:v.captions,size:v.caption_size,lang:v.lang});
 const pvc=card(T('home.face'),null,h('div',{class:'screen'},cv),h('p',{class:'hint'},(fv.look&&fv.look.message)||('Look: '+((fv.look&&fv.look.label)||''))),h('div',{class:'btns'},h('button',{class:'btn',type:'button',onclick:()=>go('look')},S['settings.ui.g.look'])));
 const stats=h('div',{class:'stats'});
 stats.append(h('div',{class:'stat'},h('b',{},u.online?S['settings.online.yes']:S['settings.online.no']),h('span',{},S['settings.online'])));
 stats.append(h('div',{class:'stat'},h('b',{},o.battery?o.battery.percent+'%':'-'),h('span',{},T('home.battery')+(o.battery&&o.battery.charging?', '+T('home.charging'):''))));
 stats.append(h('div',{class:'stat'},h('b',{},'Wi-Fi'),h('span',{},S['settings.wifi.'+u.wifi]||'')));
 stats.append(h('div',{class:'stat'},h('b',{},u.firmware_version||S['settings.firmware.unknown']),h('span',{},S['settings.firmware'])));
 const sum=card(u.name,o.reachable===false?T('unit_offline'):null,stats,
  o.privacy?toggle(T('voice.mic_mute'),T('voice.mute_help'),o.privacy.mute,async on=>{const r=await save(unitPath(u.device_id,'device'),{mute:on});return r.ok}):null);
 const list=card(T('units_label'),null,h('div',{class:'list'},UNITS.map(x=>h('div',{class:'item'},h('span',{class:'dot',style:'--chipc:'+accentFor(x)}),h('div',{class:'grow'},h('b',{},x.name),h('div',{class:'hint'},x.device_id)),h('span',{class:'state'+(x.online?' on':'')},S[x.online?'settings.online.yes':'settings.online.no']),h('button',{class:'btn',type:'button',onclick:()=>pick(x.device_id)},x.name)))),h('p',{class:'hint'},T('net.pair_help')));
 const qa=card(T('rem.quick'),null,h('div',{class:'big'},...(await quickActions(u.device_id,!!u.online&&o.reachable!==false))),h('div',{class:'btns'},h('button',{class:'btn',type:'button',onclick:()=>go('remote')},S['settings.ui.g.remote'])));
 p.append(h('div',{class:'grid'},sum,qa,pvc,list))};

/* ---- LOOK ---- */
BUILDERS.look=async(p,u)=>{
 const id=u.device_id,fv=await faceView(id);
 if(fv.error||!fv.values){p.append(card(S['settings.face'],null,h('div',{class:'banner bad'},fv.error||T('net_error')),h('button',{class:'btn',onclick:()=>{BUILT.look=false;p.querySelectorAll(':scope>:not(h1)').forEach(n=>n.remove());go('look',true)}},T('retry'))));return}
 let v=Object.assign({},fv.values);const c=fv.choices;const feats=fv.features;const has=f=>feats==null||feats.includes(f);
 const cv=h('canvas',{width:640,height:480,role:'img','aria-label':T('preview')});
 const face=new Face(cv,{recipe:(fv.look&&fv.look.recipe)||'bigeyes',captions:v.captions,size:v.caption_size,lang:v.lang,c24:v.clock24,cstyle:v.clock_style,ccolor:v.clock_color,cfont:v.clock_font});
 const refresh=()=>face.set({captions:v.captions,size:v.caption_size,lang:v.lang,c24:v.clock24,cstyle:v.clock_style,ccolor:v.clock_color,cfont:v.clock_font,dim:v.tod&&bandNow(v.tod_hours)==='night'?1:0});
 const put=async patch=>{const old=Object.assign({},v);Object.assign(v,patch);refresh();const r=await save(facePath(id),patch);if(!r.ok){v=old;refresh();return false}return true};
 const looks=['neutral','happy','sad','angry','surprised','thinking','sleepy','sleeping','tired','speaking','love'];
 const states=seg(T('try_look'),looks.map(s=>({v:s,t:T('state.'+s)})).concat([{v:'clock',t:S['settings.ui.nav.time']}]),'neutral',s=>{if(s==='clock')face.set({mode:'clock'});else face.set({mode:'face',state:s});return true});
 const pv=card(T('preview'),T('preview_note'),h('div',{class:'pv'},h('div',{class:'screen'},cv),states));
 const rr=await api('/api/stackchan/kit-faces');
 if(!rr.ok){p.append(card(S['settings.face'],null,h('div',{class:'banner bad'},rr.d.error||T('net_error'))));return}
 const data=rr.d,all=data.faces||[],list=h('div',{class:'tiles',role:'radiogroup','aria-label':S['settings.face']});
 let current=(fv.look&&fv.look.recipe)||data.default;
 let sending=false;
 const markCurrent=recipe=>tiles.forEach(t=>t.setAttribute('aria-checked',String(t.dataset.recipe===recipe||t.dataset.character&&recipe.indexOf(t.dataset.character+'-L')===0)));
 const sendImg=h('img',{alt:'',width:240,height:180}),sendTitle=h('h2',{'id':'face-send-title'}),sendSpin=h('div',{class:'face-send-spin','aria-hidden':'true'}),sendText=h('p',{'aria-live':'polite'});
 const sendDialog=h('dialog',{class:'face-send',role:'dialog','aria-live':'polite','aria-labelledby':'face-send-title'},sendImg,sendTitle,sendSpin,sendText);
 sendDialog.addEventListener('click',e=>{if(e.target===sendDialog)sendDialog.close()});sendDialog.addEventListener('close',()=>{if(sendDialog._returnFocus&&sendDialog._returnFocus.isConnected)sendDialog._returnFocus.focus({preventScroll:true})});
 const showSending=(recipe,entry,tile,pending,message)=>{const name=entry.name.replace(/(^|\s)\S/g,c=>c.toUpperCase());sendDialog._returnFocus=tile;sendImg.src=kitSrc(recipe,'neutral');sendTitle.textContent=(pending?T('face.drawing_title'):T('face.sending_title')).replace('{name}',name);sendText.textContent=message||T('face.sending');if(!sendDialog.open)sendDialog.showModal()};
 let tok=0;
 const settle=async(recipe,previous)=>{const mine=++tok,w=await waitForFace(api,id,recipe,{canceled:()=>mine!==tok});if(w.result==='canceled')return;if(sendDialog.open)sendDialog.close();
  if(w.result==='ready'){current=w.recipe||recipe;markCurrent(current);paintLevels();toast(S['settings.saved'])}
  else if(w.result==='failed'){current=previous;markCurrent(previous);paintLevels();toast(w.error||T('net_error'),'bad')}
  else toast(T('face.still_drawing'))};
 const choose=async(recipe,tile,entry)=>{if(sending)return false;sending=true;tok++;const previous=current;if(tile){markCurrent(recipe);showSending(recipe,entry||all.find(x=>x.id===recipe)||all.find(x=>x.character&&recipe.indexOf(x.character+'-L')===0)||{name:recipe},tile,false,T('face.sending'))}tiles.forEach(t=>t.disabled=true);const r=await api('/api/stackchan/faces/'+encodeURIComponent(id)+'/recipe',{recipe});tiles.forEach(t=>t.disabled=false);sending=false;if(!r.ok){if(tile)markCurrent(previous);if(sendDialog.open)sendDialog.close();toast(r.d.error||T('net_error'),'bad');return false}current=recipe;face.set({recipe});if(r.d.pending){showSending(recipe,entry||all.find(x=>x.id===recipe)||{name:recipe},tile,true,r.d.message||T('face.sending'));settle(recipe,previous)}else{if(sendDialog.open)sendDialog.close();toast(r.d.message||S['settings.saved'])}return true};
 const tiles=[];
 const LV=[3,2,1,0],LVN={3:T('Full look'),2:T('Simple'),1:T('Basic'),0:T('Plain')},LVF={3:5,2:4,1:3,0:2},LVD={3:T('face.lvl3'),2:T('face.lvl2'),1:T('face.lvl1'),0:T('face.lvl0')};
 const lvOf=r=>{const m=/-L(\d)$/.exec(r||'');return m?+m[1]:null};
 let level=lvOf(current)!=null?lvOf(current):3;
 const panel=h('aside',{class:'lvpanel','aria-label':T('face.lvl_title')}),badges=[];
 const curChar=()=>{const t=tiles.find(x=>x.dataset.character&&current.indexOf(x.dataset.character+'-L')===0||x.dataset.recipe===current&&x.dataset.character);return t||null};
 const paintLevels=()=>{panel.replaceChildren(h('h3',null,T('face.lvl_title')),h('p',{class:'lvhelp'},T('face.lvl_help')));const cc=curChar();
  for(const n of LV){const r=h('input',{type:'radio',name:'face-detail-level',value:String(n),checked:level===n,onchange:()=>pickLevel(n)});panel.append(h('label',{class:'lvrow'+(level===n?' on':'')},r,h('span',{class:'lvtx'},h('b',null,LVN[n]+' · '+LVF[n]+' '+T('face.lvl_features')),h('small',null,LVD[n]))))}
  panel.append(h('p',{class:'lvnote'},cc?T('face.lvl_now').replace('{name}',cc.title).replace('{level}',LVN[lvOf(current)!=null?lvOf(current):3]):T('face.lvl_calm')));
  for(const b of badges){const own=b.t.dataset.character&&current.indexOf(b.t.dataset.character+'-L')===0||b.t.dataset.recipe===current;b.s.textContent=own&&lvOf(current)!=null?LVN[lvOf(current)]:own?LVN[3]:LVN[level]}};
 const pickLevel=async n=>{const old=level;level=n;paintLevels();const cc=curChar();if(cc){const ok=await choose(cc.dataset.character.toLowerCase()+'-L'+n,cc,all.find(x=>x.id===cc.dataset.recipe)||{name:cc.dataset.character});if(!ok){level=old;paintLevels()}else paintLevels()}};
 for(const f of all){const title=f.name.replace(/(^|\s)\S/g,c=>c.toUpperCase()),own=f.id===current||(f.character&&current.indexOf(f.character+'-L')===0),
  img=h('img',{src:kitSrc(f.id,'neutral'),alt:'',width:160,height:120,loading:'lazy',style:'width:100%;height:auto;border-radius:10px;background:#000;display:block'}),
  b=h('button',{type:'button',role:'radio',class:'tile','aria-checked':String(own),title,onclick:async()=>{if(sending)return;const ok=await choose(f.kind==='character'?f.character.toLowerCase()+'-L'+level:f.id,b,f);if(ok)paintLevels()}},img,title);b.title=title;b.dataset.recipe=f.id;if(f.character)b.dataset.character=f.character;tiles.push(b);list.append(b)}
 for(const t of tiles)if(t.dataset.character){const sp=h('span',{class:'lvbadge'});t.append(sp);badges.push({t,s:sp})}
 paintLevels();
 const note=card(S['settings.face'],null,h('div',{class:'facecols'},list,panel));
 const tintcard=card(S['settings.face.tint'],S['settings.face.tint_help'],toggle(S['settings.face.tint'],null,v.emotion_tint!==false,on=>put({emotion_tint:on}),!has('tint')));
 const caps=card(S['settings.face.captions'],T('face.captions_help'),toggle(S['settings.face.captions'],null,v.captions,on=>put({captions:on}),!has('captions')),
  seg(S['settings.face.caption_size'],c.caption_size.map(s=>({v:s,t:S['settings.face.caption_size.'+s]})),v.caption_size,s=>put({caption_size:s}),!has('packs')),
  field(S['settings.face.lang'],(()=>{const sel=h('select',{onchange:e=>put({screen_lang:e.target.value})});for(const l of c.lang)sel.append(h('option',{value:l,selected:l===v.lang},S['settings.lang.'+l]||l));return sel})()));
 const hrs=h('div',{class:'hrs'});const hv=v.tod_hours.slice();
 ['morning','day','evening','night'].forEach((b,i)=>{const inp=h('input',{type:'number',min:0,max:23,value:hv[i],'aria-label':T('face.band.'+b),onchange:async()=>{const n=hv.slice();n[i]=parseInt(inp.value,10);const ok=await put({tod_hours:n});if(ok)hv[i]=n[i];else inp.value=hv[i]}});hrs.append(field(T('face.band.'+b),inp))});
 const tod=card(S['settings.face.tod'],T('face.tod_help'),toggle(S['settings.face.tod'],null,v.tod,on=>put({tod:on}),!has('tod')),h('p',{class:'hint'},T('face.hours_help')),hrs);
  const reset=h('button',{class:'btn',type:'button',onclick:async()=>{const r=await save(facePath(id)+'/reset',{});if(r.ok){BUILT.look=false;p.querySelectorAll(':scope>:not(h1)').forEach(n=>n.remove());go('look',true)}}},S['settings.face.reset']);
 const banners=[];if(fv.pending)banners.push(h('div',{class:'banner'},S['settings.face.pending']));if(fv.unavailable&&fv.unavailable.length)banners.push(h('div',{class:'banner'},S['settings.face.unavailable']+' '+fv.unavailable.join(', ')));
 /* screen brightness and light ring */
 const dv=await api(unitPath(id,'overview'));const sv=dv.ok?dv.d.saved:{brightness:100,led:'off'};
 const bright=card(T('look.brightness'),T('look.brightness_help'),slider(T('look.brightness'),10,100,5,sv.brightness,x=>x+'%',null,x=>save(unitPath(id,'device'),{brightness:x}),[ '10%','100%']),
  toggle(T('look.auto'),dv.ok&&dv.d.light!=null?T('home.room_light')+': '+Math.round(dv.d.light)+' lux':null,false,()=>false,true),toggle(T('look.night_dim'),null,false,()=>false,true));
 const ledSw=swatches(T('look.led'),['off','mint','sky','amber','rose','lilac','lime','coral'],ledName(sv.led),async n=>{const hex=n==='off'?'off':PAL[n];return (await save(unitPath(id,'device'),{led:hex})).ok},false);
 ledSw.querySelector('[data-v=off]').classList.add('none');ledSw.querySelector('[data-v=off]').title=T('look.led_off');ledSw.querySelector('[data-v=off]').setAttribute('aria-label',T('look.led_off'));
 const led=card(T('look.led'),T('look.led_help'),ledSw,slider(T('look.led_bright'),10,100,5,100,x=>x+'%',null,null,null,true));
 refresh();const pol=await lookCards(id,u,v,has,face);
 p.append(h('div',{class:'two'},h('div',{class:'stack sticky'},pv,...banners),h('div',{class:'stack'},note,pol.cards[2],tintcard,pol.cards[0],pol.cards[1],pol.cards[3],pol.cards[4],pol.cards[5],pol.cards[6],caps,tod,bright,led,card(null,null,reset))),sendDialog);
 const pics=picSection(u.device_id);p.append(h('div',{class:'stack',style:'margin-top:18px'},pics))};


/* ---- VOICE AND SOUND ---- */
BUILDERS.voice=async(p,u)=>{const id=u.device_id,ov=await api(unitPath(id,'overview')),sv=ov.ok?ov.d.saved:{volume:70};const pr=ov.ok?ov.d.privacy:null;
 const fv=await faceView(id);const v=fv.values||{lang:'en'};const feats=fv.features;const has=f=>feats==null||feats.includes(f);
 const vol=card(T('voice.volume_now'),null,slider(T('voice.volume_now'),0,100,5,sv.volume,x=>x+'%',null,x=>save(unitPath(id,'device'),{volume:x}),['0%','100%']),
  slider(T('voice.volume'),0,100,5,u.volume_cap,x=>x+'%',null,x=>unitSet(id,{volume_cap:x}),['0%','100%']),
  toggle(T('voice.mic_mute'),T('voice.mute_help'),pr?pr.mute:u.muted,async on=>(await save(unitPath(id,'device'),{mute:on})).ok),toggle(T('voice.speaker_mute'),null,false,()=>false,true));
 const speech=card(S['settings.ui.nav.voice'],null,slider(T('voice.speed'),.75,1.5,.05,u.speech_speed,x=>x.toFixed(2)+'x',null,x=>unitSet(id,{speech_speed:x}),[T('voice.slow'),T('voice.fast')]),
  slider(T('voice.pitch'),-12,12,1,u.speech_pitch,x=>(x>0?'+':'')+x,null,x=>unitSet(id,{speech_pitch:x}),['-12',(+12)+'']),
  seg(T('Wait after you stop talking'),[{v:'quick',t:T('Quick')},{v:'normal',t:T('Normal')},{v:'patient',t:T('Patient')}],u.wait_after_talking||'normal',async m=>(await unitSet(id,{wait_after_talking:m})).ok),h('p',{class:'help'},T('How long it waits in silence before it answers. Patient suits slow talkers.')),
  seg(T('Ignore background noise'),[{v:'low',t:T('Low')},{v:'medium',t:T('Medium')},{v:'high',t:T('High')}],u.ignore_noise||'medium',async m=>(await unitSet(id,{ignore_noise:m})).ok),h('p',{class:'help'},T('Higher ignores more fans and hiss, but may miss quiet speech.')),null);
 const wake=card(T('voice.wake'),T('voice.wake_help'),toggle(T('voice.wake'),null,true,()=>false,true),slider(T('voice.wake_sens'),0,100,5,50,x=>x+'%',null,null,null,true),toggle(T('voice.stop_word'),null,true,()=>false,true));
 const lang=card(S['settings.face.lang'],null,(()=>{const sel=h('select',{'aria-label':S['settings.face.lang'],onchange:e=>save(facePath(id),{screen_lang:e.target.value})});for(const l of (fv.choices?fv.choices.lang:LANGS_ALL))sel.append(h('option',{value:l,selected:l===v.lang},S['settings.lang.'+l]||l));return sel})());
 const vc=await voiceCards(id,u,v);p.append(h('div',{class:'grid'},vol,speech,...vc,lang,wake))};

/* ---- NETWORK ---- */
BUILDERS.network=async(p,u)=>{const id=u.device_id;
 const net=card(h('span',{},'Wi-Fi'),null);const nt=await api(unitPath(id,'network-test'),{});const steps=nt.ok&&nt.d.steps?nt.d.steps:[];
 const wl=steps.find(s=>/wifi/i.test(s.step||''));
 net.append(kv([[T('net.current'),S['settings.wifi.'+u.wifi]],[T('net.signal'),wl?wl.line.replace(/^Wi-Fi:\s*/i,''):null],[S['settings.online'],S[u.online?'settings.online.yes':'settings.online.no']]]),
  h('div',{class:'row off'},h('div',{class:'lbl'},h('b',{},T('net.join'),' ',soonBadge()),h('span',{},T('net.join_help'))),h('button',{class:'btn',disabled:true,type:'button'},T('net.join'))));
 const tr=await tsCard(p,u);
 const test=card(S['settings.net'],T('system.net_help'));const out=h('div',{});test.append(out,h('button',{class:'btn pri',type:'button',onclick:async()=>{out.replaceChildren(h('p',{class:'hint'},'...'));const r=await api(unitPath(id,'network-test'),{});const d=r.d;
  out.replaceChildren(d.steps&&d.steps.length?simpleList(d.steps.map(s=>[s.state==='ok'?'':s.state==='warn'?'warn':'fail',s.line])):'',h('p',{},d.summary||d.error||''),d.fix?h('p',{class:'hint'},d.fix):null)}},S['settings.net.run']));
 const pair=card(T('net.paired'),T('net.pair_help'),kv([[T('system.host'),HOST],[S['settings.device_id'],id]]));
 p.append(h('div',{class:'grid'},net,tr,test,pair))};


async function tsCard(p,u){const id=u.device_id,tv=await api(unitPath(id,'travel')),c=card(T('units.travel'),T('units.travel_help'));
 const again=()=>{BUILT.network=false;p.querySelectorAll(':scope>:not(h1)').forEach(n=>n.remove());go('network',true)};
 c.append(h('ol',{class:'how'},h('li',{},T('ts.step1'),' ',h('a',{class:'lnk',href:'https://login.tailscale.com/admin/settings/keys',target:'_blank',rel:'noopener noreferrer'},T('ts.step1_link'))),h('li',{},T('ts.step2')),h('li',{},T('ts.step3'))),
  h('h3',{},T('ts.happens')),h('ul',{class:'steps'},['h1','h2','h3','h4'].map(k=>h('li',{},T('ts.'+k)))));
 const about=h('details',{},h('summary',{style:'cursor:pointer;font-weight:600;min-height:44px;display:flex;align-items:center'},T('ts.about')),h('p',{class:'hint'},T('ts.about_body')),h('p',{},h('a',{class:'lnk',href:'https://github.com/getmaipai/stackchan/blob/main/docs/user/use-it-anywhere.md',target:'_blank',rel:'noopener noreferrer'},T('ts.guide'))));
 if(!(tv.ok&&tv.d.available)){c.append(h('div',{class:'banner'},tv.ok?(tv.d.error||T('ts.err.not_compiled')):(tv.d.error||T('net_error'))),h('span',{class:'badge'},T('soon')),about);return c}
 const d=tv.d;const errText={refusal:T('ts.err.refusal'),key:T('ts.err.bad_key'),error:T('ts.err.bad_key')}[d.last_error]||'';
 c.append(h('h3',{},T('units.travel_state')),kv([[T('units.travel_state'),T('ts.state.'+d.phase)],[T('ts.addr'),d.ip||''],[T('ts.route'),d.route==='private'?T('ts.route.private'):T('ts.route.home')],[T('ts.last_error'),errText]]));
 c.append(toggle(T('net.private_on'),null,!!d.enabled,async on=>(await save(unitPath(id,'travel'),{enabled:on})).ok));
 const key=h('input',{type:'password',autocomplete:'off',spellcheck:'false','aria-label':T('units.travel_key'),name:'ts-'+uid()});
 const peer=h('input',{type:'text',inputmode:'decimal',autocomplete:'off',value:d.peer||'','aria-label':T('net.hub_addr'),name:'ts-'+uid()});
 c.append(field(T('units.travel_key'),key),h('p',{class:'hint'},T('units.travel_hidden')),
  h('div',{class:'btns'},h('button',{class:'btn pri',type:'button',onclick:async()=>{const r=await save(unitPath(id,'travel'),{key:key.value});if(r.ok){key.value='';again()}}},T('units.travel_send'))),
  field(T('net.hub_addr'),peer),h('p',{class:'hint'},d.peer_saved?S['settings.saved']:''),
  h('div',{class:'btns'},h('button',{class:'btn pri',type:'button',onclick:async()=>{const r=await save(unitPath(id,'travel'),{peer:peer.value});if(r.ok)again()}},T('ts.peer_save'))));
 const out=h('p',{role:'status'});
 c.append(h('div',{class:'btns'},h('button',{class:'btn',type:'button',onclick:async e=>{const b=e.currentTarget;b.disabled=true;const r=await api(unitPath(id,'travel'));b.disabled=false;const x=r.d;
   out.textContent=!r.ok||!x.available?(x.error||T('net_error')):x.phase==='connected'?T('ts.test.ok'):!x.ready_to_use?T('ts.test.nokey'):x.last_error?errOf(x):T('ts.test.ready')}},T('ts.test')),
  h('button',{class:'btn bad',type:'button',onclick:async()=>{if(await ask(T('units.travel_forget')+'?',T('units.travel_forget'))){const r=await save(unitPath(id,'travel'),{forget:true});if(r.ok)again()}}},T('units.travel_forget'))),out,about);
 function errOf(x){return {refusal:T('ts.err.refusal'),key:T('ts.err.bad_key'),error:T('ts.err.bad_key')}[x.last_error]||''}
 return c}

/* ---- BEHAVIOR ---- */
BUILDERS.behavior=async(p,u)=>{const id=u.device_id,ov=await api(unitPath(id,'overview')),sv=ov.ok?ov.d.saved:{idle_motion:true},pr=ov.ok?ov.d.privacy:null;
 const body=card(T('beh.head'),null,seg(T('Idle movement'),[{v:'off',t:T('Off')},{v:'calm',t:T('Calm')},{v:'lively',t:T('Lively')}],sv.idle_movement||'off',async m=>(await save(unitPath(id,'device'),{idle_movement:m})).ok),h('p',{class:'help'},T('Off keeps the head still until it is spoken to. Calm and lively let it look around when nobody is talking.')),
  toggle(T('Look toward the speaker'),T('Turns or glances toward you when you start talking.'),!!sv.look_speaker,async on=>(await save(unitPath(id,'device'),{look_speaker:on})).ok),
  toggle(T('wake_look'),T('wake_look_help'),sv.look_on_wake!==false,async on=>(await save(unitPath(id,'device'),{look_on_wake:on})).ok),
  toggle(T('Look for faces'),T('Searches the room with the camera when something moves. Needs the camera on.'),!!sv.look_faces,async on=>(await save(unitPath(id,'device'),{look_faces:on})).ok),
  toggle(T('beh.sleep'),T('beh.sleep_help'),false,()=>false,true));
 const seek=await lookSeekCard(id,sv);
 const swipe=await swipePagesCard(id);
 const priv=card(S['settings.ui.nav.privacy'],T('privacy.lead'),toggle(T('beh.vision'),T('beh.vision_help'),pr?pr.vision_off:false,async on=>(await save(unitPath(id,'device'),{vision_off:on})).ok,!pr),
  toggle(T('beh.quiet_mode'),T('beh.quiet_mode_help'),pr?pr.quiet:false,async on=>(await save(unitPath(id,'device'),{quiet:on})).ok,!pr),
  toggle(T('voice.mic_mute'),T('voice.mute_help'),pr?pr.mute:u.muted,async on=>(await save(unitPath(id,'device'),{mute:on})).ok,!pr));
 p.append(h('div',{class:'grid'},body,seek,priv,quietCard(id,sv),musicCard(id,sv)),h('div',{class:'stack',style:'margin-top:18px'},...(swipe?[swipe]:[]),await timeCard(u),await alarmCard(u),await reactCard(u),await peopleCard(u)))};
/* Quiet hours like a phone's Do Not Disturb (owner decision 22): off until set; Quiet now holds until turned off; alarms and timers still ring. */
function quietCard(id,sv){const q=Object.assign({enabled:false,from:'22:00',to:'07:00',days:[0,1,2,3,4,5,6]},sv.quiet_schedule||{});
 const persist=async()=>(await save2(id,{quiet_schedule:q})).ok;
 const dn=['Sun','Mon','Tue','Wed','Thu','Fri','Sat'];
 const time=(k,label)=>h('label',{class:'f'},T(label),h('input',{type:'time',value:q[k],onchange:e=>{q[k]=e.target.value||q[k];persist()}}));
 const days=h('div',{class:'pills',role:'group','aria-label':T('Days')});
 dn.forEach((n,i)=>days.append(h('button',{class:'pill',type:'button','aria-pressed':String(q.days.includes(i)),onclick:e=>{const on=!q.days.includes(i);q.days=on?[...q.days,i].sort():q.days.filter(d=>d!==i);e.currentTarget.setAttribute('aria-pressed',String(on));persist()}},T(n))));
 return card(T('Quiet hours'),null,
  toggle(T('Quiet now'),T('Holds until you turn it off. Alarms and timers you set still ring.'),!!sv.quiet_now,async on=>(await save2(id,{quiet_now:on})).ok),
  toggle(T('Quiet on a schedule'),T('Off until you turn it on. Sounds stay quiet in these hours, on the days you pick.'),q.enabled,async on=>{q.enabled=on;return persist()}),
  h('div',{class:'grid2'},time('from','From'),time('to','To')),days)}
function save2(id,body){return save(unitPath(id,'device'),body)}
/* Dance to music: the unit measures sound levels and tempo only; the host turns the dance controller on (off until chosen). */
function musicCard(id,sv){const st=h('p',{class:'hint',role:'status'},T('pol.dance.status.'+(sv.dance_status||'off')));
 const c=card(T('pol.dance.title'),T('pol.dance.privacy'),toggle(T('pol.dance.toggle'),T('pol.dance.help'),!!sv.dance_to_music,async on=>{const r=await save(unitPath(id,'device'),{dance_to_music:on});if(r.ok&&r.d.status)st.textContent=T('pol.dance.status.'+r.d.status);return r.ok}),st);return c}
function clockPreview(v){/* the clock as the robot will show it: the person picks here, the host sends the one chosen look (no switching on the robot) */
 const cv=h('canvas',{width:640,height:480,role:'img','aria-label':T('preview'),style:'width:100%;border-radius:12px;background:#000'});
 const face=new Face(cv,{recipe:'bigeyes',mode:'clock',c24:v.clock24,cstyle:v.clock_style,ccolor:v.clock_color,cfont:v.clock_font});face.set({mode:'clock'});
 return{el:h('div',{class:'screen',style:'max-width:360px'},cv),upd:()=>face.set({mode:'clock',c24:v.clock24,cstyle:v.clock_style,ccolor:v.clock_color,cfont:v.clock_font})}}
async function timeCard(u){const id=u.device_id,cv=await api(unitPath(id,'clock')),fv=await faceView(id),v=fv.values||{},has=f=>fv.features==null||(fv.features||[]).includes(f);
 const c=card(S['settings.clock'],T('time.zone_help'));
 if(cv.ok&&cv.d.zones){const sel=h('select',{'aria-label':S['settings.clock.zone'],onchange:e=>save(unitPath(id,'clock'),{zone:e.target.value})});for(const z of cv.d.zones)sel.append(h('option',{value:z.id,selected:z.id===cv.d.zone},z.label));
  c.append(field(S['settings.clock.zone'],sel),h('div',{class:'btns'},h('button',{class:'btn',type:'button',onclick:()=>save(unitPath(id,'clock'),{sync:true})},S['settings.clock.sync'])))}
 else c.append(h('div',{class:'banner'},(cv.d&&cv.d.error)||T('net_error')));
 if(fv.values){const pv=clockPreview(v);c.append(pv.el,toggle(T('face.clock24'),null,v.clock24,async on=>{v.clock24=on;pv.upd();return (await save(facePath(id),{clock24:on})).ok},!has('clock')),
  seg(T('face.clock_style'),[{v:'digits',t:T('face.clock_digits')},{v:'ring',t:T('face.clock_ring')},{v:'desk',t:T('Desk')},{v:'flip',t:T('Flip')}],v.clock_style,async s=>{v.clock_style=s;pv.upd();return (await save(facePath(id),{clock_style:s})).ok},!has('clock')),
  seg(T('Clock color'),['white','amber','green','cyan','blue','pink','red','violet'].map(k=>({v:k,t:T(k.charAt(0).toUpperCase()+k.slice(1))})),v.clock_color,async s=>{v.clock_color=s;pv.upd();return (await save(facePath(id),{clock_color:s})).ok},!has('clock')),
  seg(T('Clock font'),[{v:'segments',t:T('Segments')},{v:'round',t:T('Round')},{v:'slim',t:T('Slim')}],v.clock_font,async s=>{v.clock_font=s;pv.upd();return (await save(facePath(id),{clock_font:s})).ok},!has('clock')),
  slider(T('face.clock_idle'),0,3600,30,v.clock_idle_s,x=>x===0?T('face.never'):x+' '+T('face.seconds'),null,x=>save(facePath(id),{clock_idle_s:x}),null,!has('clock')))}
 c.append(h('h3',{},T('time.timers')),h('p',{class:'hint'},T('time.timers_help')));return c}
async function alarmCard(u){const id=u.device_id;let rows=(u.alarms||[]).map(a=>({time:a.time,label:a.label||'',days:a.days||['mon','tue','wed','thu','fri','sat','sun']}));
 const c=card(S['settings.alarms'],T('time.alarms_help'));const list=h('div',{class:'list'});
 const DAYS=['mon','tue','wed','thu','fri','sat','sun'];
 const persist=()=>unitSet(id,{alarms:rows.filter(r=>/^\d\d:\d\d$/.test(r.time)&&r.days.length)});
 const draw=()=>{list.replaceChildren();if(!rows.length)list.append(h('div',{class:'empty'},T('time.no_alarms')));
  rows.forEach((r,i)=>list.append(h('div',{class:'item'},h('input',{type:'time',value:r.time,style:'width:130px','aria-label':S['settings.alarm_time'],onchange:e=>{r.time=e.target.value;persist()}}),
   h('input',{type:'text',value:r.label,maxlength:60,class:'grow','aria-label':S['settings.alarm_label'],style:'flex:1 1 140px;width:auto',onchange:e=>{r.label=e.target.value;persist()}}),
   h('div',{class:'days'},DAYS.map(d=>h('button',{type:'button',class:'pill','aria-pressed':String(r.days.includes(d)),onclick:e=>{r.days=r.days.includes(d)?r.days.filter(x=>x!==d):DAYS.filter(x=>x===d||r.days.includes(x));e.target.setAttribute('aria-pressed',String(r.days.includes(d)));persist()}},T('day.'+d)))),
   h('button',{class:'btn',type:'button',onclick:()=>{rows.splice(i,1);draw();persist()}},T('time.remove')))))};
 draw();c.append(list,h('div',{class:'btns'},h('button',{class:'btn',type:'button',onclick:()=>{rows.push({time:'07:30',label:'',days:DAYS.slice()});draw();persist()}},S['settings.alarm_add'])));return c}
async function reactCard(u){const id=u.device_id,r=await api(unitPath(id,'reactions')),c=card(S['settings.react'],S['settings.react.help']);
 if(!r.ok){c.append(h('div',{class:'banner'},r.d.error||T('net_error')));return c}
 let rows=r.d.rows.map(x=>Object.assign({},x));const ch=r.d.choices;let dirty=false;
 const list=h('div',{class:'list'});const saveB=h('button',{class:'btn pri',type:'button',disabled:true,onclick:async()=>{const k=await save(unitPath(id,'reactions'),{rows});if(k.ok){dirty=false;saveB.disabled=true;note.hidden=true}}},S['settings.react.save']);
 const note=h('p',{class:'hint',hidden:!r.d.builtin},S['settings.react.builtin']);const mark=()=>{dirty=true;saveB.disabled=false};
 const sel=(row,key,vals,lab)=>field(lab,(()=>{const s=h('select',{onchange:e=>{row[key]=e.target.value;mark()}});for(const v of vals)s.append(h('option',{value:v,selected:v===row[key]},pretty(v)));return s})());
 const draw=()=>{list.replaceChildren(h('div',{class:'rx h','aria-hidden':'true'},h('span',{},T('react.words')),h('span',{},T('react.face')),h('span',{},T('react.sound')),h('span',{},T('react.dance')),h('span',{})));
  rows.forEach((row,i)=>list.append(h('div',{class:'rx'},field(T('react.words'),h('input',{type:'text',value:row.say,maxlength:23,onchange:e=>{row.say=e.target.value;mark()}})),sel(row,'face',ch.face,T('react.face')),sel(row,'sound',ch.sound,T('react.sound')),sel(row,'dance',ch.dance,T('react.dance')),h('button',{class:'btn',type:'button','aria-label':T('time.remove')+' '+row.say,onclick:()=>{rows.splice(i,1);draw();mark()}},'×'))))};
 draw();c.append(note,h('div',{class:'list',style:'max-height:520px;overflow:auto;padding-right:4px'},list),h('div',{class:'btns'},h('button',{class:'btn',type:'button',onclick:()=>{rows.push({say:'',face:'happy',sound:'none',dance:'none'});draw();mark()}},T('react.add')),saveB,
  h('button',{class:'btn',type:'button',onclick:async()=>{const k=await save(unitPath(id,'reactions')+'/reset',{});if(k.ok){const n=await api(unitPath(id,'reactions'));rows=n.d.rows;note.hidden=false;dirty=false;saveB.disabled=true;draw()}}},S['settings.react.reset'])));return c}
async function peopleCard(u){const id=u.device_id,r=await api('/api/stackchan/people'),c=card(S['settings.people'],T('people.empty_help'));
 if(!r.ok){c.append(h('div',{class:'banner'},r.d.error||T('net_error')));return c}
 let d=r.d;const list=h('div',{class:'list'});
 const one=(person)=>{const p=Object.assign({id:'',name:'',color:'none',caption_size:'medium',wake_phrase:''},person);
  const name=h('input',{type:'text',value:p.name,maxlength:24}),wake=h('input',{type:'text',value:p.wake_phrase,maxlength:24});
  const sw=swatches(S['settings.people.color'],d.choices.color,p.color,x=>{p.color=x});
  const sz=seg(S['settings.people.caption'],d.choices.caption_size.map(s=>({v:s,t:S['settings.face.caption_size.'+s]})),p.caption_size,x=>{p.caption_size=x});
  const row=h('div',{class:'item',style:'display:grid;gap:12px'},h('div',{class:'hrs'},field(S['settings.people.name'],name),field(S['settings.people.wake'],wake)),sw,sz,h('div',{class:'btns'},
   h('button',{class:'btn pri',type:'button',onclick:async()=>{const k=await save('/api/stackchan/people',{id:p.id,name:name.value,color:p.color,caption_size:p.caption_size,wake_phrase:wake.value});if(k.ok){d=k.d;draw()}}},S['settings.people.save']),
   p.id?h('button',{class:'btn',type:'button',onclick:()=>save('/api/stackchan/people/'+encodeURIComponent(p.id)+'/use/'+encodeURIComponent(id),{})},S['settings.people.use']):null,
   p.id?h('button',{class:'btn bad',type:'button',onclick:async()=>{const k=await api('/api/stackchan/people/'+encodeURIComponent(p.id)+'/remove',{});if(k.ok){d=k.d;draw()}}},S['settings.people.remove']):null));return row};
 const draw=()=>{list.replaceChildren();if(!d.people.length)list.append(h('div',{class:'empty'},S['settings.people.none']));for(const x of d.people)list.append(one(x))};
 draw();const add=h('div',{});c.append(list,h('div',{class:'btns'},h('button',{class:'btn',type:'button',onclick:()=>{add.replaceChildren(one({}));add.scrollIntoView({block:'nearest'})}},T('people.add'))),add);return c}

/* ---- GAMES AND FUN ---- */
BUILDERS.play=async(p,u)=>{const id=u.device_id,g=await api(unitPath(id,'games')),fv=await faceView(id);
 const games=card(S['settings.games'],null);
 if(g.ok&&g.d.games){if(g.d.playing)games.append(h('div',{class:'banner'},T('games.playing')));
  const L=h('div',{class:'list'});for(const x of g.d.games)L.append(h('div',{class:'item'},h('div',{class:'grow'},h('b',{},x.title)),h('div',{class:'pills'},x.scores.length?x.scores.map((s,i)=>h('span',{class:'badge',title:T('games.best')},(i===0?T('games.best')+' ':'')+s+(x.unit?' '+x.unit:''))):h('span',{class:'hint'},T('games.empty')))));games.append(L)}
 else games.append(h('div',{class:'banner'},(g.d&&g.d.error)||T('net_error')),h('span',{class:'badge'},T('soon')));
 const bp=g.ok&&g.d.by_person&&g.d.by_person.length?card(T('Best scores by person'),T('Scores are filed under a name only when MaiPai Home or the notes passphrase says who is playing; otherwise they go under Someone. They stay on this computer.'),...g.d.by_person.map(x=>{const who=x.person==='Someone'?T('Someone'):x.person;
  return h('div',{class:'item'},h('div',{class:'grow'},h('b',{},who),...x.games.map(gm=>{const t=(g.d.games.find(q=>q.id===gm.id)||{title:gm.id});return h('div',{class:'hint'},t.title+': '+gm.scores.join(', '))})),
   h('button',{type:'button',class:'btn bad',onclick:async()=>{if(!(await ask(T('Delete scores')+' - '+who+'?',T('Delete scores'))))return;const r=await save(unitPath(id,'forget-scores'),{person:x.person},true);if(r.ok){BUILT.play=false;p.querySelectorAll(':scope>:not(h1)').forEach(n=>n.remove());go('play',true)}else toast(r.d.error,'bad')}},T('Delete scores')))})):null;
 const pn=await api('/api/stackchan/pantry');
 const pantryCard=pn.ok&&pn.d.enabled?(()=>{const kinds=['joke','riddle','trivia','story','line','object'],f={kind:'',language:'',q:''},list=h('div',{class:'list'}),note=h('p',{class:'hint',role:'status'});
  const load=async()=>{const r=await fetch('/api/stackchan/pantry/list',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(f)}).then(x=>x.json()).catch(()=>null);list.replaceChildren();if(!r||!r.rows){list.append(h('div',{class:'banner'},T('net_error')));return}
   if(!r.rows.length)list.append(h('div',{class:'empty'},T('Nothing here yet. Press Refill now and your model will write some.')));
   for(const x of r.rows)list.append(h('div',{class:'item',style:'min-height:56px'},h('div',{class:'grow'},h('b',{},x.text.replace('|',' ')),x.answer?h('div',{class:'hint'},x.answer):null,h('div',{class:'hint'},x.kind+' · '+x.language+(x.situation?' · '+x.situation:'')+(x.built_in?' · built-in':''))),
    h('div',{class:'btns'},h('button',{type:'button',class:'btn',onclick:async()=>{const d=await save('/api/stackchan/pantry/delete',{id:x.id},true);if(d.ok)load()}},T('Delete')),
    h('button',{type:'button',class:'btn bad',onclick:async()=>{if(!(await ask(T('Never again')+'?',T('Never again'))))return;const d=await save('/api/stackchan/pantry/never-again',{id:x.id},true);if(d.ok)load()}},T('Never again')))));
   note.textContent=(r.total+' · '+T('Used today')+' '+r.calls_today+'/'+r.daily_cap)+(f.kind==='line'&&r.situations?' · '+Object.entries(r.situations).sort().map(([k,v])=>k+' '+v).join(', '):'')};
  const kind=h('select',{'aria-label':T('Kind'),onchange:e=>{f.kind=e.target.value;load()}},h('option',{value:''},T('Kind')),...kinds.map(k=>h('option',{value:k},k)));
  const lang=h('select',{'aria-label':T('Language'),onchange:e=>{f.language=e.target.value;load()}},h('option',{value:''},T('Language')),...['en','es','fr','de','pt','it'].map(k=>h('option',{value:k},k)));
  const q=h('input',{type:'search','aria-label':T('Search'),placeholder:T('Search'),oninput:e=>{f.q=e.target.value;load()}});
  const refill=h('button',{type:'button',class:'btn pri',onclick:async()=>{if(!f.kind||!f.language){toast(T('Kind')+' + '+T('Language'),'warn');return}note.textContent=T('Asking your model. This can take a minute.');const d=await save('/api/stackchan/pantry/refill',{kind:f.kind,language:f.language},true);if(!d.ok)toast(d.d.error,'bad');else if(d.d.stopped)toast(d.d.stopped,'warn');load()}},T('Refill now'));
  load();return card(T('Jokes and games content'),null,...(pn.d.built_in&&pn.d.built_in.text?[h('p',{class:'hint'},pn.d.built_in.text)]:[]),h('div',{class:'grid2'},kind,lang),q,h('div',{class:'btns'},refill),note,list)})():null;
 const tk=g.d&&g.d.talk,talkCard=tk?card(tk.title,tk.help,h('div',{class:'list'},...tk.games.map(x=>h('div',{class:'item'},h('div',{class:'grow'},h('b',{},x.title),h('div',{class:'hint'},x.hint)))))):null;

 p.append(h('div',{class:'grid'},games,...(bp?[bp]:[]),...(pantryCard?[pantryCard]:[]) ,...(talkCard?[talkCard]:[]))) };

/* ---- SYSTEM ---- */
BUILDERS.system=async(p,u)=>{const id=u.device_id;
 const name=h('input',{type:'text',value:u.name,maxlength:40,onchange:async e=>{const r=await unitSet(id,{name:e.target.value});if(r.ok){u.name=e.target.value;drawChips()}}});
 const persona=h('textarea',{value:u.persona,maxlength:2000,onchange:e=>unitSet(id,{persona:e.target.value})});
 const url=h('input',{type:'text',value:u.llm.url||''}),model=h('input',{type:'text',value:u.llm.model||''}),key=h('input',{type:'text',value:u.llm.api_key_env||''});
 const llmSave=()=>unitSet(id,{llm:{url:url.value,model:model.value,api_key_env:key.value}});[url,model,key].forEach(i=>i.addEventListener('change',llmSave));
 const unit=card(S['settings.unit'],null,field(S['settings.unit_name'],name),field(S['settings.persona'],persona),h('p',{class:'hint'},T('units.persona_help')),
  h('details',{},h('summary',{style:'cursor:pointer;font-weight:600;min-height:44px;display:flex;align-items:center'},S['settings.llm']),h('div',{class:'list',style:'margin-top:10px'},field(S['settings.llm_url'],url),field(S['settings.llm_model'],model),field(S['settings.llm_key_env'],key))));
 const det=card(S['settings.details'],null);const dd=await api(unitPath(id,'details'));
 if(dd.ok&&dd.d.version){const d=dd.d,free=d.internal_free||0,low=d.internal_min||0;det.append(kv([[S['settings.firmware'],d.version],['Tag',d.tag],[T('sys.storage'),d.image+', '+d.slot],[T('sys.memory'),bytesWord(free)+' '+T('sys.free')+', '+bytesWord(low)+' '+T('sys.lowest')]]),
  h('div',{class:'meter','aria-hidden':'true'},h('i',{style:'width:'+clamp(free/1000/1.2,2,100)+'%'})))}
 else det.append(h('div',{class:'banner'},(dd.d&&dd.d.error)||T('net_error')));
 const upd=card(T('nav.system'),T('system.update_help'));const out=h('p',{role:'status'});
 upd.append(kv([[S['settings.firmware'],u.firmware_version||S['settings.firmware.unknown']]]),out,h('div',{class:'btns'},h('button',{class:'btn pri',type:'button',onclick:async()=>{const r=await api(setPath(id)+'/update',{});out.textContent=r.ok?(r.d.message||''):(r.d.error||'')}},T('system.check')),
  h('button',{class:'btn',type:'button',onclick:async()=>{if(await ask(S['settings.update_confirm_ask'],S['settings.update_confirm'])){const r=await api(setPath(id)+'/update',{confirm:true});out.textContent=r.ok?(r.d.message||''):(r.d.error||'');if(!r.ok)toast(r.d.error,'bad')}}},S['settings.update_confirm'])));
 const rst=card(T('sys.restart'),T('sys.restart_help'),h('div',{class:'btns'},h('button',{class:'btn',disabled:true,type:'button'},T('sys.restart'),' ',soonBadge())));
 const word=h('input',{type:'text',autocomplete:'off','aria-label':T('sys.reset_type')});
 const reset=card(T('sys.reset'),T('sys.reset_help'),field(T('sys.reset_type'),word),h('div',{class:'btns'},h('button',{class:'btn bad',type:'button',onclick:async()=>{if(word.value!=='RESET'){toast(T('sys.reset_type'),'bad');return}if(await ask(T('sys.reset_help'),T('sys.reset_go'))){const r=await save(unitPath(id,'reset'),{confirm_word:word.value});if(r.ok)word.value=''}}},T('sys.reset_go'))));
 const lk=(t,u2)=>h('a',{class:'lnk',href:u2,target:'_blank',rel:'noopener noreferrer'},t);
 const about=card(T('sys.about'),T('sys.source_note'),kv([[S['settings.firmware'],u.firmware_version||S['settings.firmware.unknown']],[T('sys.host_version'),HOSTV],[T('sys.license'),'GNU AGPL-3.0']]),
  h('div',{class:'list'},h('div',{},lk(T('sys.source'),'https://github.com/getmaipai/stackchan')),h('div',{},lk(T('sys.docs'),'https://github.com/getmaipai/stackchan/tree/main/docs/user'))));
 p.append(h('div',{class:'grid'},unit,det,upd,about,rst,reset))};
"""

from maipai_body.settings_ui_nav import CSS as CSS_NAV, JS as JS_NAV

CSS = CSS + CSS_NAV
JS = JS + JS_NAV
RR_PATH_JS = "function rrPath(c,x,y,w,h,r){r=Math.min(r,w/2,h/2);c.moveTo(x+r,y);c.arcTo(x+w,y,x+w,y+h,r);c.arcTo(x+w,y+h,x,y+h,r);c.arcTo(x,y+h,x,y,r);c.arcTo(x,y,x+w,y,r);c.closePath()}\n"
JS = JS.replace("/*__CLK_LAY__*/{}", (Path(__file__).with_name("clock_layouts.json")).read_text()).replace("/*__FACE_SHAPES__*/", RR_PATH_JS + banner_js() + overlay_js()) + JS_POLISH + JS_PAGES_FULL + JS_LOCK + JS_LINK + JS_FAMILY + JS_WAKEMAKER + JS_CHARACTER

from maipai_body.settings_ui_shell import css as _shell_css, js as _shell_js  # noqa: E402

CSS = CSS + _shell_css()
JS = JS + JS_FACEWAIT + _shell_js()

PAGE = r"""<!doctype html><html lang='__CODE__'><head><meta charset='utf-8'>
<meta name='viewport' content='width=device-width, initial-scale=1'>
<meta name='color-scheme' content='light dark'>
<link rel='icon' href='/assets/brand/maipai-stackchan-icon-light.png'>
<title>__TITLE__ - MaiPai for StackChan</title>
<style>__CSS__</style>
</head><body>
<noscript>__TITLE__</noscript>
<script>
let S=__STRINGS__;
__JS__
__PICS__
main();
</script></body></html>"""
