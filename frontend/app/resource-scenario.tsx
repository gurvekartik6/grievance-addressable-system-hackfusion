'use client';
import {useState} from 'react';
import {tr} from '../lib/i18n';
import {SimulationResult} from './civic-visuals';
import {useWorkspaceController} from './workspace-shared';

const inputs = [
  ['queue','Queue',120,0],['staff','Staff',5,1],['jobs_per_staff_day','Jobs per staff day',6,1],
  ['arrivals_per_day','Arrivals per day',20,0],['sla_days','SLA days',7,1],
  ['staff_change','Staff change',0,-100000],['extra_arrivals','Additional daily reports',0,0],
  ['revised_sla_days','Revised SLA days','',1],
] as const;
type Props = {controller:ReturnType<typeof useWorkspaceController>;lang:string};
export default function ResourceScenario({controller,lang}:Props) {
  const {api,run,busy}=controller;
  const [result,setResult]=useState<unknown>(null);
  return <>
    <p>{tr(lang,'Use a negative staff change to move staff out. During an outage only added staff can work.')}</p>
    <form onChange={()=>setResult(null)} onSubmit={event=>{
      event.preventDefault();
      const form=new FormData(event.currentTarget);
      const numbers=Object.fromEntries(inputs.map(([k])=>[k,form.get(k)===''?null:Number(form.get(k))]));
      const body={...numbers,department_unavailable:form.has('outage'),snapshot:new Date().toISOString()};
      setResult(null);
      void run(async()=>setResult(await api('/admin/civic-intelligence/simulate','POST',body)));
    }}>
      <fieldset className="insight-filters" disabled={busy}>
        {inputs.map(([name,label,value,min])=><label key={name}>{tr(lang,label)}
          <input type="number" required={value!==''} min={min} max={100000} defaultValue={value} name={name}/>
        </label>)}
        <label><input name="outage" type="checkbox"/>{tr(lang,'Department unavailable')}</label>
        <button>{tr(lang,'Run scenario')}</button>
      </fieldset>
    </form>
    {result!==null&&<SimulationResult value={result} lang={lang}/>}
  </>;
}
