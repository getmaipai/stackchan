# ruff: noqa: E501
# Placement: host dashboard (AI, the sixth left-nav item: the front page rows live in settings_ui_table.py, Interpreter and Language coach in their own files)
"""The AI section's Speech detail page (``#ai/speech``): the listening and speaking engines and the Voice and listening page of Personalize.

The AI page itself (the four paths and their details) is maipai_bot_host/settings_ui/p_aipaths.py. The engines' addresses are set in the Your own model panel there; a row here opens it.
The way the robot talks stays in Personalize."""

JS = r"""
/* ---- AI (settings_ui_p_ai.py) ---- */
DETAIL['ai/speech']=async v=>{add(v,...detailHead(T('Speech'),'ai'));
 const r=await api('/api/stackchan/brain'),b=r.ok?r.d:null,bare=u=>String(u||'').replace(/^https?:\/\//,'');
 const eng=u=>!b?'':b.route==='stock'?T('Stock'):b.mode==='home'?T('MaiPai Home AI'):b.mode==='local'?T('MaiPai Mini AI'):bare(u);
 const own=()=>{AIP.sel='own';nav('ai','')};
 const id=UNIT&&UNIT.device_id,c=await cx(),saved=(c.o&&c.o.saved)||{};
 add(v,grp(null,
  rowEl({label:T('Listening engine'),icon:'mic',value:eng(b&&b.stt_url)||T('Not set'),go:own}),
  rowEl({label:T('Speaking engine'),icon:'vol',value:eng(b&&b.tts_url)||T('Not set'),go:own}),
  rowEl({label:T('Voice and listening'),icon:'talk',go:()=>nav('personalize','voice')}),
  id?swRow(T('Stop words'),saved.stop_words!==false,async on=>{const r=await api(unitPath(id,'device'),{stop_words:on});if(r.ok){if(!c.o.saved)c.o.saved={};c.o.saved.stop_words=on}return r.ok},{icon:'talk',help:T('Say “stop” or another listed phrase while the robot speaks to cut it off.')}):null))};
"""
