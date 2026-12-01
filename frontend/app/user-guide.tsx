'use client';
import {useId,useState} from 'react';
import Link from 'next/link';
import {guideCopy,guideLabels,guideRoles} from '../lib/guide';
export default function UserGuide({lang,role}:{lang:string;role?:number}){
 const [selected,Select]=useState(0),[step,Step]=useState(0);const id=useId();
 const index=role===undefined?selected:role;const current=guideRoles[index]||guideRoles[0];
 const t=(values:string[])=>guideCopy(lang,values);
 const currentStep=current.steps[step];
 const number=(n:number)=>new Intl.NumberFormat(lang==='en'?'en-IN':lang+'-IN').format(n);
 return <section className="user-guide" aria-labelledby={id+'-title'} lang={lang}>
 <h2 id={id+'-title'}>{t(guideLabels.guide)}</h2><p className="guide-intro">{t(guideLabels.intro)}</p>
 {role===undefined&&<div className="guide-roles" role="group" aria-label={t(guideLabels.guide)}>{guideRoles.map((item,i)=><button key={item.path} type="button" aria-pressed={index===i} onClick={()=>{Select(i);Step(0)}}>{t(item.title)}</button>)}</div>}
 <h3>{t(current.title)}</h3><div className="guide-progress"><span>{t(guideLabels.step)} {number(step+1)} / {number(current.steps.length)}</span><progress aria-label={t(guideLabels.step)} max={current.steps.length} value={step+1}/></div>
 <ol className="guide-timeline">{current.steps.map(([title],i)=><li key={i}><button type="button" aria-current={step===i?'step':undefined} onClick={()=>Step(i)}><span aria-hidden="true" className="guide-number">{number(i+1)}</span><span>{t(title)}</span></button></li>)}</ol>
 <div className="guide-detail" aria-live="polite" aria-atomic="true"><div key={index+':'+step} className="guide-animated"><h4>{t(currentStep[0])}</h4><p>{t(currentStep[1])}</p></div></div>
 <div className="guide-controls"><button type="button" disabled={step===0} onClick={()=>Step(s=>s-1)}>{t(guideLabels.previous)}</button><button type="button" disabled={step===current.steps.length-1} onClick={()=>Step(s=>s+1)}>{t(guideLabels.next)}</button></div>
 <details className="guide-all"><summary>{t(guideLabels.all)}</summary><ol>{current.steps.map(([title,body],i)=><li key={i}><strong>{t(title)}</strong><p>{t(body)}</p></li>)}</ol></details>
 <p className="guide-note">{t(guideLabels.note)}</p>
 {role===undefined&&<Link className="primary-link guide-open" href={'/'+current.path}>{t(guideLabels.open)}</Link>}
 </section>
}
