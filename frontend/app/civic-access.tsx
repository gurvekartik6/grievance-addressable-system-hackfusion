'use client';
import {SiteLocation} from './site-location';
import {useEffect,useRef,useState,type FormEvent} from 'react';
import {ApiError,request,errorMessage} from '../lib/api';
import {tr} from '../lib/i18n';
import {Feedback} from './feedback';
import {compress} from './evidence-comparison';
import {draftSlot} from '../lib/private-draft';
import {encryptOfflineBlob,hasOfflineDeviceEncryption,initializeOfflineDevice,unlockOfflineDevice} from '../lib/offline-crypto';
import {stageOfflineAttachment,listOfflineAttachments,synchronizeOfflineAttachments,type OfflineAttachment} from '../lib/offline-attachments';

type Props={token:string;lang:string;logout:()=>void};
type CaseOption={id:string;reference:string;status?:string;version?:number};
type CaseProps=Props&{cases:CaseOption[];onRefresh:()=>void;online?:boolean};
function useActions({token,lang,logout}:Props){
 const [busy,B]=useState(false),[message,M]=useState(''),[error,E]=useState(false);
 const pending=useRef(false),active=useRef(true),saved=useRef(false),current=useRef(token),failedToken=useRef(token);current.current=token;
 useEffect(()=>{active.current=true;return()=>{active.current=false}},[]);
 const api=async<T,>(path:string,method='GET',body?:unknown)=>{
  if(!active.current)throw new Error('Workspace unavailable');
  const used=current.current;failedToken.current=used;
  let value:T;
  try{value=await request<T>(used,path,method,body)}
  catch(e){
   if(e instanceof ApiError&&e.status===401&&method==='GET'&&active.current&&used!==current.current){
    failedToken.current=current.current;value=await request<T>(current.current,path,method,body);
   }else throw e;
  }
  if(method!=='GET')saved.current=true;
  if(!active.current)throw new Error('Workspace unavailable');
  return value;
 };
 const run=async(fn:()=>Promise<void>,success='')=>{
  if(pending.current||!active.current)return;
  pending.current=true;saved.current=false;B(true);M('');E(false);
  try{await fn();if(active.current)M(success)}
  catch(e){if(active.current){if(e instanceof ApiError&&e.status===401&&failedToken.current===current.current)logout();E(true);M(saved.current?'An action was saved, but a later request failed. Refresh before retrying.':errorMessage(e))}}
  finally{pending.current=false;if(active.current)B(false)}
 };
 return {api,run,busy,message,error,t:(s:string)=>tr(lang,s),notice:<Feedback busy={busy} message={message} error={error} lang={lang}/>};
}
function CasePicker({cases,id,onChange,disabled,lang,onRefresh}:{cases:CaseOption[];id:string;onChange:(s:string)=>void;disabled:boolean;lang:string;onRefresh:()=>void}){
 return <><div className="civic-access-row"><button type="button" disabled={disabled} onClick={onRefresh}>{tr(lang,'Refresh queue')}</button></div><label>{tr(lang,'Choose grievance')}<select value={id} disabled={disabled} onChange={e=>onChange(e.target.value)}><option value="">{tr(lang,'Select grievance')}</option>{cases.map(c=><option key={c.id} value={c.id}>{c.reference}{c.status?' · '+tr(lang,c.status.replaceAll('_',' ')):''}</option>)}</select></label></>;
}
export function AssistedConsent(props:Props&{onRecover:()=>void}){
 const a=useActions(props),t=a.t;
 const [consent,C]=useState<{code:string;expires_at:string}|null>(null),[allowed,A]=useState(false),[seconds,S]=useState(0);
 useEffect(()=>{if(!consent)return;const tick=()=>{const remaining=Math.max(0,Math.ceil((Date.parse(consent.expires_at)-Date.now())/1000));S(remaining);if(!remaining)C(null)};tick();const id=setInterval(tick,1000);return()=>clearInterval(id)},[consent]);
 return <section className="civic-access-panel"><h3>{t('Helpdesk consent')}</h3><p>{t('Give a trusted helpdesk operator one-time permission to prepare a draft. Only you can review and submit it.')}</p><label className="civic-access-check"><input type="checkbox" checked={allowed} onChange={e=>A(e.target.checked)}/>{t('I authorize draft preparation only.')}</label>
 <div className="civic-access-row"><button type="button" disabled={a.busy||!allowed} onClick={()=>void a.run(async()=>{C(await a.api('/citizen/assisted-consent','POST'));A(false)})}>{t('Generate consent code')}</button><button type="button" disabled={a.busy} onClick={()=>void a.run(async()=>{await a.api('/citizen/assisted-consent','DELETE');C(null);A(false)},'Consent revoked')}>{t('Revoke consent')}</button></div>
 {consent&&<article><strong>{t('One-time code')}</strong><code>{consent.code}</code><p>{t('Expires in')}: {Math.floor(seconds/60)}:{String(seconds%60).padStart(2,'0')}</p><p>{t('Share only with the authorized operator. Never share your password.')}</p></article>}{a.notice}<button type="button" className="civic-outline" onClick={props.onRecover}>{t('Recover saved complaints')}</button></section>;
}
type Catalog={id:string;name:string;department:string};
type HelpdeskActivity={id:string;activity:string;at:string;operator:string|null;consent_status:string;consent_verified:boolean;submission_authorized:boolean;category?:string|null;destination_department?:string|null;draft_status?:string|null;citizen_reviewed?:boolean};
export function AssistedHelpdesk(props:Props){
 const a=useActions(props),t=a.t;
 const [rows,R]=useState<Catalog[]>([]),[offset,O]=useState(0),[code,C]=useState(''),[description,D]=useState(''),[locality,L]=useState(''),[category,G]=useState(''),[approved,A]=useState(false),[language,Language]=useState(props.lang);
 const [activity,Activity]=useState<HelpdeskActivity[]>([]),[activityOffset,ActivityOffset]=useState(0);
 const load=(next:number)=>a.run(async()=>{R(await a.api<Catalog[]>('/admin/assisted-categories?offset='+next));O(next);G('')});
 const loadActivity=(next=0)=>a.run(async()=>{const page=await a.api<{items:HelpdeskActivity[]}>('/workspace/helpdesk/activity?offset='+next+'&limit=50');Activity(page.items);ActivityOffset(next)});
 function submit(e:FormEvent){e.preventDefault();if(!approved||!code.trim()||!description.trim()||!locality.trim()||!category)return;void a.run(async()=>{await a.api('/admin/assisted-drafts','POST',{code:code.trim(),draft:{language,input_mode:'manual',transcript:null,draft_fields:{description:description.trim(),locality_reference:locality.trim(),category_candidate:category}}});C('');D('');L('');G('');A(false)},'Citizen draft ready for review')}
 return <section className="civic-access-panel"><h3>{t('Assisted registration')}</h3><p>{t('Prepare a draft only with a valid citizen consent code. Do not enter protected complaints or request a password.')}</p><div className="civic-access-row"><button disabled={a.busy} onClick={()=>void load(0)}>{t('Load categories')}</button><button disabled={a.busy||offset===0} onClick={()=>void load(Math.max(0,offset-100))}>{t('Previous page')}</button><button disabled={a.busy||rows.length<100} onClick={()=>void load(offset+100)}>{t('Next page')}</button></div><form onSubmit={submit}><fieldset disabled={a.busy}><label>{t('One-time code')}<input type="password" value={code} onChange={e=>C(e.target.value)} autoComplete="off" spellCheck={false} required minLength={32} maxLength={32} pattern="[A-Za-z0-9_\\-]{32}"/></label><label>{t('Language')}<select value={language} onChange={e=>Language(e.target.value)}>{[['en','English'],['hi','हिन्दी'],['mr','मराठी'],['gu','ગુજરાતી'],['te','తెలుగు']].map(([key,label])=><option key={key} value={key}>{label}</option>)}</select></label><label>{t('Description')}<textarea required rows={4} maxLength={10000} value={description} onChange={e=>D(e.target.value)}/></label><label>{t('Locality')}<input required maxLength={100} value={locality} onChange={e=>L(e.target.value)}/></label><label>{t('Category')}<select required value={category} onChange={e=>G(e.target.value)}><option value="">{t('Select category')}</option>{rows.map(c=><option key={c.id} value={c.id}>{t(c.name)} · {t(c.department)}</option>)}</select></label><label className="civic-access-check"><input type="checkbox" checked={approved} onChange={e=>A(e.target.checked)} required/>{t('The citizen has reviewed these draft details with me.')}</label><button disabled={!approved||!category||code.trim().length!==32}>{t('Create assisted draft')}</button></fieldset></form><section className="workspace-detail"><h4>{t('Assisted registration activity')}</h4><button type="button" disabled={a.busy} onClick={()=>void loadActivity(0)}>{t('Load activity history')}</button>{activity.map(item=><article key={item.id}><strong>{t(item.activity==='draft_prepared'?'Draft prepared':item.activity==='consent_issued'?'Consent issued':'Consent revoked')}</strong><p>{item.operator?t('Operator')+': '+item.operator:''}</p>{item.category&&<p>{t('Category')}: {t(item.category)} · {t('Department')}: {t(item.destination_department||'Not recorded')}</p>}{item.draft_status&&<p>{t('Draft status')}: {t(item.draft_status.replaceAll('_',' '))} · {t('Citizen reviewed')}: {t(item.citizen_reviewed?'Yes':'No')}</p>}<p>{t('Consent status')}: {t(item.consent_status)} · {t('Consent verified')}: {t(item.consent_verified?'Yes':'No')} · {t('Submission authorized')}: {t(item.submission_authorized?'Yes':'No')}</p><small>{new Date(item.at).toLocaleString(props.lang)}</small></article>)}{activity.length===0&&activityOffset===0&&<p>{t('No activity loaded.')}</p>}<div className="civic-access-row"><button type="button" disabled={a.busy||activityOffset===0} onClick={()=>void loadActivity(Math.max(0,activityOffset-50))}>{t('Previous')}</button><button type="button" disabled={a.busy||activity.length<50} onClick={()=>void loadActivity(activityOffset+50)}>{t('Next')}</button></div></section>{a.notice}</section>;
}
type Site={location:{latitude?:number;longitude?:number;landmark?:string}|null;photos:{id:string;verification:string}[];can_edit:boolean;checklist:{landmark:boolean;approximate_location:boolean;photo:boolean}};
function OfflineAttachmentPanel(props:CaseProps) {
 const t=(key:string)=>tr(props.lang,key);
 const [caseId,CaseId]=useState('');
 const [file,FileState]=useState<File|null>(null);
 const [documentType,DocumentType]=useState('');
 const [requirements,Requirements]=useState<{required_documents:string[];uploaded_document_types:string[]}>({required_documents:[],uploaded_document_types:[]});
 const [passphrase,Passphrase]=useState('');
 const [binding,Binding]=useState('');
 const [rows,Rows]=useState<OfflineAttachment[]>([]);
 const [message,Message]=useState('');
 const [busy,Busy]=useState(false);
 useEffect(()=>{let active=true;draftSlot(props.token).then(value=>{if(active)Binding(value)}).catch(()=>{if(active)Message('Offline account binding unavailable.')});return()=>{active=false}},[props.token]);
 async function refresh(){if(!binding)return;Rows(await listOfflineAttachments(binding))}
 useEffect(()=>{void refresh().catch(()=>Message('Could not read local evidence queue.'))},[binding]);
 useEffect(()=>{
  let active=true;
  Requirements({required_documents:[],uploaded_document_types:[]});
  DocumentType('');
  if(!caseId)return;
  request<{required_documents:string[];uploaded_document_types:string[]}>(props.token,
   '/citizen/grievances/'+encodeURIComponent(caseId)+'/evidence-requirements')
   .then(value=>{if(active){Requirements(value);DocumentType(value.required_documents[0]||'')}})
   .catch(()=>{if(active)Message('Could not load the active evidence requirements.')});
  return()=>{active=false};
 },[caseId,props.token]);
 async function stage(){
  if(!file||!caseId||passphrase.length<12||!binding)return;
  if(requirements.required_documents.length&&!documentType){Message('Choose one of the required evidence types.');return;}
  Busy(true);Message('');
  try{
   if(await hasOfflineDeviceEncryption())await unlockOfflineDevice(passphrase);
   else await initializeOfflineDevice(passphrase);
   const encryptedBlob=await encryptOfflineBlob(file,passphrase);
   await stageOfflineAttachment({attachmentId:crypto.randomUUID(),accountBinding:binding,
    operationId:crypto.randomUUID(),grievanceId:caseId,file,documentType:documentType||null,encryptedBlob});
   FileState(null);await refresh();Message('Evidence encrypted and saved on this device. It has not reached the department yet.');
  }catch(error){Message(error instanceof Error?error.message:'Could not stage evidence.')}
  finally{Busy(false)}
 }
 async function sync(){
  if(!props.online||!binding||passphrase.length<12)return;
  Busy(true);Message('');
  try{const result=await synchronizeOfflineAttachments({accountBinding:binding,passphrase,token:props.token});
   await refresh();
   const latest=await request<{required_documents:string[];uploaded_document_types:string[]}>(props.token,
    '/citizen/grievances/'+encodeURIComponent(caseId)+'/evidence-requirements').catch(()=>requirements);
   Requirements(latest);
   Message(result.uploaded+' uploaded; '+result.deferred+' waiting to resume.');
  }catch{Message('Upload outcome is unknown. Reconnect and retry; the same attachment ID will resume the multipart upload.')}
  finally{Busy(false)}
 }
 return <details className="workspace-detail"><summary>{t('Encrypted offline evidence uploads')}</summary>
  <p>{t('Stage evidence while offline. Upload resumes in parts after reconnecting. Evidence remains unverified until reviewed.')}</p>
  <label>{t('Choose grievance')}<select value={caseId} onChange={e=>CaseId(e.target.value)}><option value="">{t('Select grievance')}</option>{props.cases.map(item=><option key={item.id} value={item.id}>{item.reference}</option>)}</select></label>
  {requirements.required_documents.length>0&&<div>
   <p>{t('Required evidence types')}: {requirements.required_documents.map(type=>type+' · '+(requirements.uploaded_document_types.some(value=>value.toLowerCase()===type.toLowerCase())?t('Uploaded'):t('Missing'))).join(', ')}</p>
   <label>{t('Evidence type')}<select value={documentType} onChange={e=>DocumentType(e.target.value)}>
    <option value="">{t('Select required evidence type')}</option>
    {requirements.required_documents.map(type=><option key={type} value={type}>{t(type)}</option>)}
   </select></label>
  </div>}
  <label>{t('Evidence image')}<input type="file" accept="image/jpeg,image/png" onChange={e=>FileState(e.target.files?.[0]||null)}/></label>
  <label>{t('Device passphrase (12+ characters)')}<input type="password" autoComplete="new-password" value={passphrase} onChange={e=>Passphrase(e.target.value)}/></label>
  <div className="civic-access-row"><button type="button" disabled={busy||!file||!caseId||passphrase.length<12||!binding||(requirements.required_documents.length>0&&!documentType)} onClick={()=>void stage()}>{t('Encrypt and save offline')}</button>
  <button type="button" disabled={busy||!props.online||!rows.some(row=>row.state!=='uploaded')||passphrase.length<12} onClick={()=>void sync()}>{t('Resume evidence uploads')}</button></div>
  {rows.filter(row=>row.grievanceId===caseId).map(row=><p key={row.attachmentId}>{row.fileName} · {row.documentType||t('General evidence')} · {row.state} · {row.uploadedBytes}/{row.size} bytes</p>)}
  <p role="status">{t(message)}</p>
 </details>;
}

