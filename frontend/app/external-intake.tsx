'use client';
import {useEffect,useRef,useState} from 'react';
import {request,ApiError,errorMessage} from '../lib/api';
import {Feedback} from './feedback';
type Channel='email'|'sms'|'whatsapp';
type Row={channel:Channel;available:boolean;draft:{version:number;status:string;category_name?:string|null;draft_fields:Record<string,unknown>}|null};
type Session={channel:Channel;prefix:string;destination:string;expires_at:string};
const labels={
 en:['External grievance conversation','Refresh','Start secure session','Unavailable','Draft version','Review your draft in the portal before confirmation. Send each command prefixed by the temporary session text. Do not share the session text.','Session destination','Expires','Use START, DESC description, LOC locality, CAT category name or code, CONFIRM reviewed version, STATUS, RESET.'],
 hi:['बाहरी शिकायत वार्तालाप','रीफ़्रेश','सुरक्षित सत्र शुरू करें','अनुपलब्ध','ड्राफ्ट संस्करण','पुष्टि से पहले पोर्टल पर ड्राफ्ट देखें। हर कमांड से पहले अस्थायी सत्र टेक्स्ट लिखें। इसे साझा न करें।','सत्र गंतव्य','समाप्ति','START, DESC विवरण, LOC स्थान, CAT श्रेणी, CONFIRM संस्करण, STATUS, RESET का उपयोग करें।'],
 mr:['बाह्य तक्रार संवाद','रीफ्रेश','सुरक्षित सत्र सुरू करा','अनुपलब्ध','मसुदा आवृत्ती','पुष्टीपूर्वी पोर्टलवर मसुदा तपासा. प्रत्येक आदेशापूर्वी तात्पुरता सत्र मजकूर लिहा. तो शेअर करू नका.','सत्र गंतव्य','कालबाह्यता','START, DESC वर्णन, LOC ठिकाण, CAT श्रेणी, CONFIRM आवृत्ती, STATUS, RESET वापरा.'],
 gu:['બાહ્ય ફરિયાદ સંવાદ','રીફ્રેશ','સુરક્ષિત સત્ર શરૂ કરો','અનુપલબ્ધ','ડ્રાફ્ટ આવૃત્તિ','પુષ્ટિ પહેલાં પોર્ટલમાં ડ્રાફ્ટ જુઓ. દરેક આદેશ પહેલાં કામચલાઉ સત્ર લખાણ લખો. તે શેર ન કરો.','સત્ર ગંતવ્ય','સમાપ્તિ','START, DESC વર્ણન, LOC વિસ્તાર, CAT શ્રેણી, CONFIRM આવૃત્તિ, STATUS, RESET વાપરો.'],
 te:['బాహ్య ఫిర్యాదు సంభాషణ','రిఫ్రెష్','సురక్షిత సెషన్ ప్రారంభించండి','అందుబాటులో లేదు','డ్రాఫ్ట్ వెర్షన్','నిర్ధారణ ముందు పోర్టల్‌లో డ్రాఫ్ట్ చూడండి. ప్రతి కమాండ్ ముందు తాత్కాలిక సెషన్ టెక్స్ట్ ఇవ్వండి. దాన్ని పంచుకోవద్దు.','సెషన్ గమ్యం','గడువు','START, DESC వివరణ, LOC ప్రాంతం, CAT వర్గం, CONFIRM వెర్షన్, STATUS, RESET ఉపయోగించండి.']
};
export default function ExternalIntake({token,lang,logout}:{token:string;lang:string;logout:()=>void}){
 const t=labels[lang as keyof typeof labels]||labels.en;
 const [rows,R]=useState<Row[]>([]),[session,S]=useState<Session|null>(null),[busy,B]=useState(false),[error,E]=useState('');
 const generation=useRef(0),pending=useRef(false);
 async function load(channel?:Channel){
  if(pending.current)return;pending.current=true;const n=++generation.current;B(true);E('');
  try{if(channel){const s=await request<Session>(token,'/citizen/external-intake/session','POST',{channel});if(n===generation.current)S(s)}
    const value=await request<Row[]>(token,'/citizen/external-intake');if(n===generation.current){R(value);S(old=>old&&value.some(row=>row.channel===old.channel&&row.available)?old:null)}
  }catch(e){if(n===generation.current){R([]);S(null);if(e instanceof ApiError&&e.status===401)logout();E(errorMessage(e))}}
  finally{if(n===generation.current){pending.current=false;B(false)}}
 }
 useEffect(()=>{generation.current++;pending.current=false;R([]);S(null);void load();return()=>{generation.current++;pending.current=false}},[token]);
 useEffect(()=>{if(!session)return;const delay=Math.max(0,new Date(session.expires_at).getTime()-Date.now());const timer=setTimeout(()=>S(null),delay);return()=>clearTimeout(timer)},[session]);
 return <section className="channel-consent-panel" aria-busy={busy}><h3>{t[0]}</h3><p>{t[5]}</p><button type="button" disabled={busy} onClick={()=>void load()}>{t[1]}</button><Feedback busy={busy} message={error} error lang={lang}/>{rows.map(r=><article className="channel-consent-row" key={r.channel}><strong>{r.channel==='email'?'Email':r.channel==='sms'?'SMS':'WhatsApp'}</strong><button type="button" disabled={busy||!r.available} onClick={()=>void load(r.channel)}>{r.available?t[2]:t[3]}</button>{r.draft&&<details><summary>{t[4]} {r.draft.version}</summary><dl>{Object.entries(r.draft.draft_fields).map(([k,v])=><div key={k}><dt>{k.replaceAll('_',' ')}</dt><dd>{k==='category_candidate'?(r.draft?.category_name||'—'):String(v??'—')}</dd></div>)}</dl></details>}</article>)}{session&&<div role="status"><p>{t[6]}: <strong dir="ltr">{session.destination}</strong></p><p>{t[7]}: {new Date(session.expires_at).toLocaleString(lang)}</p><code className="break-text">{session.prefix}</code><p>{t[8]}</p></div>}</section>
}
