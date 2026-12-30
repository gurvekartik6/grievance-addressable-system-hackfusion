'use client';
import {useEffect,useState} from 'react';
import {tr} from '../lib/i18n';
export function Feedback({busy=false,message='',lang='en',error=false,label='Processing your request…'}:{busy?:boolean;message?:string;lang?:string;error?:boolean;label?:string}){
 const [slow,Slow]=useState(false);
 useEffect(()=>{Slow(false);if(!busy)return;const timer=setTimeout(()=>Slow(true),8000);return()=>clearTimeout(timer)},[busy]);
 if(!busy&&!message)return null;
 const [copy,reference]=message.split(' | ');
 const partial='An action was saved, but a later request failed. Refresh before retrying.';
 const localized=copy.startsWith(partial+' ')?tr(lang,partial)+' '+tr(lang,copy.slice(partial.length+1)):tr(lang,copy);
 return <div className="civic-feedback civic-request-feedback experience-feedback" data-error={!busy&&error} data-loading={busy} role={!busy&&error?'alert':'status'} aria-live={!busy&&error?'assertive':'polite'} aria-atomic="true">{busy?<><span className="civic-spinner" aria-hidden="true"/><span><strong>{tr(lang,label)}</strong>{slow&&<small>{tr(lang,'This may take a little longer. Please do not submit again.')}</small>}</span></>:<><span className="civic-feedback-icon" aria-hidden="true">{error?'!':'✓'}</span><span>{localized}{reference&&<small className="civic-reference">{tr(lang,'Request reference')}: <code>{reference}</code></small>}</span></>}</div>
}