export function SiteEvidence(props:CaseProps&{owner?:boolean}){
 const a=useActions(props),t=a.t;const [id,I]=useState(''),[site,S]=useState<Site|null>(null),[lat,Lat]=useState(''),[lon,Lon]=useState(''),[landmark,L]=useState(''),[photo,P]=useState(''),[loaded,Loaded]=useState<Record<string,string>>({}),[agreed,A]=useState(false),[photoBusy,PB]=useState(false),[fileError,FE]=useState('');
 const selection=useRef(0);
 useEffect(()=>()=>{selection.current++},[]);
 const base=(gid:string)=>'/workspace/grievances/'+encodeURIComponent(gid)+'/site-evidence';
 function choose(gid:string){selection.current++;I(gid);S(null);Loaded({});Lat('');Lon('');L('');P('');A(false);FE('');PB(false)}
 async function load(){const n=selection.current;const value=await a.api<Site>(base(id));if(n===selection.current){S(value);Lat(value.location?.latitude?.toString()||'');Lon(value.location?.longitude?.toString()||'');L(value.location?.landmark||'');Loaded({})}}
 async function pick(file?:File){if(!file||photoBusy)return;const n=selection.current;PB(true);FE('');P('');try{const value=await compress(file);if(n===selection.current)P(value)}catch{if(n===selection.current)FE('Choose a smaller JPEG or PNG image.')}finally{if(n===selection.current)PB(false)}}
 function save(e:FormEvent){e.preventDefault();if(!id||!agreed||!site?.can_edit||photoBusy||a.busy)return;FE('');const paired=Boolean(lat.trim())===Boolean(lon.trim());if(!paired||(!lat.trim()&&!landmark.trim()&&!photo)){FE('Provide paired coordinates, a landmark or a photo.');return}void a.run(async()=>{await a.api('/citizen/grievances/'+encodeURIComponent(id)+'/site-evidence','POST',{latitude:lat.trim()?Number(lat):null,longitude:lon.trim()?Number(lon):null,landmark:landmark.trim(),photo:photo||null,consent:true});P('');A(false);await load()},'Action completed successfully.')}
 return <section className="civic-access-panel"><h3>{t('Site evidence')}</h3><p>{t('Public infrastructure evidence is optional and unverified. Never include faces, home locations or personal information.')}</p><CasePicker {...props} id={id} onChange={choose} disabled={a.busy||photoBusy}/><button disabled={!id||a.busy||photoBusy} onClick={()=>void a.run(load)}>{t('Load site evidence')}</button>{a.notice}{props.owner&&<OfflineAttachmentPanel {...props}/>}
 {site&&<><article><strong>{t('Evidence checklist')}</strong><p>{t('Landmark')}: {t(site.checklist.landmark?'Yes':'No')} · {t('Approximate location')}: {t(site.checklist.approximate_location?'Yes':'No')} · {t('Photo')}: {t(site.checklist.photo?'Yes':'No')}</p>{site.location&&<p>{site.location.landmark||'—'}{site.location.latitude!=null&&site.location.longitude!=null?' · '+site.location.latitude+', '+site.location.longitude:''}</p>}</article>{site.photos.map(p=><article key={p.id}><span>{t('Citizen-reported photo — unverified')}</span><button type="button" disabled={a.busy} onClick={()=>void a.run(async()=>{const result=await a.api<{image_base64?:string;image_url?:string}>(base(id)+'/'+encodeURIComponent(p.id));Loaded(old=>({...old,[p.id]:result.image_url||('data:image/jpeg;base64,'+(result.image_base64||''))}))})}>{t('Load photo')}</button>{loaded[p.id]&&<img alt={t('Citizen-reported photo — unverified')} src={loaded[p.id]}/>}</article>)}
 {props.owner&&site.can_edit&&<form onSubmit={save}><fieldset disabled={a.busy||photoBusy}><SiteLocation key={id} lang={props.lang} value={{lat,lon,landmark}} onChange={v=>{Lat(v.lat);Lon(v.lon);L(v.landmark);A(false)}}/><label>{t('Photo')}<input type="file" accept="image/jpeg,image/png" onChange={e=>{const file=e.target.files?.[0];e.target.value='';void pick(file)}}/></label>{photo&&<><img alt={t('Photo')} src={'data:image/jpeg;base64,'+photo}/><button type="button" onClick={()=>P('')}>{t('Remove evidence')}</button></>}{fileError&&<p role="alert">{t(fileError)}</p>}<label className="civic-access-check"><input type="checkbox" checked={agreed} required onChange={e=>A(e.target.checked)}/>{t('I consent to authorized officers viewing this evidence.')}</label><button disabled={!agreed||photoBusy}>{t('Save site evidence')}</button></fieldset></form>}</>}
 </section>;
}
type Incident={id:string;category:string;department:string;area?:string|null;status:string;subscribed:boolean;affected:boolean;supported:boolean;support_count:number;distance_km?:number};
type CommunityPage={incidents:Incident[];has_more:boolean;subscriptions:{id:string}[]};
type CommunityConsentCase={grievance_id:string;tracking_reference:string;status:string;eligible:boolean;consented:boolean;photos_consented:boolean;publication_status:string};
export function CommunityIncidents(props:Props&{onStart:()=>void}){
 const a=useActions(props),t=a.t;const [data,D]=useState<CommunityPage|null>(null),[offset,O]=useState(0),[filter,F]=useState('');
 const [mine,Mine]=useState<CommunityConsentCase[]|null>(null);
 const [nearby,Nearby]=useState<{latitude:number;longitude:number}|null>(null),[radiusKm,RadiusKm]=useState(5),[locating,Locating]=useState(false),[locationMessage,LocationMessage]=useState('');
 const load=async(n:number,point=nearby,radius=radiusKm)=>{
  const params=new URLSearchParams({offset:String(n)});
  if(point){params.set('latitude',String(point.latitude));params.set('longitude',String(point.longitude));params.set('radius_km',String(radius))}
  D(await a.api<CommunityPage>('/citizen/community-incidents?'+params.toString()));O(n);
 };
 const useMyLocation=()=>{
  if(!navigator.geolocation){LocationMessage(t('Location is not supported by this browser.'));return}
  Locating(true);LocationMessage('');
  navigator.geolocation.getCurrentPosition(position=>{
   const point={latitude:position.coords.latitude,longitude:position.coords.longitude};
   Nearby(point);
   void a.run(async()=>{try{await load(0,point,radiusKm)}catch{LocationMessage(t('Nearby grievances could not be loaded. Please retry.'))}finally{Locating(false)}});
  },error=>{
   LocationMessage(t(error.code===error.PERMISSION_DENIED?'Location permission was denied.':error.code===error.TIMEOUT?'Location request timed out.':'Unable to determine your location.'));
   Locating(false);
  },{enableHighAccuracy:false,timeout:12000,maximumAge:300000});
 };
 const loadMine=()=>a.run(async()=>Mine(await a.api<CommunityConsentCase[]>('/citizen/community-consents')));
 const setConsent=(item:CommunityConsentCase,enabled:boolean)=>void a.run(async()=>{
  await a.api('/citizen/grievances/'+encodeURIComponent(item.grievance_id)+'/community-consent','PUT',{enabled});
  Mine(await a.api<CommunityConsentCase[]>('/citizen/community-consents'));
 },enabled?'Public sharing consent saved':'Public sharing consent withdrawn');
 const setPhotoConsent=(item:CommunityConsentCase,enabled:boolean)=>void a.run(async()=>{await a.api('/citizen/grievances/'+encodeURIComponent(item.grievance_id)+'/community-consent','PUT',{enabled:true,include_photos:enabled});Mine(await a.api<CommunityConsentCase[]>('/citizen/community-consents'))},enabled?'Photo-sharing consent saved':'Photo-sharing consent withdrawn');
 const change=(pid:string,enabled:boolean,affected=false)=>void a.run(async()=>{await a.api('/citizen/community-incidents/'+encodeURIComponent(pid)+'/subscription','PUT',{enabled,affected});await load(offset)},'Action completed successfully.');
 const support=(pid:string,enabled:boolean)=>void a.run(async()=>{await a.api('/citizen/community-incidents/'+encodeURIComponent(pid)+'/support','PUT',{enabled});await load(offset)},'Support updated');
 return <section className="civic-access-panel"><h3>{t('Already reported nearby?')}</h3><p>{t('Find an existing public issue, support it or subscribe to updates. If your problem is different, register a separate grievance.')}</p>
 <div className="civic-access-row"><button disabled={a.busy} onClick={()=>void a.run(()=>load(0))}>{t('Refresh')}</button><button type="button" disabled={a.busy||locating} onClick={useMyLocation}>{locating?t('Finding your location…'):t('Use my location')}</button>{nearby&&<><label>{t('Search radius')}<select value={String(radiusKm)} disabled={a.busy} onChange={e=>{const value=Number(e.target.value);RadiusKm(value);void a.run(()=>load(0,nearby,value))}}><option value="1">1 km</option><option value="3">3 km</option><option value="5">5 km</option><option value="10">10 km</option><option value="25">25 km</option><option value="50">50 km</option></select></label><button type="button" className="civic-outline" disabled={a.busy} onClick={()=>{Nearby(null);void a.run(()=>load(0,null,radiusKm))}}>{t('Clear nearby filter')}</button></>}</div>
 {locationMessage&&<p role="status">{locationMessage}</p>}
 <div className="civic-access-row"><button type="button" className="civic-outline" onClick={props.onStart}>{t('Register an independent complaint')}</button><button type="button" disabled={a.busy} onClick={loadMine}>{t('Manage my public-sharing consent')}</button></div>
 {mine&&<section><h4>{t('Your public-sharing choices')}</h4><p>{t('Submitting a grievance to the department is separate from publishing a privacy-protected summary. Public sharing is optional and can be withdrawn.')}</p>{mine.map(item=><article key={item.grievance_id}><strong>{item.tracking_reference}</strong><p>{t(item.status.replaceAll('_',' '))} · {t(item.publication_status.replaceAll('_',' '))}</p>{item.eligible?<><button type="button" disabled={a.busy} onClick={()=>setConsent(item,!item.consented)}>{t(item.consented?'Withdraw public-sharing consent':'Allow privacy-protected public sharing')}</button>{item.consented&&<button type="button" disabled={a.busy} onClick={()=>setPhotoConsent(item,!item.photos_consented)}>{t(item.photos_consented?'Withdraw photo-sharing consent':'Allow approved photos in public feed')}</button>}</>:<small>{t('Not eligible for public sharing because this grievance requires privacy protection or is otherwise restricted.')}</small>}</article>)}</section>}
 <label>{t('Search loaded records')}<input value={filter} maxLength={100} onChange={e=>F(e.target.value)}/></label>{a.notice}
 {data&&<><div className="civic-access-row"><button disabled={a.busy||offset===0} onClick={()=>void a.run(()=>load(Math.max(0,offset-30)))}>{t('Previous page')}</button><button disabled={a.busy||!data.has_more} onClick={()=>void a.run(()=>load(offset+30))}>{t('Next page')}</button></div>{!data.incidents.length&&<p>{t('No records.')}</p>}{data.incidents.filter(x=>[x.category,x.department,x.area].join(' ').toLowerCase().includes(filter.trim().toLowerCase())).map(x=><article key={x.id}><strong>{t(x.category)}</strong><p>{t(x.department)}{x.area?' · '+x.area:''}</p><span>{t(x.subscribed?'Subscribed':'Not subscribed')}{x.affected?' · '+t('Affected'):''} · {x.support_count} {t('supporters')}{typeof x.distance_km==='number'?' · '+x.distance_km.toFixed(1)+' km '+t('away'):''}</span><div className="civic-access-row"><button disabled={a.busy} onClick={()=>support(x.id,!x.supported)}>{t(x.supported?'Withdraw support':'Support this issue')}</button><button disabled={a.busy} onClick={()=>change(x.id,!x.subscribed)}>{t(x.subscribed?'Unsubscribe':'Subscribe to updates')}</button>{!x.affected&&<button disabled={a.busy} onClick={()=>change(x.id,true,true)}>{t('I am also affected')}</button>}{x.affected&&<button disabled={a.busy} onClick={()=>change(x.id,true,false)}>{t('Clear affected status')}</button>}</div></article>)}{data.subscriptions.filter(x=>!data.incidents.some(i=>i.id===x.id)).map((x,i)=><article key={x.id}><span>{t('Other subscription')} {i+1}</span><button disabled={a.busy} onClick={()=>change(x.id,false)}>{t('Unsubscribe')}</button></article>)}</>}
 <CommunityActivities {...props}/>
 <CommunityContributionProfile {...props}/>
 <ServiceRatings {...props}/>
 </section>;
}

