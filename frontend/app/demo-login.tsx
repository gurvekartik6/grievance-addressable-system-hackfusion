'use client';
import {useState,type FormEvent} from 'react';
import {useRouter} from 'next/navigation';
import {useSession} from './session';
import {request} from '../lib/api';
import {saveSession} from '../lib/session-cookie';
export default function DemoLogin(){
 const [email,E]=useState(''),[password,P]=useState(''),[busy,B]=useState(false),[error,ErrorState]=useState(''),[visible,Visible]=useState(false);
 const {setSession,setAccess}=useSession();const router=useRouter();
 async function submit(e:FormEvent){e.preventDefault();if(busy)return;B(true);ErrorState('');try{
  const result=await request<{access_token:string}>('','/demo/login','POST',{email,password});
  const access=await request<Record<string,boolean>>(result.access_token,'/workspace/access');
  const route=['admin','officer','department','citizen'].find(k=>access[k]);
  if(!route)throw new Error('Denied');
  await saveSession(result.access_token);setAccess(access);setSession(result.access_token);router.replace('/'+route);
 }catch{ErrorState('Unable to sign in. Check the local demo credentials.')}finally{P('');B(false)}}
 if(process.env.NEXT_PUBLIC_ISOLATED_DEMO!=='true'||process.env.NODE_ENV==='production')return null;
 return <form onSubmit={submit}><h3>Isolated demo login</h3><label>Email<input type="email" required value={email} onChange={e=>E(e.target.value)}/></label><label>Password<input type={visible?"text":"password"} required autoComplete="current-password" value={password} onChange={e=>P(e.target.value)}/></label><button type="button" className="civic-outline" aria-pressed={visible} onClick={()=>Visible(!visible)}>{visible?"Hide password":"Show password"}</button><button disabled={busy}>Sign in to demo</button>{error&&<p role="alert">{error}</p>}</form>
}
