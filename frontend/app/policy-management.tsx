'use client';

import {useCallback,useEffect,useState} from 'react';
import {request} from '../lib/api';
import {tr} from '../lib/i18n';
import type {WorkspaceProps} from './workspace-shared';

type Release={version:string;status:string;effective_from?:string|null;effective_until?:string|null};

export default function PolicyManagement({token,lang}:WorkspaceProps){
 const [releases,setReleases]=useState<Release[]>([]);
 const [version,setVersion]=useState('V2');
 const [archive,setArchive]=useState<File|null>(null);
 const [busy,setBusy]=useState(false);
 const [error,setError]=useState('');
 const [notice,setNotice]=useState('');
 const base=(process.env.NEXT_PUBLIC_API_BASE||'http://localhost:8000/api/v1').replace(/\/$/,'');
 const refresh=useCallback(async()=>{
  try{setReleases(await request<Release[]>(token,'/policy-releases'));}
  catch(e){setError(e instanceof Error?e.message:'Could not load policy releases.');}
 },[token]);
 useEffect(()=>{void refresh()},[refresh]);
 async function upload(){
  if(!archive){setError('Choose the policy ZIP archive first.');return;}
  setBusy(true);setError('');setNotice('');
  try{
   const form=new FormData();form.append('file',archive);
   const response=await fetch(base+'/policy-releases/'+encodeURIComponent(version)+'/import',{method:'POST',headers:{Authorization:'Bearer '+token},body:form,cache:'no-store',redirect:'error',credentials:'omit'});
   if(!response.ok){let message='Policy import failed ('+response.status+').';try{const data=await response.json();message=typeof data.detail==='string'?data.detail:message}catch{}throw new Error(message);}
   setNotice(version+' imported as a draft.');setArchive(null);await refresh();
  }catch(e){setError(e instanceof Error?e.message:'Policy import failed.');}
  finally{setBusy(false);}
 }
 async function deactivate(){
  if(!window.confirm('Deactivate the active release and restore the baseline policy for open grievances?'))return;
  setBusy(true);setError('');setNotice('');
  try{await request(token,'/policy-releases/deactivate','POST',{});setNotice('Active release deactivated. Baseline policy restored.');await refresh();}
  catch(e){setError(e instanceof Error?e.message:'Policy deactivation failed.');}
  finally{setBusy(false);}
 }
 async function activate(target:string){
  if(!window.confirm('Activate policy '+target+'? This changes policy evaluation for open grievances.'))return;
  setBusy(true);setError('');setNotice('');
  try{await request(token,'/policy-releases/'+encodeURIComponent(target)+'/activate','POST',{});setNotice(target+' activated.');await refresh();}
  catch(e){setError(e instanceof Error?e.message:'Policy activation failed.');}
  finally{setBusy(false);}
 }
 return <section className="district-insights" aria-labelledby="policy-management-title">
  <div className="insight-heading"><div><h2 id="policy-management-title">{tr(lang,'Policy management')}</h2><p>{tr(lang,'Import, review and activate versioned grievance policy releases.')}</p></div><button type="button" disabled={busy} onClick={()=>void refresh()}>{tr(lang,'Refresh')}</button></div>
  <form onSubmit={e=>{e.preventDefault();void upload()}}>
   <label htmlFor="policy-version">{tr(lang,'Policy version')}</label>
   <select id="policy-version" value={version} onChange={e=>setVersion(e.target.value)}><option value="V2">V2</option><option value="V3">V3</option><option value="V4">V4</option></select>
   <label htmlFor="policy-archive">{tr(lang,'Policy ZIP archive')}</label>
   <input id="policy-archive" type="file" accept=".zip,application/zip" onChange={e=>setArchive(e.target.files?.[0]||null)}/>
   <button type="submit" disabled={busy||!archive}>{busy?tr(lang,'Working…'):tr(lang,'Import policy')}</button>
  </form>
  {error&&<p role="alert">{error}</p>}{notice&&<p role="status">{notice}</p>}
  <div className="insight-heading"><h3>{tr(lang,'Imported policy releases')}</h3>{releases.some(r=>r.status==='active')&&<button type="button" disabled={busy} onClick={()=>void deactivate()}>{tr(lang,'Deactivate active policy')}</button>}</div>
  {!releases.length?<p>{tr(lang,'No policy releases were returned. Refresh or check administrator permissions.')}</p>:<div className="table-scroll" tabIndex={0}><table><thead><tr><th>{tr(lang,'Version')}</th><th>{tr(lang,'Status')}</th><th>{tr(lang,'Effective from')}</th><th>{tr(lang,'Effective until')}</th><th>{tr(lang,'Actions')}</th></tr></thead><tbody>{releases.map(r=><tr key={r.version}><th>{r.version}</th><td>{r.status}</td><td>{r.effective_from||'—'}</td><td>{r.effective_until||'—'}</td><td>{(r.status==='draft'||r.status==='retired')&&<button type="button" disabled={busy} onClick={()=>void activate(r.version)}>{tr(lang,'Activate')}</button>}</td></tr>)}</tbody></table></div>}
 </section>;
}