type Target={id:string;name:string;department:string;recommended:boolean};
type TransferRow={id:string;source_category:string;target_category:string;source_department?:string|null;target_department:string;requested_by?:string|null;requested_at?:string|null;reason:string;reference?:string;can_decide:boolean;can_cancel:boolean;due_at:string|null};
export function JurisdictionTransfers(props:CaseProps){
 const a=useActions(props),t=a.t;const [id,I]=useState(''),[options,O]=useState<{version:number;options:Target[]}|null>(null),[category,C]=useState(''),[reason,R]=useState('incorrect_department'),[rows,Rows]=useState<TransferRow[]|null>(null),[offset,Offset]=useState(0);
 const path='/officer/grievances/'+encodeURIComponent(id);
 const load=async(n:number)=>{Rows(await a.api<TransferRow[]>('/officer/transfers?offset='+n));Offset(n)};
 const decide=(row:TransferRow,decision:string)=>{if(!window.confirm(t('Submit this human decision?')))return;void a.run(async()=>{await a.api('/officer/transfers/'+encodeURIComponent(row.id)+'/decision','POST',{decision});await load(offset);props.onRefresh()},'Action completed successfully.')};
 function submit(e:FormEvent){e.preventDefault();if(!options||!category||!id||!window.confirm(t('Submit this human decision?')))return;void a.run(async()=>{await a.api(path+'/transfer','POST',{version:options.version,category_id:category,reason});O(null);C('');await load(0)},'Action completed successfully.')}
 return <section className="civic-access-panel"><h3>{t('Jurisdiction transfers')}</h3><p>{t('Correct ordinary unassigned triage cases. A different authorized receiving reviewer must accept. Tracking and the original deadline are preserved.')}</p><CasePicker {...props} cases={props.cases.filter(c=>c.status==='triage')} id={id} onChange={v=>{I(v);O(null);C('')}} disabled={a.busy}/><button disabled={!id||a.busy} onClick={()=>void a.run(async()=>{O(null);C('');O(await a.api(path+'/transfer-options'))})}>{t('Load routing recommendations')}</button>{options&&<form onSubmit={submit}><fieldset disabled={a.busy}><label>{t('Category')}<select value={category} required onChange={e=>C(e.target.value)}><option value="">{t('Select category')}</option>{[...options.options].sort((a,b)=>Number(b.recommended)-Number(a.recommended)).map(c=><option key={c.id} value={c.id}>{t(c.name)} · {t(c.department)}{c.recommended?' · '+t('Recommended'):''}</option>)}</select></label><label>{t('Reason code')}<select value={reason} onChange={e=>R(e.target.value)}>{['incorrect_department','incorrect_category','jurisdiction_mismatch'].map(s=><option key={s} value={s}>{t(s.replaceAll('_',' '))}</option>)}</select></label><button disabled={!category}>{t('Request transfer')}</button></fieldset></form>}
 <h3>{t('Pending transfer requests')}</h3><div className="civic-access-row"><button disabled={a.busy} onClick={()=>void a.run(()=>load(0))}>{t('Refresh queue')}</button><button disabled={a.busy||offset===0} onClick={()=>void a.run(()=>load(Math.max(0,offset-30)))}>{t('Previous page')}</button><button disabled={a.busy||(rows?.length||0)<30} onClick={()=>void a.run(()=>load(offset+30))}>{t('Next page')}</button></div>{rows?.length===0&&<p>{t('No records.')}</p>}{rows?.map(r=><article key={r.id}><strong>{t(r.source_category)} → {t(r.target_category)}</strong><p>{r.source_department?t(r.source_department)+' → ':''}{t(r.target_department)} · {t(r.reason.replaceAll('_',' '))}</p>{r.requested_by&&<p>{t('Requested by')}: {r.requested_by}</p>}{r.requested_at&&<p>{t('Requested at')}: {new Date(r.requested_at).toLocaleString(props.lang)}</p>}{r.reference&&<p>{r.reference}</p>}<p>{t('Due')}: {r.due_at?new Date(r.due_at).toLocaleString(props.lang):'—'}</p><div className="civic-access-row">{r.can_decide&&<><button disabled={a.busy} onClick={()=>decide(r,'accept')}>{t('Accept transfer')}</button><button disabled={a.busy} onClick={()=>decide(r,'reject')}>{t('Reject transfer')}</button></>}{r.can_cancel&&<button disabled={a.busy} onClick={()=>decide(r,'cancel')}>{t('Cancel transfer')}</button>}</div></article>)}{a.notice}</section>;
}

