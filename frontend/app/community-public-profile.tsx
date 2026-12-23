'use client';
import {useEffect,useState} from 'react';
type Profile={counts:{resolved_grievances:number|null;issues_supported:number|null;activities_joined:number|null;improvements_verified:number|null}};
export default function CommunityPublicProfile({id}:{id:string}){
 const [data,D]=useState<Profile|null>(null),[error,E]=useState(false);
 useEffect(()=>{let active=true;(async()=>{try{
  const base=process.env.NEXT_PUBLIC_API_BASE||'http://localhost:8000/api/v1';
  const configured=new URL(base);
  if(configured.username||configured.password||configured.hash||configured.search)throw new Error();
  const url=new URL(base.replace(/\/$/,'')+'/community/profiles/'+encodeURIComponent(id));
  if(url.origin!==configured.origin||!(url.protocol==='https:'||(process.env.NODE_ENV!=='production'&&url.protocol==='http:'&&['localhost','127.0.0.1'].includes(url.hostname))))throw new Error();
  const response=await fetch(url,{cache:'no-store',credentials:'omit',redirect:'error'});
  if(!response.ok)throw new Error();const value=await response.json() as Profile;if(active)D(value);
 }catch{if(active)E(true)}})();return()=>{active=false}},[id]);
 return <main className="public-main experience-information"><h1>Civic contribution profile</h1>{error&&<p>This profile is private or unavailable.</p>}{data&&<section className="community-public-grid">
  {Object.entries(data.counts).filter(([,v])=>v!==null).map(([key,value])=><article key={key}><strong>{String(value)}</strong><p>{key.replaceAll('_',' ')}</p></article>)}
 </section>}<p>Only contribution categories explicitly made public by the citizen are shown. No personal identity or grievance details are displayed.</p></main>;
}
