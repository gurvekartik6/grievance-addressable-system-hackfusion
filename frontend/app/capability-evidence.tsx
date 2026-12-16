import {tr} from '../lib/i18n';
import {TaskIcon} from './workspace-navigation';
import type {RecordedRun} from './agent-experience';
type Evidence={run?:RecordedRun|null;protectedCase?:boolean;evidenceCount?:number;semanticCount?:number;duplicateCount?:number;sla?:string;outcome?:string};
export default function CapabilityEvidence({lang,data}:{lang:string;data:Evidence}){
 const t=(s:string)=>tr(lang,s);
 if(data.protectedCase)return null;
 const stage=(key:string)=>data.run?.steps.find(s=>s.key===key)?.status;
 const rows=[
 {key:'chat',name:'Conversational intake',detail:'Classification stage',value:stage('classification')},
 {key:'reviews',name:'Safety and policy',detail:'Policy assessment',value:stage('policy'),context:data.outcome},
 {key:'intelligence',name:'Case memory',detail:'Retrieval stage',value:stage('retrieval'),count:data.semanticCount??data.evidenceCount},
 {key:'coordination',name:'Duplicate detection',detail:'Suggested relationships',count:data.duplicateCount},
 {key:'operations',name:'Predictive intelligence',detail:'Recorded SLA risk',value:data.sla},
 {key:'execution',name:'Action and communication',detail:'Check lifecycle and notifications',value:undefined}
 ];
 return <section className="capability-evidence"><h3>{t('Six capability evidence')}</h3><p className="experience-caption">{t('Recorded evidence is shown where available. An advisory step does not prove an action was executed.')}</p><div className="capability-grid">{rows.map(row=><article key={row.key}><span className="task-icon"><TaskIcon name={row.key}/></span><strong>{t(row.name)}</strong><small>{t(row.detail)}</small><span>{row.value?t(row.value.replaceAll('_',' ')):row.count!==undefined?row.count:t('Not recorded here')}</span>{row.context&&<small>{t(row.context.replaceAll('_',' '))}</small>}{row.value&&row.count!==undefined&&<small>{t('Historical evidence')}: {row.count}</small>}</article>)}</div></section>
}