type PublicActivity={id:string;title:string;description:string;activity_type:string;department_id:string;locality:string;starts_at:string;ends_at:string;capacity:number|null;status:string;completion_summary?:string|null;volunteers:number};
export function CommunityActivities(props:Props){
 const a=useActions(props),t=a.t;
 const [rows,R]=useState<PublicActivity[]|null>(null);
 const refresh=async()=>{const value=await a.api<{activities:PublicActivity[]}>('/community/activities');R(value.activities)};
 const load=()=>void a.run(refresh);
 const join=(id:string)=>void a.run(async()=>{await a.api('/citizen/community-activities/'+encodeURIComponent(id)+'/volunteer','PUT',{enabled:true});await refresh()},'Volunteer registration saved');
 return <section className="civic-access-panel">
  <h3>{t('Help My Locality')}</h3>
  <p>{t('Discover government-published local improvement activities and register as a volunteer. Only authorized government departments can create activities.')}</p>
  <button type="button" disabled={a.busy} onClick={load}>{t('Load community activities')}</button>
  {rows?.length===0&&<p>{t('No activities are currently published.')}</p>}
  {rows?.map(row=><article key={row.id}>
   <strong>{t(row.title)}</strong><p>{t(row.activity_type.replaceAll('_',' '))} · {row.locality}</p>
   <p>{row.description}</p><p>{new Date(row.starts_at).toLocaleString(props.lang)} – {new Date(row.ends_at).toLocaleString(props.lang)}</p>
   <small>{row.volunteers} {t('volunteers registered')}{row.capacity?' · '+row.capacity+' '+t('places'):''}</small>
   {row.completion_summary&&<p>{row.completion_summary}</p>}
   {row.status==='published'&&<div className="civic-access-row"><button type="button" disabled={a.busy} onClick={()=>join(row.id)}>{t('Join as volunteer')}</button></div>}
  </article>)}
  {a.notice}
 </section>;
}

