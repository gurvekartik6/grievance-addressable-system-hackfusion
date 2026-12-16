'use client';
import {useState,useRef} from 'react';
import {request,errorMessage} from '../lib/api';
import {tr} from '../lib/i18n';
import {ServiceCard} from './service-ui';
type Receipt={action:string;result:{draft_id?:string;status:string;version?:number;tracking_reference?:string;missing_fields?:string[]}};
type Entry={event_id:string;channel:string;action:string;at:string};
export default function CommunicationSimulator({token,lang}:{token:string;lang:string}){
 const [channel,C]=useState('email'),[action,A]=useState('create_draft'),[description,D]=useState(''),[locality,L]=useState(''),[reference,R]=useState(''),[version,V]=useState(1),[receipt,ReceiptState]=useState<Receipt|null>(null),[rows,Rows]=useState<Entry[]>([]),[busy,B]=useState(false),[error,E]=useState('');
 const pending=useRef<{key:string;event_id:string}|null>(null);
 const t=(s:string)=>tr(lang,s);
 async function send(){
  if(busy)return;
  B(true);E('');ReceiptState(null);
  const command=action==='create_draft'?{action,draft:{language:lang,input_mode:'text',draft_fields:{description:description.trim(),locality_reference:locality.trim()||null}}}:action==='track'?{action,reference:reference.trim()}:{action,reference:reference.trim(),version,text:description.trim()};
  const key=JSON.stringify({channel,command});
  if(pending.current?.key!==key)pending.current={key,event_id:crypto.randomUUID()};
  try{const result=await request<Receipt>(token,'/demo/communication/inbox','POST',{event_id:pending.current.event_id,channel,command});ReceiptState(result);pending.current=null;
   try{Rows(await request<Entry[]>(token,'/demo/communication/inbox'))}catch(e){E('An action was saved, but a later request failed. Refresh before retrying.')}
  }catch(e){E(errorMessage(e))}finally{B(false)}
 }
 return <ServiceCard title={t('Simulated communication inbox')}><p>{t('Local simulation only. No external messages are sent.')}</p><form onSubmit={e=>{e.preventDefault();void send()}}><fieldset disabled={busy}><label>{t('Channel')}<select value={channel} onChange={e=>C(e.target.value)}>{['email','whatsapp','sms'].map(c=><option key={c} value={c}>{t(c==='email'?'Email':c==='whatsapp'?'WhatsApp':'SMS')}</option>)}</select></label><label>{t('Action')}<select value={action} onChange={e=>{A(e.target.value);ReceiptState(null)}}><option value="create_draft">{t('Create draft')}</option><option value="track">{t('Track grievance')}</option><option value="clarify">{t('Answer clarification')}</option></select></label>{action!=='track'&&<label>{t('Message')}<textarea required maxLength={action==='clarify'?4000:10000} value={description} onChange={e=>D(e.target.value)}/></label>}{action==='create_draft'?<label>{t('Locality')}<input value={locality} maxLength={100} onChange={e=>L(e.target.value)}/></label>:<label>{t('Tracking reference')}<input required maxLength={100} value={reference} onChange={e=>R(e.target.value)}/></label>}{action==='clarify'&&<label>{t('Version')}<input required type="number" min={1} value={version} onChange={e=>V(Number(e.target.value))}/></label>}<button type="submit">{t(busy?'Loading…':'Run simulation')}</button></fieldset></form>{error&&<p role="alert">{t(error)}</p>}{receipt&&<div role="status"><p>{t(receipt.result.status.replaceAll('_',' '))}</p>{receipt.result.tracking_reference&&<p>{receipt.result.tracking_reference}</p>}{receipt.result.version&&<p>{t('Version')}: {receipt.result.version}</p>}{receipt.result.draft_id&&<p>{t('Open the citizen assistant to review and confirm the saved draft.')}</p>}</div>}<button type="button" className="civic-outline" disabled={busy} onClick={async()=>{B(true);E('');try{Rows(await request<Entry[]>(token,'/demo/communication/inbox'))}catch(e){E(errorMessage(e))}finally{B(false)}}}>{t('Refresh inbox history')}</button>{rows.length>0&&<ul>{rows.map(row=><li key={row.event_id}>{t(row.channel==='email'?'Email':row.channel==='whatsapp'?'WhatsApp':'SMS')} · {t(row.action.replaceAll('_',' '))} · {new Date(row.at).toLocaleString(lang)}</li>)}</ul>}</ServiceCard>
}
