'use client';

import {useEffect,useMemo,useRef,useState} from 'react';

declare global { interface Window { L?: any } }

export type GeographicPoint = {
  id:string; name:string; lat:number; lon:number; count:number;
  detail?:string; approximate?:boolean;
};

let leafletPromise:Promise<any>|null=null;
function loadLeaflet():Promise<any>{
  if(typeof window==='undefined')return Promise.reject(new Error('Map is only available in the browser'));
  if(window.L)return Promise.resolve(window.L);
  if(!leafletPromise){
    leafletPromise=new Promise((resolve,reject)=>{
      const existing=document.querySelector<HTMLScriptElement>('script[data-leaflet="true"]');
      const finish=()=>window.L?resolve(window.L):reject(new Error('Map library did not initialise'));
      if(existing){existing.addEventListener('load',finish,{once:true});existing.addEventListener('error',()=>reject(new Error('Map library failed to load')),{once:true});return;}
      if(!document.querySelector('link[data-leaflet-css="true"]')){
        const link=document.createElement('link');link.rel='stylesheet';link.href='https://unpkg.com/leaflet@1.9.4/dist/leaflet.css';link.dataset.leafletCss='true';document.head.appendChild(link);
      }
      const script=document.createElement('script');script.src='https://unpkg.com/leaflet@1.9.4/dist/leaflet.js';script.async=true;script.dataset.leaflet='true';
      script.onload=finish;script.onerror=()=>reject(new Error('Map library failed to load'));document.head.appendChild(script);
    });
  }
  return leafletPromise;
}

export default function RealHotspotMap({points,selectedId,emptyLabel='No publishable geographic data yet.',className=''}:{
  points:GeographicPoint[];selectedId?:string;emptyLabel?:string;className?:string;
}){
  const node=useRef<HTMLDivElement|null>(null);
  const map=useRef<any>(null);
  const layer=useRef<any>(null);
  const [error,setError]=useState('');
  const valid=useMemo(()=>points.filter(p=>Number.isFinite(p.lat)&&Number.isFinite(p.lon)&&p.lat>=-90&&p.lat<=90&&p.lon>=-180&&p.lon<=180&&p.count>0),[points]);
  useEffect(()=>{
    let cancelled=false;
    loadLeaflet().then(L=>{
      if(cancelled||!node.current)return;
      if(!map.current){
        map.current=L.map(node.current,{scrollWheelZoom:false}).setView([19.15,77.35],9);
        L.tileLayer('https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png',{
          maxZoom:19,attribution:'&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors'
        }).addTo(map.current);
        layer.current=L.layerGroup().addTo(map.current);
      }
      layer.current.clearLayers();
      const maximum=Math.max(1,...valid.map(p=>p.count));
      let selectedMarker:any=null;
      valid.forEach(p=>{
        const intensity=p.count/maximum;
        const marker=L.circleMarker([p.lat,p.lon],{
          radius:Math.max(8,Math.min(25,8+17*Math.sqrt(intensity))),
          color:p.id===selectedId?'#102a22':'#ffffff',weight:p.id===selectedId?5:2,fillColor:p.id===selectedId?'#2563eb':intensity>.66?'#b42318':intensity>.33?'#d97706':'#08796d',
          fillOpacity:p.id===selectedId?1:.78
        }).addTo(layer.current);
        const popup=document.createElement('div');popup.className='geo-map-popup';
        const heading=document.createElement('strong');heading.textContent=p.name;popup.appendChild(heading);
        const count=document.createElement('p');count.textContent=p.count.toLocaleString()+' reports';popup.appendChild(count);
        if(p.detail){const detail=document.createElement('p');detail.textContent=p.detail;popup.appendChild(detail);}
        if(p.approximate){const note=document.createElement('small');note.textContent='Approximate public area reference — not an incident address.';popup.appendChild(note);}
        marker.bindPopup(popup);\n        if(p.id===selectedId){marker.openPopup();map.current.setView([p.lat,p.lon],Math.max(map.current.getZoom(),12),{animate:true});}
      });
      if(selectedMarker){const point=valid.find(p=>p.id===selectedId)!;map.current.setView([point.lat,point.lon],Math.max(map.current.getZoom(),12),{animate:true});selectedMarker.openPopup();}
      else if(valid.length===1)map.current.setView([valid[0].lat,valid[0].lon],11);
      else if(valid.length>1)map.current.fitBounds(L.latLngBounds(valid.map(p=>[p.lat,p.lon])),{padding:[28,28],maxZoom:11});
      else map.current.setView([19.15,77.35],9);
      window.setTimeout(()=>map.current?.invalidateSize(),80);
      setError('');
    }).catch(()=>{if(!cancelled)setError('The map tiles could not be loaded. Use the location list below or open OpenStreetMap.');});
    return()=>{cancelled=true;};
  },[valid,selectedId]);
  return <div className={'geo-map-wrap '+className}>
    <div ref={node} className="geo-map-canvas" role="region" aria-label="Interactive OpenStreetMap showing geographic grievance hotspots"/>
    {error&&<p className="geo-map-error" role="status">{error}</p>}
    {!valid.length&&<p className="geo-map-empty">{emptyLabel}</p>}
    <div className="geo-map-attribution-note">Map data &copy; OpenStreetMap contributors. Marker sizes represent aggregate report counts, not exact incident positions.</div>
  </div>;
}
