# ruff: noqa: E501
"""The Voice page under Personalize: speed, pitch and the voice name up front, the listening settings in the fold, and the optional wake word maker on its own view."""

CSS = r"""
.vp{margin:0 0 20px;display:flex;flex-direction:column;gap:12px}
.vp .vph{display:flex;gap:12px;align-items:center;justify-content:space-between;flex-wrap:wrap}.vp h2{margin:0;font:700 18px/1.3 var(--font)}
.vp .vpg{display:grid;grid-template-columns:repeat(auto-fit,minmax(320px,1fr));gap:10px}
.vpr{display:grid;grid-template-columns:minmax(0,1fr);gap:10px;align-content:space-between;align-items:center;padding:12px 14px;border-radius:14px;background:var(--grp)}
.vpr.sel{box-shadow:0 0 0 3px var(--ac) inset;background:color-mix(in srgb,var(--ac) 12%,var(--grp))}
.vpr .vpl1{display:flex;gap:12px;align-items:flex-start;cursor:pointer;min-width:0}.vpr input[type=radio]{margin-top:3px;width:20px;height:20px;flex:none;accent-color:var(--ac)}
.vpr .vpt{display:flex;flex-direction:column;gap:3px;min-width:0}.vpr .vpt b{font:600 16px/1.25 var(--font);display:flex;gap:6px;align-items:center}.vpr .vpc{color:var(--ok)}
.vpr .vpd,.vpr .vpm{color:var(--mut);font-size:13px;line-height:1.35;overflow-wrap:anywhere}
.vpr .vpt i{align-self:flex-start;font:600 12px/1 var(--font);font-style:normal;padding:4px 9px;border-radius:99px;background:var(--ac);color:var(--on-ac)}
.vpr .vpb{display:flex;gap:8px;align-items:center}.vpr .btn{min-height:40px;padding:0 14px}.vpr .brprog{grid-column:1/-1}.vpr .brprog .wzres{margin:0;text-align:left}
.vp .vpn:empty{display:none}.vp audio{width:100%;max-width:420px}
.a2 .col:has(.vp){max-width:1240px}
@media(max-width:560px){.vp .vpg{grid-template-columns:1fr}}
"""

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
 /* Pick a voice: a list of radio rows built from GET /api/stackchan/voices (the built-in engine's installed voices plus the pinned downloads, or a speech server's own list).
  Picking an installed voice saves the per-robot speech_voice at once (no restart); Download fetches a not-installed voice on demand with a progress bar and Stop; Play and Test voice say a pooled
  sentence on the robot through POST /api/stackchan/voice/test, or play a short WAV here when the robot is not connected. Home and a hosted vendor pick their own voice, so nothing is listed. */
 const voiceBlock=async()=>{
  if(br&&br.mode==='none')return grp(null,lockedRow(lockFor('brain',brainGo,{label:T('Voice')})));
  if(!ch||ch.route!=='own')return ch?grp(null,rowEl({label:T('Voice'),icon:'mic',help:T('The AI you chose sets how the robot talks.')})):null;
  const sec=h('section',{class:'vp','aria-label':T('Voice')}),note=h('p',{class:'sub vpn',role:'status','aria-live':'polite'}),state={d:null,msg:'',audio:null};
  const say=(m,bad)=>{note.textContent=m||'';note.className='sub vpn'+(bad?' bad':'');if(state.audio){state.audio.remove();state.audio=null}};
  const play=async(btn,voiceId)=>{const old=btn.textContent;btn.disabled=true;btn.textContent=T('Playing...');say('');let wait=0;
   const r=await api('/api/stackchan/voice/test',{voice:voiceId,unit:UNIT.device_id}),d=r.d||{};
   if(r.ok){wait=(d.seconds||3)*1000}
   else{say(T(d.error||'net_error'),true);const pv=d.preview;if(pv&&pv.wav_b64){say(T('The robot is not connected. Connect it, then try again.')+' '+T('Here is a preview in this browser instead.'),true);state.audio=h('audio',{controls:true,src:'data:audio/wav;base64,'+pv.wav_b64,'aria-label':T('Test voice')});note.after(state.audio);try{await state.audio.play()}catch(e){}}}
   setTimeout(()=>{btn.disabled=false;btn.textContent=old},wait)};
  const draw=()=>{const d=state.d;if(!sec.isConnected&&sec.dataset.drawn)return;sec.dataset.drawn='1';
   const dl=d.download||{},busy=dl.state==='downloading'||dl.state==='unpacking';
   const def=d.kind==='server'?'':d.default,cur=UNIT.speech_voice||'';
   const rows=d.kind==='server'?[{id:'',name:T('Default voice'),description:'',installed:true},...d.voices]:d.voices;
   const eff=rows.some(x=>x.installed&&x.id===(cur||def))?(cur||def):def;
   const choose=async x=>{const val=x.id===d.default?'':x.id;const ok=await put({speech_voice:val});if(ok)toast(T('Saved'));draw()};
   const row=x=>{const sel=x.installed&&x.id===eff,mine=busy&&dl.voice===x.id;
    const meta=[x.size_bytes?brwSize(x.size_bytes):'',x.license||''].filter(Boolean).join(' \u00b7 ');
    const radio=h('input',{type:'radio',name:'voice',value:x.id,checked:sel,disabled:!x.installed,onchange:()=>choose(x)});
    const text=h('span',{class:'vpt'},h('b',{},x.installed&&x.id!==''?[h('span',{class:'vpc','aria-label':T('Installed'),title:T('Installed')},'\u2713'),' ',x.name]:x.name),
     x.description?h('span',{class:'vpd'},x.description):null,meta?h('span',{class:'vpm'},meta):null,sel?h('i',{},T('In use')):null);
    const acts=h('span',{class:'vpb'});
    if(x.installed){const b=h('button',{type:'button',class:'btn vpplay','aria-label':T('Play')+': '+x.name,onclick:()=>play(b,x.id)},T('Play'));acts.append(b)}
    else if(!mine){const b=h('button',{type:'button',class:'btn vpdl','data-voice':x.id,disabled:busy,onclick:async()=>{b.disabled=true;say('');const r=await api('/api/stackchan/voices/download',{id:x.id});if(!r.ok||(r.d&&r.d.ok===false)){say(T((r.d&&r.d.error)||'net_error'),true);b.disabled=false;return}state.started=true;poll()}},T('Download {size}').replace('{size}',brwSize(x.size_bytes||0)));acts.append(b)}
    const prog=mine?h('div',{class:'brprog'},h('p',{class:'wzres',role:'status','data-state':'busy'},T(dl.message)+' '+(dl.percent||0)+'%'),h('div',{class:'upbar',role:'progressbar','aria-label':T('Download'),'aria-valuemin':0,'aria-valuemax':100,'aria-valuenow':dl.percent||0},h('i',{style:'width:'+(dl.percent||0)+'%'})),h('button',{type:'button',class:'btn brcancel vpstop',onclick:async()=>{await api('/api/stackchan/voices/stop',{})}},T('Stop'))):null;
    return h('div',{class:'vpr'+(sel?' sel':''),'data-voice':x.id},h('label',{class:'vpl1'},radio,text),acts,prog)};
   const test=h('button',{type:'button',class:'btn pri vptest',onclick:()=>play(test,eff)},T('Test voice'));
   sec.replaceChildren(...(rows.length?[h('div',{class:'vph'},h('h2',{},T('Choose a voice')),test),h('div',{class:'vpg',role:'radiogroup','aria-label':T('Choose a voice')},...rows.map(row))]:[h('div',{class:'rows'},rowEl({label:T('Voice'),icon:'mic',help:T('Your speech engine has one voice. Voices appear here when it offers more.'),control:[test]}))]),
    note,h('p',{class:'sub vpk'},T('Short built-in phrases such as connection messages keep the original voice.')));
   if(!busy&&state.started&&dl.state&&dl.state!=='idle'){say(T(dl.message),dl.state==='failed')}};
  const poll=async()=>{const r=await api('/api/stackchan/voices');if(!r.ok)return;state.d=r.d;draw();const s=(r.d.download||{}).state;if(s==='downloading'||s==='unpacking')setTimeout(poll,800);else if(state.started&&s==='ready'){state.started=false;toast(T('The voice is installed. Select it to use it.'))}};
  const first=await api('/api/stackchan/voices');if(!first.ok)return null;state.d=first.d;draw();const s0=(first.d.download||{}).state;if(s0==='downloading'||s0==='unpacking')setTimeout(poll,800);return sec};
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
/* the wake word maker (only when the host package is on) */
DETAIL['personalize/wakeword']=async v=>{add(v,...detailHead(T('Wake word'),'personalize'));
 const first=await api('/api/stackchan/wakeword');
 if(!first.ok){add(v,h('p',{class:'empty2'},(first.d&&first.d.error)||T('net_error')));return}
 if(!first.d.enabled){add(v,grp(null,lockedRow(pkgLock('wakepkg','wake_word_maker',T('Make your own wake word')))));return}
 const fmt=(k,o)=>T(k).replace(/\{(\w)\}/g,(m,x)=>o[x]);
 const name=h('input',{class:'tx',type:'text',value:'',maxlength:32,'aria-label':T('ww.name'),placeholder:T('ww.name')});
 const info=h('p',{class:'sub',role:'status','aria-live':'polite'}),out=h('p',{class:'sub'});
 const w=()=>name.value.trim().toLowerCase();
 const draw=async()=>{const word=w(),r=word?await api('/api/stackchan/wakeword/'+encodeURIComponent(word)):first;const d=r.ok?r.d:first.d;const k=d.counts||{positive:0,negative:0};
  info.textContent=fmt('ww.counts',{w:k.positive,o:k.negative,n:d.need});const s=d.status||{};out.textContent=(s.message||'')+(d.installed?' '+fmt('ww.installed',{w:d.installed.word}):'')};
 async function record(kind){
  if(!(navigator.mediaDevices&&navigator.mediaDevices.getUserMedia)){toast(T('ww.no_mic'),'bad');return}
  if(!w()){toast(T('ww.name'),'bad');return}
  info.textContent=T('ww.recording');toast(T('ww.recording'));
  let stream;try{stream=await navigator.mediaDevices.getUserMedia({audio:true})}catch(e){toast(T('ww.no_mic'),'bad');return}
  const ctx=new (window.AudioContext||window.webkitAudioContext)(),src=ctx.createMediaStreamSource(stream),proc=ctx.createScriptProcessor(4096,1,1),chunks=[];
  proc.onaudioprocess=e=>chunks.push(new Float32Array(e.inputBuffer.getChannelData(0)));src.connect(proc);proc.connect(ctx.destination);
  await new Promise(r=>setTimeout(r,1100));proc.disconnect();src.disconnect();stream.getTracks().forEach(t=>t.stop());const rate=ctx.sampleRate;ctx.close();
  const all=new Float32Array(chunks.reduce((n,c)=>n+c.length,0));let o=0;for(const c of chunks){all.set(c,o);o+=c.length}
  const n=16000,pcm=new Int16Array(n);for(let i=0;i<n;i++){const x=all[Math.min(all.length-1,Math.floor(i*rate/16000))]||0;pcm[i]=Math.max(-1,Math.min(1,x))*32767}
  const buf=new ArrayBuffer(44+pcm.length*2),dv=new DataView(buf),W=(a,s)=>{for(let i=0;i<s.length;i++)dv.setUint8(a+i,s.charCodeAt(i))};
  W(0,'RIFF');dv.setUint32(4,36+pcm.length*2,true);W(8,'WAVEfmt ');dv.setUint32(16,16,true);dv.setUint16(20,1,true);dv.setUint16(22,1,true);dv.setUint32(24,16000,true);dv.setUint32(28,32000,true);dv.setUint16(32,2,true);dv.setUint16(34,16,true);W(36,'data');dv.setUint32(40,pcm.length*2,true);
  new Int16Array(buf,44).set(pcm);let bin='';const bytes=new Uint8Array(buf);for(let i=0;i<bytes.length;i+=0x8000)bin+=String.fromCharCode(...bytes.subarray(i,i+0x8000));
  const r=await api('/api/stackchan/wakeword/clip',{word:w(),kind,wav_b64:btoa(bin)});if(!r.ok)toast(r.d.error||T('ww.error'),'bad');else toast(T('Saved'));await draw()}
 const post=async a=>{const r=await api('/api/stackchan/wakeword/'+a,{word:w()});if(!r.ok)toast(r.d.error||T('ww.error'),'bad');else toast(T('Saved'));await draw();return r};
 const poll=async()=>{await draw();const r=await api('/api/stackchan/wakeword/'+encodeURIComponent(w()));if(r.ok&&r.d.status&&r.d.status.state==='running')setTimeout(poll,1500)};
 add(v,grp(null,rowEl({label:T('Wake word'),icon:'mic',control:name}),
   rowEl({label:T('ww.rec_word'),icon:'mic',go:()=>record('positive')}),
   rowEl({label:T('ww.rec_other'),icon:'talk',go:()=>record('negative')}),
   rowEl({label:T('ww.train'),icon:'gear',go:async()=>{await post('train');poll()}}),
   rowEl({label:T('ww.install'),icon:'check',go:()=>post('install')})),
  info,out,moreFold(rowEl({label:T('ww.clear'),go:()=>post('clear')}),h('p',{class:'rh'},T('ww.help'))));
 await draw()};
"""
