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
export function RegistrationEvidence({lang,site,change,working,disabled,includeLocation=true}:{lang:string;site:Attachment;change:(v:Attachment)=>void;working:(b:boolean)=>void;disabled:boolean;includeLocation?:boolean}){
 const t=(s:string)=>tr(lang,s),[error,E]=useState(''),alive=useRef(true),video=useRef<HTMLVideoElement>(null),stream=useRef<MediaStream|null>(null);
 const [cameraOpen,CameraOpen]=useState(false);
 useEffect(()=>{alive.current=true;return()=>{alive.current=false;stream.current?.getTracks().forEach(track=>track.stop());stream.current=null}},[]);
 useEffect(()=>{if(cameraOpen&&video.current&&stream.current){video.current.srcObject=stream.current;void video.current.play().catch(()=>E('Camera preview could not start. Check browser camera permissions.'))}return()=>{if(!cameraOpen&&stream.current){stream.current.getTracks().forEach(track=>track.stop());stream.current=null}}},[cameraOpen]);
 async function openCamera(){E('');if(!navigator.mediaDevices?.getUserMedia){E('Camera access is unavailable. Use a secure HTTPS page or upload a photo from your device.');return}try{const active=await navigator.mediaDevices.getUserMedia({video:{facingMode:{ideal:'environment'}},audio:false});stream.current=active;CameraOpen(true)}catch{E('Camera could not open. Allow camera permission in your browser, check that no other app is using it, or upload a photo instead.')}}
 async function capture(){const node=video.current;if(!node||!node.videoWidth||!node.videoHeight){E('Camera is not ready yet.');return}const canvas=document.createElement('canvas');canvas.width=node.videoWidth;canvas.height=node.videoHeight;const context=canvas.getContext('2d');if(!context){E('Camera capture is unavailable.');return}context.drawImage(node,0,0,canvas.width,canvas.height);const blob=await new Promise<Blob|null>(resolve=>canvas.toBlob(resolve,'image/jpeg',0.88));if(!blob){E('Could not capture the photo. Try again.');return}await pick(new File([blob],'grievance-evidence.jpg',{type:'image/jpeg'}));CameraOpen(false);}
 useEffect(()=>{alive.current=true;return()=>{alive.current=false}},[]);
 function update(p:Partial<Attachment>){change({...site,consent:false,...p})}
 async function pick(file?:File){
  if(!file)return;working(true);E('');
  try{const photo=await compress(file);if(alive.current)update({photo})}
  catch{E('Choose a smaller JPEG or PNG image.')}finally{working(false)}
 }
 return <details className="registration-site"><summary>{t('Photo and location (optional)')}{hasSite(site)?' · '+t(site.consent?'Yes':'Verification pending'):''}</summary>
 <fieldset disabled={disabled}><p>{t('Public infrastructure evidence is optional and unverified. Never include faces, home locations or personal information.')}</p>
 {includeLocation&&<SiteLocation lang={lang} value={{lat:site.lat,lon:site.lon,landmark:site.landmark}} onChange={update}/>}
<label>{t('Upload photo from device')}<input type="file" accept="image/jpeg,image/png" onChange={e=>{void pick(e.target.files?.[0]);e.target.value=''}}/></label><button type="button" className="civic-outline" onClick={()=>void openCamera()} disabled={cameraOpen}>{t('Open camera')}</button><label>{t('Capture photo with camera')}<input type="file" accept="image/jpeg,image/png" capture="environment" onChange={e=>{void pick(e.target.files?.[0]);e.target.value=''}}/></label>{cameraOpen&&<div className="registration-camera"><video ref={video} autoPlay muted playsInline aria-label={t('Live camera preview')} style={{width:'100%',maxHeight:'22rem',background:'#111',objectFit:'contain'}}/><div className="registration-camera-actions"><button type="button" onClick={()=>void capture()}>{t('Take photo')}</button><button type="button" className="civic-outline" onClick={()=>CameraOpen(false)}>{t('Close camera')}</button></div></div>}
 {site.photo&&<><img alt={t('Selected grievance evidence preview')} src={'data:image/jpeg;base64,'+site.photo}/><p>{t('Photo selected. It will be sent for authorized department review after you submit the grievance.')}</p></>}
 {hasSite(site)&&<><label className="civic-access-check"><input type="checkbox" checked={site.consent} onChange={e=>update({consent:e.target.checked})}/>{t('I consent to authorized officers viewing this evidence.')}</label><button type="button" className="civic-outline" onClick={()=>change(emptySite)}>{t('Remove evidence')}</button></>}
 {error&&<p role="alert">{t(error)}</p>}</fieldset></details>
}
