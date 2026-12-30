'use client';
import dynamic from 'next/dynamic';
import {useEffect, useState} from 'react';
import {tr} from '../lib/i18n';
import {ApiError, errorMessage, request} from '../lib/api';
import {Feedback} from './feedback';
const HotspotMap=dynamic(()=>import('./hotspot-map'),{loading:()=> <div className="civic-skeleton" aria-busy="true"><span/><span/></div>});

type Props = {lang:string; token:string; logout:()=>void};
type Historical = {
  hotspots: React.ComponentProps<typeof HotspotMap>['hotspots'];
  departments:string[]; categories:[string,string][]; statuses:string[];
  sample:number|null; dated_resolutions:number|null; median_days:number|null;
  late:number|null; feedback:Record<string,number|null>;
};
type Recent = {
  start:string; end:string; confirmed:number|null; disputed:number|null; reopened:number|null;
  eligible_reports?:number|null; matched_reports?:number|null;
  operational_total?:number; unmapped_department_total?:number;
  department_totals?:{id:string;department:string;count:number}[];
  category_trends?:{id?:string;category:string;department?:string|null;count:number;recent_count:number|null}[];
  warnings:{area:string; category:string; count:number; weekly_average:number|null}[];
};

function useInsights<T extends Recent|Historical>({token, logout}:Props, path:string){
  const [data,setData]=useState<T|null>(null);
  const [error,setError]=useState('');
  const [revision,refresh]=useState(0);
  useEffect(()=>{
    let active=true;
    setData(null);
    setError('');
    request<T>(token,'/admin/civic-intelligence/'+path).then(result=>{
      if(!result || typeof result!=='object' ||
         (path==='early-warning'
           ? !('warnings' in result && Array.isArray(result.warnings) && result.start && result.end)
           : !('hotspots' in result && Array.isArray(result.hotspots) && Array.isArray(result.categories)
              && Array.isArray(result.departments) && Array.isArray(result.statuses) && result.feedback))){
        throw new ApiError(502);
      }
      if(active)setData(result);
    }).catch(reason=>{
      if(!active)return;
      if(reason instanceof ApiError&&reason.status===401)logout();
      setError(errorMessage(reason));
    });
    return ()=>{active=false};
  },[token,path,revision]);
  return {data,error,retry:()=>refresh(v=>v+1)};
}

function Metrics({items,lang}:{items:Record<string,number|null>;lang:string}) {
  return <div className="metric-grid">{Object.entries(items).map(([key,n])=>
    <article key={key}><strong>{n?.toLocaleString(lang)??'—'}</strong><span>{tr(lang,key)}</span></article>
  )}</div>;
}

export function EarlyWarning(props:Props) {
  const {lang}=props;
  const {data,error,retry}=useInsights<Recent>(props,'early-warning');
  return <section className="district-insights">
    <div className="insight-heading"><h3>{tr(lang,'District early warnings')}</h3>
      <button type="button" className="civic-outline" disabled={!data&&!error} onClick={retry}>{tr(lang,'Refresh')}</button></div>
    <Feedback busy={!data&&!error} message={error} error lang={lang}/>
    {data&&<>
      <p>{tr(lang,'Last 7 days compared with the previous 4 weeks. Only matched areas are counted.')}</p>
      {data.eligible_reports!==undefined&&<Metrics lang={lang} items={{'Eligible operational reports':data.eligible_reports,'Geographically matched reports':data.matched_reports??null}}/>}
      {data.operational_total!==undefined&&<Metrics lang={lang} items={{'Total registered complaints (all time)':data.operational_total,'Without category-master department':data.unmapped_department_total??null}}/>}
      <h3>{tr(lang,'All complaint categories')}</h3>
      <p>{tr(lang,'All-time category totals and last seven days. These are not confirmed incidents.')}</p>
      {data.category_trends===undefined?<p>{tr(lang,'Trend data unavailable.')}</p>:data.category_trends.length===0?<p>{tr(lang,'No category records available.')}</p>:<div className="category-trend-grid">
        {data.category_trends.map(item=><article className="category-trend-card" key={item.id??item.category}>
          <div className="category-trend-title">
            <strong>{tr(lang,item.category)}</strong>
            <span>{item.department?tr(lang,item.department):tr(lang,'Department unavailable')}</span>
          </div>
          <dl className="category-trend-stats">
            <div><dt>{tr(lang,'All-time reports')}</dt><dd>{item.count.toLocaleString(lang)}</dd></div>
            <div><dt>{tr(lang,'Reports in last 7 days')}</dt><dd>{item.recent_count?.toLocaleString(lang)??'—'}</dd></div>
          </dl>
          <progress value={item.count} max={Math.max(1,...(data.category_trends??[]).map(row=>row.count))} aria-label={tr(lang,item.category)+' · '+item.count+' '+tr(lang,'All-time reports')}/>
        </article>)}
      </div>}
      <h3>{tr(lang,'All department complaint totals')}</h3>
      <p>{tr(lang,'All-time totals by current category-master department.')}</p>
      {data.department_totals?<Metrics lang={lang} items={Object.fromEntries(data.department_totals.map(item=>[item.department,item.count]))}/>:<p>{tr(lang,'Department totals unavailable.')}</p>}
      <h3>{tr(lang,'High-confidence incident warnings')}</h3>
      {data.warnings.length===0?<p className="decision-note">{tr(lang,'No qualifying spikes. Review recurring categories and geographic coverage above.')}</p>:
        data.warnings.map(w=><article key={w.area+'-'+w.category} className="decision-note">
          <strong>{w.area} · {w.category}</strong>
          <p>{tr(lang,'Reports')} · {w.count} / {tr(lang,'Weekly average')} · {w.weekly_average??'—'}</p>
          <p>{tr(lang,'Compare maintenance records with repeat reports')}</p>
        </article>)}
      <h3>{tr(lang,'Resolution follow-up')}</h3>
      <p>{tr(lang,data.operational_total!==undefined?'All-time operational complaints':'35-day eligible complaints')}</p>
      <Metrics lang={lang} items={{'Citizen-confirmed closures':data.confirmed,'Cases with disputes':data.disputed,'Currently reopened':data.reopened}}/>
      <small>{tr(lang,'Zero means no matching records. A dash means unavailable.')}</small>
    </>}
  </section>;
}

