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
export function AssistedHelpdesk(props:Props){
 const a=useActions(props),t=a.t;
 const [rows,R]=useState<Catalog[]>([]),[offset,O]=useState(0),[code,C]=useState(''),[description,D]=useState(''),[locality,L]=useState(''),[category,G]=useState(''),[approved,A]=useState(false),[language,Language]=useState(props.lang);
 const load=(next:number)=>a.run(async()=>{R(await a.api<Catalog[]>('/admin/assisted-categories?offset='+next));O(next);G('')});
 function submit(e:FormEvent){e.preventDefault();if(!approved||!code.trim()||!description.trim()||!locality.trim()||!category)return;void a.run(async()=>{await a.api('/admin/assisted-drafts','POST',{code:code.trim(),draft:{language,input_mode:'manual',transcript:null,draft_fields:{description:description.trim(),locality_reference:locality.trim(),category_candidate:category}}});C('');D('');L('');G('');A(false)},'Citizen draft ready for review')}
 return <section className="civic-access-panel"><h3>{t('Assisted registration')}</h3><p>{t('Prepare a draft only with a valid citizen consent code. Do not enter protected complaints or request a password.')}</p><div className="civic-access-row"><button disabled={a.busy} onClick={()=>void load(0)}>{t('Load categories')}</button><button disabled={a.busy||offset===0} onClick={()=>void load(Math.max(0,offset-100))}>{t('Previous page')}</button><button disabled={a.busy||rows.length<100} onClick={()=>void load(offset+100)}>{t('Next page')}</button></div><form onSubmit={submit}><fieldset disabled={a.busy}><label>{t('One-time code')}<input type="password" value={code} onChange={e=>C(e.target.value)} autoComplete="off" spellCheck={false} required minLength={32} maxLength={32} pattern="[A-Za-z0-9_\\-]{32}"/></label><label>{t('Language')}<select value={language} onChange={e=>Language(e.target.value)}>{[['en','English'],['hi','हिन्दी'],['mr','मराठी'],['gu','ગુજરાતી'],['te','తెలుగు']].map(([key,label])=><option key={key} value={key}>{label}</option>)}</select></label><label>{t('Description')}<textarea required rows={4} maxLength={10000} value={description} onChange={e=>D(e.target.value)}/></label><label>{t('Locality')}<input required maxLength={100} value={locality} onChange={e=>L(e.target.value)}/></label><label>{t('Category')}<select required value={category} onChange={e=>G(e.target.value)}><option value="">{t('Select category')}</option>{rows.map(c=><option key={c.id} value={c.id}>{t(c.name)} · {t(c.department)}</option>)}</select></label><label className="civic-access-check"><input type="checkbox" checked={approved} onChange={e=>A(e.target.checked)} required/>{t('The citizen has reviewed these draft details with me.')}</label><button disabled={!approved||!category||code.trim().length!==32}>{t('Create assisted draft')}</button></fieldset></form>{a.notice}</section>;
}
type Site={location:{latitude?:number;longitude?:number;landmark?:string}|null;photos:{id:string;verification:string}[];can_edit:boolean;checklist:{landmark:boolean;approximate_location:boolean;photo:boolean}};
function OfflineAttachmentPanel(props:CaseProps) {
 const t=(key:string)=>tr(props.lang,key);
 const [caseId,CaseId]=useState('');
 const [file,FileState]=useState<File|null>(null);
 const [passphrase,Passphrase]=useState('');
 const [binding,Binding]=useState('');
 const [rows,Rows]=useState<OfflineAttachment[]>([]);
 const [message,Message]=useState('');
 const [busy,Busy]=useState(false);
 useEffect(()=>{let active=true;draftSlot(props.token).then(value=>{if(active)Binding(value)}).catch(()=>{if(active)Message('Offline account binding unavailable.')});return()=>{active=false}},[props.token]);
 async function refresh(){if(!binding)return;Rows(await listOfflineAttachments(binding))}
 useEffect(()=>{void refresh().catch(()=>Message('Could not read local evidence queue.'))},[binding]);
 async function stage(){
  if(!file||!caseId||passphrase.length<12||!binding)return;
  Busy(true);Message('');
  try{
   if(await hasOfflineDeviceEncryption())await unlockOfflineDevice(passphrase);
   else await initializeOfflineDevice(passphrase);
   const encryptedBlob=await encryptOfflineBlob(file,passphrase);
   await stageOfflineAttachment({attachmentId:crypto.randomUUID(),accountBinding:binding,
    operationId:crypto.randomUUID(),grievanceId:caseId,file,encryptedBlob});
   FileState(null);await refresh();Message('Evidence encrypted and saved on this device. It has not reached the department yet.');
  }catch(error){Message(error instanceof Error?error.message:'Could not stage evidence.')}
  finally{Busy(false)}
 }
 async function sync(){
  if(!props.online||!binding||passphrase.length<12)return;
  Busy(true);Message('');
  try{const result=await synchronizeOfflineAttachments({accountBinding:binding,passphrase,token:props.token});
   await refresh();Message(result.uploaded+' uploaded; '+result.deferred+' waiting to resume.');
  }catch{Message('Upload outcome is unknown. Reconnect and retry; the same attachment ID will resume the multipart upload.')}
  finally{Busy(false)}
 }
 return <details className="workspace-detail"><summary>{t('Encrypted offline evidence uploads')}</summary>
  <p>{t('Stage evidence while offline. Upload resumes in parts after reconnecting. Evidence remains unverified until reviewed.')}</p>
  <label>{t('Choose grievance')}<select value={caseId} onChange={e=>CaseId(e.target.value)}><option value="">{t('Select grievance')}</option>{props.cases.map(item=><option key={item.id} value={item.id}>{item.reference}</option>)}</select></label>
  <label>{t('Evidence image')}<input type="file" accept="image/jpeg,image/png" onChange={e=>FileState(e.target.files?.[0]||null)}/></label>
  <label>{t('Device passphrase (12+ characters)')}<input type="password" autoComplete="new-password" value={passphrase} onChange={e=>Passphrase(e.target.value)}/></label>
  <div className="civic-access-row"><button type="button" disabled={busy||!file||!caseId||passphrase.length<12||!binding} onClick={()=>void stage()}>{t('Encrypt and save offline')}</button>
  <button type="button" disabled={busy||!props.online||!rows.some(row=>row.state!=='uploaded')||passphrase.length<12} onClick={()=>void sync()}>{t('Resume evidence uploads')}</button></div>
  {rows.map(row=><p key={row.attachmentId}>{row.fileName} · {row.state} · {row.uploadedBytes}/{row.size} bytes</p>)}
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
type Incident={id:string;category:string;department:string;area?:string|null;status:string;subscribed:boolean;affected:boolean};
type CommunityPage={incidents:Incident[];has_more:boolean;subscriptions:{id:string}[]};
export function CommunityIncidents(props:Props&{onStart:()=>void}){
 const a=useActions(props),t=a.t;const [data,D]=useState<CommunityPage|null>(null),[offset,O]=useState(0),[filter,F]=useState('');
 const load=async(n:number)=>{D(await a.api<CommunityPage>('/citizen/community-incidents?offset='+n));O(n)};
 const change=(pid:string,enabled:boolean,affected=false)=>void a.run(async()=>{await a.api('/citizen/community-incidents/'+encodeURIComponent(pid)+'/subscription','PUT',{enabled,affected});await load(offset)},'Action completed successfully.');
 return <section className="civic-access-panel"><h3>{t('Community incidents')}</h3><p>{t('Reviewer-approved summaries only. Subscribing or reporting that you are affected does not register a grievance.')}</p><div className="civic-access-row"><button disabled={a.busy} onClick={()=>void a.run(()=>load(0))}>{t('Refresh')}</button><button type="button" className="civic-outline" onClick={props.onStart}>{t('Register an independent complaint')}</button></div><label>{t('Search loaded records')}<input value={filter} maxLength={100} onChange={e=>F(e.target.value)}/></label>{a.notice}
 {data&&<><div className="civic-access-row"><button disabled={a.busy||offset===0} onClick={()=>void a.run(()=>load(Math.max(0,offset-30)))}>{t('Previous page')}</button><button disabled={a.busy||!data.has_more} onClick={()=>void a.run(()=>load(offset+30))}>{t('Next page')}</button></div>{!data.incidents.length&&<p>{t('No records.')}</p>}{data.incidents.filter(x=>[x.category,x.department,x.area].join(' ').toLowerCase().includes(filter.trim().toLowerCase())).map(x=><article key={x.id}><strong>{t(x.category)}</strong><p>{t(x.department)}{x.area?' · '+x.area:''}</p><span>{t(x.subscribed?'Subscribed':'Not subscribed')}{x.affected?' · '+t('Affected'):''}</span><div className="civic-access-row"><button disabled={a.busy} onClick={()=>change(x.id,!x.subscribed)}>{t(x.subscribed?'Unsubscribe':'Subscribe to updates')}</button>{!x.affected&&<button disabled={a.busy} onClick={()=>change(x.id,true,true)}>{t('I am also affected')}</button>}{x.affected&&<button disabled={a.busy} onClick={()=>change(x.id,true,false)}>{t('Clear affected status')}</button>}</div></article>)}{data.subscriptions.filter(x=>!data.incidents.some(i=>i.id===x.id)).map((x,i)=><article key={x.id}><span>{t('Other subscription')} {i+1}</span><button disabled={a.busy} onClick={()=>change(x.id,false)}>{t('Unsubscribe')}</button></article>)}</>}
 </section>;
}
type Target={id:string;name:string;department:string;recommended:boolean};
type TransferRow={id:string;source_category:string;target_category:string;target_department:string;reason:string;reference?:string;can_decide:boolean;can_cancel:boolean;due_at:string|null};
export function JurisdictionTransfers(props:CaseProps){
 const a=useActions(props),t=a.t;const [id,I]=useState(''),[options,O]=useState<{version:number;options:Target[]}|null>(null),[category,C]=useState(''),[reason,R]=useState('incorrect_department'),[rows,Rows]=useState<TransferRow[]|null>(null),[offset,Offset]=useState(0);
 const path='/officer/grievances/'+encodeURIComponent(id);
 const load=async(n:number)=>{Rows(await a.api<TransferRow[]>('/officer/transfers?offset='+n));Offset(n)};
 const decide=(row:TransferRow,decision:string)=>{if(!window.confirm(t('Submit this human decision?')))return;void a.run(async()=>{await a.api('/officer/transfers/'+encodeURIComponent(row.id)+'/decision','POST',{decision});await load(offset);props.onRefresh()},'Action completed successfully.')};
 function submit(e:FormEvent){e.preventDefault();if(!options||!category||!id||!window.confirm(t('Submit this human decision?')))return;void a.run(async()=>{await a.api(path+'/transfer','POST',{version:options.version,category_id:category,reason});O(null);C('');await load(0)},'Action completed successfully.')}
 return <section className="civic-access-panel"><h3>{t('Jurisdiction transfers')}</h3><p>{t('Correct ordinary unassigned triage cases. A different authorized receiving reviewer must accept. Tracking and the original deadline are preserved.')}</p><CasePicker {...props} cases={props.cases.filter(c=>c.status==='triage')} id={id} onChange={v=>{I(v);O(null);C('')}} disabled={a.busy}/><button disabled={!id||a.busy} onClick={()=>void a.run(async()=>{O(null);C('');O(await a.api(path+'/transfer-options'))})}>{t('Load routing recommendations')}</button>{options&&<form onSubmit={submit}><fieldset disabled={a.busy}><label>{t('Category')}<select value={category} required onChange={e=>C(e.target.value)}><option value="">{t('Select category')}</option>{[...options.options].sort((a,b)=>Number(b.recommended)-Number(a.recommended)).map(c=><option key={c.id} value={c.id}>{t(c.name)} · {t(c.department)}{c.recommended?' · '+t('Recommended'):''}</option>)}</select></label><label>{t('Reason code')}<select value={reason} onChange={e=>R(e.target.value)}>{['incorrect_department','incorrect_category','jurisdiction_mismatch'].map(s=><option key={s} value={s}>{t(s.replaceAll('_',' '))}</option>)}</select></label><button disabled={!category}>{t('Request transfer')}</button></fieldset></form>}
 <h3>{t('Pending transfer requests')}</h3><div className="civic-access-row"><button disabled={a.busy} onClick={()=>void a.run(()=>load(0))}>{t('Refresh queue')}</button><button disabled={a.busy||offset===0} onClick={()=>void a.run(()=>load(Math.max(0,offset-30)))}>{t('Previous page')}</button><button disabled={a.busy||(rows?.length||0)<30} onClick={()=>void a.run(()=>load(offset+30))}>{t('Next page')}</button></div>{rows?.length===0&&<p>{t('No records.')}</p>}{rows?.map(r=><article key={r.id}><strong>{t(r.source_category)} → {t(r.target_category)}</strong><p>{t(r.target_department)} · {t(r.reason.replaceAll('_',' '))}</p>{r.reference&&<p>{r.reference}</p>}<p>{t('Due')}: {r.due_at?new Date(r.due_at).toLocaleString(props.lang):'—'}</p><div className="civic-access-row">{r.can_decide&&<><button disabled={a.busy} onClick={()=>decide(r,'accept')}>{t('Accept transfer')}</button><button disabled={a.busy} onClick={()=>decide(r,'reject')}>{t('Reject transfer')}</button></>}{r.can_cancel&&<button disabled={a.busy} onClick={()=>decide(r,'cancel')}>{t('Cancel transfer')}</button>}</div></article>)}{a.notice}</section>;
}
