'use client';
import {tr} from '../lib/i18n';
const labels:Record<string,string>={team:'Officers',disputes:'Disputes',overview:'Overview',chat:'Report',tracking:'My complaints',register:'Register',profile:'Profile',notifications:'Notifications',guide:'User guide',queue:'My work',intelligence:'Intelligence',reviews:'Reviews',lifecycle:'Lifecycle',execution:'Execution',coordination:'Coordination',operations:'AI monitoring',devops:'System health',invitations:'Staff accounts',analytics:'Analytics',simulation:'Simulation',recovery:'Recovery',helpdesk:'Assisted registration',assistance:'Helpdesk consent',community:'Community incidents',communityPublication:'Community publication',siteEvidence:'Site evidence',jurisdiction:'Jurisdiction transfers'};
const descriptions:Record<string,string>={team:'Manage officer access',disputes:'Review citizen disputes',chat:'Describe your problem',tracking:'Follow your complaint',register:'Complete the form',profile:'Manage your details',notifications:'Read service updates',guide:'Step-by-step guidance',overview:'Your tasks at a glance',queue:'Open assigned cases',intelligence:'Review AI evidence',reviews:'Make authorized decisions',lifecycle:'Review case history',execution:'Manage work orders',coordination:'Coordinate officers and support',operations:'Monitor service health',devops:'Monitor infrastructure and releases',invitations:'Manage staff and departments',analytics:'Explore historical trends',simulation:'Explore planning scenarios',recovery:'Review failed events',helpdesk:'Prepare a citizen-owned draft',assistance:'Authorize help with registration',community:'Follow verified public issues',communityPublication:'Approve public incident summaries',siteEvidence:'Review location and photos',jurisdiction:'Correct departmental routing'};
const shapes:Record<string,string>={overview:'M3 3h7v7H3zM14 3h7v7h-7zM3 14h7v7H3zM14 14h7v7h-7z',chat:'M3 4h18v12H9l-6 5z',tracking:'M12 3v18M3 12h18M5 5l14 14M19 5L5 19',register:'M6 3h12v18H6zM9 8h6M9 12h6M9 16h4',profile:'M12 12a4 4 0 1 0 0-8 4 4 0 0 0 0 8ZM4 21v-2a8 8 0 0 1 16 0v2',notifications:'M5 17h14l-2-4V8a5 5 0 0 0-10 0v5zM10 21h4',guide:'M3 4h8v16H3zM13 4h8v16h-8z',queue:'M4 4h16v16H4zM7 8h10M7 12h10M7 16h7',intelligence:'M12 2v4M12 18v4M2 12h4M18 12h4M6 6l3 3M15 15l3 3M18 6l-3 3M9 15l-3 3M9 9h6v6H9z',reviews:'M5 3h14v18H5zM8 12l3 3 5-6',lifecycle:'M5 4h14M5 12h14M5 20h14M3 4h.1M3 12h.1M3 20h.1',execution:'M4 7h16v14H4zM9 7V3h6v4M4 12h16',coordination:'M4 4h6v6H4zM14 14h6v6h-6zM10 7h7v7',operations:'M3 12h4l3-7 4 14 3-7h4',devops:'M3 4h18v6H3zM3 14h18v6H3zM7 7h.1M7 17h.1M11 7h6M11 17h6',invitations:'M8 11a4 4 0 1 0 0-8 4 4 0 0 0 0 8ZM2 21v-3a6 6 0 0 1 12 0v3M18 8v8M14 12h8',analytics:'M3 3v18h18M7 17v-5M12 17V8M17 17V4',simulation:'M4 4h16v16H4zM8 16l4-8 4 8',recovery:'M4 11a8 8 0 1 1 2 6M4 4v7h7',helpdesk:'M3 5h18v12H9l-6 4zM7 9h10M7 13h6',assistance:'M12 3l8 3v6c0 5-4 8-8 10-4-2-8-5-8-10V6zM8 12l3 3 5-6',community:'M12 11a3 3 0 1 0 0-6 3 3 0 0 0 0 6ZM5 21v-3a7 7 0 0 1 14 0v3M3 12a3 3 0 0 1 3-3M21 12a3 3 0 0 0-3-3',communityPublication:'M4 4h16v16H4zM7 9h10M7 13h10M7 17h6',siteEvidence:'M12 22s7-6 7-12a7 7 0 0 0-14 0c0 6 7 12 7 12zM12 7a3 3 0 1 0 0 6 3 3 0 0 0 0-6',jurisdiction:'M3 7h16l-4-4M21 17H5l4 4'};
export function TaskIcon({name}:{name:string}){return <svg width="21" height="21" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.7" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true"><path d={shapes[name]||shapes.overview}/></svg>}
export function taskLabel(lang:string,key:string){return tr(lang,labels[key]||key)}
// Daily work comes first. Secondary tools remain available without filling the sidebar.
const primaryByRole=[
 ['chat','tracking','notifications'],
 ['queue','siteEvidence','notifications'],
 ['queue','team','notifications'],
 ['overview','invitations','notifications'],
];
const supportKeys=['notifications','profile','guide','overview'];
function sections(menus:string[],route:number){
 const primary=(route===4?menus.filter(k=>k!=='guide').slice(0,3):primaryByRole[route]||[]).filter(k=>menus.includes(k));
 const support=supportKeys.filter(k=>menus.includes(k)&&!primary.includes(k));
 const advanced=menus.filter(k=>!primary.includes(k)&&!support.includes(k));
 return {primary,support,advanced};
}
export function taskDescription(lang:string,key:string){return tr(lang,descriptions[key]||'Choose a task to get started.')}
export default function WorkspaceNavigation({lang,menus,view,busy,onChange,route}:{lang:string;menus:string[];view:string;busy:boolean;onChange:(key:string)=>void;route:number}){
 const {primary,support,advanced}=sections(menus,route);
 const label=(k:string)=>k==='queue'&&route===2?tr(lang,'Department inbox'):taskLabel(lang,k);
 const buttons=(keys:string[])=>keys.map(k=><button type="button" key={k} disabled={busy} aria-pressed={view===k} onClick={e=>{const menu=e.currentTarget.closest('details.m45-more') as HTMLDetailsElement|null;if(menu)menu.open=false;onChange(k)}}><TaskIcon name={k==='team'?'profile':k==='disputes'?'reviews':k}/><span>{label(k)}</span></button>);
 return <aside className="dashboard-sidebar service-navigation"><nav aria-label={tr(lang,'Workspace menu')}>
 <div className="service-nav-group m45-primary"><h2>{tr(lang,'Daily tasks')}</h2><div className="service-nav-items">{buttons(primary)}</div></div><details className="m45-more"><summary>{tr(lang,"More")}</summary><div className="service-nav-items">{buttons([...support,...advanced])}</div></details>
 {support.length>0&&<div className="service-nav-group m45-desktop"><h2>{tr(lang,'Account and help')}</h2><div className="service-nav-items">{buttons(support)}</div></div>}
 {advanced.length>0&&<details className="service-nav-group workspace-advanced m45-desktop" open={advanced.includes(view)||undefined}><summary>{tr(lang,'Advanced tools')}</summary><div className="service-nav-items">{buttons(advanced)}</div></details>}
 </nav></aside>
}
export function WorkspaceOverview({lang,menus,route,onChange}:{lang:string;menus:string[];route:number;onChange:(key:string)=>void}){
 const heading=['How can we help?','My assigned work','Manage department work','Manage the service'][route];
 const {primary}=sections(menus,route);
 return <section className="service-overview"><h2>{tr(lang,heading)}</h2><p>{tr(lang,'Choose a task to get started. Your access is determined by your account permissions.')}</p><div className="service-task-grid">{primary.map(m=><button type="button" key={m} onClick={()=>onChange(m)}><span className="task-icon"><TaskIcon name={m}/></span><strong>{taskLabel(lang,m)}</strong><small>{taskDescription(lang,m)}</small><span aria-hidden="true" className="task-arrow">→</span></button>)}</div></section>
}
