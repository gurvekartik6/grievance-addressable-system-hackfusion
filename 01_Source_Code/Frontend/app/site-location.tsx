'use client';
import {useEffect,useRef,useState} from 'react';
import {tr} from '../lib/i18n';
import styles from './site-location.module.css';

type Place={lat:string;lon:string;landmark:string};
type Point=[number,number];
const origin:Point=[19.153,77.305]; // Nanded, initial viewport only
const geocoder=process.env.NEXT_PUBLIC_PHOTON_URL||'https://photon.komoot.io';
const tiles=process.env.NEXT_PUBLIC_OSM_TILES||'https://tile.openstreetmap.org';
const round=(n:number)=>Number(n.toFixed(6));
function project([lat,lon]:Point,z:number):Point{
 const size=256*2**z;
 return [size*(lon+180)/360,size*(1-Math.asinh(Math.tan(lat*Math.PI/180))/Math.PI)/2];
}
function unproject(x:number,y:number,z:number):Point{
 const size=256*2**z;
 return [Math.max(-85,Math.min(85,Math.atan(Math.sinh(Math.PI*(1-2*y/size)))*180/Math.PI)),((x/size*360%360+360)%360)-180];
}
function readPlace(feature:any){
 const [lon,lat]=feature.geometry.coordinates,p=feature.properties;
 if(!Number.isFinite(lat)||!Number.isFinite(lon)||Math.abs(lat)>85||Math.abs(lon)>180)throw Error();
 const names=[p.name,p.street,p.district,p.city,p.county,p.state,p.postcode].filter(x=>typeof x==='string'&&x.trim());
 const label=Array.from(new Set(names)).join(', ').slice(0,100);
 if(!label)throw Error();
 return {point:[round(lat),round(lon)] as Point,label};
}

