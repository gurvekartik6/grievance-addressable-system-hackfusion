'use client';
import {useState,useEffect,useRef,type FormEvent,type ReactNode} from 'react';
import {ApiError,request,errorMessage} from '../lib/api';
import {tr} from '../lib/i18n';
import {Feedback} from './feedback';
import {ServiceCard,Skeleton} from './service-ui';
import CommunicationCentre,{type Notice} from './communication-centre';
import ChannelConsent from './channel-consent';
import ExternalIntake from './external-intake';
import WorkspaceNavigation,{WorkspaceOverview} from './workspace-navigation';
import WorkspaceHeading from './workspace-heading';
import UserGuide from './user-guide';

import {useToast} from './toast';
import CommunicationSimulator from './communication-simulator';
import type {Observation} from './evidence-comparison';

export type Lang='en'|'hi'|'mr'|'gu'|'te';
export type WorkspaceProps={token:string;lang:Lang;w:string[];logout:()=>void};
export type StaffCase={id:string;reference:string;status:string;version:number;department_id:string;department_name:string};
export type WorkOrder={id:string;grievance_id:string;department_id:string;title:string;status:string;due_at:string;version:number;grievance_version:number;primary_access?:boolean;blocked:boolean;prerequisites?:{id:string;status:string;due_at:string|null}[]};
export type Lifecycle={updates?:import('./citizen-updates').Updates;status:string;version:number;resolution?:string;question?:string;dispute?:string;observations?:Observation[];clarifications?:{question?:string;response?:string;status:string}[]};
export const empty={description:'',locality_reference:'',category_candidate:''};
export function downloadReceipt(value:unknown,lang:string){
 const r=value as {tracking_reference?:string;status?:string;submitted_at?:string;due_at?:string};
 if(!r?.tracking_reference)return;
 const text=['JanSahayak AI',tr(lang,'Grievance acknowledgement'),tr(lang,'Tracking reference')+': '+r.tracking_reference,tr(lang,'Status')+': '+tr(lang,(r.status||'').replaceAll('_',' ')),r.submitted_at?tr(lang,'Submitted at')+': '+new Date(r.submitted_at).toLocaleString(lang):'',r.due_at?tr(lang,'Due')+': '+new Date(r.due_at).toLocaleString(lang):''].filter(Boolean).join('\n');
 const url=URL.createObjectURL(new Blob(['\uFEFF'+text],{type:'text/plain;charset=utf-8'}));
 const a=document.createElement('a');a.href=url;a.download='jansahayak-'+r.tracking_reference.replace(/[^a-zA-Z0-9_-]/g,'')+'.txt';a.click();setTimeout(()=>URL.revokeObjectURL(url),1000);
}
export function downloadResolution(reference:string,resolution:string,status:string,lang:string){
 if(!reference||!resolution)return;
 const text=['JanSahayak AI',tr(lang,'Resolution summary'),tr(lang,'Tracking reference')+': '+reference,tr(lang,'Status')+': '+tr(lang,status.replaceAll('_',' ')),resolution].join('\n');
 const url=URL.createObjectURL(new Blob(['\uFEFF'+text],{type:'text/plain;charset=utf-8'}));const a=document.createElement('a');a.href=url;a.download='resolution-'+reference.replace(/[^a-zA-Z0-9_-]/g,'')+'.txt';a.click();setTimeout(()=>URL.revokeObjectURL(url),1000);
}
export function Panel({title,children}:{title:string;children:ReactNode}){return <ServiceCard title={title}>{children}</ServiceCard>}
export function ResultDetails({value,lang}:{value:unknown;lang:string}){if(value===null||value===undefined)return <span>—</span>;if(Array.isArray(value))return value.length?<ul>{value.map((v,i)=><li key={i}><ResultDetails value={v} lang={lang}/></li>)}</ul>:<span>—</span>;if(typeof value==='object'){const entries=Object.entries(value).filter(([k])=>!['id','grievance_id','draft_id','user_id','citizen_id','department_id','assignment_id','review_id','order_id','order_ids','resolution_id','policy_id','event_id','workflow_id','clarification_id','dispute_id','actor_user_id','assigned_reviewer_id'].includes(k));return entries.length?<dl className="details">{entries.map(([k,v])=><div key={k}><dt>{tr(lang,k.replaceAll('_',' '))}</dt><dd><ResultDetails value={v} lang={lang}/></dd></div>)}</dl>:<span>{tr(lang,'Action completed successfully.')}</span>}return <span>{typeof value==='boolean'?tr(lang,value?'Yes':'No'):typeof value==='string'&&/^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i.test(value)?'—':tr(lang,String(value))}</span>}
export function useWorkspaceController({token,lang,logout}:WorkspaceProps,initial:string){
 const [view,View]=useState(initial),[search,Search]=useState(''),[busy,B]=useState(false),[message,M]=useState(''),[failed,Failed]=useState(false),[initialLoaded,InitialLoaded]=useState(false);
 const [lastSync,LastSync]=useState<Date|null>(null);
 const running=useRef(false),mounted=useRef(true),currentToken=useRef(token);currentToken.current=token;const toast=useToast();
 useEffect(()=>{mounted.current=true;return()=>{mounted.current=false}},[]);
 const saved=useRef(false);
 const api=async<T,>(p:string,m='GET',b?:unknown,k?:string)=>{
  if(!mounted.current)throw new Error('Workspace unavailable');
  const used=currentToken.current;let value:T;
  try{value=await request<T>(used,p,m,b,k)}catch(e){
   // Only safe reads may retry after a token renewal. Never replay a mutation.
   if(e instanceof ApiError&&e.status===401&&m.toUpperCase()==='GET'&&mounted.current&&used!==currentToken.current)value=await request<T>(currentToken.current,p,m,b,k);
   else throw e;
  }
  if(running.current&&['POST','PUT','PATCH','DELETE'].includes(m.toUpperCase()))saved.current=true;return value;
 };
 const run=async(fn:()=>Promise<void|false>,quiet=false)=>{if(running.current||!mounted.current)return;running.current=true;saved.current=false;B(true);M('');Failed(false);try{const outcome=await fn();if(mounted.current&&outcome!==false)LastSync(new Date());if(mounted.current&&!quiet&&outcome!==false){M('Action completed successfully.');toast('Action completed successfully.',lang)}}catch(e){if(!mounted.current)return;if(e instanceof ApiError&&e.status===401&&currentToken.current===token)logout();Failed(true);const detail=saved.current?'An action was saved, but a later request failed. Refresh before retrying.'+(e instanceof ApiError&&e.status===409?' '+errorMessage(e):''):errorMessage(e);M(detail);if(!quiet&&mounted.current)toast(saved.current?detail:'Request failed.',lang,true)}finally{running.current=false;if(mounted.current)B(false)}};
 const submit=(fn:()=>Promise<void|false>)=>(e:FormEvent)=>{e.preventDefault();void run(fn)};
 const show=(name:string)=>view===name;
 const matches=(value:string)=>value.toLowerCase().includes(search.trim().toLowerCase());
 const change=(m:string)=>{View(m);Search('');M('');Failed(false)};
 return {lastSync,view,View,search,Search,busy,message,M,failed,Failed,initialLoaded,InitialLoaded,api,run,submit,show,matches,change};
}
export function WorkspaceFrame({controller:c,props,route,menus,role,summary,children}:{controller:ReturnType<typeof useWorkspaceController>;props:WorkspaceProps;route:number;menus:string[];role?:string;summary?:ReactNode;children:ReactNode}){
 const {lang,w}=props;
 const [notes,Notes]=useState<Notice[]>([]),[loaded,Loaded]=useState(false);
 return <div className="dashboard-layout civic-dashboard service-workspace" data-portal={route}><WorkspaceNavigation route={route} lang={lang} menus={menus} view={c.view} busy={c.busy} onChange={c.change}/><div className="dashboard-content"><WorkspaceHeading lang={lang} view={c.view} role={role||w[route]}/>{summary}<Feedback busy={c.busy} message={c.message} error={c.failed} lang={lang}/>{c.lastSync&&<small className="m45-sync">{tr(lang,"Last updated")} · {c.lastSync.toLocaleTimeString(lang)}</small>}<fieldset disabled={c.busy} aria-busy={c.busy}>{c.busy&&!c.initialLoaded&&route!==3&&<Skeleton/>}{c.show('guide')&&<UserGuide lang={lang} role={route}/>}{route!==3&&c.show('overview')&&<WorkspaceOverview lang={lang} route={route} menus={menus} onChange={c.change}/>}
 {['tracking','reviews','execution'].includes(c.view)&&<label>{tr(lang,'Search loaded records')}<input type="search" value={c.search} onChange={e=>c.Search(e.target.value)}/></label>}
 {c.show('notifications')&&<CommunicationCentre lang={lang} rows={notes} loaded={loaded} busy={c.busy} onRefresh={()=>void c.run(async()=>{Notes(await c.api<Notice[]>('/workspace/notifications'));Loaded(true)},true)} onRead={id=>void c.run(async()=>{await c.api('/workspace/notifications/'+encodeURIComponent(id)+'/read','POST');Notes(old=>old.map(n=>n.id===id?{...n,status:'read'}:n))})}/>}
 {c.show('notifications')&&process.env.NEXT_PUBLIC_ISOLATED_DEMO!=='true'&&<ChannelConsent key={props.token} token={props.token} lang={lang} logout={props.logout}/>}
 {route===0&&c.show('notifications')&&process.env.NEXT_PUBLIC_ISOLATED_DEMO!=='true'&&<ExternalIntake key={props.token} token={props.token} lang={lang} logout={props.logout}/>}
 {route===0&&c.show('notifications')&&process.env.NEXT_PUBLIC_ISOLATED_DEMO==='true'&&<CommunicationSimulator token={props.token} lang={lang}/>}
 {children}</fieldset></div></div>
}
