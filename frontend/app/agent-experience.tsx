'use client';
import {Feedback} from './feedback';
import {useState,useEffect,useRef} from 'react';
import {request,ApiError,type Fields,errorMessage} from '../lib/api';
import {tr} from '../lib/i18n';
import {usePwa} from './pwa-provider';
const STAGES=['classification','policy','retrieval','verification','risk','recommendation'];
type Step={key:string;status:string;attempts:number;started_at:string|null;completed_at:string|null};
export type RecordedRun={status:string;steps:Step[];started_at?:string|null;completed_at?:string|null;error_code?:string|null};
export function AgentGraph({lang,run,architecture=false,protectedCase=false}:{lang:string;run?:RecordedRun|null;architecture?:boolean;protectedCase?:boolean}){
 const [selected,S]=useState('classification'),t=(x:string)=>tr(lang,x);
 const desc:Record<string,string>={classification:'Validate category and required details',policy:'Check policy and protected-case constraints',retrieval:'Retrieve relevant synthetic historical evidence',verification:'Check source integrity',risk:'Evaluate SLA risk',recommendation:'Prepare an advisory recommendation'};
 const recorded=run?.steps.find(s=>s.key===selected);
 if(protectedCase)return <p>{t('Historical retrieval and execution details are suppressed for protected cases.')}</p>;
 return <div className="m13-graph"><div className="m13-graph-heading"><span className="m13-kicker">{t(architecture?'Workflow architecture — illustrative':'Recorded agent stages')}</span><span className="m13-tag">{t(architecture?'Human-governed':run?.status?.replaceAll('_',' ')||'No recorded execution yet.')}</span></div><div className="m13-stage-grid" aria-label={t('Recorded agent stages')}>{STAGES.map((stage,i)=>{const item=run?.steps.find(s=>s.key===stage);return <button type="button" key={stage} className="m13-node" data-state={architecture?'illustrative':item?.status||'unrecorded'} aria-pressed={selected===stage} onClick={()=>S(stage)}><span className="m13-node-number">{String(i+1).padStart(2,'0')}</span><strong>{t(stage)}</strong><small>{t(architecture?'Design stage':item?.status?.replaceAll('_',' ')||'Not recorded')}</small><small className="agent-stage-explanation">{t(desc[stage])}</small>{item&&<small>{t('Attempts')}: {item.attempts}</small>}</button>})}</div><div className="m13-stage-detail"><b>{t(selected)}</b><p>{t(desc[selected])}</p>{recorded&&<div className="agent-time-details"><small>{t('Attempts')}: {recorded.attempts}</small><small>{t('Started at')}: {recorded.started_at?new Date(recorded.started_at).toLocaleString(lang):'—'}</small><small>{t('Completed at')}: {recorded.completed_at?new Date(recorded.completed_at).toLocaleString(lang):'—'}</small>{recorded.started_at&&recorded.completed_at&&<small>{t('Duration')}: {Math.max(0,(Date.parse(recorded.completed_at)-Date.parse(recorded.started_at))/1000).toLocaleString(lang)} s</small>}</div>}</div><div className="m13-human">◆ {t('Human authorization required before execution')}</div></div>
}
type Candidate={id:string;name:string;department:string;sla_days:number;protected:boolean};
type Intake={candidates:Candidate[];next_prompt:string;mode:string};
export function CitizenAssistant({token,lang,fields,onField,logout}:{token:string;lang:string;fields:Fields;onField:(key:keyof Fields,value:string)=>void;logout:()=>void}){
 const [data,D]=useState<Intake|null>(null),[busy,B]=useState(false),[error,E]=useState(''),generation=useRef(0);
 const t=(x:string)=>tr(lang,x);
 useEffect(()=>{generation.current++;D(null);E('');B(false);return()=>{generation.current++}},[token,fields.description,fields.locality_reference]);
 async function analyze(){const n=++generation.current;B(true);E('');D(null);try{const result=await request<Intake>(token,'/citizen/intake-assistance','POST',{description:fields.description,locality_reference:fields.locality_reference,category_candidate:fields.category_candidate||null});if(n===generation.current)D(result)}catch(e){if(n!==generation.current)return;if(e instanceof ApiError&&e.status===401)logout();E(errorMessage(e))}finally{if(n===generation.current)B(false)}}
 return <div className="civic-assistance"><div><strong>{t('Need help choosing a category?')}</strong><p>{t('Enter your complaint above and get a suggested service category. You can always choose a category yourself.')}</p></div><button type="button" className="civic-outline" disabled={busy||!fields.description.trim()} onClick={()=>void analyze()}>{t(busy?'Analyzing details…':'Suggest category')}</button><Feedback busy={busy} label="Analyzing details…" message={error} lang={lang} error/>{data&&<div className="civic-suggestions">{data.candidates.length?data.candidates.map(c=><button type="button" key={c.id} className="m13-candidate" aria-pressed={fields.category_candidate===c.id} onClick={()=>onField('category_candidate',c.id)}><strong>{t(c.name)}</strong><small>{t(c.department)} · {c.sla_days} {t('SLA days')}{c.protected?' · '+t('Protected review'):''}</small></button>):<p>{t('No confident match. Choose a category manually.')}</p>}</div>}{data&&fields.category_candidate&&<small>{t('Check the selected category before saving.')}</small>}</div>
}
type DecisionReceipt={outcome:string;policy_version:number|null;execution_authorized:boolean;completed_at:string|null;status:string;evidence_status:string};
type Progress={decision_receipt?:DecisionReceipt|null;reference:string;status:string;version:number;protected:boolean;sla:string;workflow_execution:RecordedRun|null};
function downloadDecisionReceipt(data:Progress,lang:string){
 if(data.protected||!data.decision_receipt)return;
 const r=data.decision_receipt,t=(key:string)=>tr(lang,key);
 const lines=['JanSahayak AI',t('Decision receipt'),t('Tracking reference')+': '+data.reference,t('Outcome')+': '+t(r.outcome.replaceAll('_',' ')),t('Policy version')+': '+(r.policy_version??'—'),t('Status')+': '+t(r.status),t('Completed at')+': '+(r.completed_at?new Date(r.completed_at).toLocaleString(lang):'—'),...(r.execution_authorized?[t('Simulated fulfillment only; no real civic work performed.')]:[t('Advisory only — not a final decision'),t('Human authorization required before execution'),t('Historical evidence only; current conditions are not verified.')])];
 lines.push('',t('Recorded agent stages'),t('SLA risk')+': '+t(data.sla.replaceAll('_',' ')),t('Status')+': '+t(data.status.replaceAll('_',' ')));\n for(const step of data.workflow_execution?.steps||[]){lines.push([t(step.key),t(step.status),t('Attempts')+': '+step.attempts,t('Started at')+': '+(step.started_at||'—'),t('Completed at')+': '+(step.completed_at||'—')].join(' | '))}\n if(!data.workflow_execution?.steps.length)lines.push(t('No recorded execution yet.'));\n const url=URL.createObjectURL(new Blob(['\uFEFF'+lines.join('\n')],{type:'text/plain;charset=utf-8'}));
 const a=document.createElement('a');a.href=url;a.download='decision-passport-'+data.reference.replace(/[^a-zA-Z0-9_-]/g,'')+'.txt';a.click();setTimeout(()=>URL.revokeObjectURL(url),1000);
}
export function CitizenProgress({token,id,lang,logout}:{token:string;id:string;lang:string;logout:()=>void}){
 const [data,D]=useState<Progress|null>(null),[error,E]=useState(''),t=(x:string)=>tr(lang,x);const {online,lowData}=usePwa();
 useEffect(()=>{D(null);E('');if(!id)return;let active=true;let busy=false;const load=async()=>{if(!active||busy||document.hidden||!navigator.onLine)return;busy=true;try{const result=await request<Progress>(token,'/citizen/grievances/'+encodeURIComponent(id)+'/agent-progress');if(active){D(result);E('')}}catch(e){if(active){if(e instanceof ApiError&&e.status===401){D(null);logout()}E(errorMessage(e))}}finally{busy=false}};if(online)void load();const timer=online&&!lowData?setInterval(load,12000):null;return()=>{active=false;if(timer!==null)clearInterval(timer)}},[token,id,online,lowData]);
 return <div className="m13-progress"><h3>{t('Agent processing and case progress')}</h3><p className="m13-muted">{t(lowData?'Automatic refresh is paused in low data mode.':'Refreshes from recorded server state every 12 seconds while open.')}</p><Feedback busy={online&&!data&&!error} label="Waiting for recorded progress…" message={error} lang={lang} error/>{data?<><div className="m13-summary"><strong>{data.reference}</strong><span className="m13-tag">{t(data.status.replaceAll('_',' '))}</span><span>{t('SLA risk')}: {t(data.sla.replaceAll('_',' '))}</span></div><AgentGraph lang={lang} run={data.workflow_execution} protectedCase={data.protected}/>{!data.protected&&data.decision_receipt&&<section className="m13-stage-detail"><h4>{t('Decision receipt')}</h4><dl className="details"><div><dt>{t('Outcome')}</dt><dd>{t(data.decision_receipt.outcome.replaceAll('_',' '))}</dd></div><div><dt>{t('Policy version')}</dt><dd>{data.decision_receipt.policy_version??'—'}</dd></div><div><dt>{t('Status')}</dt><dd>{t(data.decision_receipt.status)}</dd></div><div><dt>{t('Completed at')}</dt><dd>{data.decision_receipt.completed_at?new Date(data.decision_receipt.completed_at).toLocaleString(lang):'—'}</dd></div></dl>{data.decision_receipt.execution_authorized?<p>{t('Simulated fulfillment only; no real civic work performed.')}</p>:<><p>{t('Advisory only — not a final decision')}</p><p>{t('Human authorization required before execution')}</p><p>{t('Historical evidence only; current conditions are not verified.')}</p></>}<button type="button" onClick={()=>downloadDecisionReceipt(data,lang)}>{t('Download decision passport')}</button></section>}</>:null}</div>
}
type Plan={reference:string;version:number;status:string;sla:string;steps:string[];total:number;completed:number;support_blocked:boolean;proposal:{department_id:string;title:string;instructions:string}|null};
export function DepartmentPlanner({token,id,version,lang,logout,onApply}:{token:string;id:string;version:number;lang:string;logout:()=>void;onApply:(proposal:NonNullable<Plan['proposal']>)=>void}){
 const [plan,P]=useState<Plan|null>(null),[error,E]=useState(''),t=(x:string)=>tr(lang,x);
 const {online,lowData}=usePwa();
 useEffect(()=>{
  P(null);E('');
  if(!id||!online)return;
  let active=true,busy=false,started=false;
  const refresh=async()=>{
   if(!active||busy||document.hidden||!navigator.onLine)return;
   started=true;busy=true;try{const next=await request<Plan>(token,'/officer/grievances/'+encodeURIComponent(id)+'/action-plan');if(active){P(next);E('')}}catch(e){if(active){P(null);if(e instanceof ApiError&&e.status===401)logout();E(errorMessage(e))}}finally{busy=false}};
  void refresh();
  const timer=lowData?null:setInterval(refresh,12000);
  const onVisibility=()=>{if(!document.hidden&&(!lowData||!started))void refresh()};
  document.addEventListener('visibilitychange',onVisibility);
  return()=>{
   active=false;
   if(timer!==null)clearInterval(timer);
   document.removeEventListener('visibilitychange',onVisibility);
  };
 },[token,id,version,online,lowData]);
 if(!id)return null;
 return <div className="m13-planner"><span className="m13-kicker">{t('Planning agent · Advisory')}</span><h3>{t('Recommended next actions')}</h3>{!online?<p role="status">{t('You are offline')}</p>:error?<Feedback message={error} lang={lang} error/>:plan?<><div className="m13-summary"><span className="m13-tag">{t(plan.sla.replaceAll('_',' '))}</span><span>{plan.completed}/{plan.total} {t('Completed work orders')}</span></div><ol>{plan.steps.map(x=><li key={x}>{t(x)}</li>)}</ol>{plan.proposal&&<button type="button" disabled={plan.version!==version} onClick={()=>onApply(plan.proposal!)}>{t('Use suggested work-order draft')}</button>}<p>{t('No work order or assignment is executed without your confirmation.')}</p></>:<Feedback busy lang={lang}/>}</div>
}
type Order={id:string;title:string;status:string;blocked:boolean;due_at:string};
export function WorkBoard({orders,lang,onSelect}:{orders:Order[];lang:string;onSelect:(id:string)=>void}){
 const t=(x:string)=>tr(lang,x);
 return <div className="m13-board">{['created','in_progress','completed'].map(state=><div className="m13-column" key={state}><h4>{t(state.replaceAll('_',' '))} <span>{orders.filter(o=>o.status===state).length}</span></h4>{orders.filter(o=>o.status===state).map(o=><button type="button" className="m13-work-card" key={o.id} onClick={()=>onSelect(o.id)}><strong>{o.title}</strong><small>{t(o.blocked?'Blocked by dependencies':'No open dependencies')}</small><small>{o.due_at?new Date(o.due_at).toLocaleDateString(lang):'—'}</small></button>)}</div>)}</div>
}
