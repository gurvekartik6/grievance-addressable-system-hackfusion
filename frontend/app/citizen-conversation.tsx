'use client';
import {useState,useRef,useEffect,type FormEvent} from 'react';
import {request,ApiError,errorMessage,type Category,type Draft,type Fields} from '../lib/api';
import {tr} from '../lib/i18n';
import VoiceInput from './voice-input';
import {Feedback} from './feedback';

type Candidate={id:string;name:string;department:string;sla_days:number;protected:boolean};
type Advisory={locality?:string;locality_source?:string;department?:string|null;sla_days?:number|null;priority?:string|null;urgency?:string;protected?:boolean;affected_population?:{count:number;unit_as_reported:string}|null;duration_as_reported?:string|null};
type Assistance={candidates:Candidate[];structured_draft?:Advisory};
type Receipt={tracking_reference:string;status:string;grievance_id:string};
type Stage='issue'|'place'|'name'|'category'|'review'|'done';
const empty:Fields={description:'',locality_reference:'',category_candidate:''};

export default function CitizenConversation({token,lang,categories,profileName,logout,onTrack,onForm,onReloadCategories}:{token:string;lang:string;categories:Category[];profileName:string;logout:()=>void;onTrack:()=>void;onForm:()=>void;onReloadCategories:()=>void}){
 const t=(key:string)=>tr(lang,key);
 const [stage,Stage]=useState<Stage>('issue'),[fields,Fields]=useState<Fields>(empty),[name,Name]=useState(''),[answer,Answer]=useState(''),[candidates,Candidates]=useState<Candidate[]>([]),[busy,Busy]=useState(false),[message,Message]=useState(''),[saved,Saved]=useState<Draft|null>(null),[receipt,Receipt]=useState<Receipt|null>(null),[voice,Voice]=useState(false);
 const [advisory,AdvisoryState]=useState<Advisory|null>(null),[assistanceUnavailable,AssistanceUnavailable]=useState(false);
 const pending=useRef(false),mounted=useRef(true),latestToken=useRef(token);latestToken.current=token;
 useEffect(()=>{mounted.current=true;return()=>{mounted.current=false}},[]);
 const answerRef=useRef<HTMLInputElement|HTMLTextAreaElement|null>(null);
 const historyRef=useRef<HTMLDivElement|null>(null);
 useEffect(()=>{const area=historyRef.current;if(area)area.scrollTop=area.scrollHeight},[stage]);
 const lastStage=useRef(stage);
 useEffect(()=>{if(lastStage.current!==stage&&!busy&&['issue','place','name'].includes(stage)){answerRef.current?.focus({preventScroll:true});lastStage.current=stage}else if(!busy)lastStage.current=stage},[stage,busy]);
 const [recovery,Recovery]=useState<Draft[]|null>(null),[speech,Speech]=useState(false);
 useEffect(()=>{Speech('speechSynthesis' in window);return()=>{if('speechSynthesis' in window)window.speechSynthesis.cancel()}},[]);
 function speak(text:string){if(!speech)return;window.speechSynthesis.cancel();const u=new SpeechSynthesisUtterance(t(text));u.lang=({en:'en-IN',hi:'hi-IN',mr:'mr-IN',gu:'gu-IN',te:'te-IN'} as Record<string,string>)[lang]||'en-IN';window.speechSynthesis.speak(u)}
 const questions={issue:'What problem are you facing?',place:'Where did this happen? Enter your village, ward or locality.',name:'What name should we use for this complaint?'};
 const stages:Stage[]=['issue','place','name','category','review','done'];
 const index=stages.indexOf(stage);
 const selected=categories.find(c=>c.id===fields.category_candidate);
 const suggestion=candidates.find(c=>c.id===fields.category_candidate);
 async function run(fn:()=>Promise<void>){
  if(pending.current)return;pending.current=true;Busy(true);Message('');
  try{await fn()}catch(e){if(!mounted.current)return;if(e instanceof ApiError&&e.status===401&&latestToken.current===token)logout();Message(errorMessage(e))}finally{pending.current=false;if(mounted.current)Busy(false)}
 }
 // Assistance is read-only. If it is unavailable, manual entry and submission remain possible.
 async function analyze(next:Fields):Promise<Advisory|null>{
  try{
   const result=await request<Assistance>(token,'/citizen/intake-assistance','POST',{description:next.description,locality_reference:next.locality_reference,category_candidate:next.category_candidate||null},undefined,8000);
   Candidates(result.candidates||[]);AdvisoryState(result.structured_draft||null);AssistanceUnavailable(false);
   return result.structured_draft||null;
  }catch(e){
   if(e instanceof ApiError&&(e.status===401||e.status===403))throw e;
   Candidates([]);AdvisoryState(null);AssistanceUnavailable(true);return null;
  }
 }
 function moveNext(next:Fields,currentName:string){
  if(!next.description){Answer('');Stage('issue')}
  else if(!next.locality_reference){Answer('');Stage('place')}
  else if(!currentName.trim()){Answer('');Stage('name')}
  else{Answer('');Stage(next.category_candidate?'review':'category')}
 }
 async function advance(e:FormEvent){
  e.preventDefault();if(pending.current)return;const value=answer.trim();if(!value)return;
  if(stage==='issue'){
   await run(async()=>{
    let next={...fields,description:value,category_candidate:''};
    const result=await analyze(next);
    if(!next.locality_reference&&result?.locality_source==='explicit_text_proposal'&&typeof result.locality==='string'&&result.locality.trim()&&result.locality.length<=100)next={...next,locality_reference:result.locality};
    await persist(next);Fields(next);
    const currentName=name||profileName;Name(currentName);moveNext(next,currentName);
   });return
  }
  if(stage==='place'){await run(async()=>{const next={...fields,locality_reference:value};await persist(next);Fields(next);await analyze(next);const currentName=name||profileName;Name(currentName);moveNext(next,currentName)});return}
  if(stage==='name'){await run(async()=>{Name(value);moveNext(fields,value);if(!candidates.length)await analyze(fields)})}
 }
 function choose(id:string){if(!id||pending.current||!categories.some(c=>c.id===id)&&!candidates.some(c=>c.id===id))return;void run(async()=>{const next={...fields,category_candidate:id};await persist(next);Fields(next);await analyze(next);Stage('review')})}
 async function persist(snapshot?:Fields){
  const current=snapshot||{...fields,description:stage==='issue'?(answer.trim()||fields.description):fields.description,locality_reference:stage==='place'?(answer.trim()||fields.locality_reference):fields.locality_reference};
  const body={description:current.description||null,locality_reference:current.locality_reference||null,category_candidate:current.category_candidate||null};
  if(saved&&(['description','locality_reference','category_candidate'] as (keyof Fields)[]).every(k=>(saved.draft_fields[k]||'')===(current[k]||'')))return saved;
  const draft=saved?await request<Draft>(token,'/citizen/drafts/'+encodeURIComponent(saved.draft_id),'PATCH',{expected_draft_version:saved.version,draft_fields:body}):await request<Draft>(token,'/citizen/drafts','POST',{language:lang,input_mode:voice?'voice':'text',transcript:null,draft_fields:body});
  Saved(draft);return draft;
 }
 async function recover(id:string){
  const draft=await request<Draft>(token,'/citizen/drafts/'+encodeURIComponent(id));
  if(draft.receipt){Receipt({tracking_reference:draft.receipt.tracking_reference,status:draft.receipt.status,grievance_id:draft.receipt.grievance_id||''});Stage('done');return}
  const next={description:draft.draft_fields.description||'',locality_reference:draft.draft_fields.locality_reference||'',category_candidate:draft.draft_fields.category_candidate||''};
  Fields(next);Saved(draft);Candidates([]);Name(profileName||'');AdvisoryState(null);AssistanceUnavailable(false);moveNext(next,profileName||'');if(next.description)await analyze(next);Recovery(null)
 }
 async function confirm(){
  if(stage!=='review'||!fields.category_candidate||!fields.description.trim()||!fields.locality_reference.trim()||!name.trim())return;
  await run(async()=>{
   await request(token,'/citizen/profile','PUT',{full_name:name,preferred_language:lang});
   if(!mounted.current||latestToken.current!==token)return;
   let draft=saved;
   if(!draft||(['description','locality_reference','category_candidate'] as (keyof Fields)[]).some(k=>draft!.draft_fields[k]!==fields[k]))draft=await persist();
   if(!mounted.current||latestToken.current!==token)return;
   if(draft.missing_fields.length){Message('Required grievance fields missing');return}
   const result=await request<Receipt>(token,'/citizen/drafts/'+encodeURIComponent(draft.draft_id)+'/confirm','POST',{expected_draft_version:draft.version,citizen_confirmed:true,confirmed_fields:draft.draft_fields},'draft-confirm:'+draft.draft_id+':'+draft.version);
   if(mounted.current){Receipt(result);Stage('done')}
  });
 }
 function reset(){
  if(pending.current)return;
  if(stage!=='done'&&fields.description&&!window.confirm(t('Start a new conversation? Unsaved answers will be cleared.')))return;
  Stage('issue');Fields(empty);Name('');Answer('');Candidates([]);AdvisoryState(null);AssistanceUnavailable(false);Saved(null);Receipt(null);Message('');Voice(false);
 }
 const bubble=(question:string,value:string)=><><div className="conversation-bubble assistant">{t(question)}</div><div className="conversation-bubble citizen">{value}</div></>;
 return <div className="citizen-conversation">
  <div className="conversation-heading"><span className="assistant-mark" aria-hidden="true"><svg viewBox="0 0 24 24" width="27" height="27" fill="none" stroke="currentColor" strokeWidth="1.7"><path d="M3 4h18v12H9l-6 5zM7 9h10M7 12h7"/></svg></span><div><strong>{t('JanSahayak assistant')}</strong><p>{t('Tell me about your problem. I will guide you one step at a time.')}</p></div><span className="conversation-count">{t('Step')} {Math.min(index+1,5)}/5</span></div>
  <progress aria-label={t('Registration progress')} max={5} value={Math.min(index+1,5)}/>
  <p className="civic-safety-note">{t('Use sample information only. For an emergency, contact local emergency services.')}</p>
  {saved&&stage!=='done'&&<p role="status">{t('Conversation saved')}</p>}
  <div ref={historyRef} className="conversation-messages" role="log" aria-live="polite">
   {index>0&&bubble(questions.issue,fields.description)}
   {index>1&&fields.locality_reference&&bubble(questions.place,fields.locality_reference)}
   {index>2&&name&&bubble(questions.name,name)}
   {index>3&&bubble('Which service matches your problem?',t(selected?.name||suggestion?.name||'Category'))}
   {index<3&&<div className="conversation-bubble assistant">{t(questions[stage as keyof typeof questions])}</div>}
   {stage==='category'&&<div className="conversation-bubble assistant">{t('Which service matches your problem?')}</div>}
   {stage==='review'&&<div className="conversation-bubble assistant">{t('Please check your answers. Shall I submit this complaint?')}</div>}
   {stage==='done'&&<div className="conversation-bubble assistant"><strong>{t('Grievance registered')}</strong><p>{t('Your complaint has been submitted. Keep the tracking reference for future updates.')}</p><strong className="conversation-reference">{receipt?.tracking_reference}</strong></div>}
  </div>
  {speech&&stage!=='done'&&<button type="button" className="civic-outline" disabled={busy} onClick={()=>speak(index<3?questions[stage as keyof typeof questions]:stage==='category'?'Which service matches your problem?':'Please check your answers. Shall I submit this complaint?')}>{t('Read question aloud')}</button>}
  <Feedback busy={busy} label={stage==='category'?'Analyzing details…':stage==='review'?'Confirm registration':'Save draft'} message={message} lang={lang} error/>
  {assistanceUnavailable&&stage!=='done'&&<p role="status">{t('Automatic suggestions are unavailable. You can continue manually.')}</p>}
  {stage!=='done'&&<details className="civic-draft-recovery"><summary>{t('Save or resume conversation')}</summary><button type="button" disabled={busy||(!fields.description&&!answer.trim())} onClick={()=>void run(async()=>{await persist();Recovery(null)})}>{t('Save conversation')}</button>{saved&&<p role="status">{t('Your draft is saved. You can also recover it from the registration form.')}</p>}<button type="button" disabled={busy} onClick={()=>void run(async()=>Recovery(await request<Draft[]>(token,'/citizen/drafts?limit=30')))}>{t('Load saved complaints')}</button>{recovery?.map(d=><article key={d.draft_id}><p>{d.draft_fields.description||'—'} · {t(d.status.replaceAll('_',' '))}</p><button type="button" disabled={busy} onClick={()=>{if(window.confirm(t('Open saved complaint and replace the current form?')))void run(()=>recover(d.draft_id))}}>{t(d.status==='submitted'?'Recover receipt':'Resume draft')}</button></article>)}{recovery?.length===0&&<p>{t('No saved complaints found.')}</p>}</details>}
  {index<3&&<form onSubmit={advance} className="conversation-compose">
   <label htmlFor="conversation-answer">{t('Your answer')}</label>
   {stage==='issue'?<textarea ref={el=>{answerRef.current=el}} id="conversation-answer" rows={3} required maxLength={10000} value={answer} disabled={busy} onChange={e=>Answer(e.target.value)}/>:<input ref={el=>{answerRef.current=el}} id="conversation-answer" required maxLength={stage==='place'?100:180} value={answer} disabled={busy} onChange={e=>Answer(e.target.value)}/>}
   <VoiceInput key={stage} disabled={busy} lang={lang} onTranscript={value=>{Answer(value.slice(0,stage==='issue'?10000:stage==='place'?100:180));Voice(true)}}/>
   <button type="submit" disabled={busy||!answer.trim()}>{t('Send answer')}</button>
  </form>}
  {stage==='category'&&<div className="conversation-choices">
   {candidates.map(c=><button type="button" disabled={busy} key={c.id} onClick={()=>choose(c.id)}><strong>{t(c.name)}</strong><small>{t(c.department)}</small></button>)}
   <label>{t('Choose a category yourself')}<select disabled={busy} value={fields.category_candidate} onChange={e=>choose(e.target.value)}><option value="">{t('Select category')}</option>{categories.map(c=><option key={c.id} value={c.id}>{t(c.name)}</option>)}</select></label>
   {!categories.length&&<button type="button" disabled={busy} onClick={onReloadCategories}>{t('Load categories')}</button>}
  </div>}
  {stage==='review'&&<section className="workspace-detail intake-review"><h3>{t('Review your complaint')}</h3><dl className="details"><div><dt>{t('Description')}</dt><dd>{fields.description}</dd></div><div><dt>{t('Locality')}</dt><dd>{fields.locality_reference}</dd></div><div><dt>{t('Category')}</dt><dd>{t(selected?.name||suggestion?.name||'Category')}</dd></div>{(advisory?.department||suggestion?.department)&&<div><dt>{t('Department')}</dt><dd>{t(advisory?.department||suggestion?.department||'')}</dd></div>}{advisory?.sla_days!=null&&<div><dt>{t('SLA')}</dt><dd>{advisory.sla_days} {t('days')}</dd></div>}{advisory?.urgency&&<div><dt>{t('Urgency')}</dt><dd>{t(advisory.urgency.replaceAll('_',' '))}</dd></div>}{advisory?.priority&&<div><dt>{t('Priority')}</dt><dd>{t(advisory.priority)}</dd></div>}{advisory?.affected_population&&<div><dt>{t('Reported affected population')}</dt><dd>{advisory.affected_population.count} {advisory.affected_population.unit_as_reported}</dd></div>}{advisory?.duration_as_reported&&<div><dt>{t('Reported duration')}</dt><dd>{advisory.duration_as_reported}</dd></div>}</dl><p>{t('Extracted details are suggestions. Confirm or correct them before submission.')}</p><div className="actions"><button type="button" disabled={busy} onClick={()=>{Answer(fields.locality_reference);Stage('place')}}>{t('Edit locality')}</button><button type="button" disabled={busy} onClick={()=>Stage('category')}>{t('Change category')}</button><button type="button" disabled={busy} onClick={()=>{Answer(name);Stage('name')}}>{t('Edit name')}</button></div></section>}
  {stage==='review'&&<div className="conversation-actions"><button type="button" disabled={busy} onClick={()=>void confirm()}>{t('Yes, submit my complaint')}</button><button type="button" className="civic-outline" disabled={busy} onClick={()=>{Stage('issue');Answer(fields.description)}}>{t('Change my answers')}</button>{saved&&<p>{t('Your draft is saved. You can also recover it from the registration form.')}</p>}</div>}
  {stage==='done'&&<button type="button" onClick={onTrack}>{t('Track your complaint')}</button>}
  <div className="conversation-actions secondary"><button type="button" className="civic-outline" disabled={busy} onClick={reset}>{t('Start new conversation')}</button><button type="button" className="civic-outline" disabled={busy} onClick={()=>{if(stage==='done'||!fields.description||window.confirm(t('Open the registration form? Unsaved answers will be cleared.')))onForm()}}>{t('Use registration form instead')}</button></div>
 </div>
}
