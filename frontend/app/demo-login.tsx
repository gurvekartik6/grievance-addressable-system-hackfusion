'use client';
import {useState,type FormEvent} from 'react';
import {useRouter} from 'next/navigation';
import {useSession} from './session';
import {request,ApiError,errorMessage} from '../lib/api';
import {Feedback} from './feedback';
import {tr} from '../lib/i18n';
import {saveSession} from '../lib/session-cookie';
export default function DemoLogin({lang='en'}:{lang?:string}){
 const [email,E]=useState(''),[password,P]=useState(''),[busy,B]=useState(false),[error,ErrorState]=useState(''),[visible,Visible]=useState(false);
 const {setSession,setAccess}=useSession();const router=useRouter();
 async function submit(e:FormEvent){e.preventDefault();if(busy)return;B(true);ErrorState('');try{
  const result=await request<{access_token:string}>('','/demo/login','POST',{email,password});
  const access=await request<Record<string,boolean>>(result.access_token,'/workspace/access');
  const route=['admin','officer','department','citizen'].find(k=>access[k])||((access.reviewer||access.monitor||access.helpdesk)?'workspaces':null);
  if(!route)throw new Error('Denied');
  await saveSession(result.access_token);setAccess(access);setSession(result.access_token);router.replace('/'+route);
 }catch(e){ErrorState(e instanceof ApiError&&e.status===401?'Incorrect email or password.':errorMessage(e))}finally{P('');B(false)}}
 if(process.env.NEXT_PUBLIC_ISOLATED_DEMO!=='true'||process.env.NODE_ENV==='production')return null;
 return <form onSubmit={submit}><h3>{tr(lang,'Isolated demo login')}</h3><label>{tr(lang,'Email')}<input type="email" required value={email} onChange={e=>E(e.target.value)}/></label><label>{tr(lang,'Password')}<input type={visible?"text":"password"} required autoComplete="current-password" value={password} onChange={e=>P(e.target.value)}/></label><button type="button" className="civic-outline" aria-pressed={visible} onClick={()=>Visible(!visible)}>{tr(lang,visible?"Hide password":"Show password")}</button><button disabled={busy}>{tr(lang,"Sign in to demo")}</button><Feedback busy={busy} message={error} error lang={lang} label="Signing in securely…"/></form>
}
