// Live voice panel for the virtual unit. Audio and microphone access begin only after a click.
// Placement: host-side development tool; no firmware change.
function initTalk(root, opts) {
  opts = opts || {};
  const fetcher = opts.fetch || ((url, init) => fetch(url, init));
  const EventSourceClass = opts.EventSource || window.EventSource;
  const AudioContextClass = opts.AudioContext || window.AudioContext;
  const mediaDevices = opts.mediaDevices || (navigator && navigator.mediaDevices);
  const $ = id => root.querySelector('#' + id);
  root.innerHTML = '<div class="row" style="margin-top:0"><button id="tsession">Start session</button><button id="twake" disabled>Hey robot</button><button id="tmic" disabled>Microphone: off</button><span id="tlive" style="display:none;background:#e64646;color:#fff;border-radius:6px;padding:3px 8px;font-size:12px;font-weight:700">LIVE MIC</span></div>' +
    '<div id="tmicnote" class="t" style="font-size:12px;margin-top:5px">Microphone is off. Click Microphone to open it. Nothing is recorded or stored by this page.</div>' +
    '<div style="margin-top:8px;font-size:12px" class="t">Microphone level</div><div class="meter"><i id="tmicl" style="width:0"></i></div>' +
    '<div style="margin-top:6px;font-size:12px" class="t">Robot speaker level</div><div class="meter"><i id="tspkl" style="width:0;background:#46be6e"></i></div>' +
    '<div class="kv"><span>Voice state</span><span id="tstate">idle</span><span>Last turn</span><span id="tlat">-</span><span>Volume</span><span><input id="tvol" type="range" min="0" max="100" value="0" disabled aria-label="Reported volume"></span></div>' +
    '<div id="tprivacy" class="row" style="margin-top:4px"><span class="t">Privacy:</span><span id="tmuted" class="t">muted: unknown</span><span id="tcamera" class="t">camera off: unknown</span><span id="tquiet" class="t">quiet: unknown</span></div>' +
    '<div id="ttext" style="margin-top:6px;font-size:12px;max-height:120px;overflow:auto"></div><div id="ttouch" class="t" style="margin-top:5px;font-size:12px"></div><div id="tmsg" class="t" role="status" aria-live="polite" style="margin-top:6px;font-size:12px;min-height:2.6em">The microphone and speaker are off. No audio is recorded or stored by this page.</div>';
  const S = {active:false, mic:false, stream:null, source:null, processor:null, worklet:null, ctx:null, events:null, state:'idle', privacy:{mute:false,vision_off:false,quiet:false}, transcript:[], sources:[], schedule:0, chunks:[], uplink:Promise.resolve(), blinkTimer:0, blinkEnd:0, blinkNext:0, pose:'neutral', errorTimer:0, volume:0, autoStarting:false, autoCanceled:false};
  const esc = t => String(t).replace(/[&<>]/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;'}[c]));
  function meter(id, value) { $(id).style.width = Math.max(0, Math.min(100, value || 0)) + '%'; }
  function faceCall(name, args) {
    if (opts.call) return opts.call(name, args);
    return fetcher('/call', {method:'POST', headers:{'Content-Type':'application/json'}, body:JSON.stringify({name,arguments:args})}).catch(()=>{});
  }
  async function post(route, body) {
    const r = await fetcher('/bridge/unit/' + route, {method:'POST', headers:{'Content-Type':'application/json'}, body:JSON.stringify(body || {})});
    const text = await r.text(); let data; try { data = JSON.parse(text || '{}'); } catch (_) { data = {text}; }
    if (!r.ok) throw new Error(data.text || ('The lab bridge returned HTTP ' + r.status + '. Check that the lab host is running.'));
    return data;
  }
  function nearest(pose) {
    if (pose === 'happy' || pose === 'thinking' || pose === 'surprised' || pose === 'sleepy') return pose;
    if (pose === 'muted' || pose === 'quiet' || pose === 'error') return 'sleepy';
    return 'neutral';
  }
  function choosePose() {
    if (Date.now() < S.errorTimer) return 'error';
    if (S.privacy.quiet) return 'quiet';
    if (S.privacy.mute) return 'muted';
    if (S.privacy.vision_off) return 'camera_off';
    return S.pose;
  }
  function setPose(pose) {
    const valid = ['neutral','happy','thinking','surprised','sleepy','speaking','listening','muted','camera_off','quiet','error','blink'];
    if (!valid.includes(pose)) return;
    S.pose = pose;
    const picked = choosePose();
    if (typeof window.setFacePose === 'function') window.setFacePose(picked);
    else faceCall('self.face.bench_emotion', {emotion:nearest(picked)});
  }
  function updatePose() { setPose(S.pose); scheduleBlink(); }
  function stateEvent(value) {
    if (!['idle','listening','thinking','speaking'].includes(value)) return;
    S.state = value; $('tstate').textContent = value;
    if (value === 'idle') S.pose = 'neutral'; else S.pose = value;
    updatePose();
    if (window.FACE_ANIM) window.FACE_ANIM.setState(value);
    if (value === 'listening' && !S.mic && $('tmsg').textContent.indexOf('follow-up') < 0 && S.previousState === 'speaking') $('tmsg').textContent = 'Listening for a follow-up. The host decides when this window ends.';
    else if (value !== 'listening' || S.mic) $('tmsg').textContent = 'Session live. Microphone is ' + (S.mic ? 'open.' : 'off.');
    S.previousState = value;
  }
  function appendCaption(event) {
    const who = event.who ? String(event.who) : 'robot';
    if (!event.text || !String(event.text).replace(/[\u200b\s]/g, '')) return;   // the host clears the caption with a zero-width space
    S.transcript.push({who, text:String(event.text)});
    $('ttext').innerHTML = S.transcript.slice(-10).map(line => '<div><span class="t">'+esc(line.who)+':</span> '+esc(line.text)+'</div>').join('');
    $('ttext').scrollTop = $('ttext').scrollHeight;
  }
  function stopPlayback() {
    for (const source of S.sources) { try { source.stop(); } catch (_) {} }
    S.sources = []; S.schedule = S.ctx ? S.ctx.currentTime + 0.05 : 0; meter('tspkl', 0);
    faceCall('self.face.bench_speak', {level:1,seconds:1});
  }
  function pcmAudio(event) {
    if (!S.ctx || !event.pcm_b64) return;
    const raw = atob(event.pcm_b64), count = Math.floor(raw.length / 2), samples = new Float32Array(count), dv = new DataView(new ArrayBuffer(raw.length));
    for (let i=0;i<raw.length;i++) dv.setUint8(i, raw.charCodeAt(i));
    let peak = 0;
    for (let i=0;i<count;i++) { const n = dv.getInt16(i*2, true); samples[i] = n / 32768; peak = Math.max(peak, Math.abs(samples[i])); }
    meter('tspkl', peak * 100);
    const buffer = S.ctx.createBuffer(1, count, Number(event.rate) || 16000); buffer.copyToChannel(samples, 0);
    const source = S.ctx.createBufferSource(); source.buffer = buffer; source.connect(S.ctx.destination);
    const start = Math.max(S.schedule, S.ctx.currentTime + (S.sources.length ? 0 : 0.05));
    source.start(start); S.schedule = start + buffer.duration; S.sources.push(source);
    source.onended = () => { S.sources = S.sources.filter(s => s !== source); if (!S.sources.length) { meter('tspkl',0); if (window.FACE_ANIM) window.FACE_ANIM.speakEndSoon(); if (opts.call) opts.call('self.face.bench_speak',{level:1,seconds:1}); } };
    faceCall('self.face.bench_speak',{level:Math.max(1,Math.round(peak*100)),seconds:Math.max(1,Math.ceil(buffer.duration))});
    if (window.FACE_ANIM) window.FACE_ANIM.speakLevels(window.FACE_ANIM.levelsFromSamples(samples, Number(event.rate) || 16000, Math.min(80, buffer.duration * 1000)), Math.max(0, (start - S.ctx.currentTime) * 1000), Math.min(80, buffer.duration * 1000));
  }
  function onEvent(event) {
    let d; try { d = JSON.parse(event.data); } catch (_) { return; }
    if (d.type === 'state') stateEvent(d.state);
    else if (d.type === 'expression') {   // the lab host names it "emotion"; the contract text says "name": take either, map the host's other words to the nearest pose
      const alias = {sad: 'sleepy', tired: 'sleepy', surprise: 'surprised', think: 'thinking', joy: 'happy', excited: 'happy', worried: 'error', shocked: 'surprised'};
      const raw = String(d.name || d.emotion || ''), nm = alias[raw] || raw;
      if (window.FACE_ANIM && window.FACE_ANIM.emotionCue(raw, 6000)) return;
      if (['neutral','happy','thinking','surprised','sleepy','speaking','listening','muted','camera_off','quiet','error','blink'].includes(nm)) { S.pose=nm; updatePose(); } }
    else if (d.type === 'caption') appendCaption(d);
    else if (d.type === 'tts_audio') pcmAudio(d);
    else if (d.type === 'tts_stop') stopPlayback();
    else if (d.type === 'privacy') {
      S.privacy = {mute:!!d.mute, vision_off:!!d.vision_off, quiet:!!d.quiet};
      $('tmuted').textContent='muted: '+(d.mute?'yes':'no'); $('tcamera').textContent='camera off: '+(d.vision_off?'yes':'no'); $('tquiet').textContent='quiet: '+(d.quiet?'yes':'no'); updatePose();
    } else if (d.type === 'volume') { S.volume=Number(d.value)||0; $('tvol').value=String(Math.max(0,Math.min(100,S.volume))); }
    else if (d.type === 'error') { $('tmsg').textContent=String(d.text || 'The voice bridge reported an error. Check the lab host and try again.'); S.errorTimer=Date.now()+2500; updatePose(); setTimeout(updatePose,2505); }
    else if (d.type === 'turn_done') { $('tlat').textContent=String(d.ms)+' ms'; }
    else if (d.type === 'touch') $('ttouch').textContent='touched: '+String(d.zone || 'unknown');
    else if (d.type === 'wake') $('tmsg').textContent='Wake event received.';
  }
  function scheduleBlink() {
    clearTimeout(S.blinkTimer); clearTimeout(S.blinkEnd);
    if (window.faceBlinksItself || choosePose() !== 'neutral') return;
    S.blinkNext = 2000 + Math.random()*3000;
    S.blinkTimer = setTimeout(() => {
      if (choosePose() === 'neutral') {
        if (typeof window.setFacePose === 'function') window.setFacePose('blink');
        else faceCall('self.face.bench_emotion',{emotion:'neutral'});
      }
      S.blinkEnd = setTimeout(() => { if (choosePose() === 'neutral') updatePose(); else scheduleBlink(); },140);
    }, S.blinkNext);
  }
  async function start(isAuto) {
    try {
      if (!AudioContextClass) throw new Error('This browser has no audio playback support. Use a current browser and try again.');
      S.ctx = new AudioContextClass(); if (S.ctx.resume) { try { await Promise.race([S.ctx.resume(), new Promise(r => setTimeout(r, 400))]); } catch (_) {} }   // started without a click (auto start) the context stays suspended until the first click
      await post('start', {device_id:'virtual-' + Math.random().toString(36).slice(2,10)});
      if(isAuto&&S.autoCanceled){try{await post('stop',{});}catch(_){} if(S.ctx){try{await S.ctx.close();}catch(_){}} S.ctx=null; return false;}
      S.active=true; S.events = new EventSourceClass('/bridge/unit/events'); S.events.onmessage=onEvent;
      S.events.onerror=()=>{if(S.active)$('tmsg').textContent='The lab event stream stopped. Check the lab host and restart the session.';};
      $('tsession').textContent='Stop session'; $('twake').disabled=false; $('tmic').disabled=false;
      $('tmsg').textContent='Session live. Microphone is off. Click Microphone to open it.'; scheduleBlink(); return true;
    } catch (err) { S.active=false; if(S.ctx){try{await S.ctx.close();}catch(_){}} S.ctx=null; $('tmsg').textContent=err.message; return false; }
  }
  async function autoStart(){
    if(S.autoStarting||S.active||S.autoCanceled)return;
    S.autoStarting=true;$('tsession').textContent='Stop session';
    const waits=[1500,3000,4500,6000];let lastError='The voice session could not start. Check the lab host and try again.';
    for(let attempt=1;attempt<=5;attempt++){
      if(S.autoCanceled||document.hidden)break;
      $('tmsg').textContent='Starting the voice session (attempt '+attempt+' of 5)...';
      if(await start(true)){S.autoStarting=false;return;}
      lastError=$('tmsg').textContent||lastError;
      if(attempt===5)break;
      await new Promise(resolve=>setTimeout(resolve,waits[attempt-1]));
    }
    S.autoStarting=false;
    if(!S.autoCanceled&&!document.hidden&&!S.active){$('tsession').textContent='Start session';$('tmsg').textContent=lastError+' Press Start session to try again.';}
  }
  async function stopMic(sendFinal) {
    if (!S.mic) return;
    S.mic=false;
    if (S.processor) { try { S.processor.disconnect(); } catch (_) {} }
    if (S.worklet) { try { S.worklet.disconnect(); } catch (_) {} }
    if (S.source) { try { S.source.disconnect(); } catch (_) {} }
    if (S.stream) for (const track of S.stream.getTracks()) track.stop();
    S.processor=S.worklet=S.source=S.stream=null;
    meter('tmicl',0); $('tlive').style.display='none'; $('tmic').textContent='Microphone: off'; $('tmicnote').textContent='Microphone is off. Nothing is recorded or stored by this page.';
    if (sendFinal) {
      const pcm = takePcm();
      try { await S.uplink; await post('uplink',{pcm_b64:encodePcm(pcm),final:true}); } catch(err) { $('tmsg').textContent=err.message; }
    }
  }
  function encodePcm(samples) {
    const b=new ArrayBuffer(samples.length*2), v=new DataView(b); for(let i=0;i<samples.length;i++)v.setInt16(i*2,samples[i],true);
    let binary=''; const a=new Uint8Array(b); for(let i=0;i<a.length;i++)binary+=String.fromCharCode(a[i]); return btoa(binary);
  }
  function takePcm() { const out=S.chunks.length?new Int16Array(S.chunks.splice(0)):new Int16Array(0); return out; }
  function resample(input, rate) {
    const outN=Math.floor(input.length*16000/rate), out=new Int16Array(outN); let peak=0;
    for(let i=0;i<outN;i++){const pos=i*rate/16000, lo=Math.floor(pos), hi=Math.min(input.length-1,lo+1), f=pos-lo, x=input[lo]*(1-f)+input[hi]*f, v=Math.max(-1,Math.min(1,x));out[i]=v<0?Math.round(v*32768):Math.round(v*32767);peak=Math.max(peak,Math.abs(v));}
    meter('tmicl',peak*100); for(let i=0;i<out.length;i++) S.chunks.push(out[i]);
    while(S.chunks.length>=1600){const data=new Int16Array(S.chunks.splice(0,1600)); S.uplink=S.uplink.then(()=>post('uplink',{pcm_b64:encodePcm(data),final:false})).catch(err=>{$('tmsg').textContent=err.message;});}
  }
  async function startMic() {
    try {
      if (!mediaDevices || !mediaDevices.getUserMedia) throw new Error('This browser cannot open a microphone. Use a browser with microphone support and try again.');
      S.stream=await mediaDevices.getUserMedia({audio:true}); S.mic=true; $('tlive').style.display='inline-block'; $('tmic').textContent='Microphone: on'; $('tmic').className='on'; $('tmicnote').textContent='LIVE MIC: the browser microphone is open and audio is being sent to the lab host. Nothing is recorded or stored by this page.';
      const inputCtx = S.ctx; S.source=inputCtx.createMediaStreamSource(S.stream);
      const handler = samples => resample(samples, inputCtx.sampleRate || 48000);
      if (inputCtx.audioWorklet && typeof AudioWorkletNode !== 'undefined' && typeof Blob !== 'undefined') {
        const code='class Capture extends AudioWorkletProcessor { process(inputs){ if(inputs[0]&&inputs[0][0]) this.port.postMessage(inputs[0][0].slice()); return true; } } registerProcessor("maipai-capture",Capture);';
        const url=URL.createObjectURL(new Blob([code],{type:'application/javascript'}));
        try { await inputCtx.audioWorklet.addModule(url); S.worklet=new AudioWorkletNode(inputCtx,'maipai-capture'); S.worklet.port.onmessage=e=>handler(e.data); S.source.connect(S.worklet); S.worklet.connect(inputCtx.destination); }
        finally { URL.revokeObjectURL(url); }
      } else {
        S.processor=inputCtx.createScriptProcessor(4096,1,1); S.processor.onaudioprocess=e=>handler(e.inputBuffer.getChannelData(0)); S.source.connect(S.processor);
        if (inputCtx.createGain) { const mute=inputCtx.createGain(); mute.gain.value=0; S.processor.connect(mute); mute.connect(inputCtx.destination); S.muteGain=mute; }
        else S.processor.connect(inputCtx.destination);
      }
    } catch(err) { await stopMic(false); $('tmsg').textContent=err.message; }
  }
  async function stopSession() {
    S.autoCanceled=true;
    await stopMic(false); S.active=false;
    if(S.events){S.events.close();S.events=null;}
    if(S.ctx){stopPlayback();try{await S.ctx.close();}catch(_){}S.ctx=null;}
    try{await post('stop',{});}catch(err){$('tmsg').textContent=err.message;}
    $('tsession').textContent='Start session'; $('twake').disabled=true; $('tmic').disabled=true; $('tstate').textContent='idle'; S.state='idle'; S.pose='neutral'; updatePose(); clearTimeout(S.blinkTimer);clearTimeout(S.blinkEnd);
    if($('tmsg').textContent.indexOf('The lab host')<0)$('tmsg').textContent='Session stopped. Microphone and speaker are off.';
  }
  $('tsession').onclick=()=>{if(S.active||S.autoStarting)return stopSession();S.autoCanceled=true;return start(false);};
  const wakeAudio=()=>{if(S.ctx&&S.ctx.state==='suspended'&&S.ctx.resume)S.ctx.resume();};
  if(typeof document.addEventListener==='function')document.addEventListener('pointerdown',wakeAudio,{passive:true});
  $('twake').onclick=async()=>{wakeAudio();try{await post('wake',{});}catch(err){$('tmsg').textContent=err.message;}};
  $('tmic').onclick=()=>S.mic?stopMic(true):startMic();
  document.addEventListener('visibilitychange',()=>{if(document.hidden){S.autoCanceled=true;stopMic(true);}});
  window.addEventListener('beforeunload',()=>{stopMic(false);if(S.events)S.events.close();});
  if (opts && opts.autostart) setTimeout(() => { if (!S.active&&!document.hidden) autoStart(); }, 300);   // the lab host's virtual unit must be started again after every lab restart: the page does it at load; the microphone stays off until clicked
  window.faceBlinksItself = window.faceBlinksItself === true;
  return {stop:stopSession, touch:zone=>{$('ttouch').textContent='touched: '+String(zone || 'unknown');}, get micOpen(){return S.mic;}, get active(){return S.active;}, _event:onEvent, _state:S};
}