type ManagedDepartment={id:string;name:string};
type ManagedActivity={id:string;title:string;locality:string;starts_at:string;ends_at:string;status:string};
type VolunteerRow={user_id:string;display_name:string;status:string};
export function DepartmentCommunityActivities(props:Props){
 const a=useActions(props),t=a.t;
 const [departments,D]=useState<ManagedDepartment[]>([]),[rows,R]=useState<ManagedActivity[]>([]);
 const [department,Department]=useState(''),[title,Title]=useState(''),[description,Description]=useState('');
 const [kind,Kind]=useState('cleanliness_drive'),[locality,Locality]=useState('');
 const [starts,Starts]=useState(''),[ends,Ends]=useState(''),[capacity,Capacity]=useState('20');
 const [selected,Selected]=useState(''),[volunteers,Volunteers]=useState<VolunteerRow[]>([]);
 const refresh=async()=>{const [ds,as]=await Promise.all([
  a.api<ManagedDepartment[]>('/department/community-activities/departments'),
  a.api<ManagedActivity[]>('/department/community-activities')]);D(ds);R(as);if(ds[0]&&!department)Department(ds[0].id)};
 const load=()=>void a.run(refresh);
 const roster=(id:string)=>void a.run(async()=>{Selected(id);Volunteers(await a.api<VolunteerRow[]>('/department/community-activities/'+encodeURIComponent(id)+'/volunteers'))});
 const verify=(id:string,user:string)=>void a.run(async()=>{await a.api('/department/community-activities/'+encodeURIComponent(id)+'/volunteers/'+encodeURIComponent(user)+'/verification','PUT',{verified:true});Volunteers(await a.api<VolunteerRow[]>('/department/community-activities/'+encodeURIComponent(id)+'/volunteers'))},'Volunteer participation verified');
 const complete=(id:string)=>{const summary=window.prompt(t('Enter a short completion summary'));if(!summary?.trim())return;void a.run(async()=>{await a.api('/department/community-activities/'+encodeURIComponent(id)+'/complete','PUT',{summary:summary.trim()});await refresh()},'Activity completion verified')};
 const submit=(e:FormEvent)=>{e.preventDefault();void a.run(async()=>{
  await a.api('/department/community-activities','POST',{department_id:department,title,description,
   activity_type:kind,locality,starts_at:new Date(starts).toISOString(),ends_at:new Date(ends).toISOString(),
   capacity:capacity?Number(capacity):null});
  Title('');Description('');Locality('');Starts('');Ends('');await refresh();
 },'Government activity published')};
 return <section className="civic-access-panel"><h3>{t('Community activity management')}</h3>
  <p>{t('Only department-authorized staff can create and publish activities. Citizens can browse and volunteer.')}</p>
  <button type="button" disabled={a.busy} onClick={load}>{t('Load department activities')}</button>
  {departments.length>0&&<form onSubmit={submit}><fieldset disabled={a.busy}>
   <label>{t('Department')}<select value={department} onChange={e=>Department(e.target.value)}>{departments.map(d=><option key={d.id} value={d.id}>{d.name}</option>)}</select></label>
   <label>{t('Activity title')}<input required minLength={4} maxLength={180} value={title} onChange={e=>Title(e.target.value)}/></label>
   <label>{t('Description')}<textarea required minLength={10} maxLength={3000} value={description} onChange={e=>Description(e.target.value)}/></label>
   <label>{t('Activity type')}<select value={kind} onChange={e=>Kind(e.target.value)}>{['cleanliness_drive','tree_planting','awareness_campaign','neighbourhood_improvement','other'].map(x=><option key={x} value={x}>{t(x.replaceAll('_',' '))}</option>)}</select></label>
   <label>{t('Locality')}<input required minLength={2} maxLength={120} value={locality} onChange={e=>Locality(e.target.value)}/></label>
   <label>{t('Starts at')}<input required type="datetime-local" value={starts} onChange={e=>Starts(e.target.value)}/></label>
   <label>{t('Ends at')}<input required type="datetime-local" value={ends} onChange={e=>Ends(e.target.value)}/></label>
   <label>{t('Volunteer capacity')}<input type="number" min="1" max="10000" value={capacity} onChange={e=>Capacity(e.target.value)}/></label>
   <button disabled={!department||!title.trim()||!description.trim()||!locality.trim()||!starts||!ends}>{t('Publish activity')}</button>
  </fieldset></form>}
  {rows.map(row=><article key={row.id}><strong>{row.title}</strong><p>{row.locality} · {t(row.status)}</p>
   <div className="civic-access-row"><button type="button" disabled={a.busy} onClick={()=>roster(row.id)}>{t('View volunteers')}</button>{row.status==='published'&&<button type="button" disabled={a.busy} onClick={()=>complete(row.id)}>{t('Verify activity completion')}</button>}</div>
   {selected===row.id&&volunteers.map(v=><div key={v.user_id} className="civic-access-row"><span>{v.display_name} · {t(v.status)}</span>{v.status!=='verified'&&<button type="button" disabled={a.busy} onClick={()=>verify(row.id,v.user_id)}>{t('Verify participation')}</button>}</div>)}
  </article>)}
  {a.notice}
 </section>;
}

