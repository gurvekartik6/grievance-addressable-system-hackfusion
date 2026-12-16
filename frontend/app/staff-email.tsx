'use client';
import {useState,useRef,type FormEvent} from 'react';
import {request,ApiError,errorMessage} from '../lib/api';
import {tr} from '../lib/i18n';
import {Feedback} from './feedback';
import StaffInvitations from './staff-invitations';
type Approval={id:string;name:string;email:string;portal:string;department_id:string|null;status:string};
type Dept={id:string;name:string};
type Contact={department:string;email:string;operational:boolean};
export default function StaffEmail({token,lang,logout}:{token:string;lang:string;logout:()=>void}){
 const t=(s:string)=>tr(lang,s);
 const [name,N]=useState(''),[email,E]=useState(''),[portal,P]=useState('department'),[dept,D]=useState(''),[depts,Depts]=useState<Dept[]>([]),[rows,Rows]=useState<Approval[]>([]),[contacts,Contacts]=useState<Contact[]>([]),[busy,B]=useState(false),[error,ErrorState]=useState(''),[loaded,Loaded]=useState(false);
 const pending=useRef(false);
 async function load(){const [a,d,c]=await Promise.all([request<Approval[]>(token,'/admin/staff-email-approvals'),request<Dept[]>(token,'/admin/staff-departments'),request<Contact[]>(token,'/admin/department-contact-directory')]);Rows(a);Depts(d);Contacts(c);Loaded(true)}
 async function run(fn:()=>Promise<void>){if(pending.current)return;pending.current=true;B(true);ErrorState('');try{await fn()}catch(e){if(e instanceof ApiError&&e.status===401)logout();ErrorState(errorMessage(e))}finally{pending.current=false;B(false)}}
 async function submit(e:FormEvent){e.preventDefault();await run(async()=>{await request(token,'/admin/staff-email-approvals','POST',{name,email,portal,department_id:portal==='admin'?null:dept});N('');E('');await load()})}
 return <section className="staff-email"><h2>{t('Staff email access')}</h2><p>{t('Approve a verified email once. Staff then sign in with that email; no invitation code is needed.')}</p><button type="button" disabled={busy} onClick={()=>void run(load)}>{t('Load staff and departments')}</button><Feedback busy={busy} message={error} error lang={lang}/>
 {loaded&&<><form onSubmit={submit}><label>{t('Display name')}<input required maxLength={160} value={name} onChange={e=>N(e.target.value)}/></label><label>{t('Staff email')}<input required type="email" maxLength={254} value={email} onChange={e=>E(e.target.value)}/></label><label>{t('Role')}<select value={portal} onChange={e=>{P(e.target.value);D('')}}><option value="department">{t('Department officer')}</option><option value="officer">{t('Grievance officer')}</option><option value="admin">{t('Administrator')}</option></select></label>{portal!=='admin'&&<label>{t('Department scope')}<select required value={dept} onChange={e=>D(e.target.value)}><option value="">{t('Choose department')}</option>{depts.map(d=><option key={d.id} value={d.id}>{t(d.name)}</option>)}</select></label>}<button disabled={busy}>{t('Approve email')}</button></form><h3>{t('Approved staff emails')}</h3>{rows.length===0&&<p>{t('No records.')}</p>}{rows.map(row=><article key={row.id}><strong>{row.name}</strong><p>{row.email} · {t(row.portal)} · {t(row.status)}</p>{row.status==='pending'&&<button type="button" disabled={busy} onClick={()=>{if(window.confirm(t('Revoke staff email approval?')))void run(async()=>{await request(token,'/admin/staff-email-approvals/'+row.id+'/revoke','POST');await load()})}}>{t('Revoke')}</button>}</article>)}
 <details><summary>{t('Department contact directory')}</summary><p>{t('Imported sample addresses are reference only. They cannot sign in or receive messages.')}</p>{contacts.map(c=><article key={c.department}><strong>{t(c.department)}</strong><p>{c.email}</p></article>)}</details></>}
 <details className="civic-technical"><summary>{t('Advanced staff administration')}</summary><StaffInvitations token={token} lang={lang} logout={logout}/></details></section>
}
