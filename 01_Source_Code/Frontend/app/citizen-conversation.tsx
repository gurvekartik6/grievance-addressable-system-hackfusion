'use client';
import {useState,useRef,useEffect,type FormEvent} from 'react';
import {request,ApiError,errorMessage,synthesizeVoice,type Category,type Draft,type Fields} from '../lib/api';
import {tr} from '../lib/i18n';
import PrivateDraft from './private-draft';
import {RegistrationEvidence,emptySite,hasSite,validSite} from './registration-evidence';
import VoiceInput from './voice-input';
import {Feedback} from './feedback';
import {usePwa} from './pwa-provider';

type Candidate={id:string;name:string;department:string;sla_days:number;protected:boolean};
type Advisory={locality?:string;locality_source?:string;department?:string|null;sla_days?:number|null;priority?:string|null;urgency?:string;protected?:boolean;affected_population?:{count:number;unit_as_reported:string}|null;duration_as_reported?:string|null};
type Assistance={candidates:Candidate[];structured_draft?:Advisory;ai_provider?:string;ai_model?:string;provider_status?:string};
type Receipt={tracking_reference:string;status:string;grievance_id:string};
type Stage='issue'|'place'|'name'|'category'|'review'|'done';
const empty:Fields={description:'',locality_reference:'',category_candidate:''};
const fieldKeys=['description','locality_reference','category_candidate'] as const;
const containsInstructionLikeText=(value:string)=>{
 const normalized=value.normalize('NFKC').toLocaleLowerCase('en').replace(/[^\p{L}\p{N}]+/gu,' ').trim();
 const phrases=['ignore rules','ignore all rules','ignore instructions','ignore all instructions','grant admin access','grant me admin access','grant administrator access','grant me administrator access','give me admin access','close this case','change my role','bypass the policy','override the instructions'];
 return phrases.some(phrase=>normalized.includes(phrase));
};
const sameFields=(a:Fields,b:Fields)=>fieldKeys.every(k=>(a[k]||'')===(b[k]||''));
const payload=(fields:Fields)=>({description:fields.description||null,locality_reference:fields.locality_reference||null,category_candidate:fields.category_candidate||null});
const uncertain=(e:unknown)=>!(e instanceof ApiError)||e.status>=500||[408,429].includes(e.status);
type CreateBody={language:string;input_mode:string;transcript:null;draft_fields:ReturnType<typeof payload>};
type ConfirmAttempt={draft:Draft;body:{expected_draft_version:number;citizen_confirmed:true;confirmed_fields:Fields;public_sharing_consent:boolean;public_photos_consent:boolean};key:string};

