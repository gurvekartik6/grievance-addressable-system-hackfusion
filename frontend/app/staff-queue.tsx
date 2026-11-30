'use client';
import {useState} from 'react';
import {tr} from '../lib/i18n';
type StaffCase={id:string;reference:string;status:string;version:number;department_id:string;department_name:string};
export default function StaffQueue({lang,mode,cases,onRefresh,onOpen}:{lang:string;mode:'officer'|'department';cases:StaffCase[];onRefresh:()=>void;onOpen:(id:string)=>void}){
 const [query,Q]=useState(''),[status,S]=useState('');
 const states=[...new Set(cases.map(c=>c.status))].sort();
 const filtered=cases.filter(c=>(!status||c.status===status)&&[c.reference,c.department_name,c.status].join(' ').toLowerCase().includes(query.trim().toLowerCase()));
 return <section><h2>{tr(lang,mode==='officer'?'Grievance case queue':'Department case queue')}</h2><p>{tr(lang,'Select a case to open its authorized actions. Refresh to see new assignments.')}</p><button onClick={onRefresh}>{tr(lang,'Refresh cases')}</button>
 <div className="metric-grid"><article><strong>{cases.length}</strong><span>{tr(lang,'Loaded cases')}</span></article>{states.map(x=><article key={x}><strong>{cases.filter(c=>c.status===x).length}</strong><span>{tr(lang,x.replaceAll('_',' '))}</span></article>)}</div>
 <div className="queue-filters"><label>{tr(lang,'Search cases')}<input type="search" value={query} onChange={e=>Q(e.target.value)}/></label><label>{tr(lang,'Filter status')}<select value={status} onChange={e=>S(e.target.value)}><option value="">{tr(lang,'All statuses')}</option>{states.map(x=><option key={x} value={x}>{tr(lang,x.replaceAll('_',' '))}</option>)}</select></label></div>
 {filtered.length===0?<p>{tr(lang,cases.length?'No matching cases.':'No cases available. Refresh when a grievance reaches your queue.')}</p>:<div className="table-scroll"><table><thead><tr><th>{tr(lang,'Tracking reference')}</th><th>{tr(lang,'Department')}</th><th>{tr(lang,'Status')}</th><th>{tr(lang,'Action')}</th></tr></thead><tbody>{filtered.map(c=><tr key={c.id}><td><strong>{c.reference}</strong></td><td>{c.department_name}</td><td><span className="case-status">{tr(lang,c.status.replaceAll('_',' '))}</span></td><td><button onClick={()=>onOpen(c.id)}>{tr(lang,'Open case')}</button></td></tr>)}</tbody></table></div>}</section>
}
