# Placement: host dashboard (AI > Language coach; the host package host/maipai_packages/language_coach drives it, the unit holds nothing)
# ruff: noqa: E501
"""The Language coach pages in the new dashboard look: a front page with the language and three ways to learn, a lesson, flash cards and a five question quiz.

With the package off in robot.toml the AI row and the pages show the lock "Needs the language coach package switched on." with a button that says how to turn it on (the page asks /api/stackchan/language-coach first). The packs are labeled "not yet reviewed
by a native speaker", and a card your own model added says so."""

JS = r"""
/* ---- Language coach (settings_ui_p_language_coach.py) ---- */
const COACH={lang:'es',person:''},COACH_API='/api/stackchan/language-coach';
const coachCall=(action,extra)=>api(COACH_API+'/'+action,Object.assign({language:COACH.lang,person:COACH.person},extra||{}));
const coachErr=r=>h('p',{class:'empty2'},(r.d&&r.d.error)||T('net_error'));
const coachTopic=t=>({greetings:T('Greetings'),numbers:T('Numbers'),food:T('Food'),directions:T('Directions'),everyday:T('Everyday')})[t]||t;
const coachMade=c=>c.made_by==='model'?' ('+T('Model-made')+')':'';
const coachSelect=(label,opts,val,fn)=>{const s=h('select',{'aria-label':label,style:'border:0;background:none;color:var(--fg);font:inherit;text-align:right;max-width:60%',onchange:e=>fn(e.target.value)});for(const[v,t]of opts)s.append(h('option',{value:v,selected:v===val},t));return s};
/* the host's answer: {enabled:false} while the package is off (the lock shows), null when the host did not answer (no row, the page says so) */
const coachState=async()=>{const r=await api(COACH_API);return r.ok?r.d:null};
const coachLock=()=>lockedRow(pkgLock('coachpkg','language_coach',T('Language coach')));
/* the AI page gets one row: the language while the package is on, the lock while it is off (x:['cc'] asks coachState with the page's other reads) */
SET.push({id:'coach',page:'ai',label:'Language coach',words:'language coach learn lesson flash cards quiz practice spanish french',x:['cc'],row:c=>{const st=c.x.cc;if(!st)return null;if(!st.enabled)return coachLock();const l=(st.languages||[]).find(x=>x.code===COACH.lang);return vrow(T('Language coach'),'talk',l?l.name:'',()=>nav('ai','language-coach'),T('Not set'))}});
DETAIL['ai/language-coach']=async v=>{add(v,...detailHead(T('Language coach'),'ai'));
 const st=await coachState();
 if(!st){add(v,h('p',{class:'empty2'},T('net_error')));return}
 if(!st.enabled){add(v,grp(null,coachLock()));return}
 const pr=await coachCall('progress');const p=pr.ok?pr.d:{seen:0,total:0,best:0};
 const person=h('input',{class:'tx',type:'text',value:COACH.person,maxlength:32,'aria-label':T('Person'),placeholder:T('Person'),onchange:e=>{COACH.person=e.target.value.trim();render()}});
 add(v,grp(null,rowEl({label:T('Language'),icon:'talk',control:coachSelect(T('Language'),st.languages.map(x=>[x.code,x.name]),COACH.lang,x=>{COACH.lang=x;render()})}),
  rowEl({label:T('Lesson'),icon:'info',go:()=>nav('ai','language-coach-lesson')}),
  rowEl({label:T('Flash cards'),icon:'box',go:()=>nav('ai','language-coach-cards')}),
  rowEl({label:T('Quick quiz'),icon:'game',go:()=>nav('ai','language-coach-quiz')}),
  rowEl({label:T('Cards seen'),value:p.seen+' / '+p.total})),
  moreFold(rowEl({label:T('Person'),control:person}),rowEl({label:T('Best score'),value:p.best+' / 5'}),
   rowEl({label:T('Delete progress'),go:async()=>{if(!(await ask(T('Delete progress')+'?',T('Delete progress'))))return;
    const r=await coachCall('forget');if(r.ok){toast(T('Progress deleted'));render()}}})),
  h('p',{class:'hint'},T('Not yet reviewed by a native speaker')))};
DETAIL['ai/language-coach-lesson']=async v=>{add(v,...detailHead(T('Lesson'),'ai'));
 const r=await coachCall('lesson');if(!r.ok){add(v,coachErr(r));return}
 const steps=r.d.steps,box=h('div',{});let i=0;
 const draw=()=>{box.replaceChildren();const s=steps[i],last=i===steps.length-1;
  add(box,grp(coachTopic(s.topic)+' '+(i+1)+' / '+steps.length,...s.cards.map(c=>rowEl({label:c.text,value:c.meaning+coachMade(c)}))),
   grp(null,rowEl({label:last?T('Done'):T('Next'),icon:'check',go:async()=>{await coachCall('seen',{ids:s.cards.map(c=>c.id)});if(last){toast(T('Saved'));nav('ai','language-coach')}else{i++;draw()}}})))};
 add(v,box);draw()};
DETAIL['ai/language-coach-cards']=async v=>{add(v,...detailHead(T('Flash cards'),'ai'));
 const st=await coachState();if(!st){add(v,h('p',{class:'empty2'},T('net_error')));return}if(!st.enabled){add(v,grp(null,coachLock()));return}
 let topic='greetings',deck=[],i=0,shown=false;const box=h('div',{});
 const draw=()=>{box.replaceChildren();const c=deck[i];if(!c)return;
  add(box,h('button',{type:'button',class:'btn',style:'display:block;width:100%;padding:28px 16px;margin:12px 0;text-align:center',onclick:()=>{shown=!shown;if(shown)coachCall('seen',{ids:[c.id]});draw()}},
    h('div',{style:'font:600 26px/1.3 var(--font)'},c.text),h('div',{class:'sub',style:'margin-top:10px'},shown?c.meaning+coachMade(c):T('Show answer'))),
   grp((i+1)+' / '+deck.length,rowEl({label:T('Next'),go:()=>{i=(i+1)%deck.length;shown=false;draw()}}),rowEl({label:T('Previous'),go:()=>{i=(i+deck.length-1)%deck.length;shown=false;draw()}})))};
 const load=async()=>{const r=await coachCall('cards',{topic});if(!r.ok){box.replaceChildren(coachErr(r));return}deck=r.d.cards;i=0;shown=false;draw()};
 const more=st.extra_cards?rowEl({label:T('More cards'),icon:'plus',go:async()=>{toast(T('Asking your model. This can take a minute.'));
  const r=await coachCall('more-cards',{topic});if(!r.ok){toast((r.d&&r.d.error)||T('net_error'),'bad');return}
  if(r.d.stopped)toast(r.d.stopped,'warn');else{toast(T('Added')+' '+(r.d.added||0));load()}}}):null;
 add(v,grp(null,rowEl({label:T('Topic'),control:coachSelect(T('Topic'),st.topics.map(t=>[t,coachTopic(t)]),topic,x=>{topic=x;load()})}),more),box);load()};
DETAIL['ai/language-coach-quiz']=async v=>{add(v,...detailHead(T('Quick quiz'),'ai'));
 const box=h('div',{});
 const start=async()=>{box.replaceChildren();const r=await coachCall('quiz');if(!r.ok){box.append(coachErr(r));return}
  const qs=r.d.questions,picks=[];let i=0;
  const ask1=()=>{box.replaceChildren();const q=qs[i];
   add(box,h('p',{class:'sub'},(i+1)+' / '+qs.length),h('h2',{class:'lt'},q.text+coachMade(q)),
    grp(null,...q.choices.map(c=>rowEl({label:c,go:()=>{picks.push({id:q.id,choice:c});if(i<qs.length-1){i++;ask1()}else finish()}}))))};
  const finish=async()=>{const g=await coachCall('grade',{answers:picks});box.replaceChildren();if(!g.ok){box.append(coachErr(g));return}
   add(box,grp(T('Score')+': '+g.d.score+' / '+g.d.of,...g.d.results.map(x=>rowEl({label:x.text,value:(x.right?T('Right'):T('Wrong'))+': '+x.answer}))),
    grp(null,rowEl({label:T('Start again'),icon:'check',go:start})))};
  ask1()};
 add(v,box);start()};
"""
