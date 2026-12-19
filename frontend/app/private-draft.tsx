'use client';
import {useEffect,useRef,useState} from 'react';
import {draftSlot,sealDraft,openDraft} from '../lib/private-draft';
import {tr} from '../lib/i18n';
export default function PrivateDraft<T>({token,lang,value,restore,disabled,done}:{token:string;lang:string;value:()=>T;restore:(v:T)=>void;disabled:boolean;done:boolean}){
 const t=(s:string)=>tr(lang,s);
 const [slot,S]=useState(''),[exists,X]=useState(false),[secret,P]=useState(''),[busy,B]=useState(false),[msg,M]=useState('');
 const own=useRef(''),epoch=useRef(0);
 useEffect(()=>{let active=true;draftSlot(token).then(k=>{if(active){X(!!localStorage.getItem(k));S(k)}}).catch(()=>{if(active)M('Device storage unavailable')});return()=>{active=false;epoch.current++}},[token]);
 useEffect(()=>{if(done){epoch.current++;P('');B(false);M('');try{if(slot&&own.current&&localStorage.getItem(slot)===own.current){localStorage.removeItem(slot);X(false)}}catch{}own.current=''}},[done,slot]);
 async function act(mode:'save'|'open'|'delete'){
  if(!slot||busy||disabled)return;
  const id=++epoch.current;B(true);M('');
  try{
   const record=localStorage.getItem(slot);
   if(mode==='save'){
    if(record&&!window.confirm(t('Replace the encrypted copy?')))return;
    const next=await sealDraft(slot,secret,value());
    if(id!==epoch.current)return;
    if(localStorage.getItem(slot)!==record)throw new Error();
    localStorage.setItem(slot,next);own.current=next;X(true);M('Encrypted copy saved');
   }else if(record){
    if(mode==='delete'){
     if(!window.confirm(t('Delete encrypted copy?')))return;
     localStorage.removeItem(slot);X(false);own.current='';
    }else{
     const snapshot=await openDraft(slot,secret,record);
     if(id!==epoch.current||!window.confirm(t('Open saved complaint and replace the current form?')))return;
     restore(snapshot);own.current=record;M('Resume draft')
    }
   }
   P('');
  }catch{M('Check the passphrase or device storage.')}finally{if(id===epoch.current)B(false)}
 }
 if(done)return null;
 return <details className="private-copy"><summary>{t('Encrypted offline copy')}{exists?' · '+t('Resume draft'):''}</summary>
 <p>{t('Save a snapshot on this device. Keep the passphrase to reopen it after sign-in.')}</p>
 <fieldset disabled={busy||disabled}><label>{t('Draft passphrase (12+ characters)')}<input type="password" autoComplete="new-password" maxLength={160} value={secret} onChange={e=>P(e.target.value)}/></label>
 <button type="button" disabled={!slot||secret.length<12} onClick={()=>void act('save')}>{t('Save draft')}</button>
 {exists&&<><button type="button" disabled={secret.length<12} onClick={()=>void act('open')}>{t('Resume draft')}</button><button type="button" className="civic-outline" onClick={()=>void act('delete')}>{t('Delete encrypted copy?')}</button></>}</fieldset>
 <p role="status">{busy?t('Loading…'):t(msg)}</p></details>
}
