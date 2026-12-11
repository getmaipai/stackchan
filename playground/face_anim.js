// The face animations the robot performs, driven in the playground on the 3D unit's screen, with a checklist card and a test button for each.
// Drawing goes through the face picker (the same firmware parts core pictures). Timings that the firmware owns are marked as assumptions.
(function(root){
  var LEVEL_STEP_MS=80, RMS_EDGES=[0.02,0.06,0.12,0.2];   // assumption: the robot's own loudness-to-level thresholds are in firmware; these are the playground's
  function levelOf(rms){var n=0;for(var i=0;i<RMS_EDGES.length;i++)if(rms>=RMS_EDGES[i])n=i+1;return n;}
  function levelsFromSamples(samples,rate,stepMs){
    var per=Math.max(1,Math.round((rate||16000)*(stepMs||LEVEL_STEP_MS)/1000)),out=[];
    for(var i=0;i<samples.length;i+=per){var sum=0,n=0;for(var j=i;j<Math.min(samples.length,i+per);j++){sum+=samples[j]*samples[j];n++;}out.push(levelOf(Math.sqrt(sum/Math.max(1,n))));}
    return out;
  }
  function nextBlinkMs(rand){return 2500+Math.floor(rand()*3501);}   // the robot's kit face: 2500 + (seed mod 3501) ms, no double blink (maipai_kitface_core.h mkf_blink_interval)
  var ITEMS=[
    ['blink','Blink','live','Random 2.5 to 6 s, one blink at a time, like the robot.','Blink now'],
    ['speaking','Speaking (mouth follows the reply audio level)','live','During a Voice-tab turn the mouth follows the reply loudness in 80 ms steps.','Test'],
    ['listening','Listening','live','The listening frame while the host reports listening.','Test'],
    ['thinking','Thinking','live','The thinking dots while the host reports thinking.','Test'],
    ['emotions','Emotion cues (all 29 names, with shake, bounce and tears)','live','The emotion field from the host plays the frame and its motion, then returns to neutral after 6 s.','Test angry'],
    ['idle','Sleepy face','live','Like the robot: the sleepy face shows only for the Sleepy and Tired emotions, there is no idle timer.','Test sleepy'],
    ['touch','Pet, tap and shake reactions on the screen','planned','Needs the firmware touch code in the renderer (kit_real); not wired in the playground yet.',''],
    ['gaze','Gaze and saccades','planned','Not on the robot either; planned.',''],
    ['brows','Independent brow motion','planned','Not on the robot either; planned.','']
  ];
  function initFaceAnimations(mount,opts){
    opts=opts||{};var doc=opts.document||root.document,rand=opts.random||Math.random;
    var picker=opts.picker||function(){return root.FACE_PICKER;};
    var setT=opts.setTimeout||setTimeout, clrT=opts.clearTimeout||clearTimeout;
    var S={timers:[],blinkT:0,idleT:0,busy:false,sleeping:false,live:{},last:''};
    function P(){var p=picker();return p&&p.ensureKit?p:null;}
    function cancel(){S.timers.forEach(clrT);S.timers=[];}
    function mark(key,text){S.last=key;var el=mount&&mount.querySelector?mount.querySelector('[data-anim="'+key+'"] .anim-state'):null;if(el)el.textContent=text||'ran just now';}
    function wake(){S.sleeping=false;armIdle();}
    function armIdle(){}   // the robot has no idle timer: sleepy shows only for the Sleepy and Tired emotions
    function armBlink(){clrT(S.blinkT);S.blinkT=setT(function(){if(!S.busy&&!S.sleeping){var p=P();if(p&&!p.state.own&&!p.state.v2on){p.blink();}}armBlink();},nextBlinkMs(rand));}
    function busy(on){S.busy=on;if(!on)wake();}
    var api={
      state:S,levelsFromSamples:levelsFromSamples,levelOf:levelOf,nextBlinkMs:nextBlinkMs,
      start:function(){armBlink();},
      blink:function(){var p=P();if(!p)return;wake();p.ensureKit();p.blink();mark('blink');},
      speakLevels:function(levels,delayMs,stepMs){var p=P();if(!p)return;wake();S.busy=true;clrT(S.soonT);var step=stepMs||LEVEL_STEP_MS,gen=S.speakGen||0;   // chunks arrive faster than they play: each one is added to the timeline, never replaces the one before
        levels.forEach(function(lv,i){S.timers.push(setT(function(){if(gen!==(S.speakGen||0))return;var q=P();if(q){q.ensureKit();q.mouth(lv);}},delayMs+i*step));});
        var endIn=delayMs+levels.length*step+60;clrT(S.speakEndT);S.speakEndT=setT(function(){if(gen===(S.speakGen||0))api.speakEnd();},Math.max(endIn,S.speakEndIn||0));S.speakEndIn=endIn;mark('speaking','speaking');},
      speakEndSoon:function(){clrT(S.soonT);S.soonT=setT(function(){api.speakEnd();},400);},   // playback went quiet; more chunks may still be coming
      speakEnd:function(){clrT(S.soonT);S.speakGen=(S.speakGen||0)+1;clrT(S.speakEndT);S.speakEndIn=0;cancel();var p=P();if(p){p.ensureKit();p.choose(p.state.item,'neutral');}busy(false);mark('speaking');var next=S.pendingState;S.pendingState=null;if(next)api.setState(next);},
      setState:function(name){var p=P();if(!p)return;if(S.speakEndIn>0&&name!=='speaking'){S.pendingState=name;return;}   // the reply is still playing: the state shows after it ends, like the robot
        cancel();wake();S.busy=name==='speaking';p.ensureKit();
        if(name==='listening'||name==='thinking')p.choose(p.state.item,name);else if(name==='idle'||name==='neutral')p.choose(p.state.item,'neutral');mark(name==='idle'?'listening':name);},
      emotionCue:function(name,timeoutMs){var p=P();if(!p)return false;var known=p.state.emotions&&(p.state.emotions[(p.state.aliases||{})[name]||name]);if(!known)return false;
        cancel();wake();S.busy=true;p.ensureKit();p.emotion(name);S.timers.push(setT(function(){var q=P();if(q)q.choose(q.state.item,'neutral');busy(false);},timeoutMs||6000));mark('emotions','showing '+name);return true;}
    };
    function build(){
      if(!mount)return;mount.innerHTML='';
      var ul=doc.createElement('ul');ul.className='anim-list';
      ITEMS.forEach(function(it){
        var li=doc.createElement('li');li.setAttribute('data-anim',it[0]);
        var badge=doc.createElement('span');badge.className='anim-badge '+it[2];badge.textContent=it[2]==='live'?'Live':'Planned';
        var name=doc.createElement('strong');name.textContent=it[1];
        var note=doc.createElement('span');note.className='t';note.textContent=' '+it[3];
        var st=doc.createElement('span');st.className='anim-state t';
        li.appendChild(badge);li.appendChild(name);li.appendChild(note);li.appendChild(st);
        if(it[4]){var b=doc.createElement('button');b.type='button';b.id='anim-test-'+it[0];b.textContent=it[4];b.onclick=function(){test(it[0]);};li.appendChild(b);}
        ul.appendChild(li);
      });
      mount.appendChild(ul);
    }
    function test(key){
      if(key==='blink')api.blink();
      else if(key==='speaking'){var lv=[];for(var i=0;i<30;i++)lv.push([0,2,4,3,1,4,2,0][i%8]);api.speakLevels(lv,0);}
      else if(key==='listening')api.setState('listening');
      else if(key==='thinking')api.setState('thinking');
      else if(key==='emotions')api.emotionCue('angry',3000);
      else if(key==='idle')api.emotionCue('sleepy',3000);
    }
    api.test=test;build();
    return api;
  }
  root.initFaceAnimations=initFaceAnimations;
})(typeof window!=='undefined'?window:globalThis);
