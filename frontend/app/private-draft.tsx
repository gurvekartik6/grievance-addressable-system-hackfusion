'use client';
import {useEffect,useRef,useState} from 'react';
import {draftSlot,sealDraft,openDraft} from '../lib/private-draft';
import {tr} from '../lib/i18n';

export default function PrivateDraft<T>({token,lang,value,restore,disabled,done}:{token:string;lang:string;value:()=>T;restore:(v:T)=>void;disabled:boolean;done:boolean}){
 const t=(s:string)=>tr(lang,s);
 const [slot,S]=useState(''),[exists,X]=useState(false),[secret,P]=useState(''),[busy,B]=useState(false),[msg,M]=useState(''),[automatic,Automatic]=useState(false);
 const own=useRef(''),epoch=useRef(0),latest=useRef(value);
 latest.current=value;
 const serialized=JSON.stringify(value());
 useEffect(()=>{let active=true;draftSlot(token).then(k=>{if(active){X(!!localStorage.getItem(k));S(k)}}).catch(()=>{if(active)M('Device storage unavailable')});return()=>{active=false;epoch.current++}},[token]);
 useEffect(()=>{if(done){epoch.current++;P('');B(false);M('');Automatic(false);try{if(slot&&own.current&&localStorage.getItem(slot)===own.current){localStorage.removeItem(slot);X(false)}}catch{}own.current=''}},[done,slot]);
 useEffect(()=>{
  if(!automatic||!slot||secret.length<12||disabled||done)return;
  const id=++epoch.current;
  const timer=window.setTimeout(async()=>{
   try{
    const before=localStorage.getItem(slot);
    const next=await sealDraft(slot,secret,latest.current());
    if(id!==epoch.current||!automatic)return;
    if(localStorage.getItem(slot)!==before)return;
    localStorage.setItem(slot,next);own.current=next;X(true);M('Automatically saved on this device');
   }catch{if(id===epoch.current)M('Automatic save paused. Check device storage and passphrase.')}
  },650);
  return()=>window.clearTimeout(timer);
 },[automatic,slot,secret,disabled,done,serialized]);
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
    localStorage.setItem(slot,next);own.current=next;X(true);Automatic(true);M('Encrypted copy saved. Automatic saving enabled.');
   }else if(record){
    if(mode==='delete'){
     if(!window.confirm(t('Delete encrypted copy?')))return;
     localStorage.removeItem(slot);X(false);own.current='';Automatic(false);
    }else{
     const snapshot=await openDraft(slot,secret,record);
     if(id!==epoch.current||!window.confirm(t('Open saved complaint and replace the current form?')))return;
     restore(snapshot);own.current=record;M('Resume draft')
    }
   }
   if(mode!=='save')P('');
  }catch{M('Check the passphrase or device storage.')}finally{if(id===epoch.current)B(false)}
 }
 if(done)return null;
 return <details className="private-copy"><summary>{t('Encrypted offline copy')}{exists?' · '+t('Resume draft'):''}</summary>
 <p>{t('Save a snapshot on this device. Keep the passphrase to reopen it after sign-in.')}</p>
 <fieldset disabled={busy||disabled}>
 <label>{t('Draft passphrase (12+ characters)')}<input type="password" autoComplete="new-password" maxLength={160} value={secret} onChange={e=>P(e.target.value)}/></label>
 <button type="button" disabled={!slot||secret.length<12} onClick={()=>void act('save')}>{t('Save and enable automatic saving')}</button>
 {exists&&<><button type="button" disabled={secret.length<12} onClick={()=>void act('open')}>{t('Resume draft')}</button><button type="button" className="civic-outline" onClick={()=>void act('delete')}>{t('Delete encrypted copy?')}</button></>}
 <label><input type="checkbox" checked={automatic} onChange={e=>Automatic(e.target.checked)} disabled={!exists||secret.length<12}/>{t('Automatically save changes on this device')}</label>
 </fieldset>
 <p role="status">{busy?t('Loading…'):t(msg)}</p></details>
}
