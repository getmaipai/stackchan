// Deterministic whole-face motion for the virtual unit.
(function(root){
  const DRIFT_X=4,DRIFT_Y=3,DRIFT_MIN_MS=10000,DRIFT_MAX_MS=15000;
  const BREATH_PERIOD_MS=4000,BREATH_AMPLITUDE=1.5;
  const GLANCE_GAP_MIN_MS=4000,GLANCE_GAP_MAX_MS=9000,GLANCE_REACH_MIN_MS=150,GLANCE_REACH_MAX_MS=300,GLANCE_RETURN_MS=400,GLANCE_X=6,GLANCE_Y=2;
  const LISTENING_MS=300,LISTENING_X=-2,LISTENING_Y=3,THINKING_MS=600,THINKING_X=-5,THINKING_Y=-4;
  const SLEEPY_MS=3000,SLEEPY_Y=6,SLEEPY_BREATH_PERIOD_MS=6000,SLEEPY_BREATH_AMPLITUDE=2,SPEAKING_MS=80;
  const LIMIT_X=9,LIMIT_Y=8;
  const CONSTANTS={DRIFT_X,DRIFT_Y,DRIFT_MIN_MS,DRIFT_MAX_MS,BREATH_PERIOD_MS,BREATH_AMPLITUDE,GLANCE_GAP_MIN_MS,GLANCE_GAP_MAX_MS,GLANCE_REACH_MIN_MS,GLANCE_REACH_MAX_MS,GLANCE_RETURN_MS,GLANCE_X,GLANCE_Y,LISTENING_MS,LISTENING_X,LISTENING_Y,THINKING_MS,THINKING_X,THINKING_Y,SLEEPY_MS,SLEEPY_Y,SLEEPY_BREATH_PERIOD_MS,SLEEPY_BREATH_AMPLITUDE,SPEAKING_MS,LIMIT_X,LIMIT_Y};
  function mulberry32(seed){let a=seed>>>0;return function(){a|=0;a=a+0x6D2B79F5|0;let t=Math.imul(a^a>>>15,1|a);t=t+Math.imul(t^t>>>7,61|t)^t;return ((t^t>>>14)>>>0)/4294967296;};}
  const smooth=t=>{t=Math.max(0,Math.min(1,t));return t*t*(3-2*t);};
  const clamp=(v,n)=>Math.max(-n,Math.min(n,v));
  function createMotion(options){
    options=options||{};const random=mulberry32(Number(options.seed)||0),parts=Object.assign({drift:true,breathing:true,glances:true,state:true},options.components||{});
    const drift=[0,1].map(()=>({phase:random()*Math.PI*2,p1:DRIFT_MIN_MS+random()*(DRIFT_MAX_MS-DRIFT_MIN_MS),p2:DRIFT_MIN_MS+random()*(DRIFT_MAX_MS-DRIFT_MIN_MS),phase2:random()*Math.PI*2}));
    let level=['off','low','normal'].includes(options.level)?options.level:'normal',lastState=null,transitionAt=0,lastMouth=null,mouthAt=0;
    let glance={start:random()*(GLANCE_GAP_MAX_MS-GLANCE_GAP_MIN_MS)+GLANCE_GAP_MIN_MS,reach:200,x:6,y:2};
    let glanceStarts=[glance.start];
    function nextGlance(){const gap=GLANCE_GAP_MIN_MS+random()*(GLANCE_GAP_MAX_MS-GLANCE_GAP_MIN_MS);glance={start:glance.start+gap,reach:GLANCE_REACH_MIN_MS+random()*(GLANCE_REACH_MAX_MS-GLANCE_REACH_MIN_MS),x:random()<.5?-GLANCE_X:GLANCE_X,y:random()<.5?-GLANCE_Y:GLANCE_Y};glanceStarts.push(glance.start);}
    function glanceAt(t){while(t>=glance.start+glance.reach+GLANCE_RETURN_MS)nextGlance();if(t<glance.start)return [0,0];if(t<glance.start+glance.reach){const f=smooth((t-glance.start)/glance.reach);return [glance.x*f,glance.y*f];}const f=1-smooth((t-glance.start-glance.reach)/GLANCE_RETURN_MS);return [glance.x*f,glance.y*f];}
    function offset(tMs,state){
      const t=Math.max(0,Number(tMs)||0);state=state||{};const mode=state.state||'idle',emotion=state.emotion;
      if(lastState!==mode){lastState=mode;transitionAt=t;lastMouth=null;}const gain=level==='off'?0:level==='low' ? .5 : 1;
      if(!gain)return {dx:0,dy:0};
      const isEmotion=!!emotion, driftScale=isEmotion ? .25 : (mode==='listening'||mode==='thinking'||mode==='speaking' ? .5 : 1);
      let dx=0,dy=0;
      if(parts.drift){for(let i=0;i<2;i++){const d=drift[i],v=Math.sin(2*Math.PI*t/d.p1+d.phase)+Math.sin(2*Math.PI*t/d.p2+d.phase2);if(i===0)dx+=DRIFT_X*v*.5*driftScale;else dy+=DRIFT_Y*v*.5*driftScale;}}
      const sleeping=mode==='sleepy';if(parts.breathing&&!isEmotion){const period=sleeping?SLEEPY_BREATH_PERIOD_MS:BREATH_PERIOD_MS,amp=sleeping?SLEEPY_BREATH_AMPLITUDE:BREATH_AMPLITUDE;dy+=Math.sin(2*Math.PI*t/period)*amp;}
      if(parts.state&&!isEmotion){const f=smooth((t-transitionAt)/(mode==='listening'?LISTENING_MS:mode==='thinking'?THINKING_MS:mode==='sleepy'?SLEEPY_MS:SPEAKING_MS));
        if(mode==='listening'){dx+=LISTENING_X*f;dy+=LISTENING_Y*f;}
        else if(mode==='thinking'){dx+=THINKING_X*f;dy+=THINKING_Y*f;}
        else if(mode==='sleepy')dy+=SLEEPY_Y*f;
        else if(mode==='speaking'){const mouth=Number(state.level)||0,bob=mouth>=3?2:mouth===2?1:0;if(lastMouth!==mouth){lastMouth=mouth;mouthAt=t;}dy+=bob*smooth((t-mouthAt)/SPEAKING_MS);}
      }
      if(parts.glances&&!isEmotion&&!sleeping){const g=glanceAt(t);dx+=g[0];dy+=g[1];}
      return {dx:Math.round(clamp(dx*gain,LIMIT_X)),dy:Math.round(clamp(dy*gain,LIMIT_Y))};
    }
    return {offset,setLevel(value){if(['off','low','normal'].includes(value))level=value;},getLevel(){return level;},glanceStarts(){return glanceStarts.slice();},constants:CONSTANTS};
  }
  root.createFaceMotion=createMotion;
  if(typeof module!=='undefined'&&module.exports)module.exports={createMotion,CONSTANTS,mulberry32};
})(typeof window!=='undefined'?window:globalThis);
