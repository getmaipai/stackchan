// Mirror robot: the playground shows the look the real robot has. Every 5 seconds it asks the page's own /robot-look route (read only; the route
// reaches the host's look check when MAIPAI_ROBOT_LOOK_URL is set), compares it with the look on the 3D screen, and applies the robot's look when
// Mirror is on. A manual choice in the face picker detaches the mirror so the owner can browse; "Match robot" applies the robot's look once.
(function(root){
  function same(a,b){
    if(!a||!b)return false;
    var ia=(a.ids||[]).slice(0,13),ib=(b.ids||[]).slice(0,13);
    if(ia.length!==ib.length||ia.some(function(v,i){return v!==ib[i];}))return false;
    var pa=a.palette565||[],pb=b.palette565||[];
    if(pa.length!==pb.length||pa.some(function(v,i){return v!==pb[i];}))return false;
    return a.pack_version===b.pack_version;
  }
  function label(l){return l?((l.label||l.recipe||'unknown')+' v'+(l.pack_version===undefined?'?':l.pack_version)):'none';}
  function summary(robot,play,on){
    if(!robot)return 'Robot: not connected';
    var ok=same(robot,play);
    return 'Robot: '+label(robot)+' | Playground: '+label(play)+' '+(ok?'✓ same':'✗ differs')+(on?'':' (detached)');
  }
  function initMirror(opts){
    opts=opts||{};var doc=opts.document||root.document,fetcher=opts.fetch||root.fetch.bind(root),picker=opts.picker||function(){return root.FACE_PICKER;};
    var setI=opts.setInterval||root.setInterval,S={on:true,robot:null,play:null,applied:'',timer:0,busy:false};
    try{var saved=root.localStorage&&root.localStorage.getItem('vu-mirror');if(saved==='off')S.on=false;}catch(e){}
    var line=doc.getElementById('mirror-line'),box=doc.getElementById('mirror-on'),btn=doc.getElementById('mirror-match');
    function render(){
      var t=summary(S.robot,S.play,S.on);
      if(line)line.textContent=t;var strip=doc.getElementById('mirror-strip');if(strip)strip.textContent=t;
      if(box)box.checked=S.on;if(btn)btn.disabled=!S.robot||same(S.robot,S.play);
    }
    function playLook(){
      var p=picker();if(!p)return Promise.resolve(null);
      return fetcher('/look-state?recipe='+encodeURIComponent(p.state.item||'')).then(function(r){return r.ok?r.json():null;}).catch(function(){return null;});
    }
    function apply(host){
      var p=picker();if(!p||!host)return;
      var key=(host.recipe||'')+'|'+(host.ids||[]).join(',')+'|'+(host.palette565||[]).join(',');
      if(S.applied===key&&!S.force)return;S.applied=key;S.force=false;
      S.applying=true;
      if(p.chooseLook)p.chooseLook(host);else if(host.recipe)p.choose(host.recipe,'neutral');
      S.applying=false;
    }
    function poll(){
      if(S.busy||(root.document&&root.document.hidden))return;S.busy=true;
      fetcher('/robot-look').then(function(r){return r.json();}).then(function(j){
        S.robot=j&&j.available?j.host:null;S.unit=j&&j.unit;return playLook();
      }).then(function(look){S.play=look;if(S.on&&S.robot&&!same(S.robot,S.play))apply(S.robot);render();}).catch(function(){S.robot=null;render();}).then(function(){S.busy=false;});
    }
    if(box)box.onchange=function(){S.on=box.checked;try{root.localStorage.setItem('vu-mirror',S.on?'on':'off');}catch(e){}if(S.on){S.applied='';poll();}render();};
    if(btn)btn.onclick=function(){S.force=true;if(S.robot)apply(S.robot);setTimeout(poll,600);};
    var p0=picker();if(p0){p0.onManualChoice=function(){if(S.applying||!S.on)return;S.on=false;try{root.localStorage.setItem('vu-mirror','off');}catch(e){}render();};}
    render();poll();S.timer=setI(poll,5000);
    return {state:S,poll:poll,same:same,summary:summary,apply:apply};
  }
  root.initMirror=initMirror;root.mirrorSame=same;root.mirrorSummary=summary;
})(typeof window!=='undefined'?window:globalThis);
