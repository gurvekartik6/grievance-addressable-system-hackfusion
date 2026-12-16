'use client';
import {createContext,useContext,useState,useEffect,useRef,type ReactNode} from 'react';
import {useRouter} from 'next/navigation';
import {finishLogin} from '../lib/login';
import {request,ApiError} from '../lib/api';
const Session=createContext<{loginError:string;checking:boolean;session:string;setSession:(s:string)=>void;access:Record<string,boolean>;setAccess:(a:Record<string,boolean>)=>void}|null>(null);
export function SessionProvider({children}:{children:ReactNode}){
 const [loginError,LoginError]=useState('');const [checking,Checking]=useState(true);
 const [session,setSession]=useState(''); const [access,setAccess]=useState<Record<string,boolean>>({});
 const started=useRef(false);const router=useRouter();
 useEffect(()=>{const receive=(e:StorageEvent)=>{if(e.key==='jansahayak.logout'){setSession('');setAccess({});}};window.addEventListener('storage',receive);return()=>window.removeEventListener('storage',receive)},[]);
 useEffect(()=>{if(!session)return;let expiry:number;try{const part=session.split('.')[1];expiry=JSON.parse(atob(part.replace(/-/g,'+').replace(/_/g,'/'))).exp*1000;}catch{expiry=0;}const check=()=>{if(!Number.isFinite(expiry)||Date.now()>=expiry){setSession('');setAccess({});}};check();const timer=setInterval(check,1000);window.addEventListener('focus',check);return()=>{clearInterval(timer);window.removeEventListener('focus',check)}},[session]);
 useEffect(()=>{if(started.current)return;started.current=true;void finishLogin().then(async result=>{if(result){const {token,portal}=result;const grants=await request<Record<string,boolean>>(token,'/workspace/access');setAccess(grants);setSession(token);router.replace('/'+(grants[portal]?portal:portal==='citizen'?(['admin','department','officer','citizen'].find(p=>grants[p])||portal):portal))}}).catch(()=>{setSession('');setAccess({});LoginError('Sign-in could not be completed. Please sign in again.')}).finally(()=>Checking(false))},[]);
 useEffect(()=>{if(!session)return;let active=true;let busy=false;const refresh=async()=>{if(busy)return;busy=true;try{const current=await request<Record<string,boolean>>(session,'/workspace/access');if(active)setAccess(current)}catch(e){if(active&&e instanceof ApiError&&(e.status===401||e.status===403)){setSession('');setAccess({});LoginError('Sign-in could not be completed. Please sign in again.')}}finally{busy=false}};const timer=setInterval(refresh,60000);window.addEventListener('focus',refresh);return()=>{active=false;clearInterval(timer);window.removeEventListener('focus',refresh)}},[session]);
 return <Session.Provider value={{loginError,checking,session,setSession,access,setAccess}}>{children}</Session.Provider>;
}
export function useSession(){const state=useContext(Session);if(!state)throw new Error('Session provider missing');return state;}
