'use client';
import {useEffect,useState,useRef} from 'react';
import {request,ApiError,errorMessage} from '../lib/api';
import {tr} from '../lib/i18n';
import {Feedback} from './feedback';
import {EmptyState,Skeleton} from './service-ui';
type Member={reference:string;status:string;submitted_at:string;due_at:string|null};
type Relationship={id?:string;can_decide?:boolean;source_reference:string;target_reference:string;confirmation_status:string;confidence:number|null};
type Prediction={warning:boolean;historical_sample:number;estimated_remaining_days:number|null;remaining_days:number;historical_occurrence_days:number;reasons:string[];recommendations:string[];department_active_assignments?:number;available_capacity?:number;blocked_dependencies:number};
type Coordination={visible_confirmed_cases:number;active_orders:number;completed_orders:number;individual_resolution_required:boolean};
type Connections={department:string|null;category:string;area:string|null;history:string[];alerts:{reference:string;kind:'deadline'|'dependency'}[]};
type Incident={connections?:Connections;prediction?:Prediction|null;coordination?:Coordination|null;selected_reference:string;protected:boolean;members:Member[];relationships:Relationship[];limit:number};
function CaseConnections({data,lang}:{data:Incident;lang:string}) {
 const [focus,setFocus]=useState(data.selected_reference);
 const c=data.connections;
 const member=data.members.find(m=>m.reference===focus);
 if(!c||!member||data.protected)return null;
 const links=data.relationships.filter(r=>r.source_reference===focus||r.target_reference===focus);
 return <section className="decision-note">
   <h4>{tr(lang,'Related records')}</h4>
   <label>{tr(lang,'Tracking reference')}
    <select value={focus} onChange={e=>setFocus(e.target.value)}>
      {data.members.map(m=><option key={m.reference}>{m.reference}</option>)}
    </select>
   </label>
   <p>{tr(lang,c.category)} · {tr(lang,c.department||'—')}{c.area?' · '+c.area:''}</p>
   <p>{tr(lang,member.status.replaceAll('_',' '))}{member.due_at?' · '+tr(lang,'Due')+' '+new Date(member.due_at).toLocaleDateString(lang):''}</p>
   {c.alerts.filter(a=>a.reference===focus).map(a=><p key={a.kind}>{tr(lang,a.kind==='deadline'?'Deadline alert recorded':'Dependency escalation recorded')}</p>)}
   {focus===data.selected_reference&&c.history.length>0&&<p>{tr(lang,'Historical evidence')} · {c.history.join(', ')}</p>}
   {links.map(link=>{
     const other=link.source_reference===focus?link.target_reference:link.source_reference;
     return <p key={other}>{tr(lang,link.confirmation_status)} · <button type="button" className="civic-outline" onClick={()=>setFocus(other)}>{other}</button></p>
   })}
 </section>;
}
export default function IncidentView({token,id,mode,lang,logout}:{token:string;id:string;mode:'officer'|'department';lang:string;logout:()=>void}){
 const [data,D]=useState<Incident|null>(null),[busy,B]=useState(true),[error,E]=useState(''),[reload,R]=useState(0);const generation=useRef(0),mutation=useRef(false);const [saving,Saving]=useState(false);const t=(s:string)=>tr(lang,s);
 useEffect(()=>{const n=++generation.current;D(null);E('');B(true);request<Incident>(token,'/workspace/grievances/'+encodeURIComponent(id)+'/incidents?mode='+mode).then(result=>{if(n===generation.current)D(result)}).catch(e=>{if(n!==generation.current)return;if(e instanceof ApiError&&e.status===401)logout();E(errorMessage(e))}).finally(()=>{if(n===generation.current)B(false)});return()=>{generation.current++}},[token,id,mode,reload]);
 async function decide(link:Relationship,decision:'confirmed'|'rejected'){
  if(!link.id||!link.can_decide||mutation.current)return;
  mutation.current=true;const n=generation.current;Saving(true);E('');
  try{
   await request(token,'/workspace/grievances/'+encodeURIComponent(id)+'/incidents/'+encodeURIComponent(link.id)+'/decision','POST',{decision,expected:link.confirmation_status});
   if(n===generation.current)R(x=>x+1);
  }catch(e){if(n===generation.current){if(e instanceof ApiError&&e.status===401)logout();E(errorMessage(e))}}
  finally{mutation.current=false;Saving(false)}
 }
 const risk=data?.prediction;
 return <section className="incident-view" data-testid={"incident-map-"+mode}><h3>{t('Incident relationship map')}</h3><p className="experience-caption">{t('Only authorized linked complaints are shown. Every complaint retains its own reference and lifecycle.')}</p><button type="button" className="civic-outline" disabled={busy||saving} onClick={()=>R(x=>x+1)}>{t('Refresh incidents')}</button><Feedback busy={busy||saving} label="Loading incident relationships…" message={error} error lang={lang}/>{busy&&<Skeleton/>}{data?.connections&&!data.protected&&<CaseConnections key={data.selected_reference} data={data} lang={lang}/>}{risk&&!data?.protected&&<section className="workspace-detail"><h4>{t('Predictive SLA advisory')}</h4><p>{t(risk.warning?'Intervention recommended':'No early warning')}. {t('Advisory only; deadline and case approvals remain unchanged.')}</p><dl className="details"><div><dt>{t('Estimated remaining days')}</dt><dd>{risk.estimated_remaining_days??'—'}</dd></div><div><dt>{t('Days until deadline')}</dt><dd>{risk.remaining_days}</dd></div><div><dt>{t('Historical sample')}</dt><dd>{risk.historical_sample}</dd></div><div><dt>{t('Historical recurrence days')}</dt><dd>{risk.historical_occurrence_days}</dd></div><div><dt>{t('Blocked work orders')}</dt><dd>{risk.blocked_dependencies}</dd></div>{risk.available_capacity!==undefined&&<div><dt>{t('Active assignments / available capacity')}</dt><dd>{risk.department_active_assignments} / {risk.available_capacity}</dd></div>}</dl>{risk.recommendations?.length>0&&<ul>{risk.recommendations.map(x=><li key={x}>{t(x.replaceAll('_',' '))}</li>)}</ul>}</section>}{data?.coordination&&!data.protected&&<section className="workspace-detail"><h4>{t('Confirmed incident coordination')}</h4><p>{t('Visible confirmed cases')}: {data.coordination.visible_confirmed_cases} · {t('Active work orders')}: {data.coordination.active_orders} · {t('Completed work orders')}: {data.coordination.completed_orders}</p><p>{t('Each complaint still needs its own resolution and confirmation.')}</p></section>}{data&&(data.protected?<p>{t('Incident relationships are not disclosed for protected cases.')}</p>:data.relationships.length===0?<EmptyState message={t('No visible related complaints.')}/>:<><p>{t('Visible complaints')}: {data.members.length} · {t('Tracking reference')}: {data.selected_reference}</p><div className="incident-links">{data.relationships.map((link,i)=><article key={i}><div className="incident-link-node">{link.source_reference}</div><div className="incident-link-arrow"><small>{t(link.confirmation_status)}</small><span aria-hidden="true">→</span>{link.confidence!==null&&<small>{t('Similarity score')}: {link.confidence.toLocaleString(lang,{maximumFractionDigits:3})}</small>}</div><div className="incident-link-node">{link.target_reference}</div>{link.can_decide&&link.id&&<div className="actions">{link.confirmation_status==='suggested'&&<button type="button" disabled={busy||saving} onClick={()=>void decide(link,'confirmed')}>{t('Confirm relationship')}</button>}<button type="button" disabled={busy||saving} onClick={()=>void decide(link,'rejected')}>{t(link.confirmation_status==='confirmed'?'Remove relationship':'Reject relationship')}</button></div>}</article>)}</div><div className="incident-members">{data.members.map(m=><article key={m.reference} data-selected={m.reference===data.selected_reference}><strong>{m.reference}</strong><span className="case-status">{t(m.status.replaceAll('_',' '))}</span><small>{t('Submitted at')}: {new Date(m.submitted_at).toLocaleString(lang)}</small><small>{t('Due')}: {m.due_at?new Date(m.due_at).toLocaleString(lang):'—'}</small></article>)}</div><p className="experience-caption">{t('Suggested links are not confirmed duplicates. Results are limited to authorized records.')}</p></>)}</section>
}
