'use client';
import {useState} from 'react';
import {request,ApiError} from '../lib/api';

type Portal='officer'|'department'|'admin';
type Invitation={invitation:string;portal:Portal;expires_at:string};

export default function StaffInvitations({token,logout}:{token:string;logout:()=>void}){
 const [portal,P]=useState<Portal>('officer'),[hours,H]=useState(24),[issued,I]=useState<Invitation|null>(null),[busy,B]=useState(false),[message,M]=useState('');
 async function generate(){
  B(true);I(null);M('');
  try{I(await request<Invitation>(token,'/admin/staff-invitations','POST',{portal,expires_hours:hours}));}
  catch(e){if(e instanceof ApiError&&e.status===401)logout();M(e instanceof Error?e.message:'Unable to generate invitation.');}
  finally{B(false);}
 }
 return <section><h2>Staff invitations</h2><p>Generate a single-use, role-specific invitation for a trusted staff member. Share it privately; the code is displayed only once.</p>
 <form onSubmit={e=>{e.preventDefault();void generate()}}><label>Staff role<select value={portal} onChange={e=>P(e.target.value as Portal)}><option value="officer">Grievance officer</option><option value="department">Department officer</option><option value="admin">Administrator</option></select></label><label>Expires in hours<input type="number" min={1} max={72} required value={hours} onChange={e=>H(Number(e.target.value))}/></label><button disabled={busy}>Generate invitation</button></form>
 <p role="status">{busy?'Generating…':message}</p>{issued&&<div><label>Generated invitation code<input readOnly autoComplete="off" value={issued.invitation}/></label><p>Role: {issued.portal} · Expires: {new Date(issued.expires_at).toLocaleString()}</p><button onClick={async()=>{try{await navigator.clipboard.writeText(issued.invitation);M('Code copied. Share privately.')}catch{M('Copy the code from the field.')}}}>Copy invitation</button><button onClick={()=>{I(null);M('Code hidden.')}}>Hide code</button></div>}</section>
}
