'use client';
import {createContext,useContext,useState,useEffect,useRef,useCallback,type ReactNode} from 'react';
import {useRouter} from 'next/navigation';
import {finishLogin} from '../lib/login';
import {request,ApiError} from '../lib/api';
import {saveSession,restoreSession,clearSession} from '../lib/session-cookie';

const Session=createContext<{loginError:string;checking:boolean;session:string;setSession:(s:string)=>void;access:Record<string,boolean>;setAccess:(a:Record<string,boolean>)=>void;endSession:()=>Promise<void>}|null>(null);
export function SessionProvider({children}:{children:ReactNode}){
 const [loginError,LoginError]=useState(''),[checking,Checking]=useState(true);
 const [session,SetSession]=useState(''),[access,setAccess]=useState<Record<string,boolean>>({});
 const started=useRef(false),generation=useRef(0);const router=useRouter();
 const endSession=useCallback(async()=>{generation.current++;SetSession('');setAccess({});try{await clearSession()}catch{/* Expired or rejected tokens cannot grant backend access. */}},[]);
 const setSession=useCallback((value:string)=>{if(value){generation.current++;SetSession(value);LoginError('')}else void endSession()},[endSession]);
 useEffect(()=>{const receive=(e:StorageEvent)=>{if(e.key==='jansahayak.logout')void endSession()};window.addEventListener('storage',receive);return()=>window.removeEventListener('storage',receive)},[endSession]);
 useEffect(()=>{if(!session)return;let expiry:number;try{const part=session.split('.')[1];expiry=JSON.parse(atob(part.replace(/-/g,'+').replace(/_/g,'/'))).exp*1000}catch{expiry=0}const check=()=>{if(!Number.isFinite(expiry)||Date.now()>=expiry)void endSession()};check();const timer=setInterval(check,1000);window.addEventListener('focus',check);return()=>{clearInterval(timer);window.removeEventListener('focus',check)}},[session,endSession]);
 useEffect(()=>{if(started.current)return;started.current=true;const attempt=generation.current;
  void (async()=>{
   const result=await finishLogin();
   const token=result?.token||await restoreSession();
   if(!token)return;
   const grants=await request<Record<string,boolean>>(token,'/workspace/access');
   if(attempt!==generation.current)return;
   if(result){await saveSession(token);if(attempt!==generation.current){await clearSession();return}}
   setAccess(grants);SetSession(token);
   if(result){const portal=result.portal;router.replace('/'+(grants[portal]?portal:portal==='citizen'?(['admin','department','officer','citizen'].find(p=>grants[p])||portal):portal))}
  })().catch(async e=>{if(attempt!==generation.current)return;SetSession('');setAccess({});if(e instanceof ApiError&&(e.status===401||e.status===403))await endSession();LoginError('Sign-in could not be completed. Please sign in again.')}).finally(()=>Checking(false));
 },[router,endSession]);
 useEffect(()=>{if(!session)return;let active=true,busy=false;const sessionGeneration=generation.current;const refresh=async()=>{if(busy)return;busy=true;try{const current=await request<Record<string,boolean>>(session,'/workspace/access');if(active&&sessionGeneration===generation.current){setAccess(current);LoginError('')}}catch(e){if(active&&sessionGeneration===generation.current&&e instanceof ApiError&&(e.status===401||e.status===403)){void endSession();LoginError('Sign-in could not be completed. Please sign in again.')}}finally{busy=false}};const timer=setInterval(refresh,60000);window.addEventListener('focus',refresh);return()=>{active=false;clearInterval(timer);window.removeEventListener('focus',refresh)}},[session,endSession]);
 return <Session.Provider value={{loginError,checking,session,setSession,access,setAccess,endSession}}>{children}</Session.Provider>;
}
export function useSession(){const state=useContext(Session);if(!state)throw new Error('Session provider missing');return state;}
