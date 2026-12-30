'use client';
import {useEffect,useRef,useState} from 'react';
import {request,ApiError,errorMessage} from '../lib/api';
import {Feedback} from './feedback';
type Channel='email'|'sms'|'whatsapp';
type Row={sandbox?:boolean;window_open?:boolean;channel:Channel;available:boolean;state:string};
type Overview={live_enabled:boolean;channels:Row[]};
type Change={channel:Channel;state:string;challenge?:string;expires_at?:string;service_number?:string|null};
const labels={
 en:['External notification preferences','Refresh','Enable and verify','Withdraw consent','Not available','Not enabled','Verification pending','Verified','Revoked','Send the following verification text from your approved number to the configured service number. Then refresh. Expires in ten minutes.','Live channels are disabled.','Only generic updates are sent. You may withdraw consent at any time.'],
 hi:['बाहरी सूचना प्राथमिकताएँ','रीफ़्रेश','सक्षम और सत्यापित करें','सहमति वापस लें','उपलब्ध नहीं','सक्षम नहीं','सत्यापन लंबित','सत्यापित','रद्द','स्वीकृत नंबर से सेवा नंबर पर यह सत्यापन संदेश भेजें। फिर रीफ़्रेश करें। दस मिनट में समाप्त होगा।','लाइव चैनल बंद हैं।','केवल सामान्य अपडेट भेजे जाते हैं। आप कभी भी सहमति वापस ले सकते हैं।'],
 mr:['बाह्य सूचना प्राधान्ये','रीफ्रेश','सुरू व सत्यापित करा','संमती मागे घ्या','उपलब्ध नाही','सुरू नाही','पडताळणी प्रलंबित','पडताळले','रद्द','मंजूर क्रमांकावरून सेवा क्रमांकावर हा पडताळणी संदेश पाठवा. नंतर रीफ्रेश करा. दहा मिनिटांत कालबाह्य होईल.','लाइव्ह चॅनेल बंद आहेत.','फक्त सामान्य सूचना पाठवल्या जातात. तुम्ही कधीही संमती मागे घेऊ शकता.'],
 gu:['બાહ્ય સૂચના પસંદગીઓ','રીફ્રેશ','સક્ષમ અને ચકાસો','સંમતિ પાછી ખેંચો','ઉપલબ્ધ નથી','સક્ષમ નથી','ચકાસણી બાકી','ચકાસાયેલ','રદ','મંજૂર નંબર પરથી સેવા નંબર પર આ ચકાસણી સંદેશ મોકલો. પછી રીફ્રેશ કરો. દસ મિનિટમાં સમાપ્ત થશે.','લાઇવ ચેનલ બંધ છે.','ફક્ત સામાન્ય અપડેટ મોકલાય છે. તમે ગમે ત્યારે સંમતિ પાછી ખેંચી શકો છો.'],
 te:['బాహ్య నోటిఫికేషన్ ప్రాధాన్యతలు','రిఫ్రెష్','ప్రారంభించి ధృవీకరించండి','సమ్మతి ఉపసంహరించండి','అందుబాటులో లేదు','ప్రారంభించలేదు','ధృవీకరణ పెండింగ్','ధృవీకరించబడింది','రద్దు','ఆమోదించిన నంబర్ నుండి సేవా నంబరుకు ఈ ధృవీకరణ సందేశం పంపండి. తరువాత రిఫ్రెష్ చేయండి. పది నిమిషాల్లో గడువు ముగుస్తుంది.','లైవ్ ఛానళ్లు నిలిపివేయబడ్డాయి.','సాధారణ అప్‌డేట్‌లు మాత్రమే పంపబడతాయి. మీరు ఎప్పుడైనా సమ్మతిని ఉపసంహరించవచ్చు.']
};
export default function ChannelConsent({token,lang,logout}:{token:string;lang:string;logout:()=>void}){
 const t=labels[lang as keyof typeof labels]||labels.en;
 const [data,D]=useState<Overview|null>(null),[change,C]=useState<Change|null>(null),[busy,B]=useState(false),[error,E]=useState('');
 const generation=useRef(0),pending=useRef(false);
 const [session,S]=useState<{prefix:string;expires_at:string;channel:'sms'|'whatsapp';destination?:string}|null>(null),[issuing,I]=useState(false),[sessionError,SE]=useState('');
 const sessionGeneration=useRef(0),issuingRef=useRef(false);
 useEffect(()=>{sessionGeneration.current++;S(null);SE('');I(false);issuingRef.current=false;return()=>{sessionGeneration.current++}},[token]);
 useEffect(()=>{if(!session)return;const timer=setTimeout(()=>S(null),Math.max(0,new Date(session.expires_at).getTime()-Date.now()));return()=>clearTimeout(timer)},[session]);
 async function issueSession(channel:'sms'|'whatsapp'){
  if(issuingRef.current)return;
  issuingRef.current=true;const n=sessionGeneration.current;I(true);S(null);SE('');
  try{
   const result=await request<{prefix:string;expires_at:string;destination?:string}>(token,'/citizen/external-intake/session','POST',{channel});
   if(n===sessionGeneration.current)S({...result,channel});
  }catch(e){if(n===sessionGeneration.current){if(e instanceof ApiError&&e.status===401)logout();SE(errorMessage(e))}}
  finally{if(n===sessionGeneration.current){issuingRef.current=false;I(false)}}
 }
 async function load(action?:{channel:Channel;enabled:boolean}){
  if(pending.current)return;
  pending.current=true;const n=++generation.current;B(true);E('');
  try{
   if(action){if(action.channel!=='email'&&!action.enabled){sessionGeneration.current++;S(null);I(false);issuingRef.current=false;}const value=await request<Change>(token,'/workspace/channel-consent','POST',action);if(n!==generation.current)return;C(value)}
   const value=await request<Overview>(token,'/workspace/channel-consent');
   if(n===generation.current){D(value);C(old=>old?.challenge&&value.channels.some(row=>row.channel===old.channel&&row.state==='pending')?old:null)}
  }catch(e){if(n===generation.current){D(null);C(null);if(e instanceof ApiError&&e.status===401)logout();E(errorMessage(e))}}
  finally{if(n===generation.current){pending.current=false;B(false)}}
 }
 useEffect(()=>{generation.current++;pending.current=false;D(null);C(null);void load();return()=>{generation.current++;pending.current=false}},[token]);
 useEffect(()=>{if(!change?.challenge||!change.expires_at)return;const timer=setTimeout(()=>C(null),Math.max(0,new Date(change.expires_at).getTime()-Date.now()));return()=>clearTimeout(timer)},[change]);
 const stateIndex:Record<string,number>={not_enabled:5,pending:6,verified:7,revoked:8};
 return <section className="channel-consent-panel" aria-busy={busy}><h3>{t[0]}</h3><p>{t[11]}</p><button type="button" onClick={()=>void load()} disabled={busy}>{t[1]}</button><Feedback busy={busy} message={error} error lang={lang}/>{data&&!data.live_enabled&&<p>{t[10]}</p>}{data?.channels.map(row=><article key={row.channel} className="channel-consent-row"><strong>{row.channel==='email'?'Email':row.channel==='sms'?'SMS':'WhatsApp'}</strong><span role="status">{row.available?t[stateIndex[row.state]??5]:t[4]}</span><div><button type="button" disabled={busy||!row.available||row.state==='verified'||row.state==='pending'} onClick={()=>void load({channel:row.channel,enabled:true})}>{t[2]}</button><button type="button" disabled={busy||!['verified','pending'].includes(row.state)} onClick={()=>void load({channel:row.channel,enabled:false})}>{t[3]}</button></div>
 {row.sandbox&&row.state==='verified'&&<p>{row.window_open?'WhatsApp Sandbox updates are active for this conversation.':'Join the Twilio Sandbox first. Then send Hi from your verified WhatsApp number to open a 24-hour window for new updates.'} {!row.window_open&&<a href="https://wa.me/14155238886?text=Hi" target="_blank" rel="noopener noreferrer">Open WhatsApp</a>}</p>}
 {(row.channel==='whatsapp'||row.channel==='sms')&&row.available&&row.state==='verified'&&<div>
 <button type="button" disabled={busy||issuing} onClick={()=>void issueSession(row.channel as 'sms'|'whatsapp')}>{issuing?'Generating…':row.channel==='sms'?'Generate SMS Token':'Generate WhatsApp Token'}</button>
 {sessionError&&<p role="alert">{sessionError}</p>}
 {session&&session.channel===row.channel&&<div><p>Copy this private start command into your {row.channel==='sms'?'SMS conversation':'WhatsApp chat'}. Generating a new token invalidates the previous one for this channel.</p>{session.destination&&<p>Send to: {session.destination}</p>}<input aria-label="External intake start command" readOnly value={session.prefix+' START'} onFocus={e=>e.target.select()}/><p>Expires: {new Date(session.expires_at).toLocaleString()}</p></div>}
 </div>}
 </article>)}{change?.challenge&&<div role="status"><p>{t[9]} {change.service_number&&<strong dir="ltr">{change.service_number}</strong>}</p><code className="break-text">{change.challenge}</code></div>}</section>
}
