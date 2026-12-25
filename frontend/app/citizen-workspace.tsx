'use client';
import {GuidedCall} from './guided-call';
import {vault} from '../public/pwa/vault.js';
import {OfflineTransfer,type DeviceDraft} from './offline-transfer';
import CitizenContact from './citizen-contact';
import {citizenStatus} from './case-presentation';
import CitizenUpdates from './citizen-updates';
import {useState,useEffect,useRef} from 'react';
import {ApiError,ClientInputError,type Draft,type Fields,type Category,type Case} from '../lib/api';
import {tr} from '../lib/i18n';
import {EmptyState,Skeleton} from './service-ui';
import {WorkspaceFrame,useWorkspaceController,Panel,ResultDetails,downloadReceipt,downloadResolution,empty,type WorkspaceProps,type Lifecycle} from './workspace-shared';
import CitizenConversation from './citizen-conversation';
import {usePwa} from './pwa-provider';
import OfflineCitizenCache from './offline-citizen-cache';
import {encryptOfflineValue} from '../lib/offline-crypto';
import {enqueueOfflineOperation,listOfflineOperations} from '../lib/offline-queue';
import {AssistedConsent,CommunityIncidents,SiteEvidence} from './civic-access';
import {RegistrationEvidence,emptySite,hasSite,validSite} from './registration-evidence';
import {SiteLocation} from './site-location';
import VoiceInput from './voice-input';
import {CitizenAssistant,CitizenProgress} from './agent-experience';
import {CaseFacts,CaseHistory} from './case-presentation';
export default function CitizenWorkspace(props:WorkspaceProps){
 const {token,lang,w,logout}=props;
 const {online,lowData}=usePwa();
 useEffect(()=>{const phone=process.env.NEXT_PUBLIC_EXOTEL_NUMBER;try{if(phone&&/^\+[1-9]\d{7,14}$/.test(phone))localStorage.setItem("js-helpline",phone);else localStorage.removeItem("js-helpline")}catch{}},[]);
 const controller=useWorkspaceController(props,'chat');
 const [telephone,Telephone]=useState(false);
 const [publicSharingConsent,PublicSharingConsent]=useState(false);
 const [publicPhotosConsent,PublicPhotosConsent]=useState(false);
 const [registrationEvidence,RegistrationEvidenceState]=useState(emptySite),[evidenceBusy,EvidenceBusy]=useState(false),[evidenceError,EvidenceError]=useState(''),[evidenceSaved,EvidenceSaved]=useState(false);
 const intakeLabels={en:['AI chatbot','Registration form','Telephone registration'],hi:['एआई चैटबॉट','पंजीकरण फॉर्म','फोन से शिकायत दर्ज करें'],mr:['एआय चॅटबॉट','नोंदणी फॉर्म','फोनद्वारे तक्रार नोंदवा'],gu:['એઆઈ ચેટબોટ','નોંધણી ફોર્મ','ફોન દ્વારા ફરિયાદ નોંધાવો'],te:['ఏఐ చాట్‌బాట్','నమోదు ఫారం','ఫోన్ ద్వారా ఫిర్యాదు నమోదు']}[lang];
 const {View,busy,InitialLoaded,api,run,submit,show,matches}=controller;
 const [voiceTranscript,VoiceTranscript]=useState(''),[progressId,ProgressId]=useState('');
 const [name,N]=useState(''),[categories,C]=useState<Category[]>([]),[fields,F]=useState<Fields>(empty),[draft,D]=useState<Draft|null>(null),[confirmed,CF]=useState(false),[receipt,R]=useState<unknown>(null),[savedDrafts,SavedDrafts]=useState<Draft[]|null>(null),[draftOffset,DraftOffset]=useState(0),[cases,setCases]=useState<Case[]>([]),[ref,Ref]=useState('');
 const [referenceMatches,ReferenceMatches]=useState<Case[]>([]),[referenceSearching,ReferenceSearching]=useState(false);
 const referenceSelection=useRef(false);
 const [sync,setSync]=useState(''),[device,setDevice]=useState<DeviceDraft|null>(null);
 function CS(items:Case[]){setCases(items);setSync(new Date().toISOString())}
 async function recover(d:DeviceDraft){
  if(d.photo&&!/^data:image\/(jpeg|png|webp);base64,/.test(d.photo))throw Error();
  const linked=await vault('link:'+d.id);
  const saved=linked?await api<Draft>('/citizen/drafts/'+encodeURIComponent(linked)):null;
  if(saved?.status==='submitted'&&!saved.receipt)throw Error();
  setDevice(d);D(saved);DraftOperationId('');ConfirmationOperationId('');CF(false);R(saved?.receipt||null);VoiceTranscript('');
  const useServer=saved&&(saved.receipt||window.confirm('Resume the online version? Cancel to review your device edits instead.'));
  F(saved&&useServer?saved.draft_fields:{...empty,...saved?.draft_fields,description:d.text,locality_reference:d.place});
 }
 async function attach(){
  const id=(receipt as {grievance_id?:string})?.grievance_id;
  if(!device||!id)throw new ClientInputError('Use Site Evidence with your tracking reference.');
  if(!window.confirm('Share this public site evidence with the department? Do not include private information.'))return false as const;
  await api('/citizen/grievances/'+encodeURIComponent(id)+'/site-evidence','POST',{
   latitude:null,longitude:null,landmark:device.landmark||'',photo:device.photo?.split(',')[1]||null,consent:true
  });
  setDevice(null);
 }
 const [caseOffset,CaseOffset]=useState(0),[timeline,Timeline]=useState<{status:string;at:string}[]>([]),[timelineId,TimelineId]=useState('');
 const [life,Life]=useState<Lifecycle|null>(null),[lifeId,LifeId]=useState(''),[lifeText,LifeText]=useState('');
 const [trackingError,TrackingError]=useState(false);
 const [offlineSession,OfflineSession]=useState<{accountBinding:string;passphrase:string}|null>(null);
 const [draftOperationId,DraftOperationId]=useState('');
 const [confirmationOperationId,ConfirmationOperationId]=useState('');
 const [trackingLoading,TrackingLoading]=useState(false);
 const refreshLock=useRef(false);
 const selected=cases.find(c=>c.grievance_id===lifeId);
 const displayedCases=ref.trim().length>0?referenceMatches:cases;
 const trackingVisible=show('tracking');
 useEffect(()=>{
  if(!trackingVisible||!online||lowData)return;
  let active=true;
  const refresh=async()=>{
   if(!active||refreshLock.current||busy||document.hidden)return;
   refreshLock.current=true;
   try{
    const items=await api<Case[]>('/citizen/grievances?offset='+caseOffset+'&limit=50');
    if(active){CS(items);TrackingError(false)}
   }catch{if(active)TrackingError(true)}
   finally{refreshLock.current=false}
  };
  const timer=setInterval(()=>void refresh(),30000);
  const visible=()=>{if(!document.hidden)void refresh()};
  document.addEventListener('visibilitychange',visible);
  return()=>{active=false;clearInterval(timer);document.removeEventListener('visibilitychange',visible)};
 },[trackingVisible,online,lowData,token,caseOffset,busy]);
 useEffect(()=>{
  if(referenceSelection.current){referenceSelection.current=false;ReferenceSearching(false);return}
  const prefix=ref.trim();
  if(prefix.length<1||!online){ReferenceMatches([]);ReferenceSearching(false);return}
  let active=true;
  const timer=setTimeout(async()=>{
   ReferenceSearching(true);
   try{
    const items=await api<Case[]>('/citizen/grievances?prefix='+encodeURIComponent(prefix)+'&limit=100');
    if(active)ReferenceMatches(items);
   }catch{if(active)ReferenceMatches([])}
   finally{if(active)ReferenceSearching(false)}
  },250);
  return()=>{active=false;clearTimeout(timer)};
 },[ref,online,token]);
 const lifeBase=(id:string)=>'/citizen/grievances/'+encodeURIComponent(id);
 const clearSelection=()=>{ProgressId('');Timeline([]);TimelineId('');Life(null);LifeId('');LifeText('')};
 const loadLife=async(id:string)=>{if(id!==lifeId){Life(null);LifeText('')}LifeId(id);Life(await api<Lifecycle>(lifeBase(id)+'/lifecycle'))};
 const openDetails=async(c:Case)=>{
  TrackingLoading(true);TrackingError(false);
  if(lifeId!==c.grievance_id){Timeline([]);TimelineId('');ProgressId('')}
  try{
   const results=await Promise.allSettled([loadLife(c.grievance_id),api<{status:string;at:string}[]>('/citizen/grievances/'+encodeURIComponent(c.tracking_reference)+'/timeline').then(events=>{Timeline(events);TimelineId(c.grievance_id)})]);
   if(results.some(result=>result.status==='rejected'))TrackingError(true);
  }finally{TrackingLoading(false)}
 };
 const actLife=async(path:string,body:unknown):Promise<false|void>=>{
  if(!window.confirm(tr(lang,'Submit this action?')))return false as const;
  if(!online){
   if(!offlineSession)throw new ClientInputError('Unlock the encrypted offline tracking workspace before queuing this decision.');
   const commandType=path.endsWith('/resolution/accept')?'CITIZEN_ACCEPT_RESOLUTION':path.endsWith('/resolution/dispute')?'CITIZEN_DISPUTE_RESOLUTION':'';
   if(!commandType)throw new ClientInputError('This lifecycle action must be completed online.');
   const operationId=crypto.randomUUID();
   const encryptedPayload=await encryptOfflineValue(body,offlineSession.passphrase);
   await enqueueOfflineOperation({operationId,accountBinding:offlineSession.accountBinding,actorRole:'citizen',
    entityType:'grievance',entityId:lifeId,commandType,payloadVersion:1,
    encryptedPayload,encryptionKeyId:'pbkdf2-aes-gcm-v1',
    baseVersion:life?.version??null,dependsOn:[],createdAtClient:new Date().toISOString(),
    attemptCount:0,nextAttemptAt:Date.now(),syncState:'queued',lastErrorCode:null,serverReceipt:null});
   LifeText('');
   controller.M('Decision securely queued. It is not official until the server acknowledges it after reconnection.');
   return;
  }
  await api(lifeBase(lifeId)+path,'POST',body);Life(null);LifeText('');Timeline([]);TimelineId('');
  CS(await api<Case[]>('/citizen/grievances?offset='+caseOffset+'&limit=50'));await loadLife(lifeId)
 };
 async function loadCategories(){
  const result:Category[]=[];
  for(let offset=0;offset<10000;offset+=100){
   const page=await api<Category[]>('/categories?limit=100&offset='+offset);result.push(...page);
   if(page.length<100)return result;
  }
  throw new ApiError(503);
 }
 useEffect(()=>{if(!online||controller.initialLoaded)return;void run(async()=>{const results=await Promise.allSettled([loadCategories().then(C),api<Case[]>('/citizen/grievances').then(CS),api<{profile:{full_name:string}|null}>('/me').then(me=>N(old=>old||me.profile?.full_name||''))]);const failed=results.find(result=>result.status==='rejected');if(failed?.status==='rejected')throw failed.reason;InitialLoaded(true)},true)},[token,online]);
 useEffect(()=>{let intent=new URLSearchParams(window.location.search).get('view');try{intent=intent||sessionStorage.getItem('jansahayak.citizen-view');sessionStorage.removeItem('jansahayak.citizen-view')}catch{}if(intent==='tracking'||intent==='register'||intent==='chat')View(intent)},[]);
 useEffect(()=>{if(!show('register'))Telephone(false)},[controller.view]);
 const field=(k:keyof Fields,v:string|number|null)=>{F(s=>({...s,[k]:v} as Fields));CF(false)};
 return <WorkspaceFrame controller={controller} props={props} route={0} menus={['chat','tracking','register','community','siteEvidence','assistance','profile','notifications','guide','overview']}>
 <OfflineCitizenCache token={token} lang={lang} online={online} value={{cases,life,lifeId,timeline,timelineId,lifeText,name,categories,fields,voiceTranscript,draft,draftOperationId,confirmationOperationId}} restore={(snapshot)=>{CS(snapshot.cases);Life(snapshot.life);LifeId(snapshot.lifeId||'');Timeline(snapshot.timeline||[]);TimelineId(snapshot.timelineId||'');LifeText(snapshot.lifeText||'');N(snapshot.name||'');C(snapshot.categories||[]);F(snapshot.fields||empty);VoiceTranscript(snapshot.voiceTranscript||'');D(snapshot.draft||null);DraftOperationId(snapshot.draftOperationId||'');ConfirmationOperationId(snapshot.confirmationOperationId||'');}} onUnlock={OfflineSession} onSynced={(context)=>void run(async()=>{
 CS(await api<Case[]>('/citizen/grievances?offset='+caseOffset+'&limit=50'));
 const acknowledged=await listOfflineOperations(context.accountBinding,['acknowledged']);
 const created=acknowledged.find(item=>item.operationId===draftOperationId&&item.serverReceipt);
 if(created?.serverReceipt){
  const result=JSON.parse(created.serverReceipt) as {draft_id?:string};
  if(result.draft_id){const saved=await api<Draft>('/citizen/drafts/'+encodeURIComponent(result.draft_id));D(saved);F(saved.draft_fields);DraftOperationId('');}
 }
 const confirmedOp=acknowledged.find(item=>item.operationId===confirmationOperationId&&item.serverReceipt);
 if(confirmedOp?.serverReceipt){R(JSON.parse(confirmedOp.serverReceipt));ConfirmationOperationId('');D(null);DraftOperationId('');}
 if(lifeId)await loadLife(lifeId);
})}/>
 {(show('chat')||show('register'))&&<Panel title={tr(lang,'Start complaint')}><div className="citizen-intake-options"><button type="button" aria-pressed={show('chat')&&!telephone} onClick={()=>{Telephone(false);View('chat')}}>{intakeLabels[0]}</button><button type="button" aria-pressed={show('register')&&!telephone} onClick={()=>{Telephone(false);View('register')}}>{intakeLabels[1]}</button><button type="button" aria-pressed={telephone} onClick={()=>{Telephone(true);View('register')}}>{intakeLabels[2]}</button></div><div className="citizen-intake-secondary"><button className="civic-outline" type="button" onClick={()=>{Telephone(false);View('tracking');void run(async()=>{CS(await api<Case[]>('/citizen/grievances'));CaseOffset(0)},true)}}>{tr(lang,'Track your complaint')}</button></div></Panel>}
 {show('register')&&telephone&&<Panel title={intakeLabels[2]}><CitizenContact token={token} lang={lang} logout={logout}/></Panel>}
 <div hidden={!show('chat')} className="pwa-conversation-container"><Panel title={w[4]}><CitizenConversation token={token} lang={lang} categories={categories} profileName={name} logout={logout} onForm={()=>{Telephone(false);View('register')}} onEvidence={()=>{View('siteEvidence');void run(async()=>{CS(await api<Case[]>('/citizen/grievances'));CaseOffset(0)},true)}} onTrack={()=>{View('tracking');void run(async()=>{CS(await api<Case[]>('/citizen/grievances'));CaseOffset(0)},true)}} onReloadCategories={()=>void run(async()=>C(await loadCategories()),true)}/></Panel></div>
 {show('assistance')&&<AssistedConsent {...props} onRecover={()=>View('register')}/>} {show('community')&&<CommunityIncidents {...props} onStart={()=>View('chat')}/>} {show('siteEvidence')&&<SiteEvidence {...props} owner online={online} cases={cases.map(c=>({id:c.grievance_id,reference:c.tracking_reference}))} onRefresh={()=>void run(async()=>{CS(await api<Case[]>('/citizen/grievances'));CaseOffset(0)},true)}/>} {show('profile')&&<Panel title={w[11]}><form onSubmit={submit(async()=>{await api('/citizen/profile','PUT',{full_name:name,preferred_language:lang})})}><label>{w[11]}<input required maxLength={180} value={name} onChange={e=>N(e.target.value)}/></label><button>{w[12]}</button></form><CitizenContact token={token} lang={lang} logout={logout}/></Panel>}
 {show('register')&&!telephone&&<Panel title={intakeLabels[1]}><GuidedCall token={token} lang={lang} apply={(description,locality_reference)=>{D(null);CF(false);R(null);setDevice(null);VoiceTranscript(description);F({...empty,description,locality_reference})}}/>
 <OfflineTransfer cases={cases} lang={lang} apply={recover}/>
 {device&&(device.photo||device.landmark)&&<aside>
 <p>{tr(lang,'Device evidence')} · {device.landmark} · {tr(lang,'Attach separately after registration.')}</p>
 {device.photo&&<img src={device.photo} alt={tr(lang,'Saved evidence')} style={{maxWidth:'100%',maxHeight:'14rem'}}/>}
 {!!receipt&&<button type="button" disabled={busy||!online} onClick={()=>run(attach)}>{tr(lang,'Attach to this receipt')}</button>}
 </aside>}
 <p className="civic-quote">{tr(lang,'Every concern deserves to be heard.')}</p><ol className="registration-steps" aria-label={tr(lang,'Registration progress')}>{['Describe issue','Review details','Registration complete'].map((label,i)=><li key={label} aria-current={i===(receipt?2:draft?1:0)?'step':undefined}>{i+1}. {tr(lang,label)}</li>)}</ol>{!receipt&&<><p className="civic-form-help">{tr(lang,'Complete the details below. Review your draft before submitting your grievance.')}</p><details className="civic-draft-recovery workspace-detail"><summary>{tr(lang,'Recover saved complaints')}</summary><p>{tr(lang,'Resume a saved draft or recover the reference of an already submitted complaint. Opening a draft replaces the current form.')}</p><button type="button" onClick={()=>run(async()=>{SavedDrafts(await api<Draft[]>('/citizen/drafts?limit=30'));DraftOffset(0)},true)}>{tr(lang,'Load saved complaints')}</button>{savedDrafts!==null&&<><button type="button" disabled={draftOffset===0} onClick={()=>run(async()=>{const next=Math.max(0,draftOffset-30);SavedDrafts(await api<Draft[]>('/citizen/drafts?limit=30&offset='+next));DraftOffset(next)},true)}>{tr(lang,'Previous page')}</button><button type="button" disabled={savedDrafts.length<30} onClick={()=>run(async()=>{const next=draftOffset+30;SavedDrafts(await api<Draft[]>('/citizen/drafts?limit=30&offset='+next));DraftOffset(next)},true)}>{tr(lang,'Next page')}</button>{savedDrafts.length===0&&<p>{tr(lang,'No saved complaints found.')}</p>}{savedDrafts.map(item=><article key={item.draft_id}><p>{item.draft_fields.description?.slice(0,140)||'—'} · {tr(lang,item.status.replaceAll('_',' '))} {item.created_at&&new Date(item.created_at).toLocaleDateString(lang)}</p><button type="button" onClick={()=>run(async()=>{if(!window.confirm(tr(lang,'Open saved complaint and replace the current form?')))return false;const next=await api<Draft>('/citizen/drafts/'+encodeURIComponent(item.draft_id));setDevice(null);D(next);F({description:next.draft_fields.description??'',locality_reference:next.draft_fields.locality_reference??'',category_candidate:next.draft_fields.category_candidate??''});CF(false);VoiceTranscript('');R(next.receipt||null)},true)}>{tr(lang,item.status==='submitted'?'Recover receipt':'Resume draft')}</button></article>)}</>}</details><p className="civic-safety-note">{tr(lang,'For an immediate threat to life or safety, contact local emergency services. This portal is not an emergency response service.')}</p>{categories.length===0&&<button type="button" onClick={()=>run(async()=>C(await api<Category[]>('/categories?limit=100')))}>{tr(lang,'Load categories')}</button>}<form onSubmit={submit(async()=>{if(device&&!draft&&await vault('link:'+device.id))throw new ClientInputError('Unlock the offline draft again to recover its saved version.');
if(!name.trim())throw new ClientInputError('Enter your name before saving the complaint.');
if(!validSite(registrationEvidence))throw new ClientInputError('Confirm authorized department access to the uploaded evidence, or remove the evidence.');
if(!online){
 if(!offlineSession)throw new ClientInputError('Unlock encrypted offline tracking before saving a grievance.');
 const localId=crypto.randomUUID(),operationId=crypto.randomUUID();
 const profileOperationId=crypto.randomUUID();
 const encryptedProfile=await encryptOfflineValue({full_name:name.trim(),preferred_language:lang},offlineSession.passphrase);
 await enqueueOfflineOperation({operationId:profileOperationId,accountBinding:offlineSession.accountBinding,actorRole:'citizen',
  entityType:'citizen_profile',entityId:profileOperationId,commandType:'CITIZEN_SAVE_PROFILE',payloadVersion:1,
  encryptedPayload:encryptedProfile,encryptionKeyId:'pbkdf2-aes-gcm-v1',baseVersion:null,dependsOn:[],
  createdAtClient:new Date().toISOString(),attemptCount:0,nextAttemptAt:Date.now(),
  syncState:'queued',lastErrorCode:null,serverReceipt:null});
 const payload={language:lang,input_mode:voiceTranscript?'voice':'text',transcript:voiceTranscript||null,draft_fields:fields};
 const encryptedPayload=await encryptOfflineValue(payload,offlineSession.passphrase);
 await enqueueOfflineOperation({operationId,accountBinding:offlineSession.accountBinding,actorRole:'citizen',
  entityType:'grievance_draft',entityId:localId,commandType:'CITIZEN_CREATE_DRAFT',payloadVersion:1,
  encryptedPayload,encryptionKeyId:'pbkdf2-aes-gcm-v1',baseVersion:null,dependsOn:[],
  createdAtClient:new Date().toISOString(),attemptCount:0,nextAttemptAt:Date.now(),
  syncState:'queued',lastErrorCode:null,serverReceipt:null});
 const missing=[...(!fields.description.trim()?['description']:[]),...(!fields.locality_reference.trim()?['locality_reference']:[]),...(!fields.category_candidate?['category_candidate']:[])];
 const localDraft:Draft={draft_id:localId,version:1,status:missing.length?'needs_clarification':'awaiting_citizen_confirmation',draft_fields:fields,missing_fields:missing};
 DraftOperationId(operationId);D(localDraft);F(fields);CF(false);R(null);SavedDrafts(null);
 controller.M('Encrypted draft queued on this device. Synchronize to create the server draft, then review and explicitly confirm submission.');
 return;
}
await api('/citizen/profile','PUT',{full_name:name.trim(),preferred_language:lang});const next=await api<Draft>(draft?`/citizen/drafts/${draft.draft_id}`:'/citizen/drafts',draft?'PATCH':'POST',draft?{expected_draft_version:draft.version,draft_fields:fields}:{language:lang,input_mode:voiceTranscript?'voice':'text',transcript:voiceTranscript||null,draft_fields:fields},device&&!draft?'offline:'+device.id:undefined);if(device&&!draft){
 const key='link:'+device.id;
 try{await vault(key,'add',next.draft_id)}
 catch{throw new ClientInputError('Unlock the offline draft again to resume its linked complaint.')}
}
DraftOperationId('');D(next);F(next.draft_fields);CF(false);PublicSharingConsent(false);PublicPhotosConsent(false);R(null);SavedDrafts(null);RegistrationEvidenceState(emptySite);EvidenceSaved(false);EvidenceError('')})}><label htmlFor="grievance-name">{w[11]}</label><input id="grievance-name" required maxLength={180} value={name} onChange={e=>N(e.target.value)}/><label htmlFor="grievance-description">{w[5]}</label><textarea id="grievance-description" required maxLength={10000} value={fields.description} onChange={e=>{field('description',e.target.value);VoiceTranscript('')}}/>{!draft&&<VoiceInput token={token} lang={lang} onTranscript={value=>{VoiceTranscript(value);field('description',value)}}/>}<label>{w[6]}</label><SiteLocation lang={lang} value={{lat:fields.latitude?.toString()||'',lon:fields.longitude?.toString()||'',landmark:fields.locality_reference}} onChange={v=>{field('latitude',v.lat?Number(v.lat):null);field('longitude',v.lon?Number(v.lon):null);field('locality_reference',v.landmark)}}/><CitizenAssistant key={draft?.draft_id||'new'} token={token} lang={lang} fields={fields} onField={field} logout={logout}/><label htmlFor="grievance-category">{w[7]}</label><select id="grievance-category" aria-label={w[7]} required value={fields.category_candidate} onChange={e=>field('category_candidate',e.target.value)}><option value="">{w[13]}</option>{categories.map(c=><option key={c.id} value={c.id}>{c.code} · {tr(lang,c.name)}</option>)}</select><RegistrationEvidence lang={lang} site={registrationEvidence} change={value=>{RegistrationEvidenceState(value);EvidenceSaved(false);EvidenceError('')}} working={EvidenceBusy} disabled={busy||evidenceBusy||!!receipt}/><button disabled={!!receipt||categories.length===0||evidenceBusy||!validSite(registrationEvidence)}>{w[8]}</button>{categories.length===0&&<p role="alert">{tr(lang,"Categories unavailable. Retry loading categories before submitting.")}</p>}</form></>}{draft&&<>{!receipt&&<><h3>{w[14]}</h3><dl className="details"><div><dt>{w[5]}</dt><dd>{draft.draft_fields.description}</dd></div><div><dt>{w[6]}</dt><dd>{draft.draft_fields.locality_reference}</dd></div><div><dt>{w[7]}</dt><dd>{tr(lang,categories.find(c=>c.id===draft.draft_fields.category_candidate)?.name||w[13])}</dd></div></dl><p>{tr(lang,draft.status.replaceAll('_',' '))} · {tr(lang,'Missing fields')}: {draft.missing_fields.map(x=>tr(lang,x.replaceAll('_',' '))).join(', ')||'—'}</p><label className="civic-access-check civic-confirm-check"><input type="checkbox" checked={confirmed} onChange={e=>CF(e.target.checked)}/><span>{w[15]}</span></label><label className="civic-access-check"><input type="checkbox" checked={publicSharingConsent} onChange={e=>{PublicSharingConsent(e.target.checked);if(!e.target.checked)PublicPhotosConsent(false)}}/>{tr(lang,'I separately consent to a privacy-protected community summary. This is optional and does not affect department submission.')}</label><label className="civic-access-check"><input type="checkbox" checked={publicPhotosConsent} disabled={!publicSharingConsent} onChange={e=>PublicPhotosConsent(e.target.checked)}/>{tr(lang,'I separately consent to displaying my uploaded grievance photos and approved before/after evidence publicly after privacy and human review. This is optional.')}</label><button disabled={!confirmed||!!receipt||!!confirmationOperationId||draft.missing_fields.length>0||(Object.keys(fields) as (keyof Fields)[]).some(k=>fields[k]!==draft.draft_fields[k])} onClick={()=>run(async()=>{
 if(!online||draftOperationId){
  if(!offlineSession)throw new ClientInputError('Unlock encrypted offline tracking before confirming submission.');
  const operationId=crypto.randomUUID();
  const payload={expected_draft_version:draft.version,citizen_confirmed:true,confirmed_fields:draft.draft_fields,public_sharing_consent:publicSharingConsent,public_photos_consent:publicPhotosConsent};
  const encryptedPayload=await encryptOfflineValue(payload,offlineSession.passphrase);
  await enqueueOfflineOperation({operationId,accountBinding:offlineSession.accountBinding,actorRole:'citizen',
   entityType:'grievance_draft',entityId:draft.draft_id,commandType:'CITIZEN_CONFIRM_DRAFT',payloadVersion:1,
   encryptedPayload,encryptionKeyId:'pbkdf2-aes-gcm-v1',baseVersion:draft.version,
   dependsOn:draftOperationId?[draftOperationId]:[],createdAtClient:new Date().toISOString(),
   attemptCount:0,nextAttemptAt:Date.now(),syncState:'queued',lastErrorCode:null,serverReceipt:null});
  ConfirmationOperationId(operationId);
  controller.M('Submission confirmation queued. The grievance will be officially submitted only after the server validates and acknowledges it.');
  return;
 }
 const submitted=await api<{grievance_id:string}>(`/citizen/drafts/${draft.draft_id}/confirm`,'POST',{expected_draft_version:draft.version,citizen_confirmed:true,confirmed_fields:draft.draft_fields,public_sharing_consent:publicSharingConsent,public_photos_consent:publicPhotosConsent},'draft-confirm:'+draft.draft_id+':'+draft.version);R(submitted);EvidenceError('');EvidenceSaved(false);if(hasSite(registrationEvidence)){try{await api('/citizen/grievances/'+encodeURIComponent(submitted.grievance_id)+'/site-evidence','POST',{latitude:registrationEvidence.lat?Number(registrationEvidence.lat):null,longitude:registrationEvidence.lon?Number(registrationEvidence.lon):null,landmark:registrationEvidence.landmark.trim(),photo:registrationEvidence.photo||null,consent:true});EvidenceSaved(true);EvidenceError('')}catch(error){EvidenceError(error instanceof Error?error.message:'Evidence upload failed.');}}
})}>{w[9]}</button></>}<button onClick={()=>{setDevice(null);DraftOperationId('');ConfirmationOperationId('');D(null);F(empty);CF(false);PublicSharingConsent(false);PublicPhotosConsent(false);R(null);VoiceTranscript('')}}>{tr(lang,'New draft')}</button>{receipt!==null&&<>{hasSite(registrationEvidence)&&!evidenceSaved&&<section role="alert"><p>{tr(lang,'Grievance registered. Your photo evidence still needs to be uploaded for department review.')}{evidenceError&&' '+evidenceError}</p><button type="button" disabled={!online||busy||evidenceBusy||!validSite(registrationEvidence)} onClick={()=>run(async()=>{const id=(receipt as {grievance_id?:string}).grievance_id;if(!id)throw new ClientInputError('Tracking identifier unavailable.');await api('/citizen/grievances/'+encodeURIComponent(id)+'/site-evidence','POST',{latitude:registrationEvidence.lat?Number(registrationEvidence.lat):null,longitude:registrationEvidence.lon?Number(registrationEvidence.lon):null,landmark:registrationEvidence.landmark.trim(),photo:registrationEvidence.photo||null,consent:true});EvidenceSaved(true);EvidenceError('')})}>{tr(lang,'Retry evidence upload')}</button></section>}{evidenceSaved&&<p role="status">{tr(lang,'Photo evidence saved for authorized department review. Public display remains controlled by your separate consent and review.')}</p>}<div className="receipt" role="status"><h3>{tr(lang,'Grievance registered')}</h3><p>{tr(lang,"Your complaint has been submitted. Keep the tracking reference for future updates.")}</p><ResultDetails lang={lang} value={receipt}/><button type="button" onClick={()=>downloadReceipt(receipt,lang)}>{tr(lang,'Download receipt')}</button></div><button onClick={()=>{View('tracking');ProgressId('');Timeline([]);void run(async()=>CS(await api<Case[]>('/citizen/grievances')))}}>{tr(lang,'Track your complaint')}</button></>}</>}</Panel>}
 {show('tracking')&&<Panel title={w[10]}><OfflineTransfer cases={cases} sync={sync} lang={lang}/>{trackingError&&<p role="status">{tr(lang,'Request failed.')} · {tr(lang,'Last updated')} {sync&&new Date(sync).toLocaleTimeString(lang)}</p>}<button disabled={caseOffset===0} onClick={()=>run(async()=>{const next=Math.max(0,caseOffset-50);CS(await api<Case[]>('/citizen/grievances?offset='+next+'&limit=50'));CaseOffset(next);clearSelection()})}>{tr(lang,'Previous page')}</button><button disabled={cases.length<50} onClick={()=>run(async()=>{const next=caseOffset+50;CS(await api<Case[]>('/citizen/grievances?offset='+next+'&limit=50'));CaseOffset(next);clearSelection()})}>{tr(lang,'Next page')}</button><button onClick={()=>run(async()=>{CS(await api<Case[]>('/citizen/grievances'));CaseOffset(0)})}>{w[10]}</button><form className="citizen-tracking-lookup" onSubmit={submit(async()=>{const item=await api<Case>('/citizen/grievances/'+encodeURIComponent(ref.trim()));referenceSelection.current=true;Ref(item.tracking_reference);ReferenceMatches([item]);clearSelection();Life(null);LifeId('');LifeText('')})}><label>{w[16]}<input data-testid="citizen-tracking-reference" autoComplete="off" required value={ref} onChange={e=>{referenceSelection.current=false;Ref(e.target.value);ReferenceMatches([])}}/></label>{referenceMatches.length>0&&<div className="citizen-reference-suggestions" role="listbox" aria-label={tr(lang,'Matching grievances')}>{referenceMatches.map(item=><button key={item.grievance_id} type="button" role="option" aria-selected="false" onClick={()=>{referenceSelection.current=true;Ref(item.tracking_reference);clearSelection();void run(()=>openDetails(item),true)}}><span className="citizen-reference-suggestion-main"><strong>{item.tracking_reference}</strong><small>{item.description}</small></span><span className="case-status">{citizenStatus(lang,item.status)}</span></button>)}</div>}{referenceSearching&&<small className="citizen-reference-searching" role="status">{tr(lang,'Searching grievances…')}</small>}<button>{w[17]}</button></form>{ref.trim().length>0&&!referenceSearching&&referenceMatches.length===0&&<EmptyState message={tr(lang,'No matching grievances found.')}/>}{ref.trim().length<2&&cases.length===0&&!busy&&<EmptyState message={tr(lang,"No grievances loaded. Register a complaint or refresh your list.")}/>}{displayedCases.filter(c=>matches(c.tracking_reference+' '+c.description+' '+c.status)).map(c=><article key={c.grievance_id} className="service-case">
 <header className="service-case-header">
  <div className="service-case-title"><b>{tr(lang,c.category_name||"Category")}</b><small>{tr(lang,'Grievance')}</small></div>
  <span className="case-status">{citizenStatus(lang,c.status)}</span>
 </header>
 <div className="service-case-meta">
  <div><span>{tr(lang,'Tracking reference')}</span><strong>{c.tracking_reference}</strong></div>
  <div><span>{tr(lang,'Submitted at')}</span><strong>{new Date(c.submitted_at).toLocaleString(lang)}</strong></div>
 </div>
 <section className="service-case-summary" aria-label={tr(lang,'Complaint description')}>
  <h4>{tr(lang,'Problem description')}</h4>
  <p className="service-case-description">{c.description}</p>
 </section>
 <div className="service-case-facts"><CaseFacts lang={lang} grievance={c}/></div>
 <div className="service-case-controls">
  <button type="button" onClick={()=>run(()=>openDetails(c),true)} aria-expanded={lifeId===c.grievance_id||timelineId===c.grievance_id||progressId===c.grievance_id}>{tr(lang,'Open grievance details')}</button>
  <div className="m56-case-actions">
   <button type="button" onClick={()=>downloadReceipt(c,lang)}>{tr(lang,'Download receipt')}</button>
   <button type="button" onClick={()=>run(async()=>{Timeline([]);TimelineId('');ProgressId('');await loadLife(c.grievance_id)},true)}>{tr(lang,"View resolution / clarification")}</button>
   <button type="button" className="civic-outline" onClick={()=>{ProgressId(old=>old===c.grievance_id?'':c.grievance_id);Timeline([]);TimelineId('')}}>{tr(lang,progressId===c.grievance_id?'Hide progress details':'View agent progress')}</button>
   <button type="button" onClick={()=>run(async()=>{Timeline([]);TimelineId('');ProgressId('');Life(null);LifeId('');const events=await api<{status:string;at:string}[]>('/citizen/grievances/'+encodeURIComponent(c.tracking_reference)+'/timeline');Timeline(events);TimelineId(c.grievance_id)},true)}>{tr(lang,'Load timeline')}</button>
  </div>
 </div>
 {((lifeId===c.grievance_id)||(timelineId===c.grievance_id)||(progressId===c.grievance_id))&&<section className="service-case-details" aria-live="polite"><h3>{tr(lang,'Open grievance details')}</h3>
 {trackingLoading&&<Skeleton/>}
 {trackingError&&<p role="alert">{tr(lang,'Request failed.')} {selected&&<button type="button" onClick={()=>run(()=>openDetails(selected),true)}>{tr(lang,'Retry')}</button>}</p>}
 {selected&&<><CaseFacts lang={lang} grievance={selected}/><button type="button" onClick={()=>downloadReceipt(selected,lang)}>{tr(lang,'Download receipt')}</button><button type="button" onClick={()=>ProgressId(old=>old===lifeId?'':lifeId)}>{tr(lang,'View agent progress')}</button></>}
 {timelineId&&<CaseHistory lang={lang} events={timeline}/>}
 {progressId&&<CitizenProgress key={progressId} token={token} id={progressId} lang={lang} logout={logout}/>}
 <p className="service-selected">{tr(lang,'Tracking reference')}: {cases.find(c=>c.grievance_id===lifeId)?.tracking_reference||'—'}</p>{life&&<><p className="service-selected">{citizenStatus(lang,life.status)}</p>{life.updates&&<CitizenUpdates lang={lang} data={life.updates}/>}{life.resolution&&<div><p>{tr(lang,'Resolution')}: {life.resolution}</p><button type="button" onClick={()=>{const c=cases.find(x=>x.grievance_id===lifeId);downloadResolution(c?.tracking_reference||'',life.resolution||'',life.status,lang)}}>{tr(lang,'Download resolution summary')}</button></div>}{life.question&&<p>{tr(lang,'Clarification')}: {life.question}</p>}{life.dispute&&<p>{tr(lang,'Dispute')}: {life.dispute}</p>}
 {['resolved','awaiting_clarification'].includes(life.status)&&<label>{tr(lang,'Response or decision reason')}<textarea maxLength={4000} value={lifeText} onChange={e=>LifeText(e.target.value)}/></label>}
  {life.status==='resolved'&&<><button onClick={()=>run(()=>actLife('/resolution/accept',{version:life.version}))}>{tr(lang,"Accept and close")}</button><button disabled={!lifeText.trim()} onClick={()=>run(()=>actLife('/resolution/dispute',{version:life.version,text:lifeText}))}>{tr(lang,"Dispute resolution")}</button></>}
 {life.status==='awaiting_clarification'&&<button disabled={!lifeText.trim()} onClick={()=>run(()=>actLife('/clarification',{version:life.version,text:lifeText}))}>{tr(lang,"Submit clarification")}</button>}</>}</section>}</article>)}</Panel>}

 </WorkspaceFrame>
}

