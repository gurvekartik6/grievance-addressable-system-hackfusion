'use client';
import {useEffect,useState} from 'react';
import {ApiError,errorMessage,request} from '../lib/api';
import ChannelConsent from './channel-consent';

type Contact={phone:string|null;email:string|null};
export default function CitizenContact({token,lang,logout}:{token:string;lang:string;logout:()=>void}){
 const [data,setData]=useState<Contact>(),[message,setMessage]=useState('');
 const [phone,setPhone]=useState('+91'),[code,setCode]=useState(''),[pending,setPending]=useState(false),[busy,setBusy]=useState(false);
 useEffect(()=>{
  let current=true;
  void (async()=>{
   try{
    const info=await request<Contact>(token,'/citizen/contact');
    if(!current)return;
    setData(info);
    if(!info.email){
     await request(token,'/citizen/contact/email','POST',{});
     if(current)setMessage('Check your inbox, then renew your session.');
    }
   }catch{if(current)setMessage('Verification unavailable. Please try again later.')}
  })();
  return ()=>{current=false};
 },[token]);
 async function verify(){
  setBusy(true);
  try{
   const result=await request<{status:string}>(token,'/citizen/contact/phone','POST',{phone,...(pending?{code}:{})});
   setPending(result.status==='pending');
   setCode('');
   if(result.status==='verified'){
    setData(await request<Contact>(token,'/citizen/contact'));
    setMessage('Phone verified. Choose your notification preferences below.');
   }else setMessage('Enter the SMS code within 10 minutes.');
  }catch{setMessage('Unable to verify. Check the number or code and try again later.')}
  finally{setBusy(false)}
 }
 const helpline=process.env.NEXT_PUBLIC_EXOTEL_NUMBER||'';
 async function authorizeCall(purpose:"register"|"status"){
  setBusy(true);
  try{
   const result=await request<{code:string}>(token,'/citizen/contact/call?purpose='+purpose+'&language='+encodeURIComponent(lang),'POST',{});
   setMessage((purpose==='status'?'Latest complaint status':'New complaint')+' · One-time call code '+result.code+' · valid for five minutes');
  }catch(error){
   if(error instanceof ApiError&&error.status===429){
    setMessage(current=>current.includes('One-time call code')?current:'A call code was already issued. Use the code shown earlier. If you no longer have it, wait five minutes from the previous request, then request a new code.');
   }else if(error instanceof ApiError&&error.status===409){
    setMessage('Calling is unavailable. Verify your phone and complete your citizen profile, then try again.');
   }else setMessage(errorMessage(error));
  }
  finally{setBusy(false)}
 }
 return <section>
  <h3>Email verification</h3><p>{data?.email ? 'Verified · '+data.email : data?'Awaiting Auth0 verification':'Checking account…'}</p>
  <h3>Phone verification</h3>
  {data?.phone&&<p>Verified · •••• {data.phone}</p>}
  <form onSubmit={e=>{e.preventDefault();void verify()}}>
   <label>Mobile number with country code<input type="tel" required autoComplete="tel" pattern="[+][1-9][0-9]{7,14}" value={phone} disabled={pending||busy} onChange={e=>setPhone(e.target.value.trim())}/></label>
   {pending&&<label>SMS code<input required inputMode="numeric" autoComplete="one-time-code" pattern="[0-9]{4,10}" value={code} onChange={e=>setCode(e.target.value)}/></label>}
   <button disabled={!data||busy}>{busy?'Please wait…':pending?'Verify phone':'Send verification code'}</button>
   {pending&&<button type="button" disabled={busy} onClick={()=>{setPending(false);setCode('')}}>Change number</button>}
  </form>
  {data?.phone&&/^\+[1-9]\d{7,14}$/.test(helpline)&&<div>
   <p>Call from your verified phone. Sarvam transcribes your speech, including the one-time call code. Answers are saved as a draft. JanSahayak does not store call audio. Only confirm after hearing the details. If disconnected, open Register → Recover saved complaints. A new call requires a new code.</p>
   <button type="button" disabled={busy} onClick={()=>authorizeCall("register")}>Get Code to Register Complaint</button>
   <p>For a status call, only the latest complaint’s status is read aloud. For private cases, use My complaints.</p>
   <button type="button" disabled={busy} onClick={()=>authorizeCall("status")}>Get Code to Check Complaint Status</button>
   <a href={'tel:'+helpline}>Call helpline</a>
  </div>}
  <p role="status">{message}</p>
  <ChannelConsent key={data?.phone||'initial'} token={token} lang={lang} logout={logout}/>
 </section>
}
