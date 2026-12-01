'use client';
import {useState} from 'react';
import {tr} from '../lib/i18n';
import {request} from '../lib/api';
type StaffCase={id:string;reference:string;status:string;version:number;department_id:string;department_name:string};
export default function StaffQueue({lang,token,mode,cases,onPage,onRefresh,onOpen}:{lang:string;token:string;mode:'officer'|'department';cases:StaffCase[];onPage:(cases:StaffCase[])=>void;onRefresh:()=>void;onOpen:(id:string)=>void}){
 const [query,Q]=useState(''),[status,S]=useState(''),[offset,O]=useState(0),[busy,B]=useState(false),[error,E]=useState('');
 async function page(next:number){B(true);E('');try{onPage(await request<StaffCase[]>(token,'/workspace/grievances?mode='+mode+'&offset='+next+'&limit=50'));O(next)}catch(e){E(e instanceof Error?e.message:'Request failed')}finally{B(false)}}
 const states=[...new Set(cases.map(c=>c.status))].sort();
 const filtered=cases.filter(c=>(!status||c.status===status)&&[c.reference,c.department_name,c.status].join(' ').toLowerCase().includes(query.trim().toLowerCase()));
 return <section><h2>{tr(lang,mode==='officer'?'Grievance case queue':'Department case queue')}</h2><p>{tr(lang,'Select a case to open its authorized actions. Refresh to see new assignments.')}</p><button disabled={busy} onClick={()=>{O(0);onRefresh()}}>{tr(lang,'Refresh cases')}</button><p role="status">{error}</p><div className="actions"><button disabled={busy||offset===0} onClick={()=>void page(Math.max(0,offset-50))}>{tr(lang,'Previous page')}</button><span>{tr(lang,'Page')} {offset/50+1}</span><button disabled={busy||cases.length<50} onClick={()=>void page(offset+50)}>{tr(lang,'Next page')}</button></div>
 <div className="metric-grid"><article><strong>{cases.length}</strong><span>{tr(lang,'Loaded cases')}</span></article>{states.map(x=><article key={x}><strong>{cases.filter(c=>c.status===x).length}</strong><span>{tr(lang,x.replaceAll('_',' '))}</span></article>)}</div>
 <div className="queue-filters"><label>{tr(lang,'Search cases')}<input type="search" value={query} onChange={e=>Q(e.target.value)}/></label><label>{tr(lang,'Filter status')}<select value={status} onChange={e=>S(e.target.value)}><option value="">{tr(lang,'All statuses')}</option>{states.map(x=><option key={x} value={x}>{tr(lang,x.replaceAll('_',' '))}</option>)}</select></label></div>
 {filtered.length===0?<p>{tr(lang,cases.length?'No matching cases.':'No cases available. Refresh when a grievance reaches your queue.')}</p>:<div className="table-scroll"><table><thead><tr><th>{tr(lang,'Tracking reference')}</th><th>{tr(lang,'Department')}</th><th>{tr(lang,'Status')}</th><th>{tr(lang,'Action')}</th></tr></thead><tbody>{filtered.map(c=><tr key={c.id}><td><strong>{c.reference}</strong></td><td>{c.department_name}</td><td><span className="case-status">{tr(lang,c.status.replaceAll('_',' '))}</span></td><td><button onClick={()=>onOpen(c.id)}>{tr(lang,'Open case')}</button></td></tr>)}</tbody></table></div>}</section>
}
