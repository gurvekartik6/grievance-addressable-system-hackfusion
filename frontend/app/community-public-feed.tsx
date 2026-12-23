'use client';
import {useEffect,useState} from 'react';
import Link from 'next/link';

type PublicIncident={id:string;category:string;department:string;area:string|null;status:string;support_count:number;verification_status?:string;published_at?:string};
type FeedResponse={incidents:PublicIncident[];has_more:boolean};
type PublicActivity={id:string;title:string;description:string;activity_type:string;locality:string;starts_at:string;ends_at:string;status:string;completion_summary?:string|null;volunteers:number};

export default function CommunityPublicFeed({compact=false}:{compact?:boolean}){
 const [data,setData]=useState<FeedResponse|null>(null);
 const [activities,setActivities]=useState<PublicActivity[]>([]);
 const [error,setError]=useState(false);
 const [search,setSearch]=useState(''),[locality,setLocality]=useState('');
 const [loading,setLoading]=useState(true);
 useEffect(()=>{
  setLoading(true);setError(false);
  let active=true;
  const load=async()=>{
   try{
    const base=process.env.NEXT_PUBLIC_API_BASE||'http://localhost:8000/api/v1';
    const configured=new URL(base);
    if(configured.username||configured.password||configured.hash||configured.search)throw new Error('Invalid API base');
    const prefix=configured.pathname.replace(/\/$/,'');
    const url=new URL(base.replace(/\/$/,'')+'/community/public-incidents?offset=0');
    if(locality.trim())url.searchParams.set('locality',locality.trim());
    if(url.origin!==configured.origin||!url.pathname.startsWith(prefix+'/'))throw new Error('Invalid API path');
    if(url.protocol!=='https:'&&!(process.env.NODE_ENV!=='production'&&url.protocol==='http:'&&['localhost','127.0.0.1'].includes(url.hostname)))throw new Error('HTTPS required');
    const [response,activityResponse]=await Promise.all([
     fetch(url,{cache:'no-store',credentials:'omit',redirect:'error',headers:{Accept:'application/json'}}),
     fetch(new URL(base.replace(/\/$/,'')+'/community/activities?offset=0'),{cache:'no-store',credentials:'omit',redirect:'error',headers:{Accept:'application/json'}})
    ]);
    if(!response.ok||!activityResponse.ok)throw new Error('Feed unavailable');
    const result=await response.json() as FeedResponse;
    const activityResult=await activityResponse.json() as {activities:PublicActivity[]};
    if(active){setData(result);setActivities(activityResult.activities||[])}
   }catch{if(active)setError(true)}
   finally{if(active)setLoading(false)}
  };
  void load();
  return()=>{active=false};
 },[locality]);
 return <section className="public-community-feed" aria-labelledby="community-feed-heading">
  <div className="civic-section-heading">
   <h2 id="community-feed-heading">{compact?'Community updates':'JanSahayak Community'}</h2>
   <p>{compact?'Privacy-protected civic issues reviewed for public sharing.':'Explore reviewer-approved, privacy-protected civic issue summaries. Department submission and public sharing are separate.'}</p>
  </div>
  <form className="community-locality-filter" onSubmit={e=>{e.preventDefault();setLocality(search.trim())}}>
   <label>Explore another locality<input value={search} maxLength={100} onChange={e=>setSearch(e.target.value)} placeholder="Enter locality or ward"/></label>
   <button type="submit" disabled={loading}>{locality?'Update locality':'Search locality'}</button>
   {locality&&<button type="button" onClick={()=>{setSearch('');setLocality('')}}>Clear locality</button>}
  </form>
  {loading&&<p role="status">Loading community updates…</p>}
  {error&&<p role="status">Community updates are temporarily unavailable. Please try again later.</p>}
  {data&&data.incidents.length===0&&<p>No public community updates are available yet.</p>}
  {data&&data.incidents.length>0&&<div className="community-public-grid">
   {data.incidents.slice(0,compact?3:30).map(item=><article key={item.id}>
    <span className="case-status">Pending verification</span>
    <h3>{item.category}</h3><small>Department status: {item.status}</small>
    <p>{item.department}</p>
    {item.area&&<p>{item.area}</p>}
    <small>{item.support_count} supporters · Public summary · Personal details and exact location are hidden</small>
   </article>)}
  </div>}
  {compact&&<Link className="guide-link" href="/community">Explore the community <span aria-hidden="true">→</span></Link>}
  {activities.length>0&&<section className="community-activities-public"><h2>Help My Locality</h2><p>Activities published by authorized government departments.</p><div className="community-public-grid">{activities.slice(0,compact?2:30).map(activity=><article key={activity.id}><span className="case-status">{activity.status==='completed'?'Completed activity':'Government activity'}</span><h3>{activity.title}</h3><p>{activity.activity_type.replaceAll('_',' ')} · {activity.locality}</p><p>{activity.description}</p><small>{new Date(activity.starts_at).toLocaleString()} · {activity.volunteers} volunteers</small>{activity.completion_summary&&<p>{activity.completion_summary}</p>}</article>)}</div></section>}
  {!compact&&<div className="community-public-note"><p>Community summaries are not official grievance records. Verification labels do not replace authorized field or departmental review.</p><Link className="primary-link" href="/citizen">Sign in to support an issue or report a different problem</Link></div>}
 </section>;
}
