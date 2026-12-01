'use client';
import {useState} from 'react';
import {tr} from '../lib/i18n';
import {request,ApiError} from '../lib/api';
import GeminiDemo from './gemini-demo';
type Step={key:string;type:string;status:string;attempts:number;started_at:string|null;completed_at:string|null};
type Intelligence={case_summary:{reference:string;description:string;category:string;locality:string;language:string;status:string};workflow_execution?:{type:string;status:string;error_code?:string|null;started_at:string|null;completed_at:string|null;steps:Step[]}|null;workflow_analysis?:{outcome?:string;warning?:string;version?:number;policy_version?:number}|null;protected?:boolean;gemini_demo_eligible?:boolean;version?:number;policy_version?:number;outcome?:string;sla?:string;missing_fields?:string[];evidence?:{source_reference:string;lexical_score:number;content_hash:string}[];duplicate_candidates?:string[]};
type CaseOption={id:string;reference:string;status:string};
export function AgentDetails({value,lang}:{value:unknown;lang:string}){
 if(!value||typeof value!=='object'||Array.isArray(value))return null;
 const data=value as Intelligence;
 if(!data.case_summary)return <p>{tr(lang,'No case intelligence available.')}</p>;
 const c=data.case_summary,run=data.workflow_execution,analysis=data.workflow_analysis;
 const label=(v?:string)=>tr(lang,(v||'unknown').replaceAll('_',' '));
 const time=(v:string|null)=>v?new Date(v).toLocaleString(lang):'—';
 return <div className="agent-intelligence"><h2>{tr(lang,'Agentic AI intelligence')}</h2><p>{tr(lang,'Advisory only. Human authorization is required for execution.')}</p>
 <div className="metric-grid"><article><strong className="metric-text">{c.reference}</strong><span>{tr(lang,'Tracking reference')}</span></article><article><strong className="metric-text">{label(c.status)}</strong><span>{tr(lang,'Status')}</span></article><article><strong className="metric-text">{label(data.sla)}</strong><span>{tr(lang,'SLA risk')}</span></article><article><strong>{data.policy_version??'—'}</strong><span>{tr(lang,'Policy version')}</span></article></div>
 <h3>{tr(lang,'Case summary')}</h3><dl className="details"><div><dt>{tr(lang,'Category')}</dt><dd>{c.category}</dd></div><div><dt>{tr(lang,'Locality')}</dt><dd>{c.locality||'—'}</dd></div><div><dt>{tr(lang,'Description')}</dt><dd>{c.description}</dd></div></dl>
 <h3>{tr(lang,'Recorded workflow execution')}</h3>{data.protected?<p>{tr(lang,'Historical retrieval and execution details are suppressed for protected cases.')}</p>:run?<><p><span className="case-status">{label(run.status)}</span> · {time(run.started_at)} – {time(run.completed_at)}</p>{run.error_code&&<p role="status">{tr(lang,'Advisory processing failed. Use retry or manual review.')}</p>}<ol className="agent-steps">{run.steps.map(step=><li key={step.key}><strong>{label(step.key)}</strong><span>{label(step.status)} · {tr(lang,'Attempts')}: {step.attempts}</span><small>{time(step.started_at)} – {time(step.completed_at)}</small></li>)}</ol>{!run.steps.length&&<p>{tr(lang,'No recorded steps.')}</p>}</>:<p>{tr(lang,'No recorded execution yet.')}</p>}
 <h3>{tr(lang,'Policy and advisory decision')}</h3><p>{label(data.outcome)}</p>{analysis&&<><p>{tr(lang,'Recorded outcome')}: {label(analysis.outcome)}</p>{analysis.warning&&<p>{analysis.warning}</p>}{analysis.version!==data.version&&<p>{tr(lang,'Recorded assessment predates the current case version.')}</p>}</>}
 <p>{tr(lang,'Missing fields')}: {data.missing_fields?.join(', ')||'—'}</p><h3>{tr(lang,'Historical evidence')}</h3><p>{tr(lang,'Synthetic historical references are not proof of current conditions.')}</p>
 {data.evidence?.length?<div className="table-scroll"><table><thead><tr><th>{tr(lang,'Source reference')}</th><th>{tr(lang,'Lexical score')}</th></tr></thead><tbody>{data.evidence.map(e=><tr key={e.source_reference}><td>{e.source_reference}<details><summary>{tr(lang,'Evidence hash')}</summary><code className="break-text">{e.content_hash}</code></details></td><td>{e.lexical_score.toFixed(3)}</td></tr>)}</tbody></table></div>:<p>{tr(lang,'No historical evidence returned.')}</p>}
 <h3>{tr(lang,'Potential duplicates')}</h3><p>{data.duplicate_candidates?.join(', ')||'—'}</p><p>{tr(lang,'Candidates are suggestions, not confirmed duplicates.')}</p></div>
}
export default function AgentIntelligence({token,lang,cases,initialId,onReview,logout}:{token:string;lang:string;cases:CaseOption[];initialId:string;onReview:(id:string)=>void;logout:()=>void}){
 const [id,I]=useState(initialId),[data,D]=useState<unknown>(null),[busy,B]=useState(false),[error,E]=useState('');
 const selected=cases.find(c=>c.id===id);
 async function load(){if(!selected)return;B(true);D(null);E('');try{D(await request(token,'/officer/grievances/'+encodeURIComponent(id)+'/intelligence'))}catch(e){if(e instanceof ApiError&&e.status===401)logout();E(e instanceof Error?e.message:'Request failed')}finally{B(false)}}
 return <section><h2>{tr(lang,'Agentic AI workspace')}</h2><label>{tr(lang,'Choose grievance')}<select disabled={busy} value={selected?id:''} onChange={e=>{I(e.target.value);D(null);E('')}}><option value="">{tr(lang,'Select a grievance')}</option>{cases.map(c=><option key={c.id} value={c.id}>{c.reference} · {c.status.replaceAll('_',' ')}</option>)}</select></label><button disabled={busy||!selected} onClick={()=>void load()}>{tr(lang,'Load advisory intelligence')}</button><button disabled={busy||!selected} onClick={()=>onReview(id)}>{tr(lang,'Open case lifecycle')}</button><p role="status">{busy?tr(lang,'Loading…'):error}</p>{data!==null&&<AgentDetails value={data} lang={lang}/>} {(data as Intelligence|null)?.gemini_demo_eligible&&selected&&<GeminiDemo key={id} token={token} lang={lang} logout={logout} caseId={id}/>}<GeminiDemo token={token} lang={lang} logout={logout}/></section>
}
