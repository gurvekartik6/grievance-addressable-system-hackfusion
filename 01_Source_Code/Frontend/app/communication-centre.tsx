'use client';
import {useState} from 'react';
import {tr} from '../lib/i18n';
import {ServiceCard,ServiceButton,EmptyState} from './service-ui';
export type Notice={id:string;event:string;status:string;at:string;reference?:string;message?:string;channel?:string;attempts?:number};
export default function CommunicationCentre({lang,rows,loaded,busy,onRefresh,onRead}:{lang:string;rows:Notice[];loaded:boolean;busy:boolean;onRefresh:()=>void;onRead:(id:string)=>void}){
 const [channel,C]=useState(''),[query,Q]=useState('');const t=(s:string)=>tr(lang,s);
 const channels=['in_app','email','whatsapp','sms'];
 const names:Record<string,string>={in_app:'In-app',email:'Email',whatsapp:'WhatsApp',sms:'SMS'};
 const filtered=rows.filter(n=>(!channel||(n.channel||'in_app')===channel)&&[n.reference,n.message,n.event,n.status].join(' ').toLowerCase().includes(query.trim().toLowerCase()));
 return <ServiceCard title={t('Notifications')}><p>{t('Communication centre')}</p><ServiceButton disabled={busy} onClick={onRefresh}>{t('Refresh notifications')}</ServiceButton>{loaded&&<><div className="channel-filters"><ServiceButton variant="secondary" aria-pressed={!channel} onClick={()=>C('')}>{t('All channels')} · {rows.length}</ServiceButton>{channels.map(c=><ServiceButton key={c} variant="secondary" aria-pressed={channel===c} onClick={()=>C(c)}>{t(names[c])} · {rows.filter(n=>(n.channel||'in_app')===c).length}</ServiceButton>)}</div><label>{t('Search loaded records')}<input type="search" value={query} onChange={e=>Q(e.target.value)}/></label></>}
 {!loaded?<EmptyState icon="notifications" message={t('No notifications loaded.')}/>:!filtered.length?<EmptyState icon="notifications" message={t('No records.')}/>:<div className="communication-list">{filtered.map(n=><article key={n.id}><div className="service-case-header"><strong>{t(names[n.channel||'in_app']||n.channel||'In-app')}</strong><span className="case-status">{t(n.status.replaceAll('_',' '))}</span></div><p>{t(n.event.replaceAll('.',' ').replaceAll('_',' '))}</p>{n.reference&&<p>{t('Tracking reference')}: {n.reference}</p>}{n.message&&<p>{n.message}</p>}<small>{new Date(n.at).toLocaleString(lang)}{n.attempts ? ' · '+t('Attempts')+': '+n.attempts : ''}</small>{n.status==='pending'&&(!n.channel||n.channel==='in_app')&&<ServiceButton onClick={()=>onRead(n.id)}>{t('Mark as read')}</ServiceButton>}</article>)}</div>}</ServiceCard>
}
