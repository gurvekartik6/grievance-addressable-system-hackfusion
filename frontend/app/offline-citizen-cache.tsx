'use client';

import {useEffect,useState} from 'react';
import {draftSlot} from '../lib/private-draft';
import {hasOfflineDeviceEncryption,initializeOfflineDevice,unlockOfflineDevice} from '../lib/offline-crypto';
import {readOfflineSnapshot,saveOfflineSnapshot} from '../lib/offline-snapshots';
import {tr} from '../lib/i18n';

export default function OfflineCitizenCache<T>({
 token,lang,online,value,restore,
}:{
 token:string;lang:string;online:boolean;value:T;
 restore:(value:T)=>void;
}){
 const t=(key:string)=>tr(lang,key);
 const [binding,Binding]=useState('');
 const [secret,Secret]=useState('');
 const [unlocked,Unlocked]=useState(false);
 const [message,Message]=useState('');
 const [busy,Busy]=useState(false);
 useEffect(()=>{let active=true;draftSlot(token).then(value=>{if(active)Binding(value)}).catch(()=>{if(active)Message('Offline account binding unavailable.')});return()=>{active=false}},[token]);
 useEffect(()=>{
  if(!unlocked||!online||!binding||!secret)return;
  void saveOfflineSnapshot({accountBinding:binding,role:'citizen',resource:'citizen-tracking-v1',value,passphrase:secret,ttlMs:48*60*60*1000})
   .then(()=>Message('Encrypted citizen tracking snapshot refreshed.'))
   .catch(()=>Message('Could not refresh the encrypted tracking snapshot.'));
 },[value,unlocked,online,binding,secret]);
 async function unlock(){
  if(secret.length<12||!binding)return;
  Busy(true);Message('');
  try{
   if(await hasOfflineDeviceEncryption())await unlockOfflineDevice(secret);
   else await initializeOfflineDevice(secret);
   const snapshot=await readOfflineSnapshot<T>({accountBinding:binding,role:'citizen',resource:'citizen-tracking-v1',passphrase:secret});
   if(snapshot){restore(snapshot.value);Message(snapshot.expired?'Restored an expired snapshot. Reconnect to refresh before taking action.':'Encrypted tracking snapshot restored.');}
   else Message('Device encryption enabled. Your current tracking records will be saved while online.');
   Unlocked(true);
  }catch{Message('Could not unlock the offline workspace. Check the device passphrase.');}
  finally{Busy(false)}
 }
 return <details className="workspace-detail">
  <summary>{t('Encrypted offline tracking')}</summary>
  <p>{t('Keep a private, encrypted copy of your latest synchronized grievance tracking records on this device.')}</p>
  <label>{t('Device passphrase (12+ characters)')}<input type="password" autoComplete="new-password" value={secret} onChange={e=>Secret(e.target.value)}/></label>
  <button type="button" disabled={busy||secret.length<12||!binding} onClick={()=>void unlock()}>{t('Unlock or restore tracking')}</button>
  <p role="status">{t(message)}</p>
 </details>;
}
