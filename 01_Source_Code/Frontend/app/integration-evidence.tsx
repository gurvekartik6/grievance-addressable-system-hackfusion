'use client';
import {useEffect,useRef,useState} from 'react';
import {request,ApiError,errorMessage} from '../lib/api';
import {Feedback} from './feedback';

type Counts=Record<'pending'|'provider_accepted'|'delivery_unknown'|'failed'|'delivered'|'workflow_completed'|'workflow_failed',number>;
type Evidence={live_enabled:boolean;period_start:string;period_end:string;channels:{channel:string;configured:boolean;counts:Counts}[]};
const copy={
 en:['External integrations','Refresh','Live mode enabled','Live mode disabled','Configured','Not configured','Provider','Pending','Provider accepted','Outcome unknown','Failed','Last 30 days. Acceptance is not final delivery. Configuration alone does not verify connectivity.'],
 hi:['बाहरी एकीकरण','रीफ़्रेश करें','लाइव मोड चालू','लाइव मोड बंद','कॉन्फ़िगर किया गया','कॉन्फ़िगर नहीं किया गया','प्रदाता','लंबित','प्रदाता ने स्वीकार किया','परिणाम अज्ञात','विफल','पिछले 30 दिन। स्वीकार होना अंतिम डिलीवरी नहीं है। कॉन्फ़िगरेशन से कनेक्टिविटी की पुष्टि नहीं होती।'],
 mr:['बाह्य एकत्रीकरण','रीफ्रेश करा','लाइव्ह मोड सुरू','लाइव्ह मोड बंद','कॉन्फिगर केलेले','कॉन्फिगर केलेले नाही','सेवा प्रदाता','प्रलंबित','प्रदात्याने स्वीकारले','परिणाम अज्ञात','अयशस्वी','मागील 30 दिवस. स्वीकृती म्हणजे अंतिम वितरण नाही. कॉन्फिगरेशनने कनेक्टिव्हिटी सिद्ध होत नाही.'],
 gu:['બાહ્ય એકીકરણ','રીફ્રેશ કરો','લાઇવ મોડ ચાલુ','લાઇવ મોડ બંધ','ગોઠવેલ છે','ગોઠવેલ નથી','પ્રદાતા','બાકી','પ્રદાતાએ સ્વીકાર્યું','પરિણામ અજ્ઞાત','નિષ્ફળ','છેલ્લા 30 દિવસ. સ્વીકાર એટલે અંતિમ વિતરણ નહીં. ગોઠવણીથી જોડાણની ખાતરી થતી નથી.'],
 te:['బాహ్య అనుసంధానాలు','రిఫ్రెష్ చేయండి','లైవ్ మోడ్ ప్రారంభం','లైవ్ మోడ్ నిలిపివేత','కాన్ఫిగర్ చేయబడింది','కాన్ఫిగర్ చేయబడలేదు','ప్రదాత','పెండింగ్','ప్రదాత అంగీకరించారు','ఫలితం తెలియదు','విఫలమైంది','గత 30 రోజులు. అంగీకారం తుది డెలివరీ కాదు. కాన్ఫిగరేషన్ కనెక్టివిటీని నిర్ధారించదు.']
};
const deliveredLabels:Record<string,string>={en:'Provider reported delivered',hi:'प्रदाता के अनुसार वितरित',mr:'प्रदात्यानुसार वितरित',gu:'પ્રદાતા મુજબ વિતરિત',te:'ప్రదాత ప్రకారం డెలివరీ అయింది'};
const workflowLabels:Record<string,string[]>={en:['Workflow completed','Workflow failed'],hi:['वर्कफ़्लो पूरा','वर्कफ़्लो विफल'],mr:['कार्यप्रवाह पूर्ण','कार्यप्रवाह अयशस्वी'],gu:['કાર્યપ્રવાહ પૂર્ણ','કાર્યપ્રવાહ નિષ્ફળ'],te:['వర్క్‌ఫ్లో పూర్తయింది','వర్క్‌ఫ్లో విఫలమైంది']};
const names:Record<string,string>={email:'Resend (email)',whatsapp:'WhatsApp',sms:'Twilio (SMS)',n8n:'n8n'};
export default function IntegrationEvidence({token,lang,logout}:{token:string;lang:string;logout:()=>void}){
 const labels=copy[lang as keyof typeof copy]||copy.en;
 const [value,V]=useState<Evidence|null>(null),[error,E]=useState(''),[busy,B]=useState(false);
 const generation=useRef(0),pending=useRef(false);
 async function load(){
  if(pending.current)return;
  const n=++generation.current;pending.current=true;B(true);E('');
  try{const next=await request<Evidence>(token,'/admin/integrations');if(!Array.isArray(next?.channels)||next.channels.some(row=>!row?.channel||!row.counts))throw new Error('Invalid service response. Try again later.');
   if(n===generation.current)V(next)}
  catch(e){if(n===generation.current){V(null);if(e instanceof ApiError&&e.status===401)logout();E(errorMessage(e))}}
  finally{if(n===generation.current){pending.current=false;B(false)}}
 }
 useEffect(()=>{generation.current++;pending.current=false;V(null);void load();return()=>{generation.current++;pending.current=false}},[token]);
 return <section aria-busy={busy}><h3>{labels[0]}</h3><p>{labels[11]}</p><button type="button" disabled={busy} onClick={()=>void load()}>{labels[1]}</button><Feedback busy={busy} message={error} error lang={lang}/>{value&&<><p role="status">{value.live_enabled?labels[2]:labels[3]}</p><div className="table-scroll" tabIndex={0} role="region" aria-label={labels[0]}><table><caption>{labels[0]}</caption><thead><tr><th scope="col">{labels[6]}</th><th scope="col">{labels[4]}</th>{labels.slice(7,11).map(label=><th key={label} scope="col">{label}</th>)}<th scope="col">{deliveredLabels[lang]||deliveredLabels.en}</th>{(workflowLabels[lang]||workflowLabels.en).map(label=><th key={label} scope="col">{label}</th>)}</tr></thead><tbody>{value.channels.map(row=><tr key={row.channel}><th scope="row">{names[row.channel]||row.channel}</th><td>{row.configured?labels[4]:labels[5]}</td><td>{row.counts.pending}</td><td>{row.counts.provider_accepted}</td><td>{row.counts.delivery_unknown}</td><td>{row.counts.failed}</td><td>{row.counts.delivered??0}</td><td>{row.channel==='n8n'?(row.counts.workflow_completed??0):'—'}</td><td>{row.channel==='n8n'?(row.counts.workflow_failed??0):'—'}</td></tr>)}</tbody></table></div></>}</section>
}
