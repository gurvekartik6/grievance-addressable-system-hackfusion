'use client';
import {useState} from 'react';
import type {Case} from '../lib/api';
import {seal} from '../public/pwa/vault.js';
import {tr} from '../lib/i18n';

export type DeviceDraft={id:string;text:string;place:string;landmark?:string;photo?:string};

export function OfflineTransfer({cases,sync,apply,lang}:{cases:Case[];sync?:string;lang:string;apply?:(draft:DeviceDraft)=>Promise<void>}){
 const t=(key:string)=>tr(lang,key);
 const [pass,P]=useState(''),[note,N]=useState(''),[busy,B]=useState(false);
 async function transfer(){
  B(true);
  try{
   if(apply){
    const d=await seal('draft',pass);
    if(!d.id||typeof d.text!=='string'||typeof d.place!=='string')throw Error();
    if(!window.confirm(t('Recover this device draft for the signed-in account? Review before submitting.')))return;
    await apply(d);
    N(t('Recovered. Review your details or existing receipt.'));
   }else{
    if(!sync||!cases.length)return;
    await seal('status',pass,{time:sync,synced:true,items:cases.map(c=>[c.tracking_reference,c.status])});
    N(t('Encrypted snapshot saved on this device.'));
   }
  }catch{N(t('Check your passphrase, saved copy, account and connection.'))}
  finally{B(false);P('')}
 }
 return <details><summary>{t(apply?'Recover offline draft':'Save this page of statuses for offline use')}</summary>
 <label>{t('Device passphrase (12+ characters)')}<input type="password" autoComplete="off" value={pass} onChange={e=>P(e.target.value)}/></label>
 <button type="button" disabled={busy||pass.length<12||(!apply&&(!sync||!cases.length))} onClick={transfer} >{t(apply?'Unlock draft':'Save encrypted snapshot')}</button>
 <p role="status">{note}</p></details>
}
