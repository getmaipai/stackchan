// The controls tabs: hash links, keyboard selection and session-only memory.
(function(root){
  const KEYS=['robot','faces','voice','games','scenarios','utilization','faults','systems'];
  function initTabs(doc,win){
    doc=doc||document;win=win||window;
    const tabs=KEYS.map(k=>doc.getElementById('tab-'+k)).filter(Boolean),select=doc.getElementById('tab-select');
    const panels=KEYS.map(k=>doc.getElementById('panel-'+k));
    let current='robot';
    function apply(key,focus){if(!KEYS.includes(key))key='robot';current=key;
      tabs.forEach((tab,i)=>{const active=tab.dataset.tab===key;tab.setAttribute('aria-selected',active?'true':'false');tab.tabIndex=active?0:-1;if(active&&focus)tab.focus();});
      panels.forEach((panel,i)=>{if(panel){const active=KEYS[i]===key;panel.hidden=!active;panel.classList.toggle('active',active);}});
      const list=doc.getElementById('tablist'),activeTab=tabs.find(t=>t.dataset.tab===key);if(list&&activeTab){list.style.setProperty('--pill-left',activeTab.offsetLeft+'px');list.style.setProperty('--pill-width',activeTab.offsetWidth+'px');if(list.scrollWidth>list.clientWidth)list.scrollLeft=Math.max(0,activeTab.offsetLeft-(list.clientWidth-activeTab.offsetWidth)/2);}
      if(select)select.value=key;
      try{win.sessionStorage.setItem('vu-tab',key);}catch(_){}
      if(win.location.hash!=='#'+key){try{win.history.replaceState(null,'','#'+key);}catch(_){win.location.hash=key;}}
    }
    function fromHash(){const h=(win.location.hash||'').slice(1);if(KEYS.includes(h)){apply(h,false);return true;}return false;}
    tabs.forEach(tab=>{tab.addEventListener('click',()=>apply(tab.dataset.tab,false));tab.addEventListener('keydown',e=>{if(!['ArrowRight','ArrowLeft','Home','End'].includes(e.key))return;e.preventDefault();const i=KEYS.indexOf(current),n=e.key==='Home'?0:e.key==='End'?KEYS.length-1:(i+(e.key==='ArrowRight'?1:KEYS.length-1))%KEYS.length;apply(KEYS[n],true);});});
    if(select)select.addEventListener('change',()=>apply(select.value,false));
    win.addEventListener('hashchange',fromHash);
    win.addEventListener('resize',()=>apply(current,false));win.addEventListener('load',()=>apply(current,false));
    doc.addEventListener('keydown',e=>{if(e.altKey||e.ctrlKey||e.metaKey)return;const t=e.target||doc.activeElement;if(t&&(/^(INPUT|TEXTAREA|SELECT)$/.test(t.tagName)||t.isContentEditable))return;const n=Number(e.key);if(n>=1&&n<=8){e.preventDefault();apply(KEYS[n-1],false);}});
    let stored='';try{stored=win.sessionStorage.getItem('vu-tab')||'';}catch(_){}
    if(!fromHash())apply(KEYS.includes(stored)?stored:'robot',false);
    if(select){select.innerHTML='';KEYS.forEach((k,i)=>{const o=doc.createElement('option');o.value=k;o.textContent=tabs[i]?tabs[i].textContent:k;select.appendChild(o);});select.value=current;}
    return {select:apply,current:()=>current};
  }
  root.initTabs=initTabs;
})(typeof window!=='undefined'?window:globalThis);
