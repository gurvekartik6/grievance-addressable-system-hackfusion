'use client';
import {useMemo,useState} from 'react';
import {tr} from '../lib/i18n';
import type {Report} from '../lib/api';
import RealHotspotMap,{type GeographicPoint} from './real-hotspot-map';

// Public reference points inside talukas, not centroids or incident sites.
const points:Record<string,[number,number]>={ardhapur:[19.2075,77.3386],bhokar:[19.2418,77.5732],biloli:[18.7735,77.7225],degloor:[18.4189,77.4627],dharmabad:[18.9584,77.7442],hadgaon:[19.3061,77.6431],himayatnagar:[19.4677,77.8444],kandhar:[18.8242,77.1453],kinwat:[19.6067,78.201],loha:[19.0355,77.3538],mahur:[19.7483,78.0194],mudkhed:[19.2273,77.4633],mukhed:[18.6982,77.3787],naigaon:[18.9939,77.5001],nanded:[19.2101,77.2922],umri:[19.0543,77.6246]};
const key=(area:string)=>area.trim().toLowerCase().replace(/^deglur$/,'degloor').replace(/^umari$/,'umri').replace(/^mudhkehd$/,'mudkhed').replace(/^mudkhed$/,'mudkhed');
export default function HotspotMap({hotspots,lang,filtered=false}:{hotspots:Report['hotspots'];lang:string;filtered?:boolean}){
 const [category,C]=useState(''),[selected,S]=useState('');
 const categories=useMemo(()=>[...new Set(hotspots.map(h=>h.category))].sort(),[hotspots]);
 const areas=useMemo(()=>{const result=new Map<string,{name:string;count:number}>();for(const h of hotspots){if(category&&h.category!==category)continue;const k=key(h.area);const previous=result.get(k);result.set(k,{name:h.area,count:(previous?.count||0)+h.count})}return [...result.entries()].sort((a,b)=>b[1].count-a[1].count)},[hotspots,category]);
 const mapped:GeographicPoint[]=areas.flatMap(([k,a])=>{const p=points[k];return p?[{id:k,name:a.name,lat:p[0],lon:p[1],count:a.count,approximate:true,detail:'Historical aggregate across '+(category||'all categories')}]:[]});
 return <section className="hotspot-map"><h3>{tr(lang,'Geographic hotspot overview')}</h3>
 <p>{tr(lang,'Historical aggregate counts at approximate taluka reference points; not complaint locations.')}</p>
 {!filtered&&<label>{tr(lang,'Category')}<select value={category} onChange={e=>{C(e.target.value);S('')}}><option value="">{tr(lang,'All categories')}</option>{categories.map(c=><option key={c} value={c}>{tr(lang,c)}</option>)}</select></label>}
 <RealHotspotMap points={mapped} selectedId={selected} emptyLabel={tr(lang,'No mapped areas for this selection.')}/>
 <div className="hotspot-area-list">{areas.map(([k,a])=><button type="button" key={k} className="civic-outline" aria-pressed={selected===k} data-selected={selected===k?'true':'false'} onClick={()=>S(k)}>{a.name} · {a.count}{!points[k]?' · '+tr(lang,'Location unavailable'):''}</button>)}</div>
 {selected&&<ul>{hotspots.filter(h=>key(h.area)===selected&&(!category||h.category===category)).map(h=><li key={h.category}>{tr(lang,h.category)} · {h.count} · {h.start} – {h.end}
 {h.departments?.length?<p>{tr(lang,'Department')} · {h.departments.join(', ')}</p>:null}
 {h.recurring_categories?.length?<p>{tr(lang,'Recurring categories')} · {h.recurring_categories.join(', ')}</p>:null}
 {filtered&&<p>{tr(lang,'Past SLA')} · {h.late??'—'}</p>}</li>)}</ul>}
 <p><a href="https://gsda.maharashtra.gov.in/wp-content/uploads/2025/08/DWLR-NHP-351.pdf" target="_blank" rel="noreferrer">{tr(lang,'Public geographic reference')}</a></p></section>
}
