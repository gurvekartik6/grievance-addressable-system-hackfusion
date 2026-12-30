'use client';
import {useEffect,useState} from 'react';
import {tr} from '../lib/i18n';
import {request,errorMessage,ApiError} from '../lib/api';
import {Feedback} from './feedback';
import {Skeleton} from './service-ui';
import {OverviewHotspots} from './district-insights';
import RealHotspotMap,{type GeographicPoint} from './real-hotspot-map';
import type {WorkspaceProps} from './workspace-shared';

type Row={department:string;total:number|null;pending:number|null;resolved:number|null;overdue:number|null};
type Month={month:string;total:number;on_time:number|null};
type Cell={lat:number;lon:number;count:number};
type Metrics={totals:Row;departments:Row[];months:Month[];cells:Cell[];as_of:string};
const labels={total:'Total complaints',pending:'Pending complaints',resolved:'Resolved complaints',overdue:'Overdue complaints'};
const metrics=Object.keys(labels) as (keyof typeof labels)[];
function csv(data:Metrics,t:(s:string)=>string){
 const rows=[[t('Last updated'),data.as_of],[t('Department'),...metrics.map(k=>t(labels[k]))],...[data.totals,...data.departments].map(r=>[r.department||t('District overview'),...metrics.map(k=>r[k]??'—')]),[],[t('Month'),t('Resolved complaints'),t('On time')],...data.months.map(m=>[m.month,m.total,m.on_time??'—']),[],[t('Latitude'),t('Longitude'),t('Total complaints')],...data.cells.map(c=>[c.lat,c.lon,c.count])];
 const content=rows.map(row=>row.map(v=>{const safe=typeof v==='string'&&/^\s*[=+@-]/.test(v)?"'"+v:String(v);return '"'+safe.replaceAll('"','""')+'"'}).join(',')).join('\r\n');
 const url=URL.createObjectURL(new Blob(['\uFEFF'+content],{type:'text/csv;charset=utf-8'}));const link=document.createElement('a');link.href=url;link.download='district-'+data.as_of.slice(0,10)+'.csv';link.click();setTimeout(()=>URL.revokeObjectURL(url),1000)
}
function Heatmap({cells,lang}:{cells:Cell[];lang:string}){
 const t=(s:string)=>tr(lang,s);const [selected,select]=useState(0);const current=cells[selected]||cells[0];
 const points:GeographicPoint[]=cells.map((c,i)=>({id:String(i),name:t('Approximate location')+' '+(i+1),lat:c.lat,lon:c.lon,count:c.count,detail:c.lat.toFixed(3)+'° N, '+c.lon.toFixed(3)+'° E'}));
 if(!current)return <p>{t('No publishable data yet.')}</p>;
 return <><p>{t('Approximate 0.1° location cells from grievance evidence. Each published cell represents at least five distinct citizens; these are not exact complaint addresses.')}</p>
 <RealHotspotMap points={points} emptyLabel={t('No publishable data yet.')}/>
 <label>{t('Approximate location')}<select value={selected} onChange={e=>select(Number(e.target.value))}>{cells.map((c,i)=><option key={i} value={i}>{c.lat.toFixed(2)}°, {c.lon.toFixed(2)}° · {c.count}</option>)}</select></label>
 <a target="_blank" rel="noopener noreferrer" href={'https://www.openstreetmap.org/#map=11/'+current.lat+'/'+current.lon}>{t('Open map')}</a></>
}
export default function DistrictOverview({token,lang,logout,onChange}:WorkspaceProps&{onChange:(view:string)=>void}){
 const [legacy,L]=useState(false);const [data,D]=useState<Metrics|null>(null),[busy,B]=useState(true),[error,E]=useState(''),[revision,R]=useState(0);
 const [metric,pick]=useState<keyof typeof labels>('pending'),[query,Q]=useState('');const t=(s:string)=>tr(lang,s);
 useEffect(()=>{let active=true;B(true);E('');L(false);D(null);
 request<Metrics>(token,'/admin/service-performance').catch(async e=>{if(!(e instanceof ApiError)||e.status!==404)throw e;const old=await request<{grievance_statuses:Record<string,number|null>;period_end:string}>(token,'/admin/operations');const sum=(filter:(k:string)=>boolean)=>Object.entries(old.grievance_statuses).filter(([k])=>filter(k)).reduce<number|null>((n,[,v])=>n===null||v===null?null:n+v,0);const closed=(k:string)=>['resolved','closed'].includes(k);if(active)L(true);return {as_of:old.period_end,totals:{department:'',total:sum(()=>true),pending:sum(k=>!closed(k)),resolved:sum(closed),overdue:null},departments:[],cells:[],months:[]}}).then(d=>{if(!d?.totals||!Array.isArray(d.departments))throw new Error();if(active)D(d)}).catch(e=>{if(active){E(errorMessage(e));if(e instanceof ApiError&&e.status===401)logout()}}).finally(()=>{if(active)B(false)});return()=>{active=false}},[token,revision]);
 const rows=(data?.departments||[]).filter(r=>[r.department,t(r.department)].some(n=>n.toLowerCase().includes(query.toLowerCase().trim())));
 const max=Math.max(1,...rows.map(r=>r[metric]??0));const pct=(a:number|null,b:number|null)=>a===null||!b?'—':new Intl.NumberFormat(lang,{style:'percent',maximumFractionDigits:1}).format(a/b);
 return <section className="district-board"><div className="desk-title"><h3>{t('District overview')}</h3><div className="actions"><button type="button" className="secondary" disabled={busy} onClick={()=>R(n=>n+1)}>{t('Refresh')}</button><button type="button" disabled={!data||busy||legacy} onClick={()=>data&&csv(data,t)}>{t('Export CSV')}</button></div></div>
 <Feedback busy={busy} message={error} error lang={lang}/>{busy&&!data&&<Skeleton/>}
 {data&&<><small>{t('Last updated')} · {new Date(data.as_of).toLocaleString(lang)}</small><div className="m45-kpis">{metrics.map(k=><button type="button" aria-pressed={metric===k} key={k} onClick={()=>pick(k)}><small>{t(labels[k])}</small><strong>{data.totals[k]?.toLocaleString(lang)??'—'}</strong></button>)}</div>
 <p className="metric-note">{t('Operational data; protected cases excluded from civic metrics.')} {t('Small samples are hidden.')}</p>
 {legacy ? (<p>{t('Analytics')} · {t('No publishable data yet.')}</p>) : (<div className="district-overview-sections">
 <section className="district-sla-first"><article className="sla-panel"><div className="district-panel-heading"><div><h3>{t('SLA compliance')}</h3><p>{t('Resolved by deadline, by month')}</p></div></div>{!data.months.length&&<p className="district-empty">{t('No publishable data yet.')}</p>}{data.months.map(m=><div className="month-bar" key={m.month}><div className="month-bar-heading"><span>{m.month}</span><strong>{pct(m.on_time,m.total)}</strong></div>{m.on_time!==null&&<progress max={Math.max(1,m.total)} value={m.on_time} aria-label={m.month+' · '+m.on_time+' of '+m.total+' resolved on time'}/>}<small>{m.on_time===null?t('On-time count suppressed for small samples'):m.on_time+' / '+m.total+' '+t('resolved complaints on time')}</small></div>)}</article></section>
 <section className="district-departments-section"><article className="district-performance-panel"><div className="district-panel-heading"><div><h3>{t('Department performance')}</h3><p>{t('All departments')} · {data.departments.length.toLocaleString(lang)}</p></div><label className="district-search">{t('Search')}<input type="search" value={query} onChange={e=>Q(e.target.value)} placeholder={t('Search departments')}/></label></div>
 <p className="department-coverage-note">{t('Every department is listed, including departments with no eligible complaints. Small complaint samples remain hidden to protect privacy.')}</p><h4 className="district-metric-label" aria-live="polite">{t('Highest total first')} · {t('Bars show')} {t(labels[metric])}</h4>
 {!rows.length&&<p className="district-empty">{data.departments.length?t('No departments match your search.'):t('No departments are available.')}</p>}
 <div className="ranked-list department-performance-list">{rows.map(row=><details className="department-performance-row" key={row.department}><summary><span className="department-performance-name">{t(row.department)}{row.total===0&&<small className="department-performance-status">{t('No eligible complaints')}</small>}{row.total===null&&<small className="department-performance-status">{t('Small sample withheld')}</small>}</span><span className="department-total-count"><small>{t('Total complaints')}</small><strong>{row.total?.toLocaleString(lang)??'—'}</strong></span>{row[metric]!==null&&<progress max={max} value={row[metric]??0} aria-label={t(row.department)+' · '+t(labels[metric])}/>}</summary>
 <dl className="department-metric-grid">{metrics.map(k=><div className="department-metric-card" key={k}><dt>{t(labels[k])}</dt><dd>{row[k]?.toLocaleString(lang)??'—'}</dd></div>)}<div className="department-metric-card"><dt>{t('Resolution rate')}</dt><dd>{pct(row.resolved,row.total)}</dd></div></dl></details>)}</div></article></section>
 <section className="district-hotspots-wide" aria-labelledby="district-hotspots-title"><div className="district-hotspots-heading"><div><h3 id="district-hotspots-title">{t('Geographic hotspots')}</h3><p>{t('Explore historical patterns and live privacy-safe location clusters on the map.')}</p></div></div><div className="district-hotspots-content"><div className="district-hotspot-history"><OverviewHotspots key={token} lang={lang} token={token} logout={logout}/></div>{data.cells.length>0&&<details className="district-live-hotspots"><summary>{t('Live publishable location cells')}</summary><Heatmap key={data.as_of} cells={data.cells} lang={lang}/></details>}</div></section></div>)}</>}
 <div className="district-links">{[['Analytics','analytics'],['Disputes','disputes'],['Staff accounts','invitations']].map(([label,target])=><button type="button" key={target} onClick={()=>onChange(target)}>{t(label)} →</button>)}</div></section>
}