type ContributionData={counts:{resolved_grievances:number;issues_supported:number;activities_joined:number;improvements_verified:number};visibility:Record<string,boolean>;public_profile_id:string|null};
export function CommunityContributionProfile(props:Props){
 const a=useActions(props),t=a.t;
 const [data,D]=useState<ContributionData|null>(null);
 const load=()=>void a.run(async()=>D(await a.api<ContributionData>('/citizen/community-profile')));
 const toggle=(key:string,value:boolean)=>{if(!data)return;D({...data,visibility:{...data.visibility,[key]:value}})};
 const save=()=>void a.run(async()=>{if(!data)return;await a.api('/citizen/community-profile/visibility','PUT',data.visibility);D(await a.api<ContributionData>('/citizen/community-profile'))},'Contribution visibility saved');
 return <section className="civic-access-panel"><h3>{t('Civic contribution profile')}</h3>
  <p>{t('Your contribution totals are based on recorded outcomes and verified participation, not likes or unverified posts.')}</p>
  <button type="button" disabled={a.busy} onClick={load}>{t('Load my contribution profile')}</button>
  {data&&<><div className="civic-access-row"><span>{t('Resolved grievances')}: <strong>{data.counts.resolved_grievances}</strong></span><span>{t('Issues supported')}: <strong>{data.counts.issues_supported}</strong></span><span>{t('Activities joined')}: <strong>{data.counts.activities_joined}</strong></span><span>{t('Verified improvements')}: <strong>{data.counts.improvements_verified}</strong></span></div>
   <h4>{t('Public profile visibility')}</h4>
   {([['public','Make my contribution profile public'],['resolved_grievances','Show resolved grievances'],['issues_supported','Show issues supported'],['activities_joined','Show activities joined'],['improvements_verified','Show verified improvements']] as [string,string][]).map(([key,label])=><label className="civic-access-check" key={key}><input type="checkbox" checked={data.visibility[key]===true} onChange={e=>toggle(key,e.target.checked)}/><span>{t(label)}</span></label>)}
   <button type="button" disabled={a.busy} onClick={save}>{t('Save visibility')}</button>{data.public_profile_id&&<p><a href={'/community/profile/'+encodeURIComponent(data.public_profile_id)}>{t('View my public contribution profile')}</a></p>}
  </>}
  {a.notice}
 </section>;
}

