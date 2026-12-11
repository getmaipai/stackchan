// V2 face animation: the face is cut into parts (bg, eyes L/R, brows L/R, mouth, props) with the firmware parts core, and every part moves on
// its own with a spring, so the face lives by its features instead of sliding as one picture. The numbers come from docs/design/kit-animation-spec.json.
// The math (createV2) is pure and deterministic (seeded random, caller-supplied time); the canvas driver (startV2) draws it onto the 3D screen.
(function(root){
  var SPEC={life:{},parts:{top:{k:90,zeta:0.6,delay_ms:90},sway:{k:40,zeta:0.9,delay_ms:0},eyes:{k:240,zeta:0.75,delay_ms:75},brows:{k:120,zeta:0.7,delay_ms:110},mouth:{k:150,zeta:0.85,delay_ms:140}},
    sway:{drift_px:[4,3],drift_period_ms:[10000,15000],breath_per_minute:15,breath_amplitude_px:1.5,brow_breath_extra_px:1,clamp_px:[9,8],max_step_px_per_100ms:3},
    saccade:{interval_ms:[1000,4000],duration_ms:[150,300],amplitude_x_px:[2,5],amplitude_y_px:[1,3],tremor_px:0.5,no_blink_first_ms:60},
    large_look:{interval_ms:[6000,10000],amplitude_px:[6,10],blink_sync_probability:0.4,head_lead_ms:75},
    blink:{gap_min_ms:2500,gap_span_ms:3501,close_ms:80,hold_ms:60,open_ms:100,height_scale_closed:0.08,sleepy_close_ms:160,sleepy_open_ms:220},
    anticipation:{height_scale:0.96,ms:60},squash_stretch:{volume_factor:0.4,clamp:[0.85,1.15]},
    mouth:{level_poses:[0,12,6,13,14],attack_ms:50,release_ms:100,hold_ms:80,crossfade_ms:60,crossfade_opacity_steps:[0.25,0.5,0.9,1.0],step_up_squash_pct:6,settle_ms:120},
    update:{tick_ms:33}};
  function mulberry(seed){var a=seed>>>0;return function(){a=(a+0x6D2B79F5)>>>0;var t=a;t=Math.imul(t^(t>>>15),t|1);t^=t+Math.imul(t^(t>>>7),t|61);return((t^(t>>>14))>>>0)/4294967296;};}
  function clamp(v,lo,hi){return v<lo?lo:v>hi?hi:v;}
  function smooth(t){t=clamp(t,0,1);return t*t*(3-2*t);}
  function spring(k,zeta){var c=2*zeta*Math.sqrt(k);return {x:0,v:0,step:function(target,dt){var n=Math.max(1,Math.ceil(dt/0.008)),h=dt/n;for(var i=0;i<n;i++){var a=k*(target-this.x)-c*this.v;this.v+=a*h;this.x+=this.v*h;}return this.x;}};}   // small sub-steps keep the spring stable for any frame time
  function createV2(opts){
    opts=opts||{};var spec=opts.spec||SPEC,rand=mulberry(opts.seed||1),amp={off:0,low:0.5,normal:1}[opts.level||'normal'];
    var S={t:0,level:opts.level||'normal',state:'idle',mouthLevel:0,mouthShown:0,mouthSince:0,emotionShake:{x:0,y:0},
      gaze:{x:0,y:0},gazeNext:1500,look:{x:0,y:0},lookNext:6000+rand()*4000,blinkNext:spec.blink.gap_min_ms+Math.floor(rand()*spec.blink.gap_span_ms),blink:null,anticipate:0,
      face:'',life:[],lifeState:[],driftPhase:[rand()*6.28,rand()*6.28,rand()*6.28,rand()*6.28],driftPeriod:[10000+rand()*5000,12000+rand()*3000],hist:[]};
    var P={};['top','eyeL','eyeR','browL','browR','mouth','props'].forEach(function(n){var g=n==='top'?'top':n.indexOf('eye')===0?'eyes':n.indexOf('brow')===0?'brows':'mouth';
      P[n]={x:spring(spec.parts[g].k,spec.parts[g].zeta),y:spring(spec.parts[g].k,spec.parts[g].zeta),sx:1,sy:1,delay:spec.parts[g].delay_ms};});
    function between(r){return r[0]+rand()*(r[1]-r[0]);}
    function sway(t){var d=spec.sway,k=amp;
      var dx=Math.sin(t/S.driftPeriod[0]*6.2832+S.driftPhase[0])*0.6+Math.sin(t/(S.driftPeriod[0]*0.57)*6.2832+S.driftPhase[1])*0.4;
      var dy=Math.sin(t/S.driftPeriod[1]*6.2832+S.driftPhase[2])*0.6+Math.sin(t/(S.driftPeriod[1]*0.61)*6.2832+S.driftPhase[3])*0.4;
      var per=S.state==='sleepy'?6000:60000/d.breath_per_minute,ba=S.state==='sleepy'?2:d.breath_amplitude_px;
      var breath=Math.sin(t/per*6.2832)*ba;
      return {x:dx*d.drift_px[0]*k,y:dy*d.drift_px[1]*k+breath*k};}
    var stateTargets={idle:{sx:0,sy:0},listening:{sx:-2,sy:3},thinking:{sx:-5,sy:-4},speaking:{sx:0,sy:0},sleepy:{sx:0,sy:6},surprised:{sx:0,sy:-2},muted:{sx:0,sy:1},quiet:{sx:0,sy:2}};
    var cur={x:0,y:0};
    function blinkScale(t){var b=S.blink;if(!b)return 1;var e=t-b.at,c=b.close,h=b.hold,o=b.open,m=spec.blink.height_scale_closed;
      if(e<0)return 1;if(e<c)return 1-(1-m)*smooth(e/c);if(e<c+h)return m;if(e<c+h+o){var u=(e-c-h)/o;return m+(1-m)*(1-(1-u)*(1-u));}S.blink=null;return 1;}
    function startBlink(t){S.lastBlink=t;var sl=S.state==='sleepy';S.blink={at:t,close:sl?spec.blink.sleepy_close_ms:spec.blink.close_ms,hold:spec.blink.hold_ms,open:sl?spec.blink.sleepy_open_ms:spec.blink.open_ms};}
    var api={state:S,parts:P,spec:spec,
      setLevel:function(l){S.level=l;amp={off:0,low:0.5,normal:1}[l]!==undefined?{off:0,low:0.5,normal:1}[l]:1;},
      setState:function(st){S.state=st;S.gazeNext=S.t+400;},
      setFace:function(name){var base=String(name||'').replace(/-L[0-3]$/,'');if(base===S.face)return;S.face=base;S.life=(spec.life&&spec.life[base])||[];S.lifeState=S.life.map(function(b){return {next:S.t+(b.interval_ms?between(b.interval_ms):0),until:0};});},
      setMouthLevel:function(l){if(l===S.mouthLevel)return;var m=spec.mouth;if(S.t-S.mouthSince<m.hold_ms&&l<S.mouthLevel){S.pendingLevel=l;return;}S.mouthLevel=l;S.mouthSince=S.t;},
      setShake:function(x,y){S.emotionShake={x:x||0,y:y||0};},
      // the runtime motion of an emotion (the table's anim: shake lists dx, bounce lists dy, both in steps of ms); bounce repeats every 1500 ms like the picker
      setMotion:function(anim){S.motion=anim&&(anim.kind==='shake'||anim.kind==='bounce')?{kind:anim.kind,list:anim.dx||anim.dy||[],ms:Math.max(40,anim.ms||100),at:S.t}:null;if(!S.motion)S.emotionShake={x:0,y:0};},
      blinkNow:function(){startBlink(S.t);},
      step:function(dtMs){
        var dt=dtMs/1000,t=S.t+dtMs;S.t=t;
        if(S.pendingLevel!==undefined&&t-S.mouthSince>=spec.mouth.hold_ms){S.mouthLevel=S.pendingLevel;S.mouthSince=t;S.pendingLevel=undefined;}
        // gaze: a small saccade every 1 to 4 s, a larger look every 6 to 10 s (the blink often goes with it)
        var calm=S.state==='listening'?1.8:S.state==='sleepy'?3:1,sac=spec.saccade;
        if(t>=S.gazeNext){S.gaze={x:(rand()<0.55?0:1)*(rand()<0.5?-1:1)*between(sac.amplitude_x_px),y:(rand()<0.5?-1:1)*between(sac.amplitude_y_px)*(rand()<0.6?1:0.3)};S.gazeNext=t+between(sac.interval_ms)*calm;}
        if(t>=S.lookNext&&S.state!=='sleepy'){var a=spec.large_look.amplitude_px;S.look={x:(rand()<0.5?-1:1)*between(a),y:(rand()-0.5)*4};S.lookNext=t+between(spec.large_look.interval_ms);S.anticipate=t+spec.anticipation.ms;if(rand()<spec.large_look.blink_sync_probability&&t-(S.lastBlink||-9999)>1500)S.blinkNext=Math.min(S.blinkNext,t+spec.large_look.head_lead_ms);S.lookHold=t+700;}
        if(S.lookHold&&t>S.lookHold){S.look={x:0,y:0};S.lookHold=0;}
        if(t>=S.blinkNext&&!S.blink){startBlink(t);S.blinkNext=t+spec.blink.gap_min_ms+Math.floor(rand()*spec.blink.gap_span_ms);}
        var bs=blinkScale(t);
        var sw=sway(t),tg=stateTargets[S.state]||stateTargets.idle,st=spec.sway;
        var bob=S.state==='speaking'?(S.mouthLevel>=3?2:S.mouthLevel===2?1:0):0;
        // the common target the head would take; every part follows it later (overlapping action), the eyes add their own gaze on top
        cur.x+= (sw.x*(S.state==='listening'||S.state==='thinking'?0.5:1)+tg.sx*amp-cur.x)*Math.min(1,dt*3);
        cur.y+= (sw.y+tg.sy*amp+bob*amp-cur.y)*Math.min(1,dt*3);
        S.hist.push({t:t,x:cur.x,y:cur.y});while(S.hist.length>40)S.hist.shift();
        function delayed(ms){var tt=t-ms,h=S.hist,i=h.length-1;while(i>0&&h[i].t>tt)i--;return h[i]||{x:0,y:0};}
        var gx=(S.gaze.x+S.look.x)*amp,gy=(S.gaze.y+S.look.y)*amp,tr=spec.saccade.tremor_px*amp;
        var tremx=Math.sin(t/230)*tr*0.5,tremy=Math.cos(t/310)*tr*0.5;
        if(S.motion){var m0=S.motion,el=t-m0.at,n=Math.floor(el/m0.ms),total=m0.list.length;
          if(m0.kind==='bounce'&&el>total*m0.ms+1500){m0.at=t;el=0;n=0;}
          var v=n<total?m0.list[n]:0;S.emotionShake=m0.kind==='shake'?{x:v,y:0}:{x:0,y:v};}
        var sh=S.emotionShake;
        var ant=t<S.anticipate?spec.anticipation.height_scale:1;
        var sq=spec.squash_stretch,sxEye=clamp(1+sq.volume_factor*(1-bs)*0.25,sq.clamp[0],sq.clamp[1]);
        var thinkBrow=S.state==='thinking'?{l:-5,r:2}:{l:0,r:0},listenBrow=S.state==='listening'?-2:0,sleepBrow=S.state==='sleepy'?3:0;
        var mods={};
        S.life.forEach(function(b,i){var st=S.lifeState[i];
          b.parts&&b.parts.forEach(function(n){var m=mods[n]||(mods[n]={sx:1,sy:1,rot:0,dy:0,alpha:1});
            if(b.kind==='pulse'){var ph=Math.sin(t/b.period_ms*6.2832);m.sx*=1+b.scale*amp*ph;m.sy*=1+b.scale*amp*ph;m.alpha*=1-(b.alpha||0)*amp*(0.5-0.5*ph);}
            else if(b.kind==='sway'){m.rot+=b.rot_deg*amp*Math.sin(t/b.period_ms*6.2832);}
            else if(b.kind==='shimmer'){m.alpha*=(Math.floor(t/b.period_ms)%2)?1-b.alpha*amp:1;}
            else if(b.kind==='twitch'){if(t>=st.next){st.until=t+b.duration_ms;st.next=t+between(b.interval_ms);}
              if(t<st.until){var u=smooth((t-(st.until-b.duration_ms))/(b.duration_ms*0.5));var back=1-smooth((t-(st.until-b.duration_ms*0.5))/(b.duration_ms*0.5));var w=Math.min(u,back);m.rot+=(b.rot_deg||0)*amp*w;m.dy+=(b.dy||0)*amp*w;}}});});
        var browGain=1;S.life.forEach(function(b){if(b.kind==='brow_follow')browGain=b.gain;});
        function set(n,tx,ty,sx,sy){var p=P[n],m=mods[n]||{sx:1,sy:1,rot:0,dy:0,alpha:1};tx=clamp(tx,-11,11);ty=clamp(ty+m.dy,-8,8);
          p.dx=p.x.step(tx,dt);p.dy=p.y.step(ty,dt);p.sx=sx*m.sx;p.sy=sy*m.sy;p.rot=m.rot;p.alpha=m.alpha;}
        var e=delayed(P.eyeL.delay),b=delayed(P.browL.delay),m=delayed(P.mouth.delay);
        var browLift=(S.state==='listening')?-3:0;
        set('eyeL',e.x+gx+tremx+sh.x,e.y+gy+tremy+sh.y,sxEye,bs*ant);
        set('eyeR',e.x+gx*1.05+tremx+sh.x,e.y+gy*0.95+tremy+sh.y,sxEye,bs*ant);
        var browY=b.y+gy*0.4*browGain+browLift+sleepBrow+(1-bs)*1.2*amp+(spec.sway.brow_breath_extra_px*Math.sin(t/(60000/spec.sway.breath_per_minute)*6.2832))*amp;
        set('browL',b.x+gx*0.5+sh.x,browY+thinkBrow.l*amp+sh.y,1,1);
        set('browR',b.x+gx*0.5+sh.x,browY+thinkBrow.r*amp+sh.y,1,1);
        var sqm=1+(S.mouthLevel>0?spec.mouth.step_up_squash_pct/100*(1-smooth((t-S.mouthSince)/spec.mouth.settle_ms)):0);set('mouth',m.x+gx*0.25+sh.x,m.y+sh.y,1,sqm);
        set('props',b.x+sh.x,b.y+sh.y,1,1);
        set('top',sh.x,sh.y,1,1);   // the top stays on the still background unless a life behavior moves it
      },
      offsets:function(){var o={};for(var n in P)o[n]={dx:+(P[n].dx||0).toFixed(2),dy:+(P[n].dy||0).toFixed(2),sx:+P[n].sx.toFixed(3),sy:+P[n].sy.toFixed(3),rot:+(P[n].rot||0).toFixed(2),alpha:+(P[n].alpha===undefined?1:P[n].alpha).toFixed(3)};return o;}
    };
    return api;
  }
  // ---- the canvas driver: loads each part layer from /kitlayer.png and draws the parts with their transforms onto a 320 by 240 canvas
  function startV2(opts){
    opts=opts||{};var doc=opts.document||root.document,fetcher=opts.fetch||root.fetch.bind(root);
    var cv=doc.createElement('canvas');cv.width=320;cv.height=240;var ctx=cv.getContext('2d');
    var v2=createV2({seed:opts.seed||Date.now(),level:opts.level||'normal',spec:opts.spec});
    var cache={},cur={recipe:'',variant:'',poses:null,img:{},other:0},prevMouth=null,mouthAt=0,timer=0,last=0,serial=0;
    var ORDER=['top','eyeL','eyeR','glasses','browL','browR','mouth','props'];
    function qs(recipe,variant,layer,pose,other){return '/kitlayer.png?recipe='+encodeURIComponent(recipe)+'&layer='+layer+'&pose='+pose+'&other='+other+(variant?'&variant='+encodeURIComponent(variant):'');}
    function load(url){
      if(cache[url])return cache[url];
      cache[url]=fetcher(url).then(function(r){if(!r.ok)throw new Error('layer');var box=(r.headers.get('X-Layer-Box')||'0,0,0,0').split(',').map(Number);return r.blob().then(function(b){return (root.createImageBitmap?root.createImageBitmap(b):Promise.reject(new Error('no bitmap'))).then(function(bmp){return {bmp:bmp,box:box};});});});
      cache[url].catch(function(){delete cache[url];});
      var keys=Object.keys(cache);if(keys.length>500)delete cache[keys[0]];
      return cache[url];
    }
    function need(recipe,variant,poses){
      var o=poses[3]||0,wants={bg:[0,o],top:[o,o],eyeL:[poses[0],o],eyeR:[poses[0],o],glasses:[o,o],browL:[poses[1],o],browR:[poses[1],o],mouth:[poses[2],o],props:[poses[13],o]};
      return Object.keys(wants).map(function(n){return {name:n,url:qs(recipe,variant,n==='bg'?'bg':n,wants[n][0],wants[n][1]),pose:wants[n][0]};});
    }
    function show(recipe,variant,poses,state,shake){
      var my=++serial;v2.setFace(recipe);v2.setState(state||'idle');v2.setShake(shake&&shake.x||0,shake&&shake.y||0);
      var lv=[0,12,6,13,14].indexOf(poses[2]);v2.setMouthLevel(lv<0?0:lv);
      Promise.all(need(recipe,variant,poses).map(function(n){return load(n.url).then(function(r){return {n:n,r:r};});})).then(function(done){
        if(my!==serial)return;
        done.forEach(function(d){
          if(d.n.name==='mouth'&&cur.img.mouth&&cur.pose&&cur.pose.mouth!==d.n.pose&&cur.recipe===recipe){prevMouth=cur.img.mouth;mouthAt=v2.state.t;}
          d.r.name=d.n.name;cur.img[d.n.name]=d.r;});
        cur.recipe=recipe;cur.variant=variant;cur.poses=poses;cur.pose={mouth:poses[2]};
        if(!timer)start();
      }).catch(function(){});
    }
    function drawPart(img,p,alpha){
      if(!img||!img.box[2])return;var b=img.box,cx=b[0]+b[2]/2,cy=b[1]+b[3]/2;
      var py=img.name==='top'?b[1]+b[3]:cy;ctx.save();ctx.globalAlpha=(alpha===undefined?1:alpha)*(p.alpha===undefined?1:p.alpha);ctx.translate(cx+(p.dx||0),py+(p.dy||0));if(p.rot)ctx.rotate(p.rot*Math.PI/180);ctx.scale(p.sx,p.sy);ctx.translate(-cx,-py);ctx.drawImage(img.bmp,0,0);ctx.restore();
    }
    function draw(){
      if(!cur.img.bg)return;ctx.globalAlpha=1;ctx.drawImage(cur.img.bg.bmp,0,0);
      var o=v2.offsets();
      ORDER.forEach(function(n){
        if(n==='mouth'&&prevMouth){var f=Math.min(1,(v2.state.t-mouthAt)/v2.spec.mouth.crossfade_ms),steps=v2.spec.mouth.crossfade_opacity_steps,a=steps[Math.min(steps.length-1,Math.floor(f*steps.length))];
          if(f>=1){prevMouth=null;}else{drawPart(prevMouth,o.mouth,1-a);drawPart(cur.img.mouth,o.mouth,a);return;}}
        drawPart(cur.img[n],o[n]||{dx:0,dy:0,sx:1,sy:1});});
    }
    function tick(){
      if(root.document&&root.document.hidden)return;var now=root.performance?root.performance.now():Date.now(),dt=Math.min(100,last?now-last:33);last=now;
      v2.step(dt);draw();if(root.setScreenCanvas)root.setScreenCanvas(cv);
    }
    function start(){if(timer)return;last=0;timer=root.setInterval(tick,v2.spec.update.tick_ms);}
    function stop(){if(timer){root.clearInterval(timer);timer=0;}serial++;}
    return {show:show,stop:stop,blink:function(){v2.blinkNow();},setLevel:function(l){v2.setLevel(l);},setState:function(s){v2.setState(s);},engine:v2,canvas:cv};
  }
  root.createV2=createV2;root.startV2=startV2;root.V2_SPEC=SPEC;
})(typeof window!=='undefined'?window:globalThis);