export function OverviewHotspots(props:Props){
  const {lang}=props;
  const {data,error,retry}=useInsights<Historical>(props,'explore');
  return <>
    <div className="district-panel-heading district-hotspot-heading">
      <p>{tr(lang,'Historical geographic summary')}</p>
      <button type="button" className="civic-outline" disabled={!data&&!error} onClick={retry}>{tr(lang,'Refresh')}</button>
    </div>
    <Feedback busy={!data&&!error} error message={error} lang={lang}/>
    {data&&data.hotspots.length>0&&<HotspotMap key="district-overview-hotspots" lang={lang} hotspots={data.hotspots}/>}
    {data&&!data.hotspots.length&&<p className="district-empty">{tr(lang,'No qualifying historical hotspot groups.')}</p>}
  </>;
}

export function HistoryExplorer(props:Props){
  const {lang}=props;
  const [query,setQuery]=useState('');
  const {data,error,retry}=useInsights<Historical>(props,'explore'+query);
  const [options,setOptions]=useState<Pick<Historical,'departments'|'categories'|'statuses'>|null>(null);
  useEffect(()=>{if(data)setOptions(data)},[data]);
  return <section className="district-insights">
    <h3>{tr(lang,'Historical trends')}</h3>
    <form className="insight-filters" onSubmit={event=>{
      event.preventDefault();
      const params=new URLSearchParams();
      new FormData(event.currentTarget).forEach((value,key)=>{if(value)params.set(key,String(value))});
      const next=params.size?'?'+params.toString():'';
      if(next===query)retry();else setQuery(next);
    }}>
      <label>{tr(lang,'From date')}<input type="date" name="start"/></label>
      <label>{tr(lang,'To date')}<input type="date" name="end"/></label>
      <label>{tr(lang,'Department')}<select name="department"><option value="">{tr(lang,'All departments')}</option>
        {options?.departments.map(d=><option key={d}>{d}</option>)}</select></label>
      <label>{tr(lang,'Category')}<select name="category"><option value="">{tr(lang,'All categories')}</option>
        {options?.categories.map(([id,name])=><option value={id} key={id}>{tr(lang,name)}</option>)}</select></label>
      <label>{tr(lang,'Status')}<select name="status"><option value="">{tr(lang,'All statuses')}</option>
        {options?.statuses.map(s=><option value={s} key={s}>{tr(lang,s)}</option>)}</select></label>
      <button disabled={!data&&!error}>{tr(lang,'Apply filters')}</button>
      <button className="civic-outline" type="reset" onClick={()=>query?setQuery(''):retry()}>{tr(lang,'Reset filters')}</button>
    </form>
    <Feedback busy={!data&&!error} error message={error} lang={lang}/>
    {data&&<>
      <Metrics lang={lang} items={{Reports:data.sample,'Dated resolutions':data.dated_resolutions,'Median days':data.median_days,'Past SLA':data.late}}/>
      <h4>{tr(lang,'Citizen feedback')}</h4>
      <Metrics lang={lang} items={data.feedback}/>
      <p>{tr(lang,'— means fewer than five observations.')}</p>
      <HotspotMap key={query} lang={lang} hotspots={data.hotspots} filtered/>
    </>}
  </section>;
}
