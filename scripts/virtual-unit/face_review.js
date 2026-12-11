// Compare and Sheet views for the Faces tab: two faces side by side, or every face as a tile for one pose or emotion.
// Pictures come from the same-origin /kitface.png route; a click on a tile selects that face on the 3D unit through the picker.
(function(root){
  var POSES=['neutral','happy','thinking','surprised','sleepy','speaking','listening','muted','camera_off','quiet','error','blink'];
  function initFaceReview(mount,opts){
    opts=opts||{};var fetcher=opts.fetch||function(u){return fetch(u);};
    var picker=opts.picker||function(){return root.FACE_PICKER;};
    var doc=opts.document||root.document;
    var S={faces:[],emotions:{},aliases:{},mode:'',a:'',b:'',spec:'pose:neutral',sheetMode:'all',sheetFace:'',sheetKind:'poses',timers:[],inflight:0,queue:[]};
    function el(tag,attrs,text){var e=doc.createElement(tag);Object.keys(attrs||{}).forEach(function(k){if(k==='class')e.className=attrs[k];else e.setAttribute(k,attrs[k]);});if(text!==undefined)e.textContent=text;return e;}
    function url(recipe,spec,poses){
      var u='/kitface.png?recipe='+encodeURIComponent(recipe);
      if(poses)return u+'&poses='+poses.join(',');
      var kind=spec.split(':')[0],name=spec.slice(kind.length+1);
      if(kind==='emotion'){var entry=S.emotions[S.aliases[name]||name]||{};return u+'&emotion='+encodeURIComponent(name)+(entry.palette_variant?'&variant='+encodeURIComponent(entry.palette_variant):'');}
      return u+'&pose='+encodeURIComponent(name);
    }
    function load(img,src){S.queue.push([img,src]);pump();}
    function pump(){
      while(S.inflight<6&&S.queue.length){
        var job=S.queue.shift(),img=job[0];S.inflight++;
        var done=function(){S.inflight--;pump();};
        img.onload=function(){this.classList&&this.classList.remove('skeleton');done();};
        img.onerror=function(){done();};
        img.src=job[1];
      }
    }
    function stopLoops(){S.timers.forEach(clearTimeout);S.timers=[];}
    function stepSel(sel,dir){
      var n=sel.options.length;if(!n)return;
      sel.selectedIndex=(sel.selectedIndex+dir+n)%n;
      if(sel.onchange)sel.onchange();
    }
    function option(sel,value,label){var o=el('option',{value:value},label||value);sel.appendChild(o);return o;}
    function specSelect(id){
      var sel=el('select',{id:id,'aria-label':'Pose or emotion'});
      var g1=el('optgroup',{label:'Poses'});POSES.forEach(function(p){option(g1,'pose:'+p,p);});sel.appendChild(g1);
      var g2=el('optgroup',{label:'Emotions'});Object.keys(S.emotions).filter(function(n){return !S.emotions[n].helper;}).forEach(function(n){option(g2,'emotion:'+n,n);});sel.appendChild(g2);
      sel.value=S.spec;return sel;
    }
    function faceSelect(id,value){var sel=el('select',{id:id,'aria-label':'Face'});S.faces.forEach(function(f){option(sel,f.name,(f.group?f.group+': ':'')+(f.title||f.name));});sel.value=value;return sel;}
    function tile(recipe,spec,caption,onclick){
      var fig=el('figure',{class:'review-tile'});var img=el('img',{alt:caption,width:'160',height:'120',class:'skeleton'});
      fig.appendChild(img);fig.appendChild(el('figcaption',{},caption));
      if(onclick){fig.tabIndex=0;fig.setAttribute('role','button');fig.addEventListener('click',onclick);fig.addEventListener('keydown',function(e){if(e.key==='Enter'||e.key===' '){e.preventDefault();onclick();}});}
      load(img,url(recipe,spec));return fig;
    }
    function selectFace(name){var p=picker();if(p&&p.choose)p.choose(name,'neutral');}
    function renderCompare(box){
      box.innerHTML='';
      var row=el('div',{class:'row'});
      var a=faceSelect('rv-a',S.a),b=faceSelect('rv-b',S.b),spec=specSelect('rv-spec');
      var swap=el('button',{type:'button',id:'rv-swap'},'Swap');
      row.appendChild(el('label',{for:'rv-a'},'A'));row.appendChild(a);row.appendChild(el('label',{for:'rv-b'},'B'));row.appendChild(b);row.appendChild(swap);box.appendChild(row);
      var row2=el('div',{class:'row'});row2.appendChild(el('label',{for:'rv-spec'},'Show'));row2.appendChild(spec);
      var blink=el('button',{type:'button',id:'rv-blink'},'Blink both'),speak=el('button',{type:'button',id:'rv-speak','aria-pressed':'false'},'Speak both');
      row2.appendChild(blink);row2.appendChild(speak);box.appendChild(row2);
      var pair=el('div',{class:'review-pair'});box.appendChild(pair);
      var ia=el('img',{id:'rv-img-a',alt:'Face A',width:'320',height:'240',class:'skeleton'}),ib=el('img',{id:'rv-img-b',alt:'Face B',width:'320',height:'240',class:'skeleton'});
      var fa=el('figure',{class:'review-big'}),fb=el('figure',{class:'review-big'});
      var ca=el('figcaption',{id:'rv-cap-a'}),cb=el('figcaption',{id:'rv-cap-b'});
      fa.appendChild(ia);fa.appendChild(ca);fb.appendChild(ib);fb.appendChild(cb);pair.appendChild(fa);pair.appendChild(fb);
      function show(){stopLoops();speak.setAttribute('aria-pressed','false');S.a=a.value;S.b=b.value;S.spec=spec.value;load(ia,url(S.a,S.spec));load(ib,url(S.b,S.spec));ca.textContent='A: '+S.a;cb.textContent='B: '+S.b;}
      function frame(poses){load(ia,url(S.a,'',poses));load(ib,url(S.b,'',poses));}
      a.onchange=b.onchange=spec.onchange=show;
      swap.onclick=function(){var t=a.value;a.value=b.value;b.value=t;show();};
      blink.onclick=function(){stopLoops();var eyes=[0,12,5,12,0],i=0;(function tick(){if(i>=eyes.length){show();return;}var p=Array(14).fill(0);p[0]=eyes[i++];frame(p);S.timers.push(setTimeout(tick,80));})();};
      speak.onclick=function(){
        if(speak.getAttribute('aria-pressed')==='true'){show();return;}
        stopLoops();speak.setAttribute('aria-pressed','true');var mouth=[0,12,6,13,14],level=1;
        (function tick(){level=Math.max(0,Math.min(4,level+(Math.random()<.5?-1:1)));var p=Array(14).fill(0);p[2]=mouth[level];frame(p);S.timers.push(setTimeout(tick,110));})();
      };
      show();
    }
    function renderSheet(box){
      box.innerHTML='';
      var row=el('div',{class:'row'});
      var mode=el('select',{id:'rs-mode','aria-label':'Sheet kind'});option(mode,'all','Every face, one pose or emotion');option(mode,'one','One face, every pose or emotion');mode.value=S.sheetMode;
      row.appendChild(mode);
      var spec=specSelect('rs-spec');var face=faceSelect('rs-face',S.sheetFace);var kind=el('select',{id:'rs-kind','aria-label':'Poses or emotions'});option(kind,'poses','all 12 poses');option(kind,'emotions','all emotions');kind.value=S.sheetKind;
      if(S.sheetMode==='all')row.appendChild(spec);else{row.appendChild(face);row.appendChild(kind);}
      box.appendChild(row);var grid=el('div',{class:'review-grid',id:'rs-grid'});box.appendChild(grid);
      S.queue=[];
      if(S.sheetMode==='all'){S.faces.forEach(function(f){grid.appendChild(tile(f.name,S.spec,f.title||f.name,function(){selectFace(f.name);}));});}
      else{var names=S.sheetKind==='poses'?POSES.map(function(p){return 'pose:'+p;}):Object.keys(S.emotions).filter(function(n){return !S.emotions[n].helper;}).map(function(n){return 'emotion:'+n;});
        names.forEach(function(sp){grid.appendChild(tile(S.sheetFace,sp,sp.split(':')[1],null));});}
      mode.onchange=function(){S.sheetMode=mode.value;renderSheet(box);};
      spec.onchange=function(){S.spec=spec.value;renderSheet(box);};face.onchange=function(){S.sheetFace=face.value;renderSheet(box);};kind.onchange=function(){S.sheetKind=kind.value;renderSheet(box);};
    }
    function build(data){
      S.emotions=data.emotions||{};S.aliases=data.emotion_aliases||{};
      (data.groups||[]).forEach(function(g){if(g.name==='Levels')return;(g.items||[]).forEach(function(it){S.faces.push({name:it.name,title:it.title||it.name,group:g.name});});});
      S.a=S.faces.length?S.faces[0].name:'';S.b=S.faces.length>1?S.faces[1].name:S.a;S.sheetFace=S.a;
      function faceOk(n){for(var i=0;i<S.faces.length;i++)if(S.faces[i].name===n)return true;return false;}
      function specOk(sp){
        var i=sp.indexOf(':');if(i<0)return false;
        var k=sp.slice(0,i),n=sp.slice(i+1);
        if(k==='pose')return POSES.indexOf(n)>=0;
        if(k==='emotion')return !!S.emotions[n]&&!S.emotions[n].helper;
        return false;
      }
      var h=(root.location&&root.location.hash)||'';
      if(h.slice(0,7)==='#faces'){
        var q=h.indexOf('?');
        if(q>=0)h.slice(q+1).split('&').forEach(function(pair){
          var i=pair.indexOf('=');if(i<0)return;
          var k=pair.slice(0,i),v;
          try{v=decodeURIComponent(pair.slice(i+1));}catch(err){return;}
          if(k==='a'&&faceOk(v))S.a=v;
          else if(k==='b'&&faceOk(v))S.b=v;
          else if(k==='spec'&&specOk(v))S.spec=v;
          else if(k==='mode'&&(v==='compare'||v==='sheet'))S.mode=v;
        });
      }
      mount.innerHTML='';
      var bar=el('div',{class:'row review-bar'});
      var bc=el('button',{type:'button',id:'rv-toggle-compare','aria-pressed':'false'},'Compare'),bs=el('button',{type:'button',id:'rv-toggle-sheet','aria-pressed':'false'},'Sheet');
      bar.appendChild(bc);bar.appendChild(bs);
      var copy=el('button',{type:'button',id:'rv-copy'},'Copy link');
      var linkIn=null;
      copy.onclick=function(){
        var loc=root.location||{};
        var l=(loc.origin||'')+(loc.pathname||'')+'#faces?a='+encodeURIComponent(S.a)+'&b='+encodeURIComponent(S.b)+'&spec='+encodeURIComponent(S.spec)+'&mode='+encodeURIComponent(S.mode);
        try{
          var cb=root.navigator&&root.navigator.clipboard;
          if(cb&&cb.writeText){cb.writeText(l);if(linkIn&&linkIn.parentNode)linkIn.parentNode.removeChild(linkIn);linkIn=null;return;}
          throw new Error('no clipboard');
        }catch(err){
          if(!linkIn){linkIn=el('input',{id:'rv-link',type:'text'});linkIn.setAttribute('readonly','readonly');copy.parentNode.appendChild(linkIn);}
          linkIn.value=l;
        }
      };
      bar.appendChild(copy);
      bar.appendChild(el('span',{class:'t'},'Keys: C compare, S sheet'));mount.appendChild(bar);
      var box=el('div',{id:'rv-box',class:'review-box'});mount.appendChild(box);
      function set(mode){
        stopLoops();S.queue=[];
        S.mode=S.mode===mode?'':mode;bc.setAttribute('aria-pressed',String(S.mode==='compare'));bs.setAttribute('aria-pressed',String(S.mode==='sheet'));
        if(S.mode==='compare')renderCompare(box);else if(S.mode==='sheet')renderSheet(box);else box.innerHTML='';
      }
      bc.onclick=function(){set('compare');};bs.onclick=function(){set('sheet');};
      doc.addEventListener('keydown',function(e){
        var t=e.target&&e.target.tagName;if(t==='INPUT'||t==='TEXTAREA'||t==='SELECT'||e.ctrlKey||e.metaKey||e.altKey)return;
        if(e.key==='c'||e.key==='C'){set('compare');return;}
        if(e.key==='s'||e.key==='S'){set('sheet');return;}
        var specSel=null;
        if(S.mode==='compare')specSel=doc.getElementById('rv-spec');
        else if(S.mode==='sheet'&&S.sheetMode==='all')specSel=doc.getElementById('rs-spec');
        if(specSel&&specSel.offsetParent===null)return;
        if(specSel&&(e.key==='ArrowLeft'||e.key==='ArrowRight')){e.preventDefault();stepSel(specSel,e.key==='ArrowRight'?1:-1);return;}
        if(S.mode==='compare'&&(e.key==='ArrowUp'||e.key==='ArrowDown')){
          var aSel=doc.getElementById('rv-a');
          if(aSel&&aSel.offsetParent!==null){e.preventDefault();stepSel(aSel,e.key==='ArrowDown'?1:-1);}
        }
      });
      api.set=set;
      if(S.mode){var m0=S.mode;S.mode='';set(m0);}
    }
    var api={state:S,set:function(){}};
    Promise.resolve(fetcher('/faces')).then(function(r){return r.json();}).then(build).catch(function(){mount.textContent='The face list could not load. Restart the playground and try again.';});
    return api;
  }
  root.initFaceReview=initFaceReview;
})(typeof window!=='undefined'?window:globalThis);
