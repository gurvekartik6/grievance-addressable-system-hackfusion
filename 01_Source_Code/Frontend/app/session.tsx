'use client';
import {createContext,useContext,useState,useEffect,useRef,useCallback,type ReactNode} from 'react';
import {useRouter} from 'next/navigation';
import {finishLogin} from '../lib/login';
import {request,ApiError} from '../lib/api';
import {saveSession,restoreSession,clearSession} from '../lib/session-cookie';

function claims(token:string):{exp?:number;iss?:string;sub?:string;session_end?:number}{try{const part=token.split('.')[1];return JSON.parse(atob(part.replace(/-/g,'+').replace(/_/g,'/')))}catch{return {}}}

const Session=createContext<{loginError:string;checking:boolean;session:string;sessionEpoch:number;setSession:(s:string)=>void;access:Record<string,boolean>;setAccess:(a:Record<string,boolean>)=>void;endSession:()=>Promise<void>}|null>(null);
export function SessionProvider({children}:{children:ReactNode}){
 const [loginError,LoginError]=useState(''),[checking,Checking]=useState(true);
 const [session,SetSession]=useState(''),[access,setAccess]=useState<Record<string,boolean>>({});
 const started=useRef(false),generation=useRef(0),lastAccess=useRef(0);const router=useRouter();
 const endSession=useCallback(async()=>{generation.current++;lastAccess.current=0;SetSession('');setAccess({});Checking(false);try{await clearSession()}catch{/* Expired or rejected tokens cannot grant backend access. */}},[]);
 const setSession=useCallback((value:string)=>{if(value){generation.current++;lastAccess.current=0;SetSession(value);LoginError('');Checking(false)}else void endSession()},[endSession]);
 useEffect(()=>{const receive=(e:StorageEvent)=>{if(e.key==='jansahayak.logout')void endSession()};window.addEventListener('storage',receive);return()=>window.removeEventListener('storage',receive)},[endSession]);
 useEffect(()=>{if(!session)return;const expiry=(claims(session).exp||0)*1000;const check=()=>{if(!Number.isFinite(expiry)||Date.now()>=expiry)void endSession()};check();const timer=setInterval(check,1000);window.addEventListener('focus',check);return()=>{clearInterval(timer);window.removeEventListener('focus',check)}},[session,endSession]);
 useEffect(()=>{if(started.current)return;started.current=true;const attempt=generation.current;
  void (async()=>{
   const result=await finishLogin();
   const token=result?.token||await restoreSession();
   if(!token)return;
   if(attempt!==generation.current)return;
   if(result){await saveSession(token);if(attempt!==generation.current)return}
   let grants:Record<string,boolean>;
   try{grants=await request<Record<string,boolean>>(token,'/workspace/access','GET',undefined,undefined,45000)}catch(e){
    if(e instanceof ApiError&&e.status<500&&e.status!==408&&e.status!==429)throw e;
    if(attempt!==generation.current)return;
    grants=await request<Record<string,boolean>>(token,'/workspace/access','GET',undefined,undefined,30000);
   }
   if(attempt!==generation.current)return;
   lastAccess.current=Date.now();setAccess(grants);SetSession(token);
   if(result){const portal=result.portal;router.replace('/'+(grants[portal]?portal:(['admin','department','officer'].find(p=>grants[p])||((grants.reviewer||grants.monitor||grants.helpdesk)?'workspaces':portal))))}
  })().catch(async e=>{if(attempt!==generation.current)return;SetSession('');setAccess({});if(e instanceof ApiError&&e.status===401){await endSession();LoginError('Sign-in could not be completed. Please sign in again.')}else LoginError(e instanceof ApiError&&e.status===403?'Access denied or service unavailable':'Service temporarily unavailable. Try again later.')}).finally(()=>{if(attempt===generation.current)Checking(false)});
 },[router,endSession]);
 useEffect(()=>{if(!session)return;let active=true,busy=false;const sessionGeneration=generation.current;const refresh=async()=>{if(busy||!navigator.onLine||document.visibilityState==='hidden'||Date.now()-lastAccess.current<15000)return;busy=true;try{let token=session;const data=claims(session);const remaining=(data.exp||0)*1000-Date.now();
  if(process.env.NEXT_PUBLIC_ISOLATED_DEMO==='true'&&data.iss==='urn:jansahayak:isolated-demo'&&remaining>0&&remaining<10*60000&&(data.session_end||0)*1000-Date.now()>60000){
   const renewed=await request<{access_token:string}>(session,'/demo/renew','POST');
   if(!active||sessionGeneration!==generation.current)return;
   token=renewed.access_token;
  }
  const current=await request<Record<string,boolean>>(token,'/workspace/access');
  if(active&&sessionGeneration===generation.current){if(token!==session){await saveSession(token);if(!active||sessionGeneration!==generation.current)return;SetSession(token)}lastAccess.current=Date.now();setAccess(current);LoginError('')}}catch(e){if(active&&sessionGeneration===generation.current&&e instanceof ApiError&&e.status===401){void endSession();LoginError('Sign-in could not be completed. Please sign in again.')}}finally{busy=false}};const timer=setInterval(refresh,60000);window.addEventListener('focus',refresh);window.addEventListener('online',refresh);return()=>{active=false;clearInterval(timer);window.removeEventListener('focus',refresh);window.removeEventListener('online',refresh)}},[session,endSession]);
 return <Session.Provider value={{loginError,checking,session,sessionEpoch:generation.current,setSession,access,setAccess,endSession}}>{children}</Session.Provider>;
}
export function useSession(){const state=useContext(Session);if(!state)throw new Error('Session provider missing');return state;}
