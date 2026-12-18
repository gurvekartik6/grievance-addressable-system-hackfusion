'use client';
import {Feedback} from './feedback';
import {useState,useRef} from 'react';
import {request,ApiError,errorMessage} from '../lib/api';
import {tr} from '../lib/i18n';
type Invitation={id:string;portal:string;department_id:string|null;status:string;expires_at:string};
type Staff={id:string;name:string;portal:string;department_id:string|null;department_ids?:string[];global_scope?:boolean;active:boolean;self:boolean};
type Department={id:string;name:string;code?:string};
export default function StaffManagement({token,lang,logout}:{token:string;lang:string;logout:()=>void}){
 const [invites,I]=useState<Invitation[]|null>(null),[staff,S]=useState<Staff[]|null>(null),[departments,D]=useState<Department[]>([]),[busy,B]=useState(false),[message,M]=useState('');
 const t=(k:string)=>tr(lang,k);
 const roleLabel=(portal:string)=>t(({officer:'Grievance officer',department:'Department officer',field:'Field officer',supervisor:'Department supervisor',admin:'Administrator'} as Record<string,string>)[portal]||portal);
 const pending=useRef(false);
 async function run(fn:()=>Promise<void>){if(pending.current)return;pending.current=true;B(true);M('');try{await fn()}catch(e){if(e instanceof ApiError&&e.status===401)logout();M(errorMessage(e))}finally{pending.current=false;B(false)}}
 async function load(){const [a,b,c]=await Promise.all([request<Invitation[]>(token,'/admin/staff-invitations'),request<Staff[]>(token,'/admin/staff-accounts'),request<Department[]>(token,'/admin/staff-departments')]);I(a);S(b);D(c)}
 const departmentLabel=(d:Department)=>t(d.name)+(d.code?' — '+d.code:'');
 const name=(id:string|null)=>{const d=departments.find(d=>d.id===id);return d?departmentLabel(d):t('Department scope')};
 return <section><h3>{t('Staff administration')}</h3><button disabled={busy} onClick={()=>void run(load)}>{t('Load staff and invitation history')}</button><Feedback busy={busy} message={message} lang={lang} error/>
 {invites&&<><h4>{t('Invitation history')}</h4>{invites.length===0&&<p>{t('No records.')}</p>}<div className="table-scroll"><table><thead><tr><th>{t('Role')}</th><th>{t('Department scope')}</th><th>{t('Status')}</th><th>{t('Expires')}</th><th>{t('Action')}</th></tr></thead><tbody>{invites.map(i=><tr key={i.id}><td>{roleLabel(i.portal)}</td><td>{name(i.department_id)}</td><td>{t(i.status)}</td><td>{new Date(i.expires_at).toLocaleString(lang)}</td><td><button disabled={busy||i.status!=='pending'} onClick={()=>{if(window.confirm(t('Revoke invitation?')))void run(async()=>{await request(token,'/admin/staff-invitations/'+i.id+'/revoke','POST');await load()})}}>{t('Revoke')}</button></td></tr>)}</tbody></table></div></>}
 {staff&&<><h4>{t('Staff accounts')}</h4>{staff.map(u=><article key={u.id}><strong>{u.name}</strong><p>{roleLabel(u.portal)} · {t(u.active?'Active':'Inactive')}</p>{!u.self&&<>{u.portal!=='admin'&&<><fieldset><legend>{t('Department scope')}</legend>{u.global_scope&&<p role="status">{t('Choose department')}</p>}{departments.map(d=><label key={d.id}><input type="checkbox" disabled={busy} checked={(u.department_ids||[]).includes(d.id)} onChange={e=>{const checked=e.target.checked;S(old=>old?.map(x=>x.id===u.id?{...x,department_ids:checked?[...(x.department_ids||[]),d.id]:(x.department_ids||[]).filter(id=>id!==d.id)}:x)||null)}}/>{departmentLabel(d)}</label>)}</fieldset><button disabled={busy||!(u.department_ids||[]).length} onClick={()=>{if(window.confirm(t('Update staff permissions?')))void run(async()=>{await request(token,'/admin/staff-accounts/'+u.id+'/update','POST',{active:u.active,department_ids:u.department_ids||[]});await load()})}}>{t('Save scope')}</button></>}<button disabled={busy||(!u.active&&u.portal!=='admin'&&!(u.department_ids||[]).length)} onClick={()=>{if(window.confirm(t('Update staff permissions?')))void run(async()=>{await request(token,'/admin/staff-accounts/'+u.id+'/update','POST',{active:!u.active,department_ids:u.department_ids||[]});await load()})}}>{t(u.active?'Deactivate':'Reactivate')}</button></>}</article>)}</>}</section>
}
