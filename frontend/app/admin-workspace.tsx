'use client';
import dynamic from 'next/dynamic';
import {useState} from 'react';
import {type Report} from '../lib/api';
import {tr} from '../lib/i18n';

import {WorkspaceFrame,useWorkspaceController,Panel,ResultDetails,type WorkspaceProps} from './workspace-shared';
import DistrictOverview from './district-overview';
import {AssistedHelpdesk} from './civic-access';
import Disputes from './role-summary';
const StaffEmail=dynamic(()=>import('./staff-email'),{loading:()=> <div className="civic-skeleton" aria-busy="true"><span/><span/></div>});
import {KnowledgeGraph} from './civic-visuals';
import {HistoryExplorer,EarlyWarning} from './district-insights';
type AdminGrievancePage = {
 items: {
  reference:string;
  title:string|null;
  category:string;
  department:string|null;
  status:string;
  priority:string;
  submitted_at:string|null;
  due_at:string|null;
  protected:boolean;
 }[];
 total:number;
 limit:number;
 offset:number;
};
function printPassport(value:unknown,lang:string){
 if(!value||typeof value!=='object')return;
 const data=value as Record<string,unknown>;
 const popup=window.open('','_blank');
 if(!popup){window.alert(tr(lang,'Allow pop-ups to print the decision passport.'));return}
 popup.opener=null;
 const doc=popup.document;
 doc.title='JanSahayak AI - Decision Passport';
 doc.documentElement.lang=lang;
 const style=doc.createElement('style');
 style.textContent='@page{size:A4;margin:18mm}*{box-sizing:border-box}body{font:11pt system-ui,sans-serif;color:#172b42;margin:24px;line-height:1.5}header{border-bottom:3px solid #155e75;padding-bottom:12px;margin-bottom:20px}h1{font-size:23pt;margin:4px 0}h2{font-size:14pt;color:#155e75;border-bottom:1px solid #cbd5e1;margin-top:22px;break-after:avoid}dl{margin:0}dt{font-weight:600;color:#475569}dd{margin:0 0 8px 12px;overflow-wrap:anywhere}li{margin-bottom:8px}small{color:#475569}button{padding:10px 16px;margin-bottom:15px}@media print{body{margin:0}button{display:none}}';
 doc.head.append(style);
 const add=(parent:HTMLElement,tag:string,text?:string)=>{const el=doc.createElement(tag);if(text!==undefined)el.textContent=text;parent.append(el);return el};
 const t=(key:string)=>tr(lang,key);
 const render=(parent:HTMLElement,item:unknown)=>{
  if(item==null){add(parent,'span',t('Not recorded'));return}
  if(Array.isArray(item)){if(!item.length){add(parent,'p',t('No recorded evidence available.'));return}const list=add(parent,'ul');for(const entry of item)render(add(list,'li'),entry);return}
  if(typeof item==='object'){const dl=add(parent,'dl');for(const [key,val] of Object.entries(item)){add(dl,'dt',t(key.replaceAll('_',' ')));render(add(dl,'dd'),val)}return}
  add(parent,'span',typeof item==='boolean'?t(item?'Yes':'No'):String(item));
 };
 const button=add(doc.body,'button',t('Print / Save as PDF'));button.onclick=()=>popup.print();
 const header=add(doc.body,'header');add(header,'small','JanSahayak AI | Public Grievance Redressal System');add(header,'h1',t('AI Decision Passport'));add(header,'p',t('Tracking reference')+': '+String(data.reference??'—'));add(header,'small',t('Generated at')+': '+new Date().toLocaleString(lang));
 const sections=[['Case overview',{category:data.category,status:data.status,sla:data.sla,version:data.version}],['Recorded decision',data.decision_receipt],['Classification',data.classification],['Assessment explanation',data.assessment_explanation],['Department routing',data.routing],['Policy evaluation',data.policy],['SLA and priority',data.priority_assessment],['Historical evidence',data.historical_evidence],['Recorded AI actions',data.recorded_actions],['Human oversight',data.human_reviews],['Model and trace provenance',data.agent_runs],['Workflow execution',data.workflow_execution],['Evidence limitations',data.limitations]] as const;
 for(const [label,content] of sections){add(doc.body,'h2',t(label));render(doc.body,content)}
 add(doc.body,'p',t('Administrative report. Historical evidence does not establish current conditions.'));
 popup.focus();
}
function AuditRecords({value}:{value:unknown}){
 const data=value as {recorded_actions?:Record<string,unknown>[];audit_truncated?:boolean};
 const [outcome,Outcome]=useState('');
 const [agent,Agent]=useState('');
 const [trace,Trace]=useState('');
 const all=data.recorded_actions||[];
 const records=all.filter(r=>(!outcome||r.outcome===outcome)&&(!agent||r.agent===agent)&&(!trace||r.trace_reference===trace));
 return <section className="district-insights"><h3>AI Agent Audit Centre</h3><p>Recorded eligible case and voice actions. Unscored confidence and missing attribution are not invented.</p>
 {data.audit_truncated&&<p>Showing the latest 200 records.</p>}
 <label>Outcome<select value={outcome} onChange={e=>Outcome(e.target.value)}><option value="">All outcomes</option>{Array.from(new Set(all.map(r=>String(r.outcome??'')))).filter(Boolean).map(v=><option key={v}>{v}</option>)}</select></label><label>Agent<select value={agent} onChange={e=>Agent(e.target.value)}><option value="">All agents</option>{Array.from(new Set(all.map(r=>String(r.agent??'')))).filter(Boolean).map(v=><option key={v}>{v}</option>)}</select></label>
 <label>Trace reference<select value={trace} onChange={e=>Trace(e.target.value)}><option value="">All traces</option>{Array.from(new Set(all.map(r=>String(r.trace_reference??'')))).filter(Boolean).map(v=><option key={v}>{v}</option>)}</select></label>
 <div className="metric-grid"><article><strong>{records.length}</strong><span>Recorded actions</span></article><article><strong>{records.filter(r=>r.action==='intake.retrieval').length}</strong><span>Retrieval actions</span></article></div>
 <details className="workspace-detail"><summary>Recorded execution timeline</summary><p>Chronological recorded actions, not inferred or skipped stages.</p><ol>{[...records].sort((a,b)=>String(a.timestamp??'').localeCompare(String(b.timestamp??''))).map((r,i)=><li key={i}><strong>{String(r.action??'Action')}</strong> · {String(r.outcome??'Not recorded')}<p>{String(r.reasoning??'Not recorded')}</p><small>{String(r.timestamp??'Not recorded')} · Trace: {String(r.trace_reference??'Not recorded')}</small></li>)}</ol></details>
 <button type="button" disabled={!records.length} onClick={()=>{const url=URL.createObjectURL(new Blob([JSON.stringify({audit_truncated:!!data.audit_truncated,records},null,2)],{type:'application/json'}));const a=document.createElement('a');a.href=url;a.download='ai-action-audit.json';a.click();setTimeout(()=>URL.revokeObjectURL(url),1000)}}>Download AI audit JSON</button>
 {!records.length?<p>No recorded AI actions.</p>:<div className="table-scroll" tabIndex={0}><table><thead><tr>{['agent','actor','model','provider','confidence','timestamp','reasoning','action','outcome','trace_reference'].map(k=><th key={k} scope="col">{k}</th>)}</tr></thead><tbody>{records.map((record,i)=><tr key={i}>{['agent','actor','model','provider','confidence','timestamp','reasoning','action','outcome','trace_reference'].map(k=><td key={k}>{String(record[k]??'Not recorded')}</td>)}</tr>)}</tbody></table></div>}</section>
}
function DecisionPassport({value,lang}:{value:unknown;lang:string}){
 if(!value||typeof value!=='object')return null;
 const data=value as Record<string,unknown>;
 const t=(key:string)=>tr(lang,key);
 const sections=[['Classification','classification'],['Assessment explanation','assessment_explanation'],['Department routing','routing'],['Policy evaluation','policy'],['SLA and priority','priority_assessment'],['Historical evidence','historical_evidence'],['Recorded AI actions','recorded_actions'],['Human oversight','human_reviews'],['Model and trace provenance','agent_runs'],['Workflow execution','workflow_execution'],['Evidence limitations','limitations']];
 return <section className="district-insights">
 <div className="insight-heading"><h3>{t('AI Decision Passport')}</h3><small>{String(data.reference??'—')}</small></div>
 <div className="metric-grid">{[['Category','category'],['Status','status'],['SLA risk','sla']].map(([label,key])=><article key={key}><strong>{t(String(data[key]??'—'))}</strong><span>{t(label)}</span></article>)}</div>
 <article className="decision-note"><h3>{t('Recorded decision')}</h3><ResultDetails value={data.decision_receipt} lang={lang}/></article>
 {sections.map(([label,key])=><article className="decision-note" key={key}><h3>{t(label)}</h3>{data[key]==null||(Array.isArray(data[key])&&(data[key] as unknown[]).length===0)?<p>{t('No recorded evidence available.')}</p>:<ResultDetails value={data[key]} lang={lang}/>}</article>)}
 </section>
}
export default function AdminWorkspace(props:WorkspaceProps){
 const {token,lang,logout}=props;
 const controller=useWorkspaceController(props,'overview');
 const {api,run,show}=controller;

 const [audit,Audit]=useState<unknown>(null);
 const [passportRef,PassportRef]=useState(''),[passport,Passport]=useState<unknown>(null);
 const [report,RP]=useState<Report|null>(null),[graphFilter,GF]=useState('');
 const [allGrievances,AllGrievances]=useState<AdminGrievancePage|null>(null);
 return <WorkspaceFrame controller={controller} props={props} route={3} menus={['overview','helpdesk','invitations','disputes','analytics','notifications','guide']}>
 {show('overview')&&<DistrictOverview {...props} onChange={controller.change}/>}{show('helpdesk')&&<AssistedHelpdesk {...props}/>} {show('invitations')&&<StaffEmail {...props}/>} {show('disputes')&&<Disputes {...props}/>} {show('analytics')&&<Panel title={tr(lang,'Synthetic historical analytics')}><section><h2>{tr(lang,'Incident Prevention')}</h2><p>{tr(lang,'Advisory recommendations only. Human approval required before execution.')}</p><EarlyWarning key={token} lang={lang} token={token} logout={logout}/></section><section><h2>District AI audit</h2><button type="button" onClick={()=>run(async()=>{Audit(null);Audit(await api<unknown>('/admin/ai-audit'))})}>Load latest AI audit records</button>{audit!==null&&<AuditRecords value={audit}/>}</section><section>
 <div className="insight-heading">
  <h2>{tr(lang,'AI Decision Passport')}</h2>
  <button type="button" onClick={()=>void run(async()=>{
   const page=await api<AdminGrievancePage>('/admin/grievances?offset=0&limit=50');
   AllGrievances(page);
  })}>View all grievances</button>
 </div>
 {allGrievances!==null&&<section className="district-insights" aria-live="polite">
  <div className="insight-heading">
   <h3>All registered grievances</h3>
   <strong>{allGrievances.total.toLocaleString(lang)} total</strong>
  </div>
  <p>All grievance statuses are included. Protected complaint titles are withheld; citizen identity and complaint descriptions are not exposed in this register.</p>
  {!allGrievances.items.length?<p>No grievances are currently stored in the database.</p>:<div className="table-scroll" tabIndex={0} role="region" aria-label="All registered grievances">
   <table>
    <caption>Grievances {allGrievances.offset+1}–{Math.min(allGrievances.offset+allGrievances.items.length,allGrievances.total)} of {allGrievances.total}</caption>
    <thead><tr><th scope="col">Tracking reference</th><th scope="col">Complaint</th><th scope="col">Category</th><th scope="col">Department</th><th scope="col">Status</th><th scope="col">Priority</th><th scope="col">Submitted</th></tr></thead>
    <tbody>{allGrievances.items.map(item=><tr key={item.reference}>
     <th scope="row">{item.reference}</th>
     <td>{item.protected?'Protected complaint':(item.title||'—')}</td>
     <td>{item.category||'—'}</td>
     <td>{item.department||'—'}</td>
     <td>{tr(lang,item.status.replaceAll('_',' '))}</td>
     <td>{tr(lang,item.priority)}</td>
     <td>{item.submitted_at?new Date(item.submitted_at).toLocaleString(lang):'—'}</td>
    </tr>)}</tbody>
   </table>
  </div>}
  {allGrievances.total>allGrievances.limit&&<div className="insight-heading">
   <button type="button" disabled={allGrievances.offset===0} onClick={()=>void run(async()=>{
    const page=await api<AdminGrievancePage>('/admin/grievances?offset='+Math.max(0,allGrievances.offset-allGrievances.limit)+'&limit='+allGrievances.limit);
    AllGrievances(page);
   })}>Previous</button>
   <small>Page {Math.floor(allGrievances.offset/allGrievances.limit)+1} of {Math.ceil(allGrievances.total/allGrievances.limit)}</small>
   <button type="button" disabled={allGrievances.offset+allGrievances.limit>=allGrievances.total} onClick={()=>void run(async()=>{
    const page=await api<AdminGrievancePage>('/admin/grievances?offset='+(allGrievances.offset+allGrievances.limit)+'&limit='+allGrievances.limit);
    AllGrievances(page);
   })}>Next</button>
  </div>}
 </section>}
 <form onSubmit={controller.submit(async()=>{Passport(null);Passport(await api<unknown>('/admin/grievances/'+encodeURIComponent(passportRef.trim())+'/decision-passport'))})}>
  <label>{tr(lang,'Tracking reference')}<input required maxLength={100} value={passportRef} onChange={e=>{PassportRef(e.target.value);Passport(null)}}/></label>
  <button>{tr(lang,'Load decision passport')}</button>
 </form>
 {passport!==null&&<><AuditRecords value={passport}/><DecisionPassport value={passport} lang={lang}/><button type="button" onClick={()=>printPassport(passport,lang)}>{tr(lang,'Export PDF')}</button><button type="button" onClick={()=>{const url=URL.createObjectURL(new Blob([JSON.stringify(passport,null,2)],{type:'application/json'}));const a=document.createElement('a');a.href=url;a.download='explainable-decision-passport.json';a.click();setTimeout(()=>URL.revokeObjectURL(url),1000)}}>{tr(lang,'Download decision passport')}</button></>}
</section><HistoryExplorer key={token} lang={lang} token={token} logout={logout}/><h3>{tr(lang,'All historical records')}</h3><button onClick={()=>run(async()=>RP(await api<Report>('/admin/civic-intelligence')))}>{tr(lang,'Load aggregate report')}</button>{report&&<><p>{report.limitations.map(x=>tr(lang,x)).join(' · ')}</p><div className="metric-grid"><article><strong>{report.hotspots.length}</strong><span>{tr(lang,"Hotspot groups")}</span></article><article><strong>{report.graph.length}</strong><span>{tr(lang,"Graph relationships")}</span></article><article><strong>{report.anomaly_candidates?.length||0}</strong><span>{tr(lang,"Anomaly candidates")}</span></article></div><details className="workspace-detail"><summary>{tr(lang,'Hotspots')}</summary>{report.hotspots.map(h=><article key={h.area+h.category}>{h.area} · {tr(lang,h.category)} · {h.count} records · {h.start} – {h.end}{h.recurrence_candidate?' · Recurrence candidate':''}<meter min={0} max={Math.max(1,...report.hotspots.map(x=>x.count))} value={h.count} aria-label={h.area+' report count'}/></article>)}</details><h3>{tr(lang,'Historical unresolved workload')}</h3><details className="civic-technical"><summary>{tr(lang,'Aggregate knowledge graph')}</summary><KnowledgeGraph edges={report.graph} lang={lang}/><label>{tr(lang,'Filter graph')}<input value={graphFilter} onChange={e=>GF(e.target.value)}/></label><div className="table-scroll" tabIndex={0}><table><thead><tr><th>{tr(lang,"Source")}</th><th>{tr(lang,"Related entity")}</th><th>{tr(lang,"Reports")}</th></tr></thead><tbody>{report.graph.filter(g=>`${g.source} ${g.target}`.toLowerCase().includes(graphFilter.toLowerCase())).map((g,i)=><tr key={i}><td>{g.source}</td><td>{g.target}</td><td>{g.count}</td></tr>)}</tbody></table></div></details><h3>{tr(lang,"Root-cause hypotheses and anomaly candidates")}</h3><p>{tr(lang,"Historical synthetic evidence only. Decisions do not authorize execution.")}</p>{(['root_cause_candidates','anomaly_candidates'] as const).map(kind=><section key={kind}><h4>{tr(lang,kind.replaceAll('_',' '))}</h4>{(report[kind]||[]).length===0&&<p>{tr(lang,"No candidates.")}</p>}{report[kind]?.map(f=><article key={f.evidence_hash}><b>{f.area} · {tr(lang,f.category)}</b><p>{f.hypothesis||f.week} · {f.count} records {f.baseline_median!==undefined?'· Baseline '+f.baseline_median:''}</p>{f.source_references&&<p>{tr(lang,'Source reference')} · {f.source_references.join(', ')}<br/>{tr(lang,'Reporting weeks')} · {f.distinct_weeks} · {tr(lang,'Advisory only')}<br/>{tr(lang,'Compare maintenance records with repeat reports')}</p>}{f.alternatives&&<p>{tr(lang,'Alternatives')}: {f.alternatives.join(', ')}</p>}<small>{tr(lang,'Evidence')}: {f.evidence_hash}</small><p>{tr(lang,'Review status')}: {tr(lang,f.human_status||'unreviewed')}</p>{['investigate','dismiss'].map(decision=><button key={decision} disabled={!!f.human_status&&f.human_status!=='unreviewed'} onClick={()=>{const reason=window.prompt(tr(lang,'Review reason (required)'));if(reason?.trim()&&window.confirm(tr(lang,'Record advisory review?')))void run(async()=>{await api('/admin/civic-intelligence/review','POST',{kind,evidence_hash:f.evidence_hash,decision,reason:reason.trim()});RP(await api<Report>('/admin/civic-intelligence'))})}}>{tr(lang,decision)}</button>)}</article>)}</section>)}<p>{tr(lang,'Forecast')}: {tr(lang,report.forecast_status||'unavailable')}</p><h3>{tr(lang,'Advisory recommendations')}</h3>{report.recommendations.length===0?<p>{tr(lang,'No candidates.')}</p>:report.recommendations.map((rec,i)=><article key={rec.evidence_hash||i}><h4>{tr(lang,rec.action)}</h4><p>{rec.area} · {tr(lang,rec.category)}</p><p>{tr(lang,'Review status')}: {tr(lang,rec.human_status||'unreviewed')}</p>{rec.evidence_hash&&['investigate','dismiss'].map(decision=><button key={decision} disabled={!!rec.human_status&&rec.human_status!=='unreviewed'} onClick={()=>{const reason=window.prompt(tr(lang,'Review reason (required)'));if(reason?.trim()&&window.confirm(tr(lang,'Record advisory review?')))void run(async()=>{await api('/admin/civic-intelligence/review','POST',{kind:'recommendations',evidence_hash:rec.evidence_hash,decision,reason:reason.trim()});RP(await api<Report>('/admin/civic-intelligence'))})}}>{tr(lang,decision)}</button>)}</article>)}</>}</Panel>}
 </WorkspaceFrame>
}
