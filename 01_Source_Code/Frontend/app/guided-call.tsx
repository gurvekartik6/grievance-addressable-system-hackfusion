'use client';
import {useEffect,useState} from 'react';
import VoiceInput from './voice-input';
import {fetchVoicePrompt} from '../lib/api';
import {tr} from '../lib/i18n';
const prompts:Record<string,string[]> = {
 en:['What happened?','Where? Include a landmark.','For how long?','How many people are affected?','Is anyone in immediate danger?'],
 hi:['क्या समस्या है?','स्थान और पहचान बताएं।','कब से?','कितने लोग प्रभावित हैं?','क्या तत्काल खतरा है?'],
 mr:['समस्या काय आहे?','ठिकाण आणि जवळची खूण सांगा.','कधीपासून?','किती लोक प्रभावित आहेत?','तातडीचा धोका आहे का?'],
 gu:['સમસ્યા શું છે?','સ્થળ અને નજીકની નિશાની જણાવો.','ક્યારથી?','કેટલા લોકોને અસર થઈ?','તાત્કાલિક જોખમ છે?'],
 te:['సమస్య ఏమిటి?','ప్రదేశం, గుర్తు చెప్పండి.','ఎప్పటి నుంచి?','ఎంత మందికి ఇబ్బంది?','తక్షణ ప్రమాదం ఉందా?']
};
export function GuidedCall({lang,token,apply}:{lang:string;token:string;apply:(description:string,place:string)=>void}){
 const [step,S]=useState(0),[answers,A]=useState(['','','','','']),[note,N]=useState('');
 const t=(key:string)=>tr(lang,key);
 const normalizedLang=lang.trim().replace(/_/g,'-').toLowerCase().split('-')[0];
 const questions=prompts[normalizedLang]||prompts.en;
 const review=questions.map((q,i)=>q+' '+answers[i]).join('\n');
 function stop(){window.speechSynthesis?.cancel()}
 useEffect(()=>()=>stop(),[]);
 async function speak(){
  stop();
  try{
   const blob=await fetchVoicePrompt(token,normalizedLang,step),url=URL.createObjectURL(blob),audio=new Audio(url);
   audio.onended=()=>URL.revokeObjectURL(url);
   audio.onerror=()=>{URL.revokeObjectURL(url);N(t('Sarvam audio could not be played. Check the device audio output and try again.'));};
   try{await audio.play();N(t('Playing Sarvam voice (Shubh).'));}catch(error){URL.revokeObjectURL(url);throw error;}
  }catch{N(t('Sarvam voice unavailable. Read the prompt below and retry.'));}
 }
 function update(text:string){A(old=>old.map((a,i)=>i===step?text.slice(0,step===1?100:1000):a))}
 return <details onToggle={e=>{if(!e.currentTarget.open)stop()}}><summary>{t('Guided voice registration')}</summary>
 <p>{t('Browser speech voices may vary by device. You can always read the prompt and type your answer.')}</p>
 <button type="button" onClick={speak}>{t('Read aloud')}</button>
 {step<5?<><label>{step+1}/5 · {questions[step]}<textarea value={answers[step]} onChange={e=>update(e.target.value)}/></label>
 <VoiceInput token={token} lang={lang} onTranscript={text=>{update(text);N(t('Check your answer.'))}}/>
 <button type="button" disabled={!answers[step].trim()} onClick={()=>{stop();S(step+1);N('')}}>{t('Next')}</button></>:<>
 <p style={{whiteSpace:'pre-line'}}>{review}</p>
 <button type="button" onClick={()=>{stop();apply(review,answers[1]);A(['','','','','']);S(0)}}>{t('Use answers in registration form')}</button></>}
 {step>0&&<button type="button" onClick={()=>{stop();S(step-1);N('')}}>{t('Back')}</button>}
 <p role="status">{note}</p></details>
}