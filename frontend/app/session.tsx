'use client';
import {createContext,useContext,useState,useEffect,useRef,type ReactNode} from 'react';
import {finishLogin} from '../lib/login';
import {request} from '../lib/api';
const Session=createContext<{session:string;setSession:(s:string)=>void;access:Record<string,boolean>;setAccess:(a:Record<string,boolean>)=>void}|null>(null);
export function SessionProvider({children}:{children:ReactNode}){
 const [session,setSession]=useState(''); const [access,setAccess]=useState<Record<string,boolean>>({});
 const started=useRef(false);
 useEffect(()=>{if(started.current)return;started.current=true;void finishLogin().then(async token=>{if(token){const grants=await request<Record<string,boolean>>(token,'/workspace/access');setAccess(grants);setSession(token)}}).catch(()=>{setSession('');setAccess({})})},[]);
 return <Session.Provider value={{session,setSession,access,setAccess}}>{children}</Session.Provider>;
}
export function useSession(){const state=useContext(Session);if(!state)throw new Error('Session provider missing');return state;}