type RateCase={grievance_id:string;tracking_reference:string;status:string};
type RatingState={resolution_available:boolean;interaction_available:boolean;ratings:{rating_type:string;rating:number;resolution_state?:string;comment?:string|null}[]};
export function ServiceRatings(props:Props){
 const a=useActions(props),t=a.t;
 const [cases,Cases]=useState<RateCase[]>([]),[selected,Selected]=useState(''),[options,Options]=useState<RatingState|null>(null);
 const [kind,Kind]=useState<'resolution'|'interaction'>('resolution'),[rating,Rating]=useState('5');
 const [outcome,Outcome]=useState('completely_resolved'),[comment,Comment]=useState('');
 const load=()=>void a.run(async()=>Cases(await a.api<RateCase[]>('/citizen/grievances')));
 const choose=(id:string)=>void a.run(async()=>{Selected(id);Options(null);const value=await a.api<RatingState>('/citizen/grievances/'+encodeURIComponent(id)+'/rating-options');Options(value);Kind(value.resolution_available?'resolution':'interaction');Comment('')});
 const submit=()=>void a.run(async()=>{await a.api('/citizen/grievances/'+encodeURIComponent(selected)+'/ratings','POST',{rating_type:kind,rating:Number(rating),resolution_state:kind==='resolution'?outcome:null,comment:comment||null});Options(await a.api<RatingState>('/citizen/grievances/'+encodeURIComponent(selected)+'/rating-options'))},'Service feedback saved');
 return <section className="civic-access-panel service-ratings-panel"><h3>{t('Rate the government service')}</h3>
  <p>{t('Rate resolution quality after a grievance is resolved, and rate staff interaction after a recorded department interaction. These are separate ratings.')}</p>
  <button type="button" disabled={a.busy} onClick={load}>{t('Load my grievances for rating')}</button>
  {cases.map(item=><article className="service-rating-case" key={item.grievance_id}><div className="service-rating-case-heading"><strong>{item.tracking_reference}</strong><span>{t(item.status.replaceAll('_',' '))}</span></div><button type="button" disabled={a.busy} aria-expanded={selected===item.grievance_id&&options!==null} onClick={()=>choose(item.grievance_id)}>{t('Rate this service')}</button>
   {selected===item.grievance_id&&options&&<div className="service-rating-form"><label>{t('Feedback type')}<select value={kind} onChange={e=>Kind(e.target.value as 'resolution'|'interaction')}><option value="resolution" disabled={!options.resolution_available}>{t('Resolution quality')}</option><option value="interaction" disabled={!options.interaction_available}>{t('Staff interaction')}</option></select></label>
    <label>{t('Rating')}<select value={rating} onChange={e=>Rating(e.target.value)}>{[1,2,3,4,5].map(v=><option key={v} value={v}>{v} / 5</option>)}</select></label>
    {kind==='resolution'&&<label>{t('Was the issue resolved?')}<select value={outcome} onChange={e=>Outcome(e.target.value)}><option value="completely_resolved">{t('Completely resolved')}</option><option value="partially_resolved">{t('Partially resolved')}</option><option value="not_resolved">{t('Not resolved')}</option></select></label>}
    <label>{t('Optional comments')}<textarea maxLength={2000} value={comment} onChange={e=>Comment(e.target.value)}/></label>
    <button type="button" disabled={a.busy||(kind==='resolution'&&!options.resolution_available)||(kind==='interaction'&&!options.interaction_available)} onClick={submit}>{t('Submit rating')}</button>
    {options.ratings.map(r=><p key={r.rating_type}>{t(r.rating_type)}: {r.rating}/5 {r.resolution_state?t(r.resolution_state.replaceAll('_',' ')):''}</p>)}
   </div>}
  </article>)}
  {a.notice}
 </section>;
}

