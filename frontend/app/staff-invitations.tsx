'use client';
import {Feedback} from './feedback';
import {useState,useRef} from 'react';
import {request,ApiError,errorMessage} from '../lib/api';
import {tr} from '../lib/i18n';

type Portal='officer'|'department'|'admin';
type Invitation={invitation:string;portal:Portal;expires_at:string};
import StaffManagement from './staff-management';

export default function StaffInvitations({token,lang,logout}:{token:string;lang:string;logout:()=>void}){
 const [portal,P]=useState<Portal>('officer'),[hours,H]=useState(24),[issued,I]=useState<Invitation|null>(null),[busy,B]=useState(false),[message,M]=useState(''),[department,Department]=useState(''),[departments,Departments]=useState<{id:string;name:string;code?:string}[]>([]);
 const pending=useRef(false);const [loadingDepartments,LoadingDepartments]=useState(false);const [failed,Failed]=useState(false);
 async function loadDepartments(){if(pending.current)return;pending.current=true;LoadingDepartments(true);M('');Failed(false);try{Departments(await request(token,'/admin/staff-departments'))}catch(e){if(e instanceof ApiError&&e.status===401)logout();Failed(true);M(errorMessage(e))}finally{pending.current=false;LoadingDepartments(false)}}
 async function generate(){
  if(pending.current)return;pending.current=true;B(true);I(null);M('');Failed(false);
  try{I(await request<Invitation>(token,'/admin/staff-invitations','POST',{portal,expires_hours:hours,...(department&&portal!=='admin'?{department_id:department}:{})}));}
  catch(e){if(e instanceof ApiError&&e.status===401)logout();Failed(true);M(errorMessage(e));}
  finally{pending.current=false;B(false);}
 }
 return <section><h2>{tr(lang,"Staff invitations")}</h2><p>{tr(lang,"Generate a single-use, role-specific invitation for a trusted staff member. Share it privately; the code is displayed only once.")}</p>
 <form onSubmit={e=>{e.preventDefault();void generate()}}><fieldset disabled={busy||loadingDepartments} aria-busy={busy||loadingDepartments}><label>{tr(lang,"Staff role")}<select value={portal} onChange={e=>{P(e.target.value as Portal);Department('')}}><option value="officer">{tr(lang,"Grievance officer")}</option><option value="department">{tr(lang,"Department officer")}</option><option value="admin">{tr(lang,"Administrator")}</option></select></label>{portal!=='admin'&&<><button type="button" onClick={()=>void loadDepartments()}>{tr(lang,'Load departments')}</button><label htmlFor="invitation-department">{tr(lang,'Department scope')}</label><select id="invitation-department" required value={department} onChange={e=>Department(e.target.value)}><option value="">{tr(lang,'Choose department')}</option>{departments.map(d=><option key={d.id} value={d.id}>{tr(lang,d.name)}{d.code?' — '+d.code:''}</option>)}</select></>}<label>{tr(lang,"Expires in hours")}<input type="number" min={1} max={72} required value={hours} onChange={e=>H(Number(e.target.value))}/></label><button disabled={busy||(portal!=='admin'&&!department)}>{tr(lang,"Generate invitation")}</button></fieldset></form>
 <Feedback busy={busy||loadingDepartments} label={busy?'Generating…':'Loading…'} message={message} lang={lang} error={failed}/>{issued&&<div><label>{tr(lang,"Generated invitation code")}<input readOnly autoComplete="off" value={issued.invitation}/></label><p>{tr(lang,'Role')}: {tr(lang,issued.portal==='officer'?'Grievance officer':issued.portal==='department'?'Department officer':'Administrator')} · {tr(lang,'Expires')}: {new Date(issued.expires_at).toLocaleString(lang)}</p><button onClick={async()=>{try{await navigator.clipboard.writeText(issued.invitation);M('Code copied. Share privately.')}catch{M('Copy the code from the field.')}}}>{tr(lang,"Copy invitation")}</button><button onClick={()=>{I(null);M('Code hidden.')}}>{tr(lang,"Hide code")}</button></div>}<StaffManagement token={token} lang={lang} logout={logout}/></section>
}
