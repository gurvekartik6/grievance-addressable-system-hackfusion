'use client';
import {useState} from 'react';
import type {Case} from '../lib/api';
const enc=new TextEncoder();
export function OfflineTransfer({cases,apply}:{cases:Case[];apply?:(text:string,place:string)=>void}){
 const [pass,P]=useState(''),[note,N]=useState(''),[evidence,E]=useState('');
 async function transfer(){
  try{
   const name=apply?'draft':'status';
   const data=apply?JSON.parse(localStorage.getItem('js-'+name)||'null'):null;
   const salt=data?new Uint8Array(data.s):crypto.getRandomValues(new Uint8Array(16));
   const iv=data?new Uint8Array(data.i):crypto.getRandomValues(new Uint8Array(12));
   const secret=await crypto.subtle.importKey('raw',enc.encode(pass),'PBKDF2',false,['deriveKey']);
   const key=await crypto.subtle.deriveKey({name:'PBKDF2',salt,iterations:600000,hash:'SHA-256'},secret,{name:'AES-GCM',length:256},false,['encrypt','decrypt']);
   const algorithm={name:'AES-GCM',iv,additionalData:enc.encode(name)};
   if(apply){
    const plain=await crypto.subtle.decrypt(algorithm,key,new Uint8Array(data.c));
    const d=JSON.parse(new TextDecoder().decode(plain));
    if(typeof d.text!=='string'||typeof d.place!=='string')throw Error();
    if(!window.confirm('Replace the current form with this device draft? Review before submitting.'))return;
    apply(d.text,d.place);
    E(/^data:image\/(jpeg|png|webp);base64,/.test(d.photo)?d.photo:'');
    N('Review the category and details. Attach any saved photo separately under Site Evidence.');
   }else{
    const plain=JSON.stringify({time:new Date().toISOString(),items:cases.map(c=>[c.tracking_reference,c.status])});
    const encrypted=await crypto.subtle.encrypt(algorithm,key,enc.encode(plain));
    localStorage.setItem('js-status',JSON.stringify({s:Array.from(salt),i:Array.from(iv),c:Array.from(new Uint8Array(encrypted))}));
    N('Encrypted snapshot saved on this device.');
   }
   P('');
  }catch{N('Check your passphrase, saved draft and device storage.')}
 }
 return <details><summary>{apply?'Recover offline draft':'Save this page of statuses for offline use'}</summary>
 <label>Device passphrase (12+ characters)<input type="password" autoComplete="off" value={pass} onChange={e=>P(e.target.value)}/></label>
 <button type="button" disabled={pass.length<12} onClick={transfer}>{apply?'Unlock draft':'Save encrypted snapshot'}</button>
 <p role="status">{note}</p>{evidence&&<a href={evidence} download="evidence">Download saved photo</a>}</details>
}
