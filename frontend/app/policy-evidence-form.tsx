'use client';
import {useEffect,useState} from 'react';
export default function PolicyEvidenceForm({token,lang,grievanceId}:{token:string;lang:string;grievanceId:string}){
 const [mode,Mode]=useState('loading'),[note,Note]=useState(''),[before,Before]=useState<File|null>(null),[after,After]=useState<File|null>(null),[message,Message]=useState(''),[busy,Busy]=useState(false);
 useEffect(()=>{let live=true;const base=process.env.NEXT_PUBLIC_API_BASE||'http://localhost:8000/api/v1';void fetch(base+'/officer/grievances/'+encodeURIComponent(grievanceId)+'/policy-evidence-requirement',{headers:{Authorization:'Bearer '+token},cache:'no-store'}).then(async r=>{if(!r.ok)throw new Error('Requirement unavailable');const d=await r.json();if(live)Mode(d.evidence_mode)}).catch(()=>{if(live)Mode('unavailable')});return()=>{live=false}},[token,grievanceId]);
 async function encode(file:File){
  if(!file.type.startsWith('image/'))throw new Error('Choose a JPEG or PNG photo.');
  const bitmap=await createImageBitmap(file),scale=Math.min(1,1000/Math.max(bitmap.width,bitmap.height)),canvas=document.createElement('canvas');
  canvas.width=Math.max(1,Math.round(bitmap.width*scale));canvas.height=Math.max(1,Math.round(bitmap.height*scale));
  const context=canvas.getContext('2d');if(!context)throw new Error('Photo processing is unavailable.');context.drawImage(bitmap,0,0,canvas.width,canvas.height);bitmap.close();
  for(const quality of [0.78,0.65,0.52,0.4]){const blob=await new Promise<Blob>((reso¶»§q«^