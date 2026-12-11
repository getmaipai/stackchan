#!/usr/bin/env python3
"""Writes ONE self-contained HTML (no network) that simulates the two six-light bars for every pattern of lights_patterns.py, with a day, night
and quiet switch, a light and dark page, and a pause. Usage: python3 scripts/virtual-unit/lights_sheet.py OUT.html
Placement: host-side development tool; no firmware change. Upstream: none."""
import html
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import lights_patterns as L

PAGE = """<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Light bar patterns</title><style>
:root{--bg:#f7f8fa;--fg:#1c2128;--mut:#58626e;--card:#fff;--line:#dde1e6;--acc:#1b63c4;--bar:#e6e9ee;color-scheme:light}
@media (prefers-color-scheme:dark){:root:not([data-theme=light]){--bg:#12161b;--fg:#e4e8ec;--mut:#a0aab5;--card:#1a2027;--line:#2c343d;--acc:#6aa8ff;--bar:#0b0e12;color-scheme:dark}}
:root[data-theme=dark]{--bg:#12161b;--fg:#e4e8ec;--mut:#a0aab5;--card:#1a2027;--line:#2c343d;--acc:#6aa8ff;--bar:#0b0e12;color-scheme:dark}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--fg);font:16px/1.5 system-ui,-apple-system,sans-serif;padding:16px}main{max-width:1000px;margin:auto}
h1{font-size:1.5rem}h2{font-size:1.1rem;margin:1.6rem 0 .5rem;border-bottom:1px solid var(--line);padding-bottom:6px}p,small{color:var(--mut)}
button,label{font:inherit;color:var(--fg);background:var(--card);border:1px solid var(--line);border-radius:8px;padding:6px 12px;cursor:pointer;margin-right:6px}
.row{display:grid;grid-template-columns:150px 1fr;gap:12px;align-items:center;background:var(--card);border:1px solid var(--line);border-radius:12px;padding:10px;margin:8px 0}
.bars{display:flex;gap:18px;background:var(--bar);border-radius:12px;padding:10px;justify-content:center}.bar{display:flex;flex-direction:column-reverse;gap:6px}
.led{width:18px;height:18px;border-radius:50%;background:#2a2f36}.name{font-weight:600}.meta{font-size:.875rem;color:var(--mut)}
@media (max-width:560px){.row{grid-template-columns:1fr}}
</style></head><body><main><h1>Light bar patterns: setup and system screens</h1>
<p>Two bars, six lights each, both the same color. Each row is one state. Colors are the documented ones; nothing flashes faster than 3 Hz. The screen text always carries the meaning. <button id="t" type="button">Light or dark page</button></p>
<p>Brightness: <label><input type="radio" name="m" value="day" checked> Day (cap __DAY__ percent)</label><label><input type="radio" name="m" value="night"> Night (__NIGHT__)</label><label><input type="radio" name="m" value="quiet"> Full quiet (off)</label>
<label><input type="checkbox" id="alt"> Show the violet alternative for setup</label> <button id="p" type="button">Pause</button></p>
<div id="rows"></div>
<h2>Rules</h2><p>Day cap __DAY__ percent, night __NIGHT__, full quiet off. Pink (camera) and the other always-on cues override these. The hard mute of the lights stays respected. Full text: docs/design/unit-ui-lights.md.</p>
<script>
var P=__DATA__, C=__COLORS__, CAP={day:__DAY__,night:__NIGHT__,quiet:0}, N=__N__, mode='day', alt=false, paused=false, t0=performance.now(), off=0;
var rows=document.getElementById('rows');
P.forEach(function(r,i){var d=document.createElement('div');d.className='row';
 d.innerHTML='<div class="bars">'+[0,1].map(function(){return '<div class="bar">'+Array(N).fill('<span class="led"></span>').join('')+'</div>'}).join('')+'</div>'
 +'<div><div class="name"></div><div class="meta"></div></div>';
 d.querySelector('.name').textContent=r.screen+': '+r.state;
 d.querySelector('.meta').textContent=r.kind+(r.period_ms?', '+r.period_ms+' ms':'')+', color '+r.color+', peak '+r.peak+'%. '+r.why;
 rows.appendChild(d);r.el=d;});
function bump(t,a,b){if(t<a||t>b)return 0;var x=(t-a)/(b-a);return Math.sin(Math.PI*x)}
function level(r,t,i){var p=r.period_ms,k=r.kind;
 if(k==='off')return 0; if(k==='steady')return Math.min(1,t/600);
 if(k==='pulse'){ if(p>=5000)return bump(t%p,0,700); return .5-.5*Math.cos(2*Math.PI*(t%p)/p)}
 if(k==='double'){var u=t%3200;return Math.max(bump(u,0,300),bump(u,450,750))}
 if(k==='sweep'){var u=t%2600,pos=Math.floor(u/(p/N)); return u<p&&pos===i?1:0}
 if(k==='fill'){var on=Math.ceil(N*r.fill); if(i>=on)return 0; return .6+.4*(.5-.5*Math.cos(2*Math.PI*(t%p)/p))}
 return 0}
function frame(now){ if(!paused){var t=now-t0;
 P.forEach(function(r){var cname=(alt&&r.screen!=='update'&&r.color==='cyn')?r.color:r.color; if(alt&&(r.screen==='connect_computer'||r.screen==='wifi_setup'||r.screen==='adopting')&&r.color!=='amber')cname='violet';
  var col=C[cname]||'#fff', cap=CAP[mode]/100, leds=r.el.querySelectorAll('.led');
  leds.forEach(function(e,j){var i=j%N; var v=level(r,t,i)*r.peak/100*(cap/ (CAP.day/100)) * (mode==='day'?1:1);
   if(mode!=='day')v=level(r,t,i)*Math.min(r.peak,CAP[mode])/100;
   v=Math.max(0,Math.min(1,v)); e.style.background=v>0.02?col:'#2a2f36'; e.style.opacity=v>0.02?(0.25+0.75*Math.min(1,v/0.6)):1; e.style.boxShadow=v>0.05?'0 0 '+Math.round(10*v)+'px '+col:'none'})})}
 requestAnimationFrame(frame)}
requestAnimationFrame(frame);
document.querySelectorAll('input[name=m]').forEach(function(e){e.onchange=function(){mode=e.value}});
document.getElementById('alt').onchange=function(e){alt=e.target.checked};
document.getElementById('p').onclick=function(){paused=!paused;this.textContent=paused?'Play':'Pause'};
document.getElementById('t').onclick=function(){var r=document.documentElement,d=r.dataset.theme==='dark'||(!r.dataset.theme&&matchMedia('(prefers-color-scheme:dark)').matches);r.dataset.theme=d?'light':'dark'};
if(matchMedia('(prefers-reduced-motion:reduce)').matches){paused=true;document.getElementById('p').textContent='Play'}
</script></main></body></html>"""


def main(dest: str) -> None:
    page = (PAGE.replace("__DATA__", json.dumps(L.ROWS)).replace("__COLORS__", json.dumps(L.COLORS)).replace("__N__", str(L.LIGHTS))
            .replace("__DAY__", str(L.DAY_CAP)).replace("__NIGHT__", str(L.NIGHT_CAP)))
    Path(dest).write_text(page)
    print("lights sheet", dest, len(L.ROWS), "patterns")


if __name__ == "__main__":
    main(sys.argv[1])
