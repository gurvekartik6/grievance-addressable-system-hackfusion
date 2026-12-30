'use client';
import {useCallback,useEffect,useState} from 'react';
type Release={id:string;version:string;status:string;effective_from:string|null;effective_until:string|null;summary:Record<string,number>};
export default function PolicyReleases({token,lang}:{token:string;lang:string}){
 const [rows,Rows]=useState<Release[]>([]),[version,Version]=useState('V2'),[file,FileValue]=useState<File|null>(null),[busy,Busy]=useState(false),[message,Message]=useState(''),[error,ErrorValue]=useState(false);
 const load=useCallback(async()=>{const base=process.env.NEXT_PUBLIC_API_BASE||'http://localhost:8000/api/v1';const r=await fetch(base+'/admin/policy-releases',{headers:{Authorization:'Bearer '+token},cache:'no-store'});if(!r.ok)throw new Error('Unable to load policy releases ('+r.status+')');Rows(await r.json())},[token]);
 useEffect(()=>{void load().catch(e=>{Message(e.message);ErrorValue(true)})},[load]);
 async function run(action:()=>Promise<string>){if(busy)return;Busy(true);Message('');ErrorValue(false);try{Message(await action());await load()}catch(e){Message(e instanceof Error?e.message:'Policy action failed');ErrorValue(true)}finally{Busy(false)}}
 const active=rows.find(r=>r.status==='active');
 return <section className="district-insights" aria-labelledby="policy-releases-heading">
  <div className="insight-heading"><div><h2 id="policy-releases-heading">Policy Releases</h2><p>Import, validate, activate and audit versioned grievance policies.</p></div><button type="button¶»§q«^