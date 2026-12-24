'use client';
import {useEffect,useState} from 'react';
import Link from 'next/link';
import {tr} from '../lib/i18n';
type Photo={data_url:string;phase:'before'|'after'|'reported'};
type Incident={id:string;category:string;department:string;area:string|null;status:'open'|'in_progress'|'resolved';support_count:number;verification_status:string;published_at?:string;reported_at?:string;photos:Photo[]};
type Activity={id:string;title:string;description:string;activity_type:string;locality:string;starts_at:string;ends_at:string;status:string;completion_summary?:string|null;volunteers:number};
const geocoder=process.env.NEXT_PUBLIC_PHOTON_URL||'https://photon.komoot.io';
const labels:Record<string,string>={pending:'Pending verification',reviewed:'Under human review',verified:'Field verified',needs_more_evidence:'More evidence requested',not_verified:'Not verified'};
export default function CommunityPublicFeed({compact=false,lang='en'}:{compact?:boolean;lang?:string}){
 const t=(value:string)=>tr(lang,value);
 const [items,Items]=useState<Incident[]>([]),[activities,Activities]=useState<Activity[]>([]);
 const [error,ErrorState]=useState(false),[search,Search]=useState(''),[locality,Locality]=useState(''),[area,Area]=useState('');
 const [sort,Sort]=useState<'recent'|'supported'>('recent'),[resolved,Resolved]=useState(false),[loading,Loading]=useState(true);
 const [locationReady,LocationReady]=useState(compact);
 useEffect(()=>{
  if(compact)return;let active=true;if(!navigator.geolocation){LocationReady(true);return()=>{active=false}}
  navigator.geolocation.getCurrentPosition(async pos=>{try{
   const url=new URL('/reverse',geocoder);url.searchParams.set('lat',String(pos.coords.latitude));url.searchParams.set('lon',String(pos.coords.longitude));
   const response=await fetch(url,{credentials:'omit',cache:'no-store',referrerPolicy:'origin'});if(!response.ok)throw Error();
   const p=(await response.json()).features?.[0]?.properties||{};const place=[p.county,p.district,p.city,p.town,p.village].find(v=>typeof v==='string'&&v.trim());
   if(active&&place){Locality(place);Area(place)}
  }catch{}finally{if(active)LocationReady(true)}},()=>{if(active)LocationReady(true)}, {timeout:10000,maximumAge:300000});return()=>{active=false};
 },[compact]);
 useEffect(()=>{if(!locationReady)return;let active=true;Loading(true);ErrorState(false);(async()=>{try{
  const base=process.env.NEXT_PUBLIC_API_BASE||'http://localhost:8000/api/v1',configured=new URL(base);
  if(configured.username||configured.password||configured.hash||configured.search)throw Error();
  if(configured.protocol!=='https:'&&!(process.env.NODE_ENV!=='production'&&configured.protocol==='http:'&&['localhost','127.0.0.1'].includes(configured.hostname)))throw Error();
  const prefix=configured.pathname.replace(/\/$/,''),url=new URL(base.replace(/\/$/,'')+'/community/public-incidents?offset=0');
  if(locality)url.searchParams.set('locality',locality);url.searchParams.set('sort',sort);url.searchParams.set('status',resolved?'resolved':'all');
  if(url.origin!==configured.origin||!url.pathname.startsWith(prefix+'/'))throw Error();
  const [r,a]=await Promise.all([fetch(url,{cache:'no-store',credentials:'omit',redirect:'error'}),fetch(new URL(base.replace(/\/$/,'')+'/community/activities?offset=0'),{cache:'no-store',credentials:'omit',redirect:'error'})]);
  if(!r.ok||!a.ok)throw Error();const feed=await r.json(),acts=await a.json();if(active){Items(feed.incidents||[]);Activities(acts.activities||[])}
 }catch{if(active)ErrorState(true)}finally{if(active)Loading(false)}})();return()=>{active=false}},[locality,sort,resolved,locationReady]);
 return <section className="public-community-feed" aria-labelledby="community-feed-heading">
  <div className="civic-section-heading"><h2 id="community-feed-heading">{t(compact?'Community updates':'JanSahayak Community')}</h2><p>{compact?'Privacy-protected civic issues reviewed for public sharing.':'Explore public civic issues, verified evidence and local improvement activities.'}</p></div>
  {!compact&&<div className="community-feed-filters" aria-label="Community feed filters">
   <button type="button" aria-pressed={!!area&&locality===area} onClick={()=>{Locality(area);Resolved(false);Sort('recent')}}>Nearby{area?' · '+area:''}</button>
   <button type="button" aria-pressed={sort==='supported'&&!resolved} onClick={()=>{Sort('supported');Resolved(false)}}>Most Supported</button>
   <button type="button" aria-pressed={sort==='recent'&&!resolved} onClick={()=>{Sort('recent');Resolved(false)}}>Recently Reported</button>
   <button type="button" aria-pressed={resolved} onClick={()=>{Resolved(true);Sort('recent')}}>Resolved</button>
  </div>}
  {!compact&&<p className="community-location-state" aria-live="polite">{!locationReady?'Finding nearby civic issues…':area?'Showing locality-level issues near '+area:'Location unavailable; showing recent public issues. You can search for a locality.'}</p>}
  {!compact&&<form className="community-locality-filter" onSubmit={e=>{e.preventDefault();Locality(search.trim())}}><label>Explore another locality<input value={search} maxLength={100} onChange={e=>Search(e.target.value)} placeholder="Enter locality or ward"/></label><button type="submit" disabled={loading}>Search locality</button><button type="button" onClick={()=>{Search('');Locality(area)}}>Use nearby</button></form>}
  {loading&&<p role="status">Loading community updates…</p>}{error&&<p role="alert">Community updates are temporarily unavailable. Please try again later.</p>}
  {!loading&&!error&&!items.length&&<p role="status">{locality?`No department-approved public grievances match “${locality}”. Try a nearby locality or clear the search.`:"No grievances have been approved for public community publication yet. Departments review citizen-consented grievances before they appear here."}</p>}
  {!!items.length&&<div className="community-public-grid">{items.slice(0,compact?3:30).map(item=><article key={item.id}>
   <span className="case-status">{t(labels[item.verification_status]||'Pending verification')}</span><h3>{item.category}</h3><small>{t('Department status')}: {t(item.status.replaceAll('_',' '))}</small><p>{item.department}</p>{item.area&&<p>{item.area}</p>}
   {!!item.photos?.length&&<div className="community-evidence-gallery">{item.photos.map((photo,i)=><figure key={i}><img src={photo.data_url} alt={photo.phase==='before'?'Before improvement':photo.phase==='after'?'After improvement':'Approved grievance evidence'} loading="lazy"/><figcaption>{photo.phase==='before'?'Before':photo.phase==='after'?'After':'Approved photo'}</figcaption></figure>)}</div>}
   <small>{item.support_count} supporters · {item.reported_at?new Date(item.reported_at).toLocaleDateString(lang):'Recently reported'} · Privacy-protected public summary</small>
  </article>)}</div>}
  {compact&&<Link className="guide-link" href="/community">Explore the community <span aria-hidden="true">→</span></Link>}
  {activities.length>0&&<section className="community-activities-public"><h2>{t('Help My Locality')}</h2><p>Activities published by authorized government departments.</p><div className="community-public-grid">{activities.slice(0,compact?2:30).map(activity=><article key={activity.id}><span className="case-status">{activity.status==='completed'?'Completed activity':'Government activity'}</span><h3>{activity.title}</h3><p>{activity.activity_type.replaceAll('_',' ')} · {activity.locality}</p><p>{activity.description}</p><small>{new Date(activity.starts_at).toLocaleString(lang)} · {activity.volunteers} volunteers</small>{activity.completion_summary&&<p>{activity.completion_summary}</p>}</article>)}</div></section>}
  {!compact&&<div className="community-public-note"><p>Verification labels reflect authorized review. Photos are shown only with separate citizen consent and reviewer approval. Public summaries are not official grievance records.</p><Link className="primary-link" href="/citizen">Sign in to support an issue or report a different problem</Link></div>}
 </section>;
}
