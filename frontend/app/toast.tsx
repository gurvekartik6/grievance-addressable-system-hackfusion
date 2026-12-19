'use client';
import {createContext,useContext,useState,useEffect,useRef,useCallback,type ReactNode} from 'react';
import {tr} from '../lib/i18n';
type Notice={id:number;message:string;lang:string;error:boolean};
const ToastContext=createContext<(message:string,lang:string,error?:boolean)=>void>(()=>{});
export function useToast(){return useContext(ToastContext)}
export function ToastProvider({children}:{children:ReactNode}){
 const [items,Items]=useState<Notice[]>([]),id=useRef(0),timers=useRef(new Map<number,ReturnType<typeof setTimeout>>());
 const dismiss=useCallback((key:number)=>{const timer=timers.current.get(key);if(timer)clearTimeout(timer);timers.current.delete(key);Items(old=>old.filter(x=>x.id!==key))},[]);
 useEffect(()=>()=>{timers.current.forEach(clearTimeout);timers.current.clear()},[]);
 const notify=useCallback((message:string,lang:string,error=false)=>{const key=++id.current;Items(old=>[...old.slice(-2),{id:key,message,lang,error}]);if(!error)timers.current.set(key,setTimeout(()=>dismiss(key),6500))},[dismiss]);
 return <ToastContext.Provider value={notify}>{children}<div className="service-toast-stack" role="region" aria-label={tr(items[items.length-1]?.lang||'en','Operation notifications')} aria-live="polite">{items.map(n=><div key={n.id} className="service-toast" data-error={n.error}><span aria-hidden="true">{n.error?'!':'✓'}</span><p>{tr(n.lang,n.message)}</p><button type="button" aria-label={tr(n.lang,'Dismiss notification')} onClick={()=>dismiss(n.id)}>×</button></div>)}</div></ToastContext.Provider>
}
