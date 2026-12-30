import {tr} from '../lib/i18n';
import type {Case} from '../lib/api';
const labels:Record<string,string>={triage:'Under initial review',assignment_pending:'Waiting for an officer',in_progress:'Work has started',resolution_proposed:'Department verifying resolution',resolved:'Please review the solution',disputed:'Resolution under review',closed:'Complaint resolved'};
export function citizenStatus(lang:string,status:string){return tr(lang,labels[status]||status.replaceAll('_',' '))}
export function CaseFacts({lang,grievance:c}:{lang:string;grievance:Case}){
 const t=(s:string)=>tr(lang,s);
 const facts=[['Department',c.department_name],['Category',c.category_name],['Priority',c.priority],['Assigned officer',c.officer_designation],['Due',c.due_at?new Date(c.due_at).toLocaleString(lang):null]];
 return <dl className="experience-facts">{facts.map(([label,value])=><div key={label}><dt>{t(label||'')}</dt><dd>{value?(label==='Due'?value:t(value)):'—'}</dd></div>)}</dl>
}
export function CaseHistory({lang,events}:{lang:string;events:{status:string;at:string}[]}){
 return <div className="service-history experience-history"><h3>{tr(lang,'Case history')}</h3>{events.length?<ol className="status-timeline">{events.map((e,i)=><li key={i}><strong>{citizenStatus(lang,e.status)}</strong><small>{new Date(e.at).toLocaleString(lang)}</small></li>)}</ol>:<p>{tr(lang,'No records.')}</p>}</div>
}
