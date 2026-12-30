'use client';
import {useCallback,useEffect,useState} from 'react';
import {request} from '../lib/api';
import {tr} from '../lib/i18n';
type Activity={id:string;type:string;at:string;status?:string;details?:Record<string,unknown>;previous_status?:string|null;actor?:string;reason?:string|null;source_department?:string;target_department?:string;department?:string;assignee?:string;assigned_by?:string;requested_by?:string;decision?:string;summary?:string|null;evidence_type?:string;source_type?:string;verification_status?:string;verified_at?:string|null;title?:string;completed_at?:string|null;}
type Result={total:number;events:Activity[]};
const labels:Record<string,string>={support_route:'Supporting department route',primary_route:'Primary department route',resolution:'Resolution recorded',evidence:'Evidence activity',work_order:'Work order activity',status_changed:'Status changed',jurisdiction_transfer:'Jurisdiction transfer','jurisdiction.requested':'Transfer requested','jurisdiction.accepted':'Transfer accepted','jurisdiction.rejected':'Transfer rejected','jurisdiction.cancelled':'Transfer cancelled','execution.support_requested':'Department support requested','execution.support_confirmed':'Department support accepted','execution.support_cancelled':'Department support cancelled',assignment:'Assignment',review:'Review activity','review.requested':'Review requested','review.decision_recorded':'Review decision recorded'};
export default function CaseActivityHistory({token,lang,grievanceId,title='Case information history'}:{token:string;lang:string;grievanceId:string;title?:string}){
 const [data,Data]=useState<Result|null>(null),[error,ErrorText]=useState(false),[offset,Offset]=useState(0),[busy,Busy]=useState(false);
 const load=useCallback(async(next=0)=>{Busy(true);ErrorText(false);try{Data(await request<Result>(token,'/workspace/grievances/'+encodeURIComponent(grievanceId)+'/history?offset='+next+'&limit=50'));Offset(next)}catch{ErrorText(true)}finally{Busy(false)}},[token,grievanceId]);
 useEffect(()=>{void load(0)},[load]);
 const t=(s:string)=>tr(lang,s);
 return <section className="case-activity-history" aria-live="polite"><div className="insight-heading"><h3>{t(title)}</h3><button type="button" disabled={busy} onClick={()=>void load(offset)}>{t('Refresh history')}</button></div>
 {busy&&!data&&<p>{t('Loading history…')}</p>}{error&&<p role="alert">{t('History could not be loaded. Check access and retry.')}</p>}
 {data&&<><p>{data.total} {t('recorded activities')}</p>{!data.events.length?<p>{t('No recorded activities.')}</p>:<ol className="status-timeline">{data.events.map(e=><li key={e.id}><strong>{t(labels[e.type]||e.type.replaceAll('_',' '))}</strong>
 {e.status&&<p>{t(e.status.replaceAll('_',' '))}{e.previous_status?' · '+t('From')+' '+t(e.previous_status.replaceAll('_',' ')):''}</p>}
 {e.source_department&&<p>{t('From')}: {t(e.source_department)}{e.target_department?' → '+t(e.target_department):''}</p>}
 {e.department&&<p>{t('Department')}: {t(e.department)}</p>}{typeof e.details?.justification==='string'&&<p>{t('Justification')}: {e.details.justification}</p>}{typeof e.details?.required_action==='string'&&<p>{t('Required action')}: {e.details.required_action}</p>}{e.assignee&&<p>{t('Assigned officer')}: {e.assignee}</p>}{e.assigned_by&&<p>{t('Assigned by')}: {e.assigned_by}</p>}{e.requested_by&&<p>{t('Requested by')}: {e.requested_by}</p>}
 {e.decision&&<p>{t('Decision')}: {t(e.decision.replaceAll('_',' '))}</p>}{e.summary&&<p>{t('Resolution')}: {e.summary}</p>}{e.title&&<p>{t('Work order')}: {e.title}</p>}{e.evidence_type&&<p>{t('Evidence')}: {t(e.evidence_type.replaceAll('_',' '))} · {t(e.verification_status||'Not recorded')}</p>}{e.completed_at&&<p>{t('Completed')}: {new Date(e.completed_at).toLocaleString(lang)}</p>}{e.reason&&<p>{t('Reason')}: {e.reason}</p>}{e.actor&&<p>{t('Recorded by')}: {e.actor}</p>}<small>{e.at?new Date(e.at).toLocaleString(lang):t('Not recorded')}</small></li>)}</ol>}
 <div className="civic-access-row"><button type="button" disabled={busy||offset===0} onClick={()=>void load(Math.max(0,offset-50))}>{t('Previous')}</button><button type="button" disabled={busy||!data.events.length||offset+data.events.length>=data.total} onClick={()=>void load(offset+50)}>{t('Next')}</button></div></>}
 </section>
}
