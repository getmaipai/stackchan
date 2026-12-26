# ruff: noqa: E501
"""The Voice page under Personalize: speed, pitch and the voice name up front, the listening settings in the fold, and the optional wake word maker on its own view."""

CSS = ""  # the voice list styles are the shared Voice frame's (commons settings_ui/p_voice.py)

JS = r"""
/* ---- Voice and listening (settings_ui_p_voice.py) ---- */
/* a voice as people read it: "Name - description" (the host sends {id,name,description}; the id is only what is saved) */
function voiceLabel(v){return v.description?v.name+' - '+v.description:v.name}
DETAIL['personalize/voice']=async v=>{add(v,...detailHead(T('Voice'),'personalize'));if(!UNIT){add(v,need());return}
 const id=UNIT.device_id,c=await cx(false,['ch','b']),fv=c.fv||{},vals=fv.values||{lang:'en'},ch=c.x.ch,br=c.x.b;
 const put=async body=>{const r=await unitSet(id,body);if(r.ok)Object.assign(UNIT,body);return r.ok};
 const lang=h('select',{'aria-label':T('Language'),style:'border:0;background:none;color:var(--fg);font:inherit;text-align:right;max-width:60%',onchange:async e=>{const old=vals.lang;const r=await save(facePath(id),{screen_lang:e.target.value});if(r.ok)vals.lang=e.target.value;else e.target.value=old}});
 for(const l of (fv.choices&&fv.choices.lang?fv.choices.lang:LANGS_ALL))lang.append(h('option',{value:l,selected:l===vals.lang},S['settings.lang.'+l]||l));
 const pv=await prefsView(id),pput=prefSaver(id,pv);
 /* Pick a voice: a list of radio rows (the shared voiceList in commons, built from GET /api/stackchan/voices (the built-in engine's installed voices plus the pinned downloads, or a speech server's own list).
  Picking an installed voice saves the per-robot speech_voice at once (no restart); Download fetches a not-installed voice on demand with a progress bar and Stop; Play and Test voice say a pooled
  sentence on the robot through POST /api/stackchan/voice/test, or play a short WAV here when the robot is not connected. Home and a hosted vendor pick their own voice, so nothing is listed. */
 const voiceBlock=async()=>{
  if(br&&br.mode==='none')return grp(null,lockedRow(lockFor('brain',brainGo,{label:T('Voice')})));
  if(!ch||ch.route!=='own')return ch?grp(null,rowEl({label:T('Voice'),icon:'mic',help:T('The AI you chose sets how the robot talks.')})):null;
  return voiceList({body:{unit:UNIT.device_id},current:()=>UNIT.speech_voice||'',choose:val=>put({speech_voice:val})})};
 const picker=await voiceBlock();
 add(v,grp(null,
  slRow(T('Speaking speed'),.75,1.5,.05,UNIT.speech_speed||1,x=>x.toFixed(2)+'x',x=>put({speech_speed:x}),{icon:'talk'}),
  slRow(T('Voice pitch'),-12,12,1,UNIT.speech_pitch||0,x=>(x>0?'+':'')+x,x=>put({speech_pitch:x}),{icon:'mic'}),
  ),
  picker,
  moreFold(
   sgRow(T('Wait after you stop'),[{v:'quick',t:T('Quick')},{v:'normal',t:T('Normal')},{v:'patient',t:T('Patient')}],UNIT.wait_after_talking||'quick',m=>put({wait_after_talking:m})),
   sgRow(T('Ignore noise'),[{v:'low',t:T('Low')},{v:'medium',t:T('Medium')},{v:'high',t:T('High')}],UNIT.ignore_noise||'medium',m=>put({ignore_noise:m})),
   rowEl({label:T('Language'),icon:'talk',control:lang}),
   slRow(T('Volume limit'),0,100,5,UNIT.volume_cap==null?100:UNIT.volume_cap,x=>x+'%',x=>put({volume_cap:x})),
   sgRow(T('Listening sound'),['off','chime','mm'].map(o=>({v:o,t:T('pol.listen_sound.'+o)})),pv.values.listen_sound||'chime',m=>pput({listen_sound:m})),
   sgRow(T('Listening light'),['off','dim','normal'].map(o=>({v:o,t:T('pol.listen_light.'+o)})),pv.values.listen_light||'normal',m=>pput({listen_light:m})),
   swRow(T('Show listening on screen'),pv.values.listen_face,on=>pput({listen_face:on}),{help:T('pol.listen.face_help')}),
   swRow(T('Steady speech'),pv.values.speech_adaptive!==false,on=>pput({speech_adaptive:on}),{help:T('Builds the whole reply first when this computer is busy.')}),
   rowEl({label:T('Speech tuning'),go:()=>nav('personalize','speech-tuning')}),
   rowEl({label:T('All voice settings'),go:()=>nav('personalize','voice-more')})))};
DETAIL['personalize/voice-more']=legacyView('voice',T('All voice settings'),'personalize');
/* steady speech: the thresholds of adaptive delivery (speech/delivery_mode.py), saved with the other per-robot choices; the host applies them to every robot */
DETAIL['personalize/speech-tuning']=async v=>{add(v,...detailHead(T('Speech tuning'),'personalize'));if(!UNIT){add(v,need());return}
 const pv=await prefsView(UNIT.device_id),pput=prefSaver(UNIT.device_id,pv),val=(k,d)=>pv.values[k]==null?d:pv.values[k],num=x=>x.toFixed(2);
 add(v,h('p',{class:'sub'},T('These numbers apply to every robot. The defaults suit most homes.')),
  grp(null,swRow(T('Steady speech'),val('speech_adaptive',true)!==false,on=>pput({speech_adaptive:on}),{help:T('Builds the whole reply first when this computer is busy.')})),
  moreFold(
   slRow(T('Slow speech ratio'),.1,3,.05,val('speech_rtf_high',.7),num,x=>pput({speech_rtf_high:x})),
   slRow(T('Calm speech ratio'),.1,3,.05,val('speech_rtf_low',.5),num,x=>pput({speech_rtf_low:x})),
   slRow(T('Busy load'),.1,4,.05,val('speech_load_high',.8),num,x=>pput({speech_load_high:x})),
   slRow(T('Calm load'),.1,4,.05,val('speech_load_low',.6),num,x=>pput({speech_load_low:x})),
   slRow(T('Calm replies needed'),1,10,1,val('speech_calm_utterances',3),x=>String(x),x=>pput({speech_calm_utterances:x})),
   slRow(T('Lead-in silence'),0,500,10,val('speech_preroll_ms',150),x=>x+' ms',x=>pput({speech_preroll_ms:x})),
   h('p',{class:'rh'},T('Whole replies start when speech runs slow or the load is high.'))))};
DETAIL['personalize/wakeword']=wakeMakerView('personalize');
"""
