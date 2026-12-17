'use client';
import {Feedback} from './feedback';
import {useState,useRef,useEffect} from 'react';
import {tr} from '../lib/i18n';
import {request,errorMessage,ApiError} from '../lib/api';
type StaffCase={id:string;reference:string;status:string;version:number;department_id:string;department_name:string};
export default function StaffQueue({lang,token,mode,cases,onPage,onRefresh,onOpen,logout}:{lang:string;token:string;mode:'officer'|'department';cases:StaffCase[];onPage:(cases:StaffCase[])=>void;onRefresh:()=>void;onOpen:(id:string)=>void;logout:()=>void}){
 const [query,Q]=useState(''),[status,S]=useState(''),[offset,O]=useState(0),[busy,B]=useState(false),[error,E]=useState('');
 const [applied,Apply]=useState({query:'',status:''});
 const pending=useRef(false),generation=useRef(0),latestToken=useRef(token);latestToken.current=token;
 useEffect(()=>{generation.current++;pending.current=false;B(false);E('');O(0);Q('');S('');Apply({query:'',status:''});return()=>{generation.current++;pending.current=false}},[token,mode]);
 async function page(next:number,filters=applied){if(pending.current)return;pending.current=true;const g=generation.current;B(true);E('');try{
  const term=filters.query.trim();
  const rows=await request<StaffCase[]>(token,'/workspace/grievances?mode='+mode+'&offset='+next+'&limit=50'+(term?'&search='+encodeURIComponent(term):'')+(filters.status?'&state='+encodeURIComponent(filters.status):''));
  if(g!==generation.current||latestToken.current!==token)return;
  onPage(rows);O(next);Apply({query:term,status:filters.status});
 }catch(e){if(g!==generation.current||latestToken.current!==token)return;if(e instanceof ApiError&&e.status===401)logout();E(errorMessage(e))}finally{if(g===generation.current){pending.current=false;B(false)}}}
 const states=mode==='officer'?['submitted','enrichment_pending','enrichment_delayed','triage','reopened','human_review','resolution_proposed','disputed']:['assignment_pending','assigned','in_progress','awaiting_dependency'];
 // Results are already filtered server-side; editable filters apply only on explicit submission.
 const filtered=cases;
 return <section className="service-queue"><h2>{tr(lang,mode==='officer'?'Grievance case queue':'Department case queue')}</h2><p>{tr(lang,'Select a case to open its authorized actions. Refresh to see new assignments.')}</p><button disabled={busy} onClick={()=>{O(0);Q('');S('');Apply({query:'',status:''});onRefresh()}}>{tr(lang,'Refresh cases')}</button><Feedback busy={busy} message={error} lang={lang} error/><div className="actions"><button disabled={busy||offset===0} onClick={()=>void page(Math.max(0,offset-50))}>{tr(lang,'Previous page')}</button><span>{tr(lang,'Page')} {offset/50+1}</span><button disabled={busy||cases.length<50} onClick={()=>void page(offset+50)}>{tr(lang,'Next page')}</button></div>
 <p className="queue-result-count">{tr(lang,'Loaded cases')}: <strong>{cases.length}</strong> · {tr(lang,'Matching cases')}: <strong>{filtered.length}</strong></p><details className="workspace-detail"><summary>{tr(lang,'Case status breakdown')}</summary><div className="metric-grid">{states.map(x=><article key={x}><strong>{cases.filter(c=>c.status===x).length}</strong><span>{tr(lang,x.replaceAll('_',' '))}</span></article>)}</div></details>
 <div className="queue-filters"><label>{tr(lang,'Search cases')}<input type="search" maxLength={100} value={query} onChange={e=>Q(e.target.value)}/></label><label>{tr(lang,'Filter status')}<select value={status} onChange={e=>S(e.target.value)}><option value="">{tr(lang,'All statuses')}</option>{states.map(x=><option key={x} value={x}>{tr(lang,x.replaceAll('_',' '))}</option>)}</select></label><button disabled={busy} onClick={()=>void page(0,{query,status})}>{tr(lang,'Apply search and filters')}</button></div>
 {filtered.length===0?<p>{tr(lang,cases.length?'No matching cases.':'No cases available. Refresh when a grievance reaches your queue.')}</p>:<ul className="service-case-list" aria-label={tr(lang,'Loaded cases')}>{filtered.map(c=><li key={c.id}><article><div className="queue-case-identity"><small>{tr(lang,'Tracking reference')}</small><strong>{c.reference}</strong></div><div className="queue-case-department"><small>{tr(lang,'Department')}</small><span>{tr(lang,c.department_name)}</span></div><div><small>{tr(lang,'Status')}</small><span className="case-status">{tr(lang,c.status.replaceAll('_',' '))}</span></div><button type="button" onClick={()=>onOpen(c.id)}>{tr(lang,'Open case')}</button></article></li>)}</ul>}</section>
}
