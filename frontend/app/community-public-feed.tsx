'use client';
import {useEffect,useState} from 'react';
import Link from 'next/link';
import {tr} from '../lib/i18n';
type Photo={data_url:string;phase:'before'|'after'|'reported'};
type Incident={id:string;category:string;department:string;area:string|null;status:'open'|'in_progress'|'resolved';support_count:number;verification_status:string;published_at?:string;reported_at?:string;summary?:string;photos:Photo[]};
type FeedPage={incidents:Incident[];has_more:boolean};
const labels:Record<string,string>={pending:'Pending verification',reviewed:'Under human review',verified:'Field verified',needs_more_evidence:'More evidence requested',not_verified:'Not verified'};
const apiBase=()=>{const base=process.env.NEXT_PUBLIC_API_BASE||'http://localhost:8000/api/v1';const configured=new URL(base);if(configured.username||configured.password||configured.hash||configured.search)throw Error('Invalid API configuration');if(configured.protocol!=='https:'&&!(process.env.NODE_ENV!=='production'&&configured.protocol==='http:'&&['localhost','127.0.0.1'].includes(configured.hostname)))throw Error('Invalid API configuration');return base.replace(/\/$/,'')};
async function fetchFeed(offset:number):Promise<FeedPage>{const base=apiBase(),configured=new URL(base);const url=new URL(base+'/community/public-incidents?offset='+offset);if(url.origin!==configured.origin||!url.pathname.startsWith(configured.pathname.replace(/\/$/,'')+'/'))throw Error('Invalid feed URL');const response=await fetch(url,{cache:'no-store',credentials:'omit',redirect:'error'});if(!response.ok)throw Error('Community feed unavailable');return response.json()}
export default function CommunityPublicFeed({compact=false,lang='en'}:{compact?:boolean;lang?:string}){
 const t=(value:string)=>tr(lang,value);
 const [items,Items]=useState<Incident[]>([]),[loading,Loading]=useState(true),[loadingMore,LoadingMore]=useState(false);
 const [error,ErrorState]=useState(false),[moreError,MoreError]=useState(false),[hasMore,HasMore]=useState(false),[offset,Offset]=useState(0);
 useEffect(()=>{let active=true;Loading(true);ErrorState(false);fetchFeed(0).then(feed=>{if(!active)return;Items(feed.incidents||[]);HasMore(Boolean(feed.has_more));Offset(30)}).catch(()=>{if(active)ErrorState(true)}).finally(()=>{if(active)Loading(false)});return()=>{active=false}},[]);
 async function loadMore(){if(loadingMore||!hasMore)return;LoadingMore(true);MoreError(false);try{const feed=await fetchFeed(offset);Items(current=>[...current,...(feed.incidents||[])]);HasMore(Boolean(feed.has_more));Offset(value=>value+30)}catch{MoreError(true)}finally{LoadingMore(false)}}
 return <section className="public-community-feed" aria-labelledby="community-feed-heading">
  <div className="civic-section-heading"><h2 id="community-feed-heading">{t(compact?'Community updates':'JanSahayak Community')}</h2><p>{t('Public posts shared with citizen consent and approved by the responsible department.')}</p></div>
  {loading&&<p role="status">{t('Loading community posts…')}</p>}
  {error&&<p role="alert">{t('Community posts are temporarily unavailable. Please try again later.')}</p>}
  {!loading&&!error&&!items.length&&<p role="status">{t('No grievances have been approved for public community publication yet. Departments review citizen-consented grievances before they appear here.')}</p>}
  {!!items.length&&<div className="community-post-list">{items.slice(0,compact?3:items.length).map(item=><article className="community-post" key={item.id}>
   <header className="community-post-header"><span className="community-post-avatar" aria-hidden="true">JS</span><div className="community-post-byline"><strong>{item.department}</strong><small>{item.area||t('Public locality')} · {item.reported_at?new Date(item.reported_at).toLocaleString(lang):t('Recently reported')}</small></div><span className="case-status">{t(labels[item.verification_status]||'Pending verification')}</span></header>
   {!!item.photos?.length&&<div className="community-post-media">{item.photos.map((photo,i)=><figure key={i}><img src={photo.data_url} alt={photo.phase==='before'?t('Before improvement'):photo.phase==='after'?t('After improvement'):t('Department-approved grievance photo')} loading="lazy"/>{item.photos.length>1&&<figcaption>{t(photo.phase==='before'?'Before':photo.phase==='after'?'After':'Reported photo')}</figcaption>}</figure>)}</div>}
   <div className="community-post-content"><h3>{t(item.category)}</h3><p>{item.summary||t('A public civic issue has been reported in this locality. The department-approved summary protects personal and complaint details.')}</p></div>
   <footer className="community-post-footer"><span><strong>{item.support_count}</strong> {t('supporters')}</span><span>{t('Department status')}: {t(item.status.replaceAll('_',' '))}</span></footer>
  </article>)}</div>}
  {!loading&&!error&&moreError&&<p role="alert">{t('More posts could not be loaded. Please try again.')}</p>}
  {!compact&&!loading&&!error&&hasMore&&<button type="button" className="community-load-more" disabled={loadingMore} onClick={()=>void loadMore()}>{loadingMore?t('Loading…'):t('Load more posts')}</button>}
  {!compact&&<div className="community-public-note"><p>{t('Only citizen-consented, department-approved public summaries are shown. Photos appear only when the citizen separately consented and a reviewer approved the photo. Private grievance details are never displayed.')}</p><Link className="primary-link" href="/citizen">{t('Sign in to support an issue or report a different problem')}</Link></div>}
  {compact&&<Link className="guide-link" href="/community">{t('Explore the community')} <span aria-hidden="true">→</span></Link>}
 </section>;
}