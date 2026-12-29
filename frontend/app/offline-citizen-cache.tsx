'use client';

import {useEffect,useState} from 'react';
import {draftSlot} from '../lib/private-draft';
import {hasOfflineDeviceEncryption,initializeOfflineDevice,unlockOfflineDevice} from '../lib/offline-crypto';
import {readOfflineSnapshot,saveOfflineSnapshot} from '../lib/offline-snapshots';
import {tr} from '../lib/i18n';
import {synchronizeOfflineOperations} from '../lib/offline-sync';
import {createJanSahayakSyncTransport} from '../lib/offline-api-transport';

export default function OfflineCitizenCache<T>({
 token,lang,online,value,restore,onUnlock,onSynced,
}:{
 token:string;lang:string;online:boolean;value:T;
 restore:(value:T)=>void;
 onUnlock?:(context:{accountBinding:string;passphrase:string})=>void;
 onSynced?:(context:{accountBinding:string;passphrase:string})=>void;
}){
 const t=(key:string)=>tr(lang,key);
 const [binding,Binding]=useState('');
 const [secret,Secret]=useState('');
 const [unlocked,Unlocked]=useState(false);
 const [message,Message]=useState('');
 const [busy,Busy]=useState(false);
 useEffect(()=>{let active=true;Binding('');Unlocked(false);Secret('');draftSlot(token).then(value=>{if(active)Binding(value)}).catch(()=>{if(active)Message('Offline account binding unavailable.')});return()=>{active=false}},[token]);
 useEffect(()=>{
  if(!unlocked||!binding||!secret||!online)return;
  void saveOfflineSnapshot({accountBinding:binding,role:'citizen',resource:'citizen-tracking-v1',value,passphrase:secret,ttlMs:48*60*60*1000})
   .then(()=>Message('Encrypted citizen tracking snapshot refreshed.'))
   .catch(()=>Message('Could not refresh the encrypted tracking snapshot.'));
 },[value,unlocked,online,binding,secret]);
 async function syncQueued(){
  if(!online||!binding||!secret)return;Busy(true);Message('');
  try{if(await draftSlot(token)!==binding)throw new Error('Offline account does not match the active session.');const summary=await synchronizeOfflineOperations({accountBinding:binding,passphrase:secret,transport:createJanSahayakSyncTransport(token),batchSize:20});
   Message(`${summary.acknowledged} ${t('actions synchronized')}; ${summary.conflicts} ${t('conflicts')}; ${summary.rejected} ${t('rejected')}; ${summary.deferred} ${t('waiting')}.`);
   if(summary.acknowledged)onSynced?.({accountBinding:binding,passphrase:secret});
  }catch{Message('Sync outcome is unknown. Reconnect and retry safely.');}finally{Busy(false)}
 }
 async function unlock(){
  if(secret.length<12||!binding)return;
  Busy(true);Message('');
  try{
   if(await draftSlot(token)!==binding)throw new Error('Offline account does not match the active session.');
   if(await hasOfflineDeviceEncryption())await unlockOfflineDevice(secret);
   else await initializeOfflineDevice(secret);
   if(online){
    await saveOfflineSnapshot({accountBinding:binding,role:'citizen',resource:'citizen-tracking-v1',value,passphrase:secret,ttlMs:48*60*60*1000});
    Message('Fresh server-authorized tracking data encrypted on this device.');
   }else{
    const snapshot=await readOfflineSnapshot<T>({accountBinding:binding,role:'citizen',resource:'citizen-tracking-v1',passphrase:secret});
    if(snapshot?.expired){Message('This offline snapshot has expired. Reconnect to load a fresh authorized copy before using tracking.');return;}
    if(snapshot){restore(snapshot.value);Message('Encrypted tracking snapshot restored.');}
    else {Message('No saved tracking snapshot is available yet. Reconnect to load your records before going offline.');return;}
   }
   Unlocked(true);onUnlock?.({accountBinding:binding,passphrase:secret});
  }catch{Message('Could not unlock the offline workspace. Check the device passphrase.');}
  finally{Busy(false)}
 }
 return <details className="workspace-detail">
  <summary>{t('Encrypted offline tracking')}</summary>
  <p>{t('Keep a private, encrypted copy of your latest synchronized grievance tracking records on this device.')}</p>
  <label>{t('Device passphrase (12+ characters)')}<input type="password" autoComplete="new-password" value={secret} onChange={e=>Secret(e.target.value)}/></label>
  <div className="civic-access-row"><button type="button" disabled={busy||secret.length<12||!binding} onClick={()=>void unlock()}>{t('Unlock or restore tracking')}</button><button type="button" disabled={busy||!unlocked||!online} onClick={()=>void syncQueued()}>{t('Synchronize queued citizen actions')}</button></div>
  <p role="status">{t(message)}</p>
 </details>;
}
