'use client';
import {useEffect,useRef,useState} from 'react';
import {tr} from '../lib/i18n';
type Recognition={lang:string;continuous:boolean;interimResults:boolean;onresult:((event:{results:ArrayLike<ArrayLike<{transcript:string}>>})=>void)|null;onerror:(()=>void)|null;onend:(()=>void)|null;start:()=>void;stop:()=>void;abort:()=>void};
export default function VoiceInput({lang,onTranscript,disabled=false}:{lang:string;onTranscript:(text:string)=>void;disabled?:boolean}){
 const active=useRef<Recognition|null>(null);
 const [supported,Supported]=useState(false),[listening,Listening]=useState(false),[message,Message]=useState('');
 const constructor=()=>{const browser=window as unknown as {SpeechRecognition?:new()=>Recognition;webkitSpeechRecognition?:new()=>Recognition};return browser.SpeechRecognition||browser.webkitSpeechRecognition};
 useEffect(()=>{Supported(!!constructor());return()=>{if(active.current){active.current.onresult=null;active.current.onerror=null;active.current.onend=null;try{active.current.abort()}catch{}active.current=null}}},[]);
 useEffect(()=>{if(active.current){const r=active.current;active.current=null;r.onresult=null;r.onerror=null;r.onend=null;try{r.abort()}catch{}Listening(false);Message('')}},[lang,disabled]);
 function start(){
  if(disabled)return;
  if(listening){try{active.current?.stop()}catch{const r=active.current;active.current=null;try{r?.abort()}catch{}Listening(false);Message('Voice recognition unavailable. Type your complaint instead.')}return}
  const RecognitionClass=constructor();if(!RecognitionClass)return;
  if(!window.confirm(tr(lang,'Voice recognition may send audio to your browser speech service. Use fictional demonstration information only. Continue?')))return;
  try{
   const r=new RecognitionClass();active.current=r;r.lang=({en:'en-IN',hi:'hi-IN',mr:'mr-IN',gu:'gu-IN',te:'te-IN'} as Record<string,string>)[lang]||'en-IN';r.continuous=false;r.interimResults=false;
   r.onresult=e=>{if(active.current!==r)return;const transcript=Array.from(e.results).map(x=>x[0]?.transcript||'').join(' ').trim();if(transcript){onTranscript(transcript.slice(0,10000));Message('Review the transcript before saving.')}};
   r.onerror=()=>{if(active.current!==r)return;active.current=null;Listening(false);Message('Voice recognition unavailable. Type your complaint instead.');};
   r.onend=()=>{if(active.current===r){Listening(false);active.current=null}};
   r.start();Listening(true);Message('');
  }catch{active.current=null;Listening(false);Message('Voice recognition unavailable. Type your complaint instead.')}
 }
 return <div className="voice-control"><button type="button" disabled={!supported||disabled} aria-pressed={listening} onClick={start}>{tr(lang,listening?'Stop recording':'Speak your complaint')}</button><p role="status">{message?tr(lang,message):(!supported?tr(lang,'Voice recognition is unavailable in this browser. Text entry is available.'):tr(lang,'Optional voice entry. Review and edit the transcript before confirmation.'))}</p></div>
}