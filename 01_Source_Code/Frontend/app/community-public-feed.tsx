'use client';
import {useEffect,useMemo,useState} from 'react';
import Link from 'next/link';
import {tr} from '../lib/i18n';
import '../styles/community-feed.css';
type Photo={data_url:string;phase:'before'|'after'|'reported'};
type Incident={id:string;category:string;department:string;area:string|null;status:'open'|'in_progress'|'resolved';support_count:number;verification_status:string;published_at?:string;reported_at?:string;summary?:string;photos:Photo[];distance_km?:number};
type Activity={id:string;title:string;description:string;activity_type:string;locality:string;starts_at:string;ends_at:string;capacity:number|null;status:string;completion_summary?:string|null;volunteers:number;department_name:string};
type FeedPage={incidents:Incident[];has_more:boolean};type ActivityPage={activities:Activity[];has_more:boolean};
type Entry={kind:'grievance';id:string;date:number;item:Incident}|{kind:'activity';id:string;date:number;item:Activity};
const labels:Record<string,string>={pending:'Pending verification',reviewed:'Under human review',verified:'Field verified',needs_more_evidence:'More evidence requested',not_verified:'Not verified'};
const apiBase=()=>{const base=process.env.NEXT_PUBLIC_API_BASE||'http://localhost:8000/api/v1',configured=new URL(base);if(configured.username||configured.password||configured.hash||configured.search)throw Error('Invalid API configuration');if(configured.protocol!=='https:'&&!(process.env.NODE_ENV!=='production'&&configured.protocol==='http:'&&['localhost','127.0.0.1'].includes(configured.hostname)))throw Error('Invalid API configuration');return (base.endsWith('/')?base.slice(0,-1):base)};
async function fetchJson<T>(path:string,offset:number,filters?:{locality:string;sort:string;status:string;latitude?:number;longitude?:number;radiusKm?:number}):Promise<T>{const base=apiBase(),configured=new URL(base),url=new URL(base+path);url.searchParams.set('offset',String(offset));if(filters&&path==='/community/public-incidents'){if(filters.locality.trim().length>=2)url.searchParams.set('locality',filters.locality.trim());url.searchParams.set('sort',filters.sort);url.searchParams.set('status',filters.status);if(filters.latitude!==undefined&&filters.longitude!==undefined){url.searchParams.set('latitude',String(filters.latitude));url.searchParams.set('longitude',String(filters.longitude));url.searchParams.set('radius_km',String(filters.radiusKm||5));}}if(url.origin!==configured.origin||!url.pathname.startsWith((configured.pathname.endsWith('/')?configured.pathname.slice(0,-1):configured.pathname)+'/'))throw Error('Invalid feed URL');const response=await fetch(url,{cache:'no-store',credentials:'omit',redirect:'error'});if(!response.ok)throw Error('Community feed unavailable');return response.json()}
function dateLabel(value:string,lang:string){const date=new Date(value);return Number.isNaN(date.getTime())?'Schedule to be confirmed':date.toLocaleString(lang,{dateStyle:'medium',timeStyle:'short'})}
async function reverseGeocode(latitude:number,longitude:number,lang:string):Promise<{locality:string;display_name:string}>{
 const base=apiBase(),url=new URL(base+'/community/location/reverse-geocode'),configured=new URL(base);
 if(url.origin!==configured.origin||!url.pathname.startsWith((configured.pathname.endsWith('/')?configured.pathname.slice(0,-1):configured.pathname)+'/'))throw Error('Invalid location URL');
 const response=await fetch(url,{method:'POST',cache:'no-store',credentials:'omit',redirect:'error',headers:{'Content-Type':'application/json','Accept-Language':lang},body:JSON.stringify({latitude,longitude})});
 if(!response.ok)throw Error('Readable location could not be determined');
 const data=await response.json() as {locality?:string;display_name?:string};
 if(typeof data.locality!=='string'||!data.locality.trim())throw Error('No locality found for this location');
 return {locality:data.locality,display_name:typeof data.display_name==='string'?data.display_name:data.locality};
}
export default function CommunityPublicFeed({compact=false,lang='en'}:{compact?:boolean;lang?:string}){
 const t=(value:string)=>tr(lang,value);
 function handleUseMyLocation(){
  if(!navigator.geolocation){LocationMessage(t('Location is not supported by this browser. Enter your locality manually.'));return}
  Locating(true);LocationMessage('');
  navigator.geolocation.getCurrentPosition(position=>{
   void reverseGeocode(position.coords.latitude,position.coords.longitude,lang).then(result=>{
    Locality(result.locality);LocationLabel(result.display_name);Nearby({latitude:position.coords.latitude,longitude:position.coords.longitude});LocationMessage(t('Location found. Nearby grievances are filtered using your selected radius.'));
   }).catch(()=>LocationMessage(t('Your location was received, but its address could not be resolved. Please enter your locality manually.'))).finally(()=>Locating(false));
  },error=>{
   const message=error.code===error.PERMISSION_DENIED?'Location permission was denied. You can still enter a locality manually.':error.code===error.TIMEOUT?'Location request timed out. Please try again or enter a locality manually.':'Unable to determine your location. Please enter a locality manually.';
   LocationMessage(t(message));Locating(false);
  },{enableHighAccuracy:false,timeout:12000,maximumAge:300000});
 }
 const [items,Items]=useState<Incident[]>([]),[activities,Activities]=useState<Activity[]>([]);
 const [grievanceLoading,GrievanceLoading]=useState(true),[activityLoading,ActivityLoading]=useState(true),[grievanceError,GrievanceError]=useState(false),[activityError,ActivityError]=useState(false);
 const [grievanceMore,GrievanceMore]=useState(false),[activityMore,ActivityMore]=useState(false),[grievanceHasMore,GrievanceHasMore]=useState(false),[activityHasMore,ActivityHasMore]=useState(false);
 const [grievanceOffset,GrievanceOffset]=useState(30),[activityOffset,ActivityOffset]=useState(30),[moreLoading,MoreLoading]=useState(false);
 const [locality,Locality]=useState(''),[sort,Sort]=useState('recent'),[status,Status]=useState('all');
 const [nearby,Nearby]=useState<{latitude:number;longitude:number}|null>(null),[radiusKm,RadiusKm]=useState(5);
 const [locationLabel,LocationLabel]=useState(''),[locating,Locating]=useState(false),[locationMessage,LocationMessage]=useState('');
 useEffect(()=>{let active=true;GrievanceLoading(true);ActivityLoading(true);GrievanceError(false);ActivityError(false);Items([]);GrievanceOffset(30);
  void fetchJson<FeedPage>('/community/public-incidents',0,{locality,sort,status,latitude:nearby?.latitude,longitude:nearby?.longitude,radiusKm}).then(feed=>{if(active){Items(feed.incidents||[]);GrievanceHasMore(Boolean(feed.has_more))}}).catch(()=>{if(active)GrievanceError(true)}).finally(()=>{if(active)GrievanceLoading(false)});
  void fetchJson<ActivityPage>('/community/activities',0).then(feed=>{if(active){Activities(feed.activities||[]);ActivityHasMore(Boolean(feed.has_more))}}).catch(()=>{if(active)ActivityError(true)}).finally(()=>{if(active)ActivityLoading(false)});
  return()=>{active=false}},[locality,sort,status,nearby?.latitude,nearby?.longitude,radiusKm]);
 const entries=useMemo<Entry[]>(()=>[...items.map(item=>({kind:'grievance' as const,id:'grievance-'+item.id,date:Date.parse(item.published_at||item.reported_at||'')||0,item})),...activities.map(item=>({kind:'activity' as const,id:'activity-'+item.id,date:Date.parse(item.starts_at||'')||0,item}))].sort((a,b)=>b.date-a.date),[items,activities]);
 async function loadMore(kind:'grievance'|'activity'){if(moreLoading)return;MoreLoading(true);
  if(kind==='grievance'){GrievanceMore(false);try{const feed=await fetchJson<FeedPage>('/community/public-incidents',grievanceOffset,{locality,sort,status,latitude:nearby?.latitude,longitude:nearby?.longitude,radiusKm});Items(current=>Array.from(new Map([...current,...(feed.incidents||[])].map(item=>[item.id,item])).values()));GrievanceHasMore(Boolean(feed.has_more));GrievanceOffset(value=>value+30)}catch{GrievanceMore(true)}}
  else{ActivityMore(false);try{const feed=await fetchJson<ActivityPage>('/community/activities',activityOffset);Activities(current=>Array.from(new Map([...current,...(feed.activities||[])].map(item=>[item.id,item])).values()));ActivityHasMore(Boolean(feed.has_more));ActivityOffset(value=>value+30)}catch{ActivityMore(true)}}
  MoreLoading(false);
 }
 const visible=compact?entries.slice(0,3):entries,anyLoading=grievanceLoading||activityLoading,allFailed=grievanceError&&activityError;
 return <section className="public-community-feed" aria-labelledby="community-feed-heading">
  <div className="civic-section-heading"><h2 id="community-feed-heading">{t(compact?'Community updates':'JanSahayak Community')}</h2><p>{t('Public grievances and activities published by responsible departments.')}</p></div>
  {anyLoading&&<p role="status">{t('Loading community updates…')}</p>}
  {allFailed&&<p role="alert">{t('Community updates are temporarily unavailable. Please try again later.')}</p>}
  {grievanceError&&!activityError&&!activityLoading&&<p className="community-feed-notice" role="status">{t('Public grievances could not be loaded. Department activities are still shown below.')}</p>}
  {activityError&&!grievanceError&&!grievanceLoading&&<p className="community-feed-notice" role="status">{t('Department activities could not be loaded. Public grievances are still shown below.')}</p>}
  {!anyLoading&&!grievanceError&&!activityError&&!allFailed&&!entries.length&&<p role="status">{t('There are no public grievances or department activities to display yet.')}</p>}
  {!compact&&<div className="community-feed-filters" aria-label={t('Community feed filters')}>
   <label>{t('Nearby locality')}<input value={locality} maxLength={100} onChange={e=>{Locality(e.target.value);LocationLabel('');Nearby(null)}} placeholder={t('Enter locality or ward')}/></label>
   <button type="button" className="community-location-button" onClick={handleUseMyLocation} disabled={locating}>{locating?t('Finding your location…'):t('Use my location')}</button>
   {locationLabel&&<p className="community-location-result" role="status">{t('Detected address')}: {locationLabel} <small>{t('OpenStreetMap')}</small></p>}
   {locationMessage&&<p className="community-location-message" role="status">{locationMessage}</p>}
   {nearby&&<><label>{t('Search radius')}<select value={String(radiusKm)} onChange={e=>RadiusKm(Number(e.target.value))}><option value="1">1 km</option><option value="3">3 km</option><option value="5">5 km</option><option value="10">10 km</option><option value="25">25 km</option><option value="50">50 km</option></select></label><button type="button" className="community-location-button" onClick={()=>{Nearby(null);LocationLabel('');LocationMessage(t('Nearby location filter cleared.'))}}>{t('Clear nearby filter')}</button></>}
   <label>{t('Sort by')}<select value={sort} onChange={e=>Sort(e.target.value)}><option value="recent">{t('Recently reported')}</option><option value="supported">{t('Most supported')}</option></select></label>
   <label>{t('Issue status')}<select value={status} onChange={e=>Status(e.target.value)}><option value="all">{t('All issues')}</option><option value="resolved">{t('Resolved')}</option></select></label>
  </div>}\n  {!!visible.length&&<div className="community-post-list">{visible.map(entry=>entry.kind==='grievance'?<article className="community-post community-grievance-post" key={entry.id}>
   <header className="community-post-header"><span className="community-post-avatar" aria-hidden="true">JS</span><div className="community-post-byline"><strong>{entry.item.department}</strong><small>{entry.item.area||t('Public locality')} · {entry.item.reported_at?dateLabel(entry.item.reported_at,lang):t('Recently reported')}</small></div><span className="community-post-type">{t('Public grievance')}</span></header>
   <div className="community-post-meta"><span className="case-status">{t(labels[entry.item.verification_status]||'Pending verification')}</span><span className="community-post-status">{t(entry.item.status.replaceAll('_',' '))}</span></div>
   {!!entry.item.photos?.length&&<div className="community-post-media">{entry.item.photos.map((photo,i)=><figure key={i}><img src={photo.data_url} alt={t(photo.phase==='before'?'Before improvement':photo.phase==='after'?'After improvement':'Department-approved grievance photo')} loading="lazy"/>{entry.item.photos.length>1&&<figcaption>{t(photo.phase==='before'?'Before':photo.phase==='after'?'After':'Reported photo')}</figcaption>}</figure>)}</div>}
   <div className="community-post-content"><h3>{t(entry.item.category)}</h3><p>{entry.item.summary||t('A public civic issue has been reported in this locality. The department-approved summary protects personal and complaint details.')}</p></div>
   <footer className="community-post-footer"><span><strong>{entry.item.support_count}</strong> {t('supporters')}</span>{typeof entry.item.distance_km==='number'&&<span>{entry.item.distance_km.toFixed(1)} km {t('away')}</span>}<span>{t('Department status')}: {t(entry.item.status.replaceAll('_',' '))}</span></footer>
  </article>:<article className="community-post community-activity-post" key={entry.id}>
   <header className="community-post-header"><span className="community-post-avatar community-activity-avatar" aria-hidden="true">↗</span><div className="community-post-byline"><strong>{entry.item.department_name}</strong><small>{entry.item.locality||t('Locality to be confirmed')} · {t('Department update')}</small></div><span className="community-post-type community-activity-type">{t('Community activity')}</span></header>
   <div className="community-post-content"><div className="community-activity-heading"><h3>{entry.item.title}</h3><span className={entry.item.status==='completed'?'community-activity-status is-completed':'community-activity-status'}>{t(entry.item.status==='completed'?'Completed':'Upcoming / ongoing')}</span></div><p>{entry.item.description}</p>
    <div className="community-activity-details"><span><strong>{t('Activity')}</strong>{t(entry.item.activity_type.replaceAll('_',' '))}</span><span><strong>{t('Starts')}</strong>{dateLabel(entry.item.starts_at,lang)}</span><span><strong>{t('Ends')}</strong>{dateLabel(entry.item.ends_at,lang)}</span><span><strong>{t('Volunteers')}</strong>{entry.item.volunteers}{entry.item.capacity?' / '+entry.item.capacity:''}</span></div>
    {entry.item.completion_summary&&<div className="community-activity-completion"><strong>{t('Department completion update')}</strong><p>{entry.item.completion_summary}</p></div>}
   </div>
  </article>)}</div>}
  {!compact&&!grievanceLoading&&!grievanceError&&grievanceHasMore&&<button type="button" className="community-load-more" disabled={moreLoading} onClick={()=>void loadMore('grievance')}>{moreLoading?t('Loading…'):t('Load more grievances')}</button>}
  {!compact&&!activityLoading&&!activityError&&activityHasMore&&<button type="button" className="community-load-more community-load-more-activities" disabled={moreLoading} onClick={()=>void loadMore('activity')}>{moreLoading?t('Loading…'):t('Load more activities')}</button>}
  {grievanceMore&&<p role="alert">{t('More grievances could not be loaded. Please try again.')}</p>}{activityMore&&<p role="alert">{t('More activities could not be loaded. Please try again.')}</p>}
  {!compact&&<div className="community-public-note"><p>{t('Only citizen-consented, department-approved public summaries are shown. Photos appear only when the citizen separately consented and a reviewer approved the photo. Private grievance details are never displayed. Department activities shown here are published by authorized departments.')}</p><Link className="primary-link" href="/citizen">{t('Sign in to support an issue or report a different problem')}</Link></div>}
  {compact&&<Link className="guide-link" href="/community">{t('Explore the community')} <span aria-hidden="true">→</span></Link>}
  
 </section>;
}
