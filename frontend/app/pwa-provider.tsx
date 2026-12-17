'use client';
import {createContext,useContext,useEffect,useState,useRef,type ReactNode} from 'react';
import {tr} from '../lib/i18n';
type InstallEvent=Event&{prompt:()=>Promise<void>;userChoice:Promise<{outcome:string}>};
type Connection=EventTarget&{saveData?:boolean;effectiveType?:string};
type PwaState={online:boolean;lowData:boolean;setLowData:(v:boolean)=>void;available:boolean;installed:boolean;canInstall:boolean;install:()=>Promise<void>};
const Pwa=createContext<PwaState>({online:true,lowData:false,setLowData:()=>{},available:false,installed:false,canInstall:false,install:async()=>{}});
export function usePwa(){return useContext(Pwa)}
export function PwaProvider({children}:{children:ReactNode}){
 const [online,O]=useState(true),[manual,M]=useState<boolean|null>(null),[automatic,A]=useState(false),[available,V]=useState(false),[installed,I]=useState(false),[canInstall,C]=useState(false);
 const prompt=useRef<InstallEvent|null>(null);
 useEffect(()=>{
  let active=true;
  const connection=(navigator as Navigator&{connection?:Connection}).connection;
  const display=window.matchMedia('(display-mode: standalone)');
  const update=()=>{O(navigator.onLine);A(Boolean(connection?.saveData||['slow-2g','2g'].includes(connection?.effectiveType||'')))};
  const mode=()=>I(display.matches||Boolean((navigator as Navigator&{standalone?:boolean}).standalone));
  const onPrompt=(event:Event)=>{event.preventDefault();prompt.current=event as InstallEvent;C(true)};
  const onInstalled=()=>{prompt.current=null;C(false);I(true)};
  try{const v=localStorage.getItem('jansahayak.low-data');if(v==='1'||v==='0')M(v==='1')}catch{}
  update();mode();
  window.addEventListener('online',update);window.addEventListener('offline',update);connection?.addEventListener('change',update);
  display.addEventListener?.('change',mode);
  window.addEventListener('beforeinstallprompt',onPrompt);window.addEventListener('appinstalled',onInstalled);
  // Use the production build only; do not interfere with hot-reload in development.
  if(process.env.NODE_ENV==='production'&&window.isSecureContext&&'serviceWorker' in navigator){
   navigator.serviceWorker.register('/sw.js',{scope:'/',updateViaCache:'none'}).then(()=>navigator.serviceWorker.ready).then(()=>{if(active)V(true)}).catch(()=>{if(active)V(false)});
  }
  return()=>{active=false;window.removeEventListener('online',update);window.removeEventListener('offline',update);connection?.removeEventListener('change',update);display.removeEventListener?.('change',mode);window.removeEventListener('beforeinstallprompt',onPrompt);window.removeEventListener('appinstalled',onInstalled)};
 },[]);
 const lowData=manual??automatic;
 useEffect(()=>{document.documentElement.dataset.lowData=lowData?'true':'false'},[lowData]);
 function setLowData(v:boolean){M(v);try{localStorage.setItem('jansahayak.low-data',v?'1':'0')}catch{}}
 async function install(){const event=prompt.current;if(!event)return;prompt.current=null;C(false);try{await event.prompt();await event.userChoice}catch{}}
 return <Pwa.Provider value={{online,lowData,setLowData,available,installed,canInstall,install}}>{children}</Pwa.Provider>;
}
export function PwaControls({lang}:{lang:string}){
 const p=usePwa(),[help,H]=useState(false);
 return <><button type="button" className="civic-outline" aria-pressed={p.lowData} onClick={()=>p.setLowData(!p.lowData)}>{tr(lang,'Low data mode')}</button>{!p.installed&&<button type="button" className="civic-outline" onClick={()=>p.canInstall?void p.install():H(!help)} aria-expanded={p.canInstall?undefined:help}>{tr(lang,'Install app')}</button>}{help&&<span className="pwa-install-help" role="status">{tr(lang,'Use your browser menu to install this app or add it to your home screen, if supported.')}</span>}</>;
}
export function PwaNotice({lang}:{lang:string}){
 const {online,available}=usePwa();
 return !online?<aside className="pwa-notice" role="status"><strong>{tr(lang,'You are offline')}</strong>{available?<><span>{tr(lang,'Public help is available offline. Sign-in and server operations require a connection.')}</span><a target="_blank" rel="noopener noreferrer" href={'/pwa/guide.html?lang='+encodeURIComponent(lang)}>{tr(lang,'Offline help and FAQ')}</a></>:<span>{tr(lang,'Reconnect to review and submit.')}</span>}</aside>:available?<aside className="pwa-guide-link"><a target="_blank" rel="noopener noreferrer" href={'/pwa/guide.html?lang='+encodeURIComponent(lang)}>{tr(lang,'Offline help and FAQ')}</a></aside>:null;
}
