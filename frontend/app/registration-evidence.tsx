'use client';
import {SiteLocation} from './site-location';
import {useState,useRef,useEffect} from 'react';
import {compress} from './evidence-comparison';
import {tr} from '../lib/i18n';
export const emptySite={lat:'',lon:'',landmark:'',photo:'',consent:false};
export type Attachment=typeof emptySite;
export function hasSite(s:Attachment){return !!(s.lat||s.lon||s.landmark.trim()||s.photo)}
export function validSite(s:Attachment){
 return !hasSite(s)||(s.consent&&((!s.lat&&!s.lon)||(!!s.lat&&!!s.lon&&Math.abs(Number(s.lat))<=90&&Math.abs(Number(s.lon))<=180)))
}
export function RegistrationEvidence({lang,site,change,working,disabled}:{lang:string;site:Attachment;change:(v:Attachment)=>void;working:(b:boolean)=>void;disabled:boolean}){
 const t=(s:string)=>tr(lang,s),[error,E]=useState(''),alive=useRef(true);
 useEffect(()=>{alive.current=true;return()=>{alive.current=false}},[]);
 function update(p:Partial<Attachment>){change({...site,consent:false,...p})}
 async function pick(file?:File){
  if(!file)return;working(true);E('');
  try{const photo=await compress(file);if(alive.current)update({photo})}
  catch{E('Choose a smaller JPEG or PNG image.')}finally{working(false)}
 }
 return <details className="registration-site"><summary>{t('Photo and location (optional)')}{hasSite(site)?' · '+t(site.consent?'Yes':'Verification pending'):''}</summary>
 <fieldset disabled={disabled}><p>{t('Public infrastructure evidence is optional and unverified. Never include faces, home locations or personal information.')}</p>
 <SiteLocation lang={lang} value={{lat:site.lat,lon:site.lon,landmark:site.landmark}} onChange={update}/>
<label>{t('Upload photo from device')}<input type="file" accept="image/jpeg,image/png" onChange={e=>{void pick(e.target.files?.[0]);e.target.value=''}}/></label><label>{t('Capture photo with camera')}<input type="file" accept="image/jpeg,image/png" capture="environment" onChange={e=>{void pick(e.target.files?.[0]);e.target.value=''}}/></label>
 {site.photo&&<><img alt={t('Selected grievance evidence preview')} src={'data:image/jpeg;base64,'+site.photo}/><p>{t('Photo selected. It will be sent for authorized department review after you submit the grievance.')}</p></>}
 {hasSite(site)&&<><label className="civic-access-check"><input type="checkbox" checked={site.consent} onChange={e=>update({consent:e.target.checked})}/>{t('I consent to authorized officers viewing this evidence.')}</label><button type="button" className="civic-outline" onClick={()=>change(emptySite)}>{t('Remove evidence')}</button></>}
 {error&&<p role="alert">{t(error)}</p>}</fieldset></details>
}
