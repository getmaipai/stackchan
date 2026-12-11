# Placement: host dashboard (AI > Web search; package code lives in maipai_packages/web_search)
"""The optional web-search switch and its plain privacy notice."""

JS = r"""
/* ---- AI > Web search ---- */
SET.push({id:'websearch',page:'ai',label:T('Web search'),words:'web search recent facts current information',x:['ws'],row:c=>{const d=c.x.ws;if(!d)return null;return vrow(T('Web search'),'info',d.available===false?T('Built-in model only'):onOff(d.active===true),()=>nav('ai','web-search'))}});
DETAIL['ai/web-search']=async v=>{add(v,...detailHead(T('Web search'),'ai'));
 const r=await api('/api/stackchan/web-search'),d=r.ok?r.d:null;
 if(!d){add(v,h('p',{class:'empty2'},(r.d&&r.d.error)||T('net_error')));return}
 if(!d.available){add(v,h('p',{class:'sub'},T('Web search works only with the built-in local model.')));return}
 add(v,grp(null,
  swRow(T('Search the web'),d.active,async enabled=>(await save('/api/stackchan/web-search/set',{enabled})).ok,{icon:'info'}),
  h('p',{class:'sub'},T('Sends what you ask to Wikipedia, Google News or Bing News, or a web search engine (Yahoo, Brave, Startpage or DuckDuckGo). Turn it off to keep everything in your home.'))))};
"""
