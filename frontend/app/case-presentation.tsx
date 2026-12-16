import {tr} from '../lib/i18n';
import type {Case} from '../lib/api';
export function CaseFacts({lang,grievance:c}:{lang:string;grievance:Case}){
 const t=(s:string)=>tr(lang,s);
 const facts=[['Department',c.department_name],['Category',c.category_name],['Priority',c.priority],['Assigned officer',c.officer_designation],['Due',c.due_at?new Date(c.due_at).toLocaleString(lang):null]];
 return <dl className="experience-facts">{facts.map(([label,value])=><div key={label}><dt>{t(label||'')}</dt><dd>{value?(label==='Due'?value:t(value)):'—'}</dd></div>)}</dl>
}
export function CaseHistory({lang,events}:{lang:string;events:{status:string;at:string}[]}){
 return <div className="service-history experience-history"><h3>{tr(lang,'Case history')}</h3>{events.length?<ol className="status-timeline">{events.map((e,i)=><li key={i}><strong>{tr(lang,e.status.replaceAll('_',' '))}</strong><small>{new Date(e.at).toLocaleString(lang)}</small></li>)}</ol>:<p>{tr(lang,'No records.')}</p>}</div>
}
