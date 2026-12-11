"""The Face page waits for the robot after a pick: poll its readback until it is ready, failed or about 150 s have passed (Placement: host settings page only)."""

JS_FACEWAIT = r"""
async function waitForFace(api,id,recipe,o){o=o||{};const sleep=o.sleep||(ms=>new Promise(r=>setTimeout(r,ms))),now=o.now||(()=>Date.now()),limit=o.limit||150000,step=o.step||1000,t0=now();let bad=0;
 while(now()-t0<limit){await sleep(step);if(o.canceled&&o.canceled())return{result:'canceled'};
  const r=await api('/api/stackchan/faces/'+encodeURIComponent(id)+'/readback/'+encodeURIComponent(recipe));
  if(!r.ok){if(++bad>=3)return{result:'failed',error:(r.d&&r.d.error)||''};continue}
  bad=0;if(r.d.result==='ready'||r.d.result==='failed')return r.d}
 return{result:'timeout'}}
"""
