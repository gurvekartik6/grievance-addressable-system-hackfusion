'use client';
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
 <label>{t('Landmark')}<input maxLength={180} value={site.landmark} onChange={e=>update({landmark:e.target.value})}/></label>
 <a href="https://www.openstreetmap.org/" target="_blank" rel="noopener noreferrer">{t('Open map')}</a>
 <div className="civic-access-coords">{(['lat','lon'] as const).map(k=><label key={k}>{t(k==='lat'?'Latitude':'Longitude')}<input type="number" step="any" min={k==='lat'?-90:-180} max={k==='lat'?90:180} value={site[k]} onChange={e=>update({[k]:e.target.value})}/></label>)}</div>
 <label>{t('Photo')}<input type="file" accept="image/jpeg,image/png" onChange={e=>{void pick(e.target.files?.[0]);e.target.value=''}}/></label>
 {site.photo&&<img alt={t('Photo')} src={'data:image/jpeg;base64,'+site.photo}/>}
 {hasSite(site)&&<><label className="civic-access-check"><input type="checkbox" checked={site.consent} onChange={e=>update({consent:e.target.checked})}/>{t('I consent to authorized officers viewing this evidence.')}</label><button type="button" className="civic-outline" onClick={()=>change(emptySite)}>{t('Remove evidence')}</button></>}
 {error&&<p role="alert">{t(error)}</p>}</fieldset></details>
}
