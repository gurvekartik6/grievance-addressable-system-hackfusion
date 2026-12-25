'use client';
import {useEffect,useRef,useState} from 'react';
import {tr} from '../lib/i18n';
import {transcribeVoice} from '../lib/api';

export default function VoiceInput({lang,token,onTranscript,disabled=false}:{lang:string;token:string;onTranscript:(text:string)=>void;disabled?:boolean}){
 const recorder=useRef<MediaRecorder|null>(null),chunks=useRef<Blob[]>([]),timer=useRef<ReturnType<typeof setTimeout>|null>(null);
 const [supported,Supported]=useState(false),[listening,Listening]=useState(false),[working,Working]=useState(false),[message,Message]=useState('');
 useEffect(()=>{Supported(typeof navigator!=='undefined'&&!!navigator.mediaDevices?.getUserMedia&&typeof MediaRecorder!=='undefined');return()=>{if(timer.current)clearTimeout(timer.current);try{recorder.current?.stream.getTracks().forEach(track=>track.stop())}catch{}recorder.current=null}},[]);
 useEffect(()=>{if(disabled&&recorder.current){try{recorder.current.stop()}catch{}recorder.current=null;Listening(false);Message('')}},[disabled]);
 async function start(){
  if(disabled||working)return;
  if(listening){try{recorder.current?.stop()}catch{}return}
  if(!supported){Message('Microphone recording is unavailable. Please type your answer.');return}
  if(!window.confirm(tr(lang,'Your audio will be securely sent to the speech service for transcription. Review the transcript before submitting.')))return;
  try{
   const stream=await navigator.mediaDevices.getUserMedia({audio:true});
   const preferred=['audio/webm;codecs=opus','audio/webm','audio/mp4'].find(type=>MediaRecorder.isTypeSupported(type));
   const r=new MediaRecorder(stream,preferred?{mimeType:preferred}:undefined);
   recorder.current=r;chunks.current=[];
   r.ondataavailable=e=>{if(e.data.size)chunks.current.push(e.data)};
   r.onerror=()=>{stream.getTracks().forEach(track=>track.stop());recorder.current=null;Listening(false);Message('Recording failed. Please type your answer.');};
   r.onstop=async()=>{
    if(timer.current)clearTimeout(timer.current);stream.getTracks().forEach(track=>track.stop());recorder.current=null;Listening(false);
    const blob=new Blob(chunks.current,{type:r.mimeType||'audio/webm'});chunks.current=[];
    if(!blob.size){Message('No audio was captured. Please try again.');return}
    if(blob.size>950000){Message('Recording is too large. Keep it under 30 seconds and try again.');return}
    Working(true);Message('Transcribing your speech…');
    try{const result=await transcribeVoice(token,lang,blob);onTranscript(result.transcript);Message('Review and edit the transcript before saving.')}
    catch{Message('Voice transcription is temporarily unavailable. You can type your answer instead.')}
    finally{Working(false)}
   };
   r.start();Listening(true);Message('Listening… Speak for up to 30 seconds.');
   timer.current=setTimeout(()=>{if(r.state==='recording')r.stop()},30000);
  }catch{recorder.current=null;Listening(false);Message('Microphone permission or device unavailable. You can type your answer instead.')}
 }
 return <div className="voice-control"><button type="button" disabled={disabled||working||!supported} aria-pressed={listening} onClick={()=>void start()}>{tr(lang,listening?'Stop recording':working?'Transcribing…':'Speak your complaint')}</button><p role="status">{message||(!supported?tr(lang,'Microphone recording is unavailable in this browser. Text entry is available.'):tr(lang,'Optional voice entry. Audio is sent securely for transcription; review and edit before confirmation.'))}</p></div>
}