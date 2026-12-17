'use client';
import {Feedback} from './feedback';
import {useState,useRef,useEffect} from 'react';
import {request,ApiError,errorMessage} from '../lib/api';
import {tr} from '../lib/i18n';
type Row={type:string;status:string;attempts?:number;created_at:string;overdue?:boolean;error_code?:string|null};
export default function OperationsFailures({token,lang,logout}:{token:string;lang:string;logout:()=>void}){
 const [data,D]=useState<{events:Row[];workflows:Row[]}|null>(null),[offset,O]=useState(0),[busy,B]=useState(false),[error,E]=useState('');
 const t=(x:string)=>tr(lang,x);
 const pending=useRef(false),generation=useRef(0);
 useEffect(()=>{generation.current++;pending.current=false;D(null);O(0);B(false);E('');return()=>{generation.current++;pending.current=false}},[token]);
 async function load(n:number){if(pending.current)return;pending.current=true;const current=++generation.current;B(true);E('');try{const result=await request<{events:Row[];workflows:Row[]}>(token,'/admin/operations/failures?offset='+n+'&limit=50');if(current===generation.current){D(result);O(n)}}catch(e){if(current===generation.current){if(e instanceof ApiError&&e.status===401)logout();E(errorMessage(e))}}finally{if(current===generation.current){pending.current=false;B(false)}}}
 return <section aria-busy={busy}><h3>{t('Operational failures and pending events')}</h3><button disabled={busy} onClick={()=>void load(0)}>{t('Load operational details')}</button><Feedback busy={busy} message={error} lang={lang} error/>{data&&<><button disabled={busy||offset===0} onClick={()=>void load(Math.max(0,offset-50))}>{t('Previous page')}</button><button disabled={busy||Math.max(data.events.length,data.workflows.length)<50} onClick={()=>void load(offset+50)}>{t('Next page')}</button>{(['events','workflows'] as const).map(key=><section key={key}><h4>{t(key==='events'?'Outbox health':'Workflow health')}</h4>{data[key].length===0?<p>{t('No records.')}</p>:<div className="table-scroll" tabIndex={0} role="region" aria-label={t(key==='events'?'Outbox health':'Workflow health')}><table><thead><tr><th scope="col">{t('Type')}</th><th scope="col">{t('Status')}</th><th scope="col">{t('Attempts')}</th><th scope="col">{t('Date')}</th></tr></thead><tbody>{data[key].map((r,i)=><tr key={i}><td>{t(r.type.replaceAll('_',' ').replaceAll('.',' '))}</td><td>{t(r.status)}{r.overdue?' · '+t('Due'):''}{r.error_code?' · '+t('Advisory processing failed. Use retry or manual review.'):''}</td><td>{r.attempts??'—'}</td><td>{new Date(r.created_at).toLocaleString(lang)}</td></tr>)}</tbody></table></div>}</section>)}</>}</section>
}
