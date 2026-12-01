'use client';
import {createContext,useContext,useState,useEffect,useRef,type ReactNode} from 'react';
import {useRouter} from 'next/navigation';
import {finishLogin} from '../lib/login';
import {request} from '../lib/api';
const Session=createContext<{loginError:string;session:string;setSession:(s:string)=>void;access:Record<string,boolean>;setAccess:(a:Record<string,boolean>)=>void}|null>(null);
export function SessionProvider({children}:{children:ReactNode}){
 const [loginError,LoginError]=useState('');
 const [session,setSession]=useState(''); const [access,setAccess]=useState<Record<string,boolean>>({});
 const started=useRef(false);const router=useRouter();
 useEffect(()=>{if(!session)return;let expiry:number;try{const part=session.split('.')[1];expiry=JSON.parse(atob(part.replace(/-/g,'+').replace(/_/g,'/'))).exp*1000;}catch{expiry=0;}const check=()=>{if(!Number.isFinite(expiry)||Date.now()>=expiry){setSession('');setAccess({});}};check();const timer=setInterval(check,1000);window.addEventListener('focus',check);return()=>{clearInterval(timer);window.removeEventListener('focus',check)}},[session]);
 useEffect(()=>{if(started.current)return;started.current=true;void finishLogin().then(async result=>{if(result){const {token,portal}=result;const grants=await request<Record<string,boolean>>(token,'/workspace/access');setAccess(grants);setSession(token);router.replace('/'+portal)}}).catch(()=>{setSession('');setAccess({});LoginError('Sign-in could not be completed. Please sign in again.')})},[]);
 return <Session.Provider value={{loginError,session,setSession,access,setAccess}}>{children}</Session.Provider>;
}
export function useSession(){const state=useContext(Session);if(!state)throw new Error('Session provider missing');return state;}
