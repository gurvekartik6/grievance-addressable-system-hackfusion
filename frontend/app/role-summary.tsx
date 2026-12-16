import {tr} from '../lib/i18n';
import {TaskIcon} from './workspace-navigation';
type Row={status:string};
export default function RoleSummary({lang,route,role,ready,cases,orders,reviewCount}:{lang:string;route:number;role:string|null;ready:boolean;cases:Row[];orders:Row[];reviewCount:number}){
 const t=(s:string)=>tr(lang,s);
 const data=route===1?[['queue','Loaded cases',cases.length],['reviews','Pending reviews',reviewCount],['lifecycle','Resolution proposed',cases.filter(c=>c.status==='resolution_proposed').length]] as const:role==='field'?[['queue','Loaded cases',cases.length],['execution','Loaded work orders',orders.length],['reviews','Completed work orders',orders.filter(o=>o.status==='completed').length]] as const:[['queue','Loaded cases',cases.length],['coordination','Assignment pending',cases.filter(c=>c.status==='assignment_pending').length],['execution','Loaded work orders',orders.length]] as const;
 return <section className="role-summary"><h2>{t(route===1?'Review and resolve grievances':role==='field'?'My assigned work':role==='supervisor'?'Department supervisor':'Manage department work')}</h2><p className="experience-caption">{t('Counts reflect loaded records, not all district cases.')}</p><div className="role-summary-grid">{data.map(([icon,label,count])=><article key={label}><span className="task-icon"><TaskIcon name={icon}/></span><small>{t(label)}</small><strong>{ready?count:'—'}</strong></article>)}</div></section>
}
