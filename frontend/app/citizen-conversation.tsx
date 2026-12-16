'use client';
import {useState,useRef,type FormEvent} from 'react';
import {request,ApiError,errorMessage,type Category,type Draft,type Fields} from '../lib/api';
import {tr} from '../lib/i18n';
import VoiceInput from './voice-input';
import {Feedback} from './feedback';

type Candidate={id:string;name:string;department:string;sla_days:number;protected:boolean};
type Receipt={tracking_reference:string;status:string;grievance_id:string};
type Stage='issue'|'place'|'name'|'category'|'review'|'done';
const empty:Fields={description:'',locality_reference:'',category_candidate:''};

export default function CitizenConversation({token,lang,categories,profileName,logout,onTrack,onForm,onReloadCategories}:{token:string;lang:string;categories:Category[];profileName:string;logout:()=>void;onTrack:()=>void;onForm:()=>void;onReloadCategories:()=>void}){
 const t=(key:string)=>tr(lang,key);
 const [stage,Stage]=useState<Stage>('issue'),[fields,Fields]=useState<Fields>(empty),[name,Name]=useState(''),[answer,Answer]=useState(''),[candidates,Candidates]=useState<Candidate[]>([]),[busy,Busy]=useState(false),[message,Message]=useState(''),[saved,Saved]=useState<Draft|null>(null),[receipt,Receipt]=useState<Receipt|null>(null),[voice,Voice]=useState(false);
 const pending=useRef(false);
 const questions={issue:'What problem are you facing?',place:'Where did this happen? Enter your village, ward or locality.',name:'What name should we use for this complaint?'};
 const stages:Stage[]=['issue','place','name','category','review','done'];
 const index=stages.indexOf(stage);
 const selected=categories.find(c=>c.id===fields.category_candidate);
 const suggestion=candidates.find(c=>c.id===fields.category_candidate);
 async function run(fn:()=>Promise<void>){
  if(pending.current)return;pending.current=true;Busy(true);Message('');
  try{await fn()}catch(e){if(e instanceof ApiError&&e.status===401)logout();Message(errorMessage(e))}finally{pending.current=false;Busy(false)}
 }
 async function advance(e:FormEvent){
  e.preventDefault();if(pending.current)return;const value=answer.trim();if(!value)return;
  if(stage==='issue'){Fields(old=>({...old,description:value}));Answer('');Stage('place');return}
  if(stage==='place'){Fields(old=>({...old,locality_reference:value}));Answer(profileName||'');Stage('name');return}
  if(stage==='name'){Name(value);Answer('');Stage('category');await run(async()=>{const result=await request<{candidates:Candidate[]}>(token,'/citizen/intake-assistance','POST',{description:fields.description,locality_reference:fields.locality_reference,category_candidate:null});Candidates(result.candidates||[])});}
 }
 function choose(id:string){if(!id||pending.current)return;Fields(old=>({...old,category_candidate:id}));Message('');Stage('review')}
 async function confirm(){
  if(stage!=='review'||!fields.category_candidate||!fields.description.trim()||!fields.locality_reference.trim()||!name.trim())return;
  await run(async()=>{
   let draft=saved;
   if(!draft){
    await request(token,'/citizen/profile','PUT',{full_name:name,preferred_language:lang});
    draft=await request<Draft>(token,'/citizen/drafts','POST',{language:lang,input_mode:voice?'voice':'text',transcript:null,draft_fields:fields});
    Saved(draft);
   }
   if(draft.missing_fields.length){Message('Required grievance fields missing');return}
   const result=await request<Receipt>(token,'/citizen/drafts/'+encodeURIComponent(draft.draft_id)+'/confirm','POST',{expected_draft_version:draft.version,citizen_confirmed:true,confirmed_fields:draft.draft_fields},'draft-confirm:'+draft.draft_id+':'+draft.version);
   Receipt(result);Stage('done');
  });
 }
 function reset(){
  if(pending.current)return;
  if(stage!=='done'&&fields.description&&!window.confirm(t('Start a new conversation? Unsaved answers will be cleared.')))return;
  Stage('issue');Fields(empty);Name('');Answer('');Candidates([]);Saved(null);Receipt(null);Message('');Voice(false);
 }
 const bubble=(question:string,value:string)=><><div className="conversation-bubble assistant">{t(question)}</div><div className="conversation-bubble citizen">{value}</div></>;
 return <div className="citizen-conversation">
  <div className="conversation-heading"><div><strong>{t('JanSahayak assistant')}</strong><p>{t('Tell me about your problem. I will guide you one step at a time.')}</p></div><span className="conversation-count">{t('Step')} {Math.min(index+1,5)}/5</span></div>
  <progress aria-label={t('Registration progress')} max={5} value={Math.min(index+1,5)}/>
  <p className="civic-safety-note">{t('Use sample information only. For an emergency, contact local emergency services.')}</p>
  <div className="conversation-messages" role="log" aria-live="polite">
   {index>0&&bubble(questions.issue,fields.description)}
   {index>1&&bubble(questions.place,fields.locality_reference)}
   {index>2&&bubble(questions.name,name)}
   {index>3&&bubble('Which service matches your problem?',t(selected?.name||suggestion?.name||'Category'))}
   {index<3&&<div className="conversation-bubble assistant">{t(questions[stage as keyof typeof questions])}</div>}
   {stage==='category'&&<div className="conversation-bubble assistant">{t('Which service matches your problem?')}</div>}
   {stage==='review'&&<div className="conversation-bubble assistant">{t('Please check your answers. Shall I submit this complaint?')}</div>}
   {stage==='done'&&<div className="conversation-bubble assistant"><strong>{t('Grievance registered')}</strong><p>{t('Your complaint has been submitted. Keep the tracking reference for future updates.')}</p><strong className="conversation-reference">{receipt?.tracking_reference}</strong></div>}
  </div>
  <Feedback busy={busy} message={message} lang={lang} error/>
  {index<3&&<form onSubmit={advance} className="conversation-compose">
   <label htmlFor="conversation-answer">{t('Your answer')}</label>
   {stage==='issue'?<textarea id="conversation-answer" rows={3} required maxLength={10000} value={answer} disabled={busy} onChange={e=>Answer(e.target.value)}/>:<input id="conversation-answer" required maxLength={stage==='place'?100:180} value={answer} disabled={busy} onChange={e=>Answer(e.target.value)}/>}
   {stage==='issue'&&<VoiceInput lang={lang} onTranscript={value=>{Answer(value);Voice(true)}}/>}
   <button type="submit" disabled={busy||!answer.trim()}>{t('Send answer')}</button>
  </form>}
  {stage==='category'&&<div className="conversation-choices">
   {candidates.map(c=><button type="button" disabled={busy} key={c.id} onClick={()=>choose(c.id)}><strong>{t(c.name)}</strong><small>{t(c.department)}</small></button>)}
   <label>{t('Choose a category yourself')}<select disabled={busy} value={fields.category_candidate} onChange={e=>choose(e.target.value)}><option value="">{t('Select category')}</option>{categories.map(c=><option key={c.id} value={c.id}>{t(c.name)}</option>)}</select></label>
   {!categories.length&&<button type="button" disabled={busy} onClick={onReloadCategories}>{t('Load categories')}</button>}
  </div>}
  {stage==='review'&&<div className="conversation-actions"><button type="button" disabled={busy} onClick={()=>void confirm()}>{t('Yes, submit my complaint')}</button><button type="button" className="civic-outline" disabled={busy||!!saved} onClick={()=>{Stage('issue');Answer(fields.description)}}>{t('Change my answers')}</button>{saved&&<p>{t('Your draft is saved. You can also recover it from the registration form.')}</p>}</div>}
  {stage==='done'&&<button type="button" onClick={onTrack}>{t('Track your complaint')}</button>}
  <div className="conversation-actions secondary"><button type="button" className="civic-outline" disabled={busy} onClick={reset}>{t('Start new conversation')}</button><button type="button" className="civic-outline" disabled={busy} onClick={()=>{if(stage==='done'||!fields.description||window.confirm(t('Open the registration form? Unsaved answers will be cleared.')))onForm()}}>{t('Use registration form instead')}</button></div>
 </div>
}
