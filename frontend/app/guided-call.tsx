'use client';
import {useEffect,useRef,useState} from 'react';
const prompts:Record<string,string[]>={
 en:['What happened?','Where? Include a landmark.','For how long?','How many people are affected?','Is anyone in immediate danger?'],
 hi:['क्या समस्या है?','स्थान और पहचान बताएं।','कब से?','कितने लोग प्रभावित हैं?','क्या तत्काल खतरा है?'],
 mr:['समस्या काय आहे?','ठिकाण आणि जवळची खूण सांगा.','कधीपासून?','किती लोक प्रभावित आहेत?','तातडीचा धोका आहे का?'],
 gu:['સમસ્યા શું છે?','સ્થળ અને નજીકની નિશાની જણાવો.','ક્યારથી?','કેટલા લોકોને અસર થઈ?','તાત્કાલિક જોખમ છે?'],
 te:['సమస్య ఏమిటి?','ప్రదేశం, గుర్తు చెప్పండి.','ఎప్పటి నుంచి?','ఎంత మందికి ఇబ్బంది?','తక్షణ ప్రమాదం ఉందా?']
};
interface Recognition {
 lang:string;start():void;abort():void;
 onresult:(e:{results:{transcript:string}[][]})=>void;
 onerror:()=>void;onend:()=>void;
}
export function GuidedCall({lang,apply}:{lang:string;apply:(description:string,place:string)=>void}){
 const [step,S]=useState(0),[answers,A]=useState(['','','','','']),[note,N]=useState('');
 const mic=useRef<Recognition|null>(null);
 const questions=prompts[lang]||prompts.en;
 const review=questions.map((q,i)=>q+' '+answers[i]).join('\n');
 function stop(){const r=mic.current;mic.current=null;r?.abort();window.speechSynthesis?.cancel()}
 useEffect(()=>()=>stop(),[]);
 function speak(){
  stop();
  if(!window.speechSynthesis){N('Audio unavailable. Read the text below.');return}
  const u=new SpeechSynthesisUtterance(questions[step]||review);
  u.lang=lang+'-IN';window.speechSynthesis.speak(u);
 }
 function update(text:string){A(old=>old.map((a,i)=>i===step?text.slice(0,step===1?100:1000):a))}
 function listen(){
  stop();
  const w=window as Window & {SpeechRecognition?:new()=>Recognition;webkitSpeechRecognition?:new()=>Recognition};
  const Engine=w.SpeechRecognition||w.webkitSpeechRecognition;
  if(!Engine){N('Voice input unavailable. Type your answer.');return}
  const r=new Engine();mic.current=r;r.lang=lang+'-IN';
  r.onresult=e=>{if(mic.current===r){update(e.results[0][0].transcript);N('Check your answer.')}};
  r.onerror=()=>{if(mic.current===r)N('Please type or try again.')};
  r.onend=()=>{if(mic.current===r){mic.current=null;N(t=>t==='Listening…'?'':t)}};
  try{r.start();N('Listening…')}catch{N('Microphone unavailable.')}
 }
 return <details onToggle={e=>{if(!e.currentTarget.open)stop()}}><summary>Guided voice registration</summary>
 <p>Browser voice services may process audio online. You can type instead.</p>
 <button type="button" onClick={speak}>Read aloud</button>
 {step<5?<><label>{step+1}/5 · {questions[step]}<textarea value={answers[step]} onChange={e=>update(e.target.value)}/></label>
 <button type="button" onClick={listen}>Speak</button>
 <button type="button" disabled={!answers[step].trim()} onClick={()=>{stop();S(step+1);N('')}}>Next</button></>:<>
 <p style={{whiteSpace:'pre-line'}}>{review}</p>
 <button type="button" onClick={()=>{stop();apply(review,answers[1]);A(['','','','','']);S(0)}}>Use answers in registration form</button></>}
 {step>0&&<button type="button" onClick={()=>{stop();S(step-1);N('')}}>Back</button>}
 <p role="status">{note}</p></details>
}
