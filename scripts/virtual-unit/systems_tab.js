// The Systems tab: one card per system, filled from /systems.json (same names and order as the docs).
(function(){
  const el=(tag,cls,text)=>{const e=document.createElement(tag);if(cls)e.className=cls;if(text!==undefined)e.textContent=text;return e;};
  function card(s,layerTitle){
    const c=el('article','sys-card'+(s.simulated?'':' sys-off'));c.id='sys-'+s.id;
    const head=el('header','sys-head');head.append(el('h3','sys-title',s.title),el('span','sys-state sys-'+s.state.replace(/\s+/g,'-'),s.state));c.append(head);
    c.append(el('p','sys-layer','Layer '+s.layer+' · '+layerTitle));
    if(s.purpose)c.append(el('p','t',s.purpose));
    const kv=el('dl','sys-kv');
    [['Switch',s.switch||'none listed'],['Loads',s.load||'unset'],['Budget',s.budget]].forEach(([k,v])=>{kv.append(el('dt','',k),el('dd','',v));});c.append(kv);
    c.append(el('p',s.simulated?'sys-sim':'sys-nosim',s.note));
    const cov=s.coverage||{tested:0,built:0};
    c.append(el('p',cov.built&&cov.tested===cov.built?'sys-sim':'sys-nosim','Test coverage: '+(cov.built?cov.tested+' of '+cov.built+' built components have tests.':'no built components to test yet.')));
    if(s.components.length){const ul=el('ul','sys-comps');s.components.forEach(k=>ul.append(el('li','',k.title+' · '+k.state+(k.simulated?' · simulated':' · not simulated')+' · '+(k.tests&&k.tests.length?k.tests.length+' test file'+(k.tests.length>1?'s':''):'no tests'))));c.append(ul);}
    const ev=el('div','sys-events');
    if(s.last_events.length)s.last_events.forEach(e=>ev.append(el('div',e.ok?'':'sys-bad',(e.at_ms/1000).toFixed(1)+' s  '+e.name+(e.ok?'':'  failed'))));
    else ev.append(el('div','t','No events yet.'));
    c.append(ev);return c;
  }
  async function refresh(){
    const host=document.getElementById('systems-list');if(!host)return;
    const panel=document.getElementById('panel-systems');if(panel&&panel.hidden)return;
    try{const d=await (await fetch('/systems.json')).json();const titles={};d.layers.forEach(l=>titles[l.n]=l.title);
      host.replaceChildren(...d.systems.map(s=>card(s,titles[s.layer])));}
    catch(e){host.textContent='The systems list could not be loaded. Restart the playground and open this tab again.';}
  }
  window.addEventListener('load',()=>{refresh();setInterval(refresh,2000);});
  window.addEventListener('hashchange',refresh);
})();
