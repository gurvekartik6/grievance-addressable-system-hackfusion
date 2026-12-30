'use client';
import {useEffect,useState} from 'react';
type Profile={counts:{resolved_grievances:number|null;issues_supported:number|null;activities_joined:number|null;improvements_verified:number|null}};
export default function CommunityPublicProfile({id}:{id:string}){
 const [data,D]=useState<Profile|null>(null),[error,E]=useState(false),[loading,L]=useState(true),[attempt,A]=useState(0);
 useEffect(()=>{let active=true;L(true);E(false);(async()=>{try{
  const base=process.env.NEXT_PUBLIC_API_BASE||'http://localhost:8000/api/v1';
  const configured=new URL(base);
  if(configured.username||configured.password||configured.hash||configured.search)throw new Error();
  const url=new URL(base.replace(/\/$/,'')+'/community/profiles/'+encodeURIComponent(id));
  if(url.origin!==configured.origin||!(url.protocol==='https:'||(process.env.NODE_ENV!=='production'&&url.protocol==='http:'&&['localhost','127.0.0.1'].includes(url.hostname))))throw new Error();
  const response=await fetch(url,{cache:'no-store',credentials:'omit',redirect:'error'});
  if(!response.ok)throw new Error();const value=await response.json() as Profile;if(active)D(value);
 }catch{if(active)E(true)}finally{if(active)L(false)}})();return()=>{active=false}},[id,attempt]);
 return <main className="public-main experience-information"><h1>Civic contribution profile</h1>{loading&&<p role="status">Loading contribution profile…</p>}{error&&<div role="alert"><p>This profile is private or unavailable, or the service could not be reached.</p><button type="button" onClick={()=>A(value=>value+1)}>Try again</button></div>}{data&&<section className="community-public-grid">
  {Object.entries(data.counts).filter(([,v])=>v!==null).map(([key,value])=><article key={key}><strong>{String(value)}</strong><p>{key.replaceAll('_',' ')}</p></article>)}
 </section>}<p>Only contribution categories explicitly made public by the citizen are shown. No personal identity or grievance details are displayed.</p></main>;
}
