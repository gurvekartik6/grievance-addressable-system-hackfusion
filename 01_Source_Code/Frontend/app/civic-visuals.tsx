'use client';
import {useState} from 'react';
import {tr} from '../lib/i18n';
type Edge={source:string;target:string;count:number};
export function KnowledgeGraph({edges,lang}:{edges:Edge[];lang:string}){
 const [selected,S]=useState(''),[query,Q]=useState(''),[page,P]=useState(0);
 const nodes=[...new Set(edges.flatMap(e=>[e.source,e.target]))].sort();
 const matching=edges.filter(e=>(!selected||e.source===selected||e.target===selected)&&(e.source+' '+e.target).toLowerCase().includes(query.toLowerCase()));
 const visible=matching.slice(page*12,page*12+12);
 return <section><p>{tr(lang,'Synthetic historical relationships; not verified causation.')}</p><label>{tr(lang,'Select graph node')}<select aria-label={tr(lang,'Select graph node')} value={selected} onChange={e=>{S(e.target.value);P(0)}}><option value="">{tr(lang,'All nodes')}</option>{nodes.map(n=><option key={n} value={n}>{n}</option>)}</select></label><label>{tr(lang,'Filter graph')}<input type="search" value={query} onChange={e=>{Q(e.target.value);P(0)}}/></label><button disabled={page===0} onClick={()=>P(n=>n-1)}>{tr(lang,'Previous page')}</button><button disabled={(page+1)*12>=matching.length} onClick={()=>P(n=>n+1)}>{tr(lang,'Next page')}</button><div className="graph-edges">{visible.map((e,i)=><div key={i} className="graph-edge"><button onClick={()=>{S(e.source);P(0)}}>{e.source}</button><span>→ {e.count} →</span><button onClick={()=>{S(e.target);P(0)}}>{e.target}</button></div>)}</div><p>{tr(lang,'Showing relationships')}: {matching.length?Math.min(page*12+1,matching.length):0}–{Math.min((page+1)*12,matching.length)} / {matching.length}</p></section>
}