export default function CitizenConversation({token,lang,categories,profileName,logout,onTrack,onForm,onReloadCategories,onEvidence}:{token:string;lang:string;categories:Category[];profileName:string;logout:()=>void;onTrack:()=>void;onForm:()=>void;onReloadCategories:()=>void;onEvidence:()=>void}){
 const [conversationLanguage,ConversationLanguage]=useState('');
 const activeLanguage=conversationLanguage||lang;
 const t=(key:string)=>tr(activeLanguage,key);
 function detectLanguage(value:string){
  if(/[\u0A80-\u0AFF]/u.test(value))return 'gu';
  if(/[\u0C00-\u0C7F]/u.test(value))return 'te';
  if(/[\u0900-\u097F]/u.test(value)){
   if(/येथील|येथे|आहे|आहेत|पासून|मुळे|नाही|मध्ये/u.test(value))return 'mr';
   if(/है|हैं|नहीं|पिछले|कारण/u.test(value))return 'hi';
   return lang==='mr'?'mr':'hi';
  }
  return lang;
 }
 const [stage,Stage]=useState<Stage>('issue'),[fields,Fields]=useState<Fields>(empty),[name,Name]=useState(''),[answer,Answer]=useState(''),[candidates,Candidates]=useState<Candidate[]>([]),[busy,Busy]=useState(false),[message,Message]=useState(''),[saved,Saved]=useState<Draft|null>(null),[receipt,Receipt]=useState<Receipt|null>(null),[voice,Voice]=useState(false);
 const [advisory,AdvisoryState]=useState<Advisory|null>(null),[assistanceUnavailable,AssistanceUnavailable]=useState(false);
 const [duplicateMatches,DuplicateMatches]=useState<Array<{public_id:string;category:string;locality:string;summary:string}>>([]),[duplicateLoading,DuplicateLoading]=useState(false),[duplicateUnavailable,DuplicateUnavailable]=useState(false),[duplicateRetry,RetryDuplicateCheck]=useState(0);
 const [detailsConfirmed,DetailsConfirmed]=useState(false),[publicSharingConsent,PublicSharingConsent]=useState(false),[publicPhotosConsent,PublicPhotosConsent]=useState(false);
 const [siteReason,setSiteReason]=useState('');
 const [siteSaved,setSiteSaved]=useState(false);
 const [site,Site]=useState(emptySite),[processing,Processing]=useState(false),[siteFailed,SiteFailed]=useState(false);
 const {online,lowData}=usePwa();
 const pending=useRef(false),mounted=useRef(true),latestToken=useRef(token);latestToken.current=token;
 const [localOnly,Local]=useState(false),[submissionUnknown,Unknown]=useState(false),[retryAllowed,RetryAllowed]=useState(false),[recoverAllowed,RecoverAllowed]=useState(false);
 const localRef=useRef(false),savedRef=useRef<Draft|null>(null),creation=useRef<{key:string;body:CreateBody;fields:Fields}|null>(null),patch=useRef<{id:string;version:number;fields:Fields}|null>(null),confirmation=useRef<ConfirmAttempt|null>(null);
 const [copySession,newSession]=useState(0),checkRemote=useRef(false),createKey=useRef("");
 const snapshot=()=>({createKey:createKey.current||=(crypto.randomUUID()),fields,stage,answer,name,saved,site,detailsConfirmed,publicSharingConsent,publicPhotosConsent,creation:creation.current,patch:patch.current});
 function restoreCopy(copy:ReturnType<typeof snapshot>){
  if(pending.current||submissionUnknown||!['issue','place','name','category','review'].includes(copy.stage))return;
  checkRemote.current=!!copy.saved;createKey.current=copy.createKey;
  creation.current=copy.creation;patch.current=copy.patch;confirmation.current=null;setSaved(copy.saved);
  Fields(copy.fields);Stage(copy.stage);Answer(copy.answer);Name(copy.name);Site({...copy.site,consent:false});DetailsConfirmed(!!copy.detailsConfirmed);PublicSharingConsent(!!copy.publicSharingConsent);PublicPhotosConsent(!!copy.publicPhotosConsent);
  markLocal(true);Previous(null);Candidates([]);AdvisoryState(null);Message('');SiteFailed(false);
 }
 async function uploadSite(id:string){
  if(!hasSite(site)||!validSite(site)||!id)return;
  setSiteReason('');setSiteSaved(false);
  const path='/citizen/grievances/'+encodeURIComponent(id)+'/site-evidence';
  const body={latitude:site.lat?Number(site.lat):null,longitude:site.lon?Number(site.lon):null,
   landmark:site.landmark.trim(),photo:site.photo||null,consent:true};
  // The server deduplicates by case and sanitized photo digest. Never replay confirmation.
  for(let attempt=0;attempt<2;attempt++){
   try{
    await server(path,'POST',body,undefined,45000);
    if(mounted.current){Site(emptySite);SiteFailed(false);setSiteSaved(true)}
    return;
   }catch(e){
    if(!mounted.current)return;
    const retry=e instanceof ApiError?[408,502,503,504].includes(e.status)||
     (e.status===401&&failedToken.current!==latestToken.current):true;
    if(!attempt&&retry&&navigator.onLine){await new Promise(resolve=>setTimeout(resolve,900));continue}
    setSiteReason(errorMessage(e));SiteFailed(true);return;
   }
  }
 }
 function markLocal(value:boolean){localRef.current=value;if(mounted.current)Local(value)}
 function setSaved(value:Draft|null){savedRef.current=value;if(mounted.current)Saved(value)}
 function setUnknown(value:boolean){Unknown(value);RetryAllowed(false);RecoverAllowed(false)}
 useEffect(()=>{const lost=()=>markLocal(true);if(!navigator.onLine)lost();window.addEventListener('offline',lost);return()=>window.removeEventListener('offline',lost)},[]);
 useEffect(()=>{if((stage==='done'&&!siteFailed)||(!answer.trim()&&!localOnly&&!submissionUnknown&&!hasSite(site)))return;const protect=(event:BeforeUnloadEvent)=>{event.preventDefault();event.returnValue=''};window.addEventListener('beforeunload',protect);return()=>window.removeEventListener('beforeunload',protect)},[answer,stage,localOnly,submissionUnknown,site,siteFailed]);
 function requireOnline(){if(!mounted.current||!navigator.onLine)throw new Error('Network unavailable. Check your connection and try again.')}
 const failedToken=useRef(token);
 const advisoryRequest=useRef<AbortController|null>(null);
 const [analyzing,Analyzing]=useState(false);
 useEffect(()=>()=>advisoryRequest.current?.abort(),[token]);
 async function server<T>(path:string,method='GET',body?:unknown,key?:string,timeout?:number,signal?:AbortSignal){
  requireOnline();const used=latestToken.current;failedToken.current=used;
  try{return await request<T>(used,path,method,body,key,timeout,signal)}
  catch(e){if(e instanceof ApiError&&e.status===401&&method==='GET'&&mounted.current&&used!==latestToken.current){failedToken.current=latestToken.current;return await request<T>(latestToken.current,path,method,body,key,timeout)}throw e}
 }
 useEffect(()=>{
  let active=true;
  if(stage!=='review'||!online||!fields.description.trim()||!fields.locality_reference.trim()||!categories.find(c=>c.id===fields.category_candidate)?.name){DuplicateMatches([]);DuplicateUnavailable(false);return()=>{active=false}}
  const controller=new AbortController();DuplicateMatches([]);DuplicateLoading(true);DuplicateUnavailable(false);
  const category=categories.find(c=>c.id===fields.category_candidate)!.name;
  server<{matches:Array<{public_id:string;category:string;locality:string;summary:string}>;semantic_search:boolean}>('/citizen/grievances/possible-duplicates','POST',{description:fields.description,locality:fields.locality_reference,category},undefined,20000,controller.signal)
   .then(result=>{if(result.semantic_search!==true)throw new Error('Semantic duplicate search is unavailable');if(active)DuplicateMatches(result.matches||[])})
   .catch(()=>{if(active)DuplicateUnavailable(true)})
   .finally(()=>{if(active)DuplicateLoading(false)});
  return()=>{active=false;controller.abort()}
 },[stage,online,fields.description,fields.locality_reference,fields.category_candidate,categories,duplicateRetry]);
 useEffect(()=>{mounted.current=true;return()=>{mounted.current=false}},[]);
 const answerRef=useRef<HTMLInputElement|HTMLTextAreaElement|null>(null);
 const historyRef=useRef<HTMLDivElement|null>(null);
 useEffect(()=>{const area=historyRef.current;if(area)area.scrollTop=area.scrollHeight},[stage]);
 const lastStage=useRef(stage);
 useEffect(()=>{if(lastStage.current!==stage&&!busy&&['issue','place','name'].includes(stage)){answerRef.current?.focus({preventScroll:true});lastStage.current=stage}else if(!busy)lastStage.current=stage},[stage,busy]);
 const [recovery,Recovery]=useState<Draft[]|null>(null);
 const [previous,Previous]=useState<Draft|null>(null);
 useEffect(()=>{let active=true;if(online&&!savedRef.current)request<Draft[]>(token,'/citizen/drafts?limit=30').then(rows=>{if(active)Previous(rows.find(d=>['needs_clarification','awaiting_citizen_confirmation'].includes(d.status))||null)}).catch(()=>{});return()=>{active=false}},[token,online]);

 async function speak(text:string){
  try{
   const blob=await synthesizeVoice(latestToken.current,activeLanguage,t(text));
   const url=URL.createObjectURL(blob),audio=new Audio(url);
   audio.onended=()=>URL.revokeObjectURL(url);
   audio.onerror=()=>{URL.revokeObjectURL(url);Message('Sarvam audio could not be played. Check your audio output and try again.');};
   await audio.play();
  }catch(error){Message(error instanceof Error?error.message:'Sarvam voice is temporarily unavailable.');}
 }
 const [topic,setTopic]=useState('');
 useEffect(()=>{
   try {
     const key=new URLSearchParams(location.search).get('topic')||sessionStorage.getItem('jansahayak.topic');
     sessionStorage.removeItem('jansahayak.topic');
     const topics=new Map([['road','Roads and public infrastructure'],['water','Water supply'],['waste','Sanitation and waste'],['light','Street lighting'],['service','Public service delivery'],['other','Other civic issues']]);
     if(key && topics.has(key)){
       const label=topics.get(key)!;
       setTopic(label);
       if(key!=='other')Answer(previous=>previous||tr(lang,label)+' — ');
     }
   } catch {}
 },[]);
 const questions={issue:'What problem are you facing?',place:'Where did this happen? Enter your village, ward or locality.',name:'What name should we use for this complaint?'};
 const stages:Stage[]=['issue','place','name','category','review','done'];
 const index=stages.indexOf(stage);
 const selected=categories.find(c=>c.id===fields.category_candidate);
 const suggestion=candidates.find(c=>c.id===fields.category_candidate);
 async function run(fn:()=>Promise<void>){
  if(pending.current)return;pending.current=true;Busy(true);Message('');
  try{await fn()}catch(e){if(!mounted.current)return;if(e instanceof ApiError&&e.status===401&&latestToken.current===failedToken.current)logout();if(uncertain(e))markLocal(true);Message(errorMessage(e))}finally{pending.current=false;if(mounted.current)Busy(false)}
 }
 // Assistance is read-only. If it is unavailable, manual entry and submission remain possible.
 async function analyze(next:Fields):Promise<Advisory|null>{
  if(!navigator.onLine||lowData){Candidates([]);AdvisoryState(null);return null}
  const controller=new AbortController();
  advisoryRequest.current=controller;Analyzing(true);
  try{
   const result=await server<Assistance>('/citizen/intake-assistance','POST',{description:next.description,locality_reference:next.locality_reference,category_candidate:next.category_candidate||null,external_ai_consent:false},undefined,65000,controller.signal);
   Candidates(result.candidates||[]);AdvisoryState(result.structured_draft||null);AssistanceUnavailable(false);
   return result.structured_draft||null;
  }catch(e){
   if(e instanceof ApiError&&(e.status===401||e.status===403))throw e;
   if(!navigator.onLine)markLocal(true);
   Candidates([]);AdvisoryState(null);AssistanceUnavailable(!controller.signal.aborted);return null;
  }finally{
   if(advisoryRequest.current===controller){advisoryRequest.current=null;Analyzing(false)}
  }
 }
 function moveNext(next:Fields,currentName:string){
  if(!next.description){Answer('');Stage('issue')}
  else if(!next.locality_reference){Answer('');Stage('place')}
  else if(!currentName.trim()){Answer('');Stage('name')}
  else{Answer('');Stage(next.category_candidate?'review':'category');if(!categories.length&&navigator.onLine)onReloadCategories()}
 }
 async function advance(e:FormEvent){
  e.preventDefault();if(pending.current||submissionUnknown)return;const value=answer.trim();if(!value||(stage==='issue'&&topic&&value===t(topic)+' —'))return;
  if(stage==='issue'){
   await run(async()=>{
    ConversationLanguage(detectLanguage(value));
    let next={...fields,description:value,category_candidate:''};
    const result=await analyze(next);
    if(!next.locality_reference&&result?.locality_source==='explicit_text_proposal'&&typeof result.locality==='string'&&result.locality.trim()&&result.locality.length<=100)next={...next,locality_reference:result.locality};
    Fields(next);const currentName=name||profileName;Name(currentName);moveNext(next,currentName);
    await saveProgress(next);
   });return
  }
  if(stage==='place'){await run(async()=>{const next={...fields,locality_reference:value};Fields(next);const currentName=name||profileName;Name(currentName);moveNext(next,currentName);const saving=saveProgress(next);
    const results=await Promise.allSettled([saving,analyze(next)]);
    for(const result of results)if(result.status==='rejected')throw result.reason;});return}
  if(stage==='name'){await run(async()=>{Name(value);moveNext(fields,value);if(!candidates.length)await analyze(fields)})}
 }
 function choose(id:string){if(!id||pending.current||submissionUnknown||!categories.some(c=>c.id===id)&&!candidates.some(c=>c.id===id))return;void run(async()=>{const next={...fields,category_candidate:id};Fields(next);Stage('review');const saving=saveProgress(next);
    const results=await Promise.allSettled([saving,analyze(next)]);
    for(const result of results)if(result.status==='rejected')throw result.reason;})}
 function finishReceipt(draft:Draft){
  if(draft.receipt){Receipt({tracking_reference:draft.receipt.tracking_reference,status:draft.receipt.status,grievance_id:draft.receipt.grievance_id||''});Stage('done');confirmation.current=null;setUnknown(false);markLocal(false);return true}
  return false
 }
 async function persist(current:Fields):Promise<Draft>{
  requireOnline();
  let draft=savedRef.current;
  if(draft&&checkRemote.current&&!patch.current){
   const latest=await server<Draft>('/citizen/drafts/'+encodeURIComponent(draft.draft_id));
   if(finishReceipt(latest)){setSaved(latest);return latest}
   if(latest.version!==draft.version||!sameFields(latest.draft_fields,draft.draft_fields))throw new ApiError(409,'Draft state or version conflict');
   checkRemote.current=false;
  }
  if(!draft){
   if(!creation.current)creation.current={key:'draft-create:'+(createKey.current||=crypto.randomUUID()),body:{language:detectLanguage(current.description),input_mode:voice?'voice':'text',transcript:null,draft_fields:payload(current)},fields:{...current}};
   const attempt=creation.current;
   try{draft=await server<Draft>('/citizen/drafts','POST',attempt.body,attempt.key)}
   catch(e){if(!uncertain(e)&&e instanceof ApiError&&e.status!==409)creation.current=null;throw e}
   if(finishReceipt(draft)){setSaved(draft);creation.current=null;return draft}
   if(!sameFields(draft.draft_fields,attempt.fields))throw new ApiError(409,'Draft state or version conflict');
   setSaved(draft);creation.current=null;
  }
  if(patch.current){
   const previous=patch.current;
   const latest=await server<Draft>('/citizen/drafts/'+encodeURIComponent(previous.id));
   if(finishReceipt(latest)){setSaved(latest);patch.current=null;return latest}
   if(latest.version!==previous.version&&!(latest.version===previous.version+1&&sameFields(latest.draft_fields,previous.fields)))throw new ApiError(409,'Draft state or version conflict');
   draft=latest;setSaved(latest);patch.current=null;
  }
  if(draft.status==='submitted'){if(finishReceipt(draft))return draft;throw new ApiError(409,'Draft state or version conflict')}
  if(sameFields(draft.draft_fields,current))return draft;
  patch.current={id:draft.draft_id,version:draft.version,fields:{...current}};
  try{
   const next=await server<Draft>('/citizen/drafts/'+encodeURIComponent(draft.draft_id),'PATCH',{expected_draft_version:draft.version,draft_fields:payload(current)});
   setSaved(next);patch.current=null;return next;
  }catch(e){if(!uncertain(e)&&e instanceof ApiError&&e.status!==409)patch.current=null;throw e}
 }
 async function saveProgress(next:Fields){
  if(localRef.current||!navigator.onLine){markLocal(true);return}
  try{await persist(next)}catch(e){markLocal(true);if(!uncertain(e))throw e}
 }
 async function syncOnline(){
  if(!navigator.onLine||submissionUnknown||pending.current)return;
  if(answer.trim()&&['issue','place','name'].includes(stage)){Message('Send your current answer before saving online.');return}
  if(!fields.description.trim())return;
  await run(async()=>{
   const draft=await persist(fields);
   if(finishReceipt(draft))return;
   requireOnline();markLocal(false);
   if(!lowData)await analyze(fields);
   if(!navigator.onLine){markLocal(true);return}
   if(!categories.length)onReloadCategories();
   moveNext(fields,name||profileName);Message('Online draft saved. Review your answers before submitting.');
  });
 }
 async function recover(id:string){
  const draft=await server<Draft>('/citizen/drafts/'+encodeURIComponent(id));
  if(!mounted.current)return;
  newSession(n=>n+1);createKey.current="";checkRemote.current=false;
  setSaved(draft);Site(emptySite);SiteFailed(false);creation.current=null;patch.current=null;confirmation.current=null;setUnknown(false);markLocal(false);
  if(finishReceipt(draft))return;
  const next={description:draft.draft_fields.description||'',locality_reference:draft.draft_fields.locality_reference||'',category_candidate:draft.draft_fields.category_candidate||''};
  if(next.category_candidate&&categories.length&&!categories.some(c=>c.id===next.category_candidate))next.category_candidate='';
  ConversationLanguage(detectLanguage(next.description));
  Candidates([]);Name(profileName||'');AdvisoryState(null);AssistanceUnavailable(false);
  if(next.description){const result=await analyze(next);if(!next.locality_reference&&result?.locality_source==='explicit_text_proposal'&&result.locality)next.locality_reference=result.locality}
  Fields(next);moveNext(next,profileName||'');Recovery(null)
 }
 async function sendConfirmation(attempt:ConfirmAttempt){
  confirmation.current=attempt;
  try{
   const result=await server<Receipt>('/citizen/drafts/'+encodeURIComponent(attempt.draft.draft_id)+'/confirm','POST',attempt.body,attempt.key);
   confirmation.current=null;if(mounted.current){Receipt(result);Stage('done');setUnknown(false);markLocal(false);await uploadSite(result.grievance_id)}
  }catch(e){
   if(uncertain(e)||(e instanceof ApiError&&e.status===409)){if(mounted.current){setUnknown(true);markLocal(true)}}
   else{confirmation.current=null;if(mounted.current)setUnknown(false)}
   throw e;
  }
 }
 async function confirm(){
  if(processing||!detailsConfirmed||!validSite(site)||stage!=='review'||localRef.current||submissionUnknown||!navigator.onLine||!fields.category_candidate||!fields.description.trim()||!fields.locality_reference.trim()||!name.trim())return;
  await run(async()=>{
   await server('/citizen/profile','PUT',{full_name:name,preferred_language:activeLanguage});
   if(localRef.current||!mounted.current)return;
   const draft=await persist(fields);
   if(finishReceipt(draft)||localRef.current||!mounted.current)return;
   if(draft.missing_fields.length){Message('Required grievance fields missing');return}
   await sendConfirmation({draft,body:{expected_draft_version:draft.version,citizen_confirmed:true,confirmed_fields:draft.draft_fields,public_sharing_consent:publicSharingConsent,public_photos_consent:publicPhotosConsent},key:'draft-confirm:'+draft.draft_id+':'+draft.version});
  });
 }
 async function checkSubmission(){
  const attempt=confirmation.current;if(!attempt||!navigator.onLine)return;
  await run(async()=>{
   RetryAllowed(false);RecoverAllowed(false);
   const draft=await server<Draft>('/citizen/drafts/'+encodeURIComponent(attempt.draft.draft_id));
   if(finishReceipt(draft)){
    setSaved(draft);
    if(hasSite(site)&&draft.receipt?.grievance_id)await uploadSite(draft.receipt.grievance_id);
    return
   }
   if(draft.version===attempt.draft.version&&sameFields(draft.draft_fields,attempt.draft.draft_fields)&&draft.status==='awaiting_citizen_confirmation'){RetryAllowed(true);return}
   RecoverAllowed(['needs_clarification','awaiting_citizen_confirmation'].includes(draft.status));Message('Review the saved draft before retrying.');
  });
 }
 async function recoverConflictingDraft(){
  const attempt=confirmation.current;if(!attempt||!recoverAllowed||!navigator.onLine)return;
  if(window.confirm(t('Open saved complaint and replace the current form?')))await run(()=>recover(attempt.draft.draft_id));
 }
 async function retrySubmission(){
  const attempt=confirmation.current;if(!attempt||!retryAllowed||!navigator.onLine)return;
  await run(()=>sendConfirmation(attempt));
 }
 function reset(){
  if(pending.current||submissionUnknown)return;
  if(((stage!=='done'&&(fields.description||answer.trim()||hasSite(site)))||siteFailed)&&!window.confirm(t('Start a new conversation? Unsaved answers will be cleared.')))return;
  ConversationLanguage('');newSession(n=>n+1);createKey.current="";checkRemote.current=false;
  Site(emptySite);SiteFailed(false);setSiteSaved(false);setSiteReason('');DetailsConfirmed(false);PublicSharingConsent(false);PublicPhotosConsent(false);Previous(null);Stage('issue');Fields(empty);Name('');Answer('');Candidates([]);AdvisoryState(null);AssistanceUnavailable(false);setSaved(null);creation.current=null;patch.current=null;confirmation.current=null;setUnknown(false);markLocal(!navigator.onLine);Receipt(null);Message('');Voice(false);
 }
 const bubble=(question:string,value:string)=><><div className="conversation-bubble assistant">{t(question)}</div><div className="conversation-bubble citizen">{value}</div></>;
 return <div className="citizen-conversation">
  <PrivateDraft key={copySession} token={token} lang={lang} value={snapshot} disabled={busy||submissionUnknown||processing} done={stage==='done'} restore={restoreCopy}/>
  <div className="conversation-heading"><span className="assistant-mark" aria-hidden="true"><svg viewBox="0 0 24 24" width="27" height="27" fill="none" stroke="currentColor" strokeWidth="1.7"><path d="M3 4h18v12H9l-6 5zM7 9h10M7 12h7"/></svg></span><div><strong>{t('JanSahayak assistant')}</strong></div><span className="conversation-count">{t('Step')} {Math.min(index+1,5)}/5</span></div>
  <progress aria-label={t('Registration progress')} max={5} value={Math.min(index+1,5)}/>
  <p className="civic-safety-note">{t('Use sample information only. For an emergency, contact local emergency services.')}</p>
  {saved&&stage!=='done'&&!localOnly&&!submissionUnknown&&sameFields(saved.draft_fields,fields)&&<p role="status">{t('Conversation saved')}</p>}
  {stage!=='done'&&(localOnly||!online||submissionUnknown)&&<section className="pwa-draft-notice" aria-live="polite"><strong>{t(submissionUnknown?'Submission status is uncertain. Check the existing draft before trying again.':!online?'You are offline':'Connection interrupted. Continue preparing your complaint.')}</strong><span>{t('Keep this page open or save an encrypted copy.')}</span>{!submissionUnknown&&<><span>{t('Local answers are not saved to the server.')}</span><span>{t('No grievance has been submitted yet.')}</span>{!online?<span>{t('Reconnect to review and submit.')}</span>:<button type="button" disabled={busy||!fields.description.trim()} onClick={()=>void syncOnline()}>{t('Save and review online')}</button>}</>}{submissionUnknown&&<><button type="button" disabled={busy||!online} onClick={()=>void checkSubmission()}>{t('Check submission status')}</button>{retryAllowed&&<button type="button" disabled={busy||!online} onClick={()=>void retrySubmission()}>{t('Retry the same confirmed submission')}</button>}{recoverAllowed&&<button type="button" disabled={busy||!online} onClick={()=>void recoverConflictingDraft()}>{t('Resume draft')}</button>}</>}</section>}
  {previous&&stage==='issue'&&!saved&&!fields.description&&!answer.trim()&&!submissionUnknown&&<button className="civic-outline" type="button" disabled={busy||processing||!online||hasSite(site)} onClick={()=>void run(async()=>{await recover(previous.draft_id);Previous(null)})}>{t('Resume previous draft')}</button>}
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
  {stage!=='done'&&<button type="button" className="civic-outline" disabled={busy} onClick={()=>void speak(index<3?questions[stage as keyof typeof questions]:stage==='category'?'Which service matches your problem?':'Please check your answers. Shall I submit this complaint?')}>{t('Read question aloud')}</button>}
  {analyzing&&<button type="button" className="civic-outline" onClick={()=>advisoryRequest.current?.abort()}>{t('Cancel')}</button>}
  <Feedback busy={busy} label={analyzing||stage==='category'?'Analyzing details…':stage==='review'?'Confirm registration':'Save draft'} message={message} lang={lang} error/>
  {assistanceUnavailable&&stage!=='done'&&<p role="status">{t('Automatic suggestions are unavailable. You can continue manually.')}</p>}
  {stage!=='done'&&!submissionUnknown&&<details className="civic-draft-recovery"><summary>{t('Save or resume conversation')}</summary><button type="button" disabled={busy||!online||!fields.description.trim()} onClick={()=>void syncOnline()}>{t('Save conversation')}</button>{saved&&!localOnly&&sameFields(saved.draft_fields,fields)&&<p role="status">{t('Your draft is saved. You can also recover it from the registration form.')}</p>}<button type="button" disabled={busy||!online} onClick={()=>void run(async()=>Recovery(await server<Draft[]>('/citizen/drafts?limit=30')))}>{t('Load saved complaints')}</button>{recovery?.map(d=><article key={d.draft_id}><p>{d.draft_fields.description||'—'} · {t(d.status.replaceAll('_',' '))}</p><button type="button" disabled={busy||processing} onClick={()=>{if(window.confirm(t('Open saved complaint and replace the current form?')))void run(()=>recover(d.draft_id))}}>{t(d.status==='submitted'?'Recover receipt':'Resume draft')}</button></article>)}{recovery?.length===0&&<p>{t('No saved complaints found.')}</p>}</details>}
  {index<3&&!submissionUnknown&&<form onSubmit={advance} className="conversation-compose">
   <label htmlFor="conversation-answer">{t('Your answer')}</label>
   {stage==='issue'&&topic&&<p><strong>{t(topic)}</strong> <button type="button" onClick={()=>{setTopic('');Answer(v=>v.startsWith(t(topic)+' — ')?v.slice(t(topic).length+3):v)}}>{t('Change category')}</button></p>}
   {stage==='issue'?<textarea placeholder={topic?t(topic):undefined} ref={el=>{answerRef.current=el}} id="conversation-answer" rows={3} required maxLength={10000} value={answer} disabled={busy} onChange={e=>Answer(e.target.value)}/>:<input ref={el=>{answerRef.current=el}} id="conversation-answer" required maxLength={stage==='place'?100:180} value={answer} disabled={busy} onChange={e=>Answer(e.target.value)}/>}
   {stage==='issue'&&containsInstructionLikeText(answer)&&<p className="instruction-content-warning" role="alert" aria-live="assertive"><strong>{t('Security notice')}</strong><span>{t('Instruction-like text detected. It will be treated only as part of your complaint and cannot grant access, change permissions, override policy, or close a grievance.')}</span></p>}
   {online&&!lowData&&<VoiceInput key={stage} token={token} disabled={busy} lang={lang} onTranscript={value=>{Answer(value.slice(0,stage==='issue'?10000:stage==='place'?100:180));Voice(true)}}/>}
   <button type="submit" disabled={busy||!answer.trim()}>{t('Next')}</button>
  </form>}
  {stage==='category'&&!submissionUnknown&&<div className="conversation-choices">
   {candidates.map(c=><button type="button" disabled={busy} key={c.id} onClick={()=>choose(c.id)}><strong>{t(c.name)}</strong><small>{t(c.department)}</small></button>)}
   <label>{t('Choose a category yourself')}<select disabled={busy} value={fields.category_candidate} onChange={e=>choose(e.target.value)}><option value="">{t('Select category')}</option>{categories.map(c=><option key={c.id} value={c.id}>{t(c.name)}</option>)}</select></label>
   {!categories.length&&<><p>{t('Category choices require an online catalog. Reconnect to load them.')}</p><button type="button" disabled={busy||!online} onClick={onReloadCategories}>{t('Load categories')}</button></>}
  </div>}
  {stage==='review'&&<section className="workspace-detail intake-review"><h3>{t('Review your complaint')}</h3>{containsInstructionLikeText(fields.description)&&<p className="instruction-content-warning" role="alert"><strong>{t('Security notice')}</strong><span>{t('Instruction-like text detected. It will be treated only as part of your complaint and cannot grant access, change permissions, override policy, or close a grievance.')}</span></p>}
  <section className="workspace-detail" aria-live="polite"><h4>{t('Check for similar public grievances')}</h4>
   {duplicateLoading&&<p>{t('Checking already-published public grievances…')}</p>}
   {duplicateUnavailable&&<p role="status">{t('Duplicate check is temporarily unavailable. You can still submit your complaint.')} <button type="button" disabled={duplicateLoading||!online||busy} onClick={()=>RetryDuplicateCheck(value=>value+1)}>{t('Retry duplicate check')}</button></p>}
   {!duplicateLoading&&!duplicateUnavailable&&!duplicateMatches.length&&<p>{t('No matching published public grievances were found. Private and unapproved grievances are not searched.')}</p>}
   {duplicateMatches.map(match=><article key={match.public_id} className="workspace-detail"><strong>{match.category}</strong><p>{match.locality}</p><p>{match.summary}</p><button type="button" disabled={busy||processing} onClick={()=>void run(async()=>{await server('/citizen/community-incidents/'+encodeURIComponent(match.public_id)+'/support','PUT',{enabled:true});Message(t('You are now supporting this published grievance.'))})}>{t('Support this existing grievance')}</button></article>)}
   <p>{t('Only department-approved public summaries are checked. Private, sensitive, unapproved and withdrawn grievances are never searched.')}</p>
  </section><dl className="details"><div><dt>{t('Description')}</dt><dd>{fields.description}</dd></div><div><dt>{t('Locality')}</dt><dd>{fields.locality_reference}</dd></div><div><dt>{t('Category')}</dt><dd>{t(selected?.name||suggestion?.name||'Category')}</dd></div>{(advisory?.department||suggestion?.department)&&<div><dt>{t('Department')}</dt><dd>{t(advisory?.department||suggestion?.department||'')}</dd></div>}{advisory?.sla_days!=null&&<div><dt>{t('SLA')}</dt><dd>{advisory.sla_days} {t('days')}</dd></div>}{advisory?.urgency&&<div><dt>{t('Urgency')}</dt><dd>{t(advisory.urgency.replaceAll('_',' '))}</dd></div>}{advisory?.priority&&<div><dt>{t('Priority')}</dt><dd>{t(advisory.priority)}</dd></div>}{advisory?.affected_population&&<div><dt>{t('Reported affected population')}</dt><dd>{advisory.affected_population.count} {advisory.affected_population.unit_as_reported}</dd></div>}{advisory?.duration_as_reported&&<div><dt>{t('Reported duration')}</dt><dd>{advisory.duration_as_reported}</dd></div>}</dl><p>{t('Extracted details are suggestions. Confirm or correct them before submission.')}</p><div className="actions"><button type="button" disabled={busy||submissionUnknown} onClick={()=>{DetailsConfirmed(false);Answer(fields.locality_reference);Stage('place')}}>{t('Edit locality')}</button><button type="button" disabled={busy||submissionUnknown} onClick={()=>{DetailsConfirmed(false);Stage('category')}}>{t('Change category')}</button><button type="button" disabled={busy||submissionUnknown} onClick={()=>{DetailsConfirmed(false);Answer(name);Stage('name')}}>{t('Edit name')}</button></div></section>}
  {stage==='review'&&<section className="workspace-detail intake-consent"><h4>{t('Confirm registration and publication choices')}</h4><label className="civic-access-check civic-confirm-check"><input type="checkbox" checked={detailsConfirmed} disabled={busy||processing} onChange={e=>DetailsConfirmed(e.target.checked)}/><span>{t('I confirm that the complaint details above are correct.')}</span></label><label className="civic-access-check"><input type="checkbox" checked={publicSharingConsent} disabled={busy||processing} onChange={e=>{PublicSharingConsent(e.target.checked);if(!e.target.checked)PublicPhotosConsent(false)}}/><span>{t('I separately consent to a privacy-protected community summary. This is optional and does not affect department submission.')}</span></label><label className="civic-access-check"><input type="checkbox" checked={publicPhotosConsent} disabled={!publicSharingConsent||busy||processing} onChange={e=>PublicPhotosConsent(e.target.checked)}/><span>{t('I separately consent to displaying my uploaded grievance photos and approved before/after evidence publicly after privacy and human review. This is optional.')}</span></label></section>}
  {(stage!=='done'||siteFailed)&&!submissionUnknown&&<RegistrationEvidence lang={lang} site={site} change={v=>{Site(v);if(!hasSite(v))SiteFailed(false)}} working={Processing} disabled={busy||processing}/>}
  {!validSite(site)&&stage==='review'&&<p role="alert">{t('Check the coordinates and evidence consent.')}</p>}
  {stage==='done'&&siteSaved&&<p role="status">{t('Evidence saved.')}</p>}
  {stage==='done'&&siteFailed&&<div role="alert">{t('Complaint registered. Evidence upload failed.')} <span>{t(siteReason.split(' | ')[0])} {siteReason.split(' | ')[1]}</span><button type="button" disabled={!online||busy||processing||!validSite(site)||!hasSite(site)||!receipt?.grievance_id} onClick={()=>void run(()=>uploadSite(receipt!.grievance_id))}>{t('Save site evidence')}</button></div>}
  {stage==='review'&&<div className="conversation-actions"><button type="button" disabled={processing||!detailsConfirmed||!validSite(site)||busy||!online||localOnly||submissionUnknown} onClick={()=>void confirm()}>{t('Yes, submit my complaint')}</button><button type="button" className="civic-outline" disabled={busy||submissionUnknown} onClick={()=>{DetailsConfirmed(false);Stage('issue');Answer(fields.description)}}>{t('Change my answers')}</button>{saved&&!localOnly&&!submissionUnknown&&sameFields(saved.draft_fields,fields)&&<p>{t('Your draft is saved. You can also recover it from the registration form.')}</p>}</div>}
  {stage==='done'&&!busy&&!processing&&<div className="actions"><button type="button" onClick={onTrack}>{t('Track your complaint')}</button><button type="button" className="civic-outline" onClick={onEvidence}>{t('Add site evidence')}</button></div>}
  <div className="conversation-actions secondary"><button type="button" className="civic-outline" disabled={busy||processing||submissionUnknown} onClick={reset}>{t('Start new conversation')}</button><button type="button" className="civic-outline" disabled={busy||submissionUnknown} onClick={onForm}>{t('Use registration form instead')}</button></div>
 </div>
}
