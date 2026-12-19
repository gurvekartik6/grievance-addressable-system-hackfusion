'use client';
import {useState} from 'react';
import {tr} from '../lib/i18n';
type Edge={source:string;target:string;count:number};
export function KnowledgeGraph({edges,lang}:{edges:Edge[];lang:string}){
 const [selected,S]=useState(''),[query,Q]=useState(''),[page,P]=useState(0);
 const nodes=[...new Set(edges.flatMap(e=>[e.source,e.target]))].sort();
 const matching=edges.filter(e=>(!selected||e.source===selected||e.target===selected)&&(e.source+' '+e.target).toLowerCase().includes(query.toLowerCase()));
 const visible=matching.slice(page*12,page*12+12);
 return <section><p>{tr(lang,'Synthetic historical relationships; not verified causation.')}</p><label>{tr(lang,'Select graph node')}<select aria-label={tr(lang,'Select graph node')} value={selected} onChange={e=>{S(e.target.value);P(0)}}><option value="">{tr(lang,'All nodes')}</option>{nodes.map(n=><option key={n} value={n}>{n}</option>)}</select></label><label>{tr(lang,'Filter graph')}<input type="search" value={query} onChange={e=>{Q(e.target.value);P(0)}}/></label><button disabled={page===0} onClick={()=>P(n=>n-1)}>{tr(lang,'Previous page')}</button><button disabled={(page+1)*12>=matching.length} onClick={()=>P(n=>n+1)}>{tr(lang,'Next page')}</button><div className="graph-edges">{visible.map((e,i)=><div key={i} className="graph-edge"><button onClick={()=>{S(e.source);P(0)}}>{e.source}</button><span>→ {e.count} →</span><button onClick={()=>{S(e.target);P(0)}}>{e.target}</button></div>)}</div><p>{tr(lang,'Showing relationships')}: {matching.length?Math.min(page*12+1,matching.length):0}–{Math.min((page+1)*12,matching.length)} / {matching.length}</p></section>
}
type Scenario={capacity_per_day:number;queue_clear_days:number|null;initial_queue_service_days:number|null;baseline_week:number;projected_week:number;backlog_reduction:number;effective_staff:number;effective_sla_days:number;scenario_sla_risk:boolean;sensitivity:{staff:number;capacity:number;net:number}[];limitations:string[]};
export function SimulationResult({value,lang}:{value:unknown;lang:string}){
 const d=value as Scenario;
 if(!d||typeof d.capacity_per_day!=='number')return <p>{tr(lang,'No scenario result.')}</p>;
 return <section aria-live="polite"><h3>{tr(lang,'Projected backlog after 7 days')}</h3><div className="metric-grid">
 <article><strong>{d.baseline_week}</strong><span>{tr(lang,'Baseline')}</span></article>
 <article><strong>{d.projected_week}</strong><span>{tr(lang,'Projection')}</span></article>
 <article><strong>{d.backlog_reduction}</strong><span>{tr(lang,'Backlog reduction')}</span></article></div>
 <p>{tr(lang,'Staff')} · {d.effective_staff} / {tr(lang,'SLA days')} · {d.effective_sla_days}</p>
 <div className="metric-grid"><article><strong>{d.capacity_per_day}</strong><span>{tr(lang,'Daily capacity')}</span></article><article><strong>{d.queue_clear_days??'—'}</strong><span>{tr(lang,'Queue clearance days')}</span></article><article><strong>{d.initial_queue_service_days??'—'}</strong><span>{tr(lang,'Initial queue service days')}</span></article></div><p>{tr(lang,d.scenario_sla_risk?'Scenario at risk':'Scenario on track')}</p><h3>{tr(lang,'Staffing sensitivity')}</h3><div className="table-scroll" tabIndex={0}><table><thead><tr><th>{tr(lang,'Staff')}</th><th>{tr(lang,'Daily capacity')}</th><th>{tr(lang,'Net daily clearance')}</th></tr></thead><tbody>{d.sensitivity?.map(s=><tr key={s.staff}><td>{s.staff}</td><td>{s.capacity}</td><td>{s.net}</td></tr>)}</tbody></table></div><ul>{d.limitations?.map(l=><li key={l}>{tr(lang,l)}</li>)}</ul></section>
}