export function SiteLocation({lang,value,onChange}:{lang:string;value:Place;onChange:(p:Place)=>void}){
 const t=(key:string)=>tr(lang,key);
 const dialog=useRef<HTMLDialogElement>(null),revision=useRef(0),request=useRef<AbortController|null>(null);
 const [center,setCenter]=useState<Point>(origin),[zoom,setZoom]=useState(12),[open,setOpen]=useState(false);
 const [selected,select]=useState(false),[address,setAddress]=useState(''),[message,status]=useState(''),[failed,fail]=useState(false);
 const [query,setQuery]=useState(''),[results,setResults]=useState<ReturnType<typeof readPlace>[]>([]);
 const drag=useRef<{id:number;x:number;y:number;start:Point}|null>(null);
 const [x,y]=project(center,zoom);
 function cancel(){revision.current++;request.current?.abort()}
 useEffect(()=>()=>cancel(),[]);
 function reset(){cancel();setResults([]);status('');fail(false)}
 async function lookup(point:Point,q=''){
  reset();
  const token=revision.current, controller=new AbortController();
  request.current=controller;
  const timer=setTimeout(()=>controller.abort(),8000);
  status('Searching…');
  try{
   const params=new URLSearchParams({lat:String(round(point[0])),lon:String(round(point[1])),limit:q?'5':'1'});
   if(q)params.set('q',q);
   const response=await fetch(geocoder+(q?'/api?':'/reverse?')+params,{signal:controller.signal,credentials:'omit',referrerPolicy:'origin'});
   if(!response.ok)throw Error();
   const items=(await response.json()).features.slice(0,5).map(readPlace);
   if(!items.length)throw Error();
   if(token!==revision.current)return;
   if(q)setResults(items);
   else setAddress(items[0].label);
   status('');
  }catch{if(token===revision.current)status('No address found. Try again or enter a landmark.')}
  finally{clearTimeout(timer)}
 }
 function pin(p:Point,label=''){
  reset();
  const point:Point=[round(p[0]),round(p[1])];
  setCenter(point);select(true);setAddress(label);
  if(!label)void lookup(point);
 }
 function locate(){
  reset();const token=revision.current;
  const error=()=>{if(token===revision.current)status('Location unavailable. Search or tap the map.')};
  status('Locating…');
  try{navigator.geolocation.getCurrentPosition(({coords})=>{
   if(token!==revision.current)return;
   if(Math.abs(coords.latitude)>85)return error();
   setZoom(16);pin([coords.latitude,coords.longitude]);
  },error,{timeout:12000,enableHighAccuracy:true})}catch{error()}
 }
 function show(gps:boolean){
  reset();setOpen(true);setQuery('');setAddress(value.landmark);
  const has=!!(value.lat&&value.lon);
  select(has);setCenter(has?[+value.lat,+value.lon]:origin);setZoom(has?16:12);
  dialog.current?.showModal();
  if(gps)locate();
 }
 function finishDrag(e:React.PointerEvent<HTMLDivElement>){
  const d=drag.current;if(!d||d.id!==e.pointerId)return;
  drag.current=null;
  const box=e.currentTarget.getBoundingClientRect(),dx=e.clientX-d.x,dy=e.clientY-d.y;
  if(Math.hypot(dx,dy)<5)pin(unproject(d.start[0]+e.clientX-box.left-box.width/2,d.start[1]+e.clientY-box.top-box.height/2,zoom));
  else pin(unproject(d.start[0]-dx,d.start[1]-dy,zoom));
 }
 return <div className={styles.picker}>
  <small>{t('OpenStreetMap and Photon receive the map area and place searches. Use public places only.')}</small>
  <div className={styles.row}><button type="button" onClick={()=>show(true)}>{t('Use current location')}</button>
  <button type="button" className="civic-outline" onClick={()=>show(false)}>{t('Open map')}</button></div>
  <label>{t('Address or landmark')}<input maxLength={100} value={value.landmark} onChange={e=>onChange({...value,landmark:e.target.value})}/></label><small role="status">{value.lat&&value.lon?t('Map location selected')+': '+Number(value.lat).toFixed(5)+', '+Number(value.lon).toFixed(5):value.landmark.trim()?t('Landmark saved; select a map point for precise geographic placement.'):t('Choose a public place or pin on the map to add the grievance location.')}</small>
  <details><summary>{t('Approximate location')}{value.lat&&value.lon?' · '+value.lat+', '+value.lon:''}</summary>
  <div className="civic-access-coords">{(['lat','lon'] as const).map(k=><label key={k}>{t(k==='lat'?'Latitude':'Longitude')}<input type="number" step="any" min={k==='lat'?-90:-180} max={k==='lat'?90:180} value={value[k]} onChange={e=>onChange({...value,[k]:e.target.value})}/></label>)}</div></details>
  <dialog ref={dialog} className={styles.sheet} aria-label={t('Approximate location')} onClose={()=>{cancel();setOpen(false);drag.current=null}} onKeyDown={e=>{if(e.key==='Enter'&&e.target instanceof HTMLInputElement)e.preventDefault()}}>
  {open&&<>
   <div className={styles.row}><strong>{t('Approximate location')}</strong><button type="button" onClick={()=>dialog.current?.close()}>{t('Cancel')}</button></div>
   <div className={styles.row}><input type="search" aria-label={t('Search public places')} placeholder={t('Search public places')} value={query} maxLength={120} onChange={e=>{reset();setQuery(e.target.value)}} onKeyDown={e=>{if(e.key==='Enter'&&query.trim()&&!e.nativeEvent.isComposing)void lookup(center,query.trim())}}/>
   <button type="button" disabled={!query.trim()} onClick={()=>void lookup(center,query.trim())}>{t('Search')}</button></div>
   {results.map(({point,label},i)=><button type="button" className="civic-outline" key={i} onClick={()=>{pin(point,label);setZoom(16);setQuery('')}}>{label}</button>)}
   <small>{t('Tap or drag the map to position the pin.')}</small>
   <div className={styles.map} tabIndex={0} role="group" aria-label={t('Approximate location')}
    onKeyDown={e=>{
     const delta:Record<string,Point>={ArrowLeft:[-40,0],ArrowRight:[40,0],ArrowUp:[0,-40],ArrowDown:[0,40]};
     if(Object.prototype.hasOwnProperty.call(delta,e.key)){e.preventDefault();const [dx,dy]=delta[e.key];pin(unproject(x+dx,y+dy,zoom))}
    }}
    onPointerDown={e=>{if(!e.isPrimary)return;reset();e.currentTarget.setPointerCapture(e.pointerId);drag.current={id:e.pointerId,x:e.clientX,y:e.clientY,start:[x,y]}}}
    onPointerMove={e=>{const d=drag.current;if(d&&e.pointerId===d.id)setCenter(unproject(d.start[0]+d.x-e.clientX,d.start[1]+d.y-e.clientY,zoom))}}
    onPointerCancel={()=>{const d=drag.current;if(d)setCenter(unproject(...d.start,zoom));drag.current=null}} onPointerUp={finishDrag}>
    {Array.from({length:9},(_,i)=>{
     const a=Math.floor(x/256)+i%3-1,b=Math.floor(y/256)+Math.floor(i/3)-1,n=2**zoom;
     if(b<0||b>=n)return null;
     return <img key={zoom+'-'+a+'-'+b} alt="" draggable={false} referrerPolicy="origin" onError={()=>fail(true)} src={tiles+'/'+zoom+'/'+((a+n)%n)+'/'+b+'.png'} style={{left:'calc(50% + '+(a*256-x)+'px)',top:'calc(50% + '+(b*256-y)+'px)'}}/>
    })}
    {selected&&<span className={styles.pin}/>}
   </div>
   <div className={styles.row}><a href="https://www.openstreetmap.org/copyright" target="_blank" rel="noreferrer">© OpenStreetMap contributors</a>
   {[1,-1].map(d=><button type="button" key={d} disabled={zoom+d<3||zoom+d>17} onClick={()=>{fail(false);setZoom(zoom+d)}}>{d>0?'+':'−'}</button>)}</div>
   {failed&&<small role="alert">{t('Map unavailable. Check the landmark.')}</small>}
   <div role="status">{message&&t(message)}</div>
   <label>{t('Address or landmark')}<input maxLength={100} value={address} onChange={e=>{reset();setAddress(e.target.value)}}/></label>
   <button type="button" disabled={!selected||message==='Searching…'||message==='Locating…'} onClick={()=>{onChange({lat:center[0].toFixed(6),lon:center[1].toFixed(6),landmark:address});dialog.current?.close()}}>{t('Confirm location')}</button>
  </>}
  </dialog>
 </div>
}