type ReviewPhoto={id:string;phase:string;status:string;data_url:string};
type ReviewIncident={id:string;category:string;department:string;area:string|null;verification_status:string;photos:ReviewPhoto[]};
export function CommunityVerificationDesk(props:Props){
 const a=useActions(props),t=a.t;const [rows,Rows]=useState<ReviewIncident[]>([]);const [publicationRows,PublicationRows]=useState<{grievance_id:string;category:string;department:string;status:string;created_at:string|null;suggested_public_summary:string}[]>([]);
 const [queueError,QueueError]=useState('');const [reviewError,ReviewError]=useState('');const [managementRows,ManagementRows]=useState<{grievance_id:string;public_id:string;category:string;department:string;publication_status:'published'|'expired'|'withdrawn';consent_active:boolean;expires_at:string|null;public_summary:string|null}[]>([]);const [queueLoading,QueueLoading]=useState(false);const [reviewLoading,ReviewLoading]=useState(false);const [decisions,Decisions]=useState<Record<string,'verified'|'rejected'|'inconclusive'>>({});
 const [states,States]=useState<Record<string,string>>({});const [notes,Notes]=useState<Record<string,string>>({});const [publicSummaries,PublicSummaries]=useState<Record<string,string>>({});
 const refresh=async()=>{QueueLoading(true);ReviewLoading(true);QueueError('');ReviewError('');const [p,r,m]=await Promise.allSettled([a.api<{incidents:typeof publicationRows}>('/department/community-public-incidents/publication-queue'),a.api<{incidents:ReviewIncident[]}>('/department/community-public-incidents/review'),a.api<{publications:typeof managementRows}>('/department/community-public-incidents/publication-management')]);if(p.status==='fulfilled'){PublicationRows(p.value.incidents||[]);QueueError('')}else QueueError(errorMessage(p.reason));if(r.status==='fulfilled'){Rows(r.value.incidents||[]);States(Object.fromEntries((r.value.incidents||[]).map(x=>[x.id,x.verification_status])));Decisions({});ReviewError('')}else ReviewError(errorMessage(r.reason));if(m.status==='fulfilled')ManagementRows(m.value.publications||[]);else QueueError(errorMessage(m.reason));QueueLoading(false);ReviewLoading(false)};
 useEffect(()=>{void refresh()},[props.token]);
 const load=()=>void a.run(refresh);
 const publish=(id:string)=>void a.run(async()=>{await a.api('/department/community-public-incidents/'+encodeURIComponent(id)+'/publication','PUT',{enabled:true,public_summary:publicSummaries[id]});await refresh()},'Grievance approved for public community publication');
 const changePublication=(id:string,enabled:boolean,summary?:string|null)=>void a.run(async()=>{await a.api('/department/community-public-incidents/'+encodeURIComponent(id)+'/publication','PUT',{enabled,public_summary:enabled?(summary||'A department-approved civic issue has been reported in this locality.'):null});await refresh()},enabled?'Community publication renewed':'Community publication withdrawn');
 const save=(item:ReviewIncident)=>void a.run(async()=>{const photos=item.photos.filter(p=>decisions[p.id]).map(p=>({evidence_id:p.id,status:decisions[p.id]}));const status=states[item.id]||'pending';await a.api('/department/community-public-incidents/'+encodeURIComponent(item.id)+'/verification','PUT',{issue_status:status==='pending'?null:status,photos,note:notes[item.id]||null});await load()},'Public verification decision saved');
 return <section className="civic-access-panel"><h3>{t('Community trust and verification')}</h3><p>{t('Review privacy-safe public summaries and evidence. Photo approval and issue verification are separate decisions; automated signals alone are not proof. Approve a photo only if it contains no identifiable faces, vehicle plates, private addresses, documents or personal details.')}</p>
  <button type="button" disabled={a.busy||queueLoading||reviewLoading} onClick={load}>{t('Refresh community review')}</button>
  <h4>{t('Publication status overview')}</h4>
  <div className="civic-access-row" aria-live="polite">
   <article><strong>{queueLoading?'…':queueError?'—':publicationRows.length}</strong><p>{t('Awaiting approval')}</p></article>
   <article><strong>{reviewLoading?'…':reviewError?'—':rows.length}</strong><p>{t('Published and under review')}</p></article>
   <article><strong>{reviewLoading?'…':reviewError?'—':rows.filter(item=>item.verification_status==='not_verified').length}</strong><p>{t('Not verified')}</p></article>
  </div>
  <p>{t('Withdrawn publications are excluded from the public feed and are not counted as awaiting approval.')}</p>
  <h4>{t('Citizen-consented grievances awaiting publication')}</h4>
  {queueLoading&&<p>{t('Loading publication queue…')}</p>}{!!queueError&&<p role="alert">{t('Publication queue unavailable')}: {queueError}</p>}
  {!queueLoading&&!queueError&&!publicationRows.length&&<p>{t('No eligible citizen-consented grievances are awaiting publication in your department.')}</p>}
  {publicationRows.map(item=><article key={item.grievance_id}><strong>{t(item.category)}</strong><p>{item.department} · {t(item.status.replaceAll('_',' '))}</p><p>{item.created_at?new Date(item.created_at).toLocaleString(props.lang):''}</p><label>{t('Privacy-safe public summary')}<textarea minLength={20} maxLength={600} value={publicSummaries[item.grievance_id]??item.suggested_public_summary} onChange={e=>PublicSummaries({...publicSummaries,[item.grievance_id]:e.target.value})}/></label><button type="button" disabled={a.busy||(publicSummaries[item.grievance_id]??item.suggested_public_summary).trim().length<20} onClick={()=>publish(item.grievance_id)}>{t('Approve for public community')}</button></article>)}
  <h4>{t('Manage published community posts')}</h4>
  {!managementRows.length&&!queueLoading&&<p>{t('No published, expired or withdrawn community posts are available for management.')}</p>}
  {managementRows.map(item=><article key={item.public_id}><strong>{t(item.category)}</strong><p>{item.department} · {t(item.publication_status.replaceAll('_',' '))}</p><p>{item.expires_at?t('Expires')+': '+new Date(item.expires_at).toLocaleString(props.lang):t('Expiry unavailable')}</p>{!item.consent_active&&<p role="alert">{t('Citizen public-sharing consent is no longer active. This post cannot be renewed.')}</p>}<label>{t('Approved public summary')}<textarea minLength={20} maxLength={600} value={publicSummaries[item.grievance_id]??item.public_summary??''} onChange={e=>PublicSummaries({...publicSummaries,[item.grievance_id]:e.target.value})}/></label>{item.publication_status==='published'&&<button type="button" disabled={a.busy} onClick={()=>changePublication(item.grievance_id,false)}>{t('Withdraw public post')}</button>}{item.publication_status!=='published'&&<button type="button" disabled={a.busy||!item.consent_active||(publicSummaries[item.grievance_id]??item.public_summary??'').trim().length<20} onClick={()=>changePublication(item.grievance_id,true,publicSummaries[item.grievance_id]??item.public_summary)}>{t(item.publication_status==='expired'?'Renew public post':'Republish to Community')}</button>}</article>)}
{reviewLoading&&<p>{t('Loading published review items…')}</p>}{!!reviewError&&<p role="alert">{t('Published review queue unavailable')}: {reviewError}</p>}
  {rows.map(item=><article key={item.id}><strong>{t(item.category)}</strong><p>{item.department}{item.area?' · '+item.area:''}</p><p>{t('Issue status')}: {t(item.verification_status.replaceAll('_',' '))}</p>
   {!!item.photos.length&&<div className="community-review-photos">{item.photos.map(photo=><figure key={photo.id}><img src={photo.data_url} alt={photo.phase+' evidence for authorized review'}/><figcaption>{t(photo.phase)} · {t(photo.status)}</figcaption><select value={decisions[photo.id]||photo.status} onChange={e=>Decisions({...decisions,[photo.id]:e.target.value as 'verified'|'rejected'|'inconclusive'})}><option value="unverified">{t('Unreviewed')}</option><option value="verified">{t('Approve photo for public display')}</option><option value="rejected">{t('Reject photo')}</option><option value="inconclusive">{t('Photo inconclusive')}</option></select></figure>)}</div>}
   <label>{t('Issue verification decision')}<select value={states[item.id]||'pending'} onChange={e=>States({...states,[item.id]:e.target.value})}><option value="pending" disabled>{t('Pending')}</option><option value="reviewed">{t('Reviewed')}</option><option value="verified" disabled={(states[item.id]||item.verification_status)==="pending"}>{t('Verified')}</option><option value="needs_more_evidence">{t('Needs more evidence')}</option><option value="not_verified">{t('Not verified')}</option></select></label>
   <label>{t('Internal review note')}<textarea maxLength={1000} value={notes[item.id]||''} onChange={e=>Notes({...notes,[item.id]:e.target.value})}/></label>
   <button type="button" disabled={a.busy||(!item.photos.some(p=>decisions[p.id])&&(states[item.id]||item.verification_status)==='pending')} onClick={()=>save(item)}>{t('Save review decision')}</button>
  </article>)}
  {a.notice}
 </section>;
}
