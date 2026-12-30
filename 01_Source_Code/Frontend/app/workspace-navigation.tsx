'use client';
import {useState} from 'react';
import {tr} from '../lib/i18n';

const labels:Record<string,string>={team:'Officers',disputes:'Disputes',overview:'Overview',chat:'Report a problem',tracking:'My complaints',register:'Register complaint',profile:'Profile',notifications:'Notifications',guide:'User guide',queue:'My work',reviews:'Reviews',lifecycle:'Lifecycle',execution:'Execution',coordination:'Coordination',invitations:'Department Management',analytics:'Analytics',policy:'Policy management',helpdesk:'Assisted registration',assistance:'Helpdesk consent',community:'Community',communityActivities:'Community activities',siteEvidence:'Site evidence',jurisdiction:'Jurisdiction transfers'};
const descriptions:Record<string,string>={team:'Manage officer access',disputes:'Review citizen disputes',overview:'Your tasks at a glance',chat:'Tell us what happened and get guided help',tracking:'Check status, updates and decisions',register:'Submit a complaint using the form',profile:'Manage your details',notifications:'Read service updates',guide:'Step-by-step guidance',queue:'Open assigned cases',reviews:'Make authorized decisions',lifecycle:'Review case history',execution:'Manage work orders',coordination:'Coordinate officers and support',invitations:'Manage departments, department policies, staff accounts and invitations',analytics:'Explore historical trends',policy:'Import and activate grievance policy releases',helpdesk:'Prepare a citizen-owned draft',assistance:'Authorize help with registration',community:'Discover and support public issues and local activities',communityActivities:'Publish government-led locality activities',siteEvidence:'Share public location and photo evidence',jurisdiction:'Correct departmental routing'};
const paths:Record<string,string>={team:'M16 21v-2a4 4 0 0 0-4-4H8a4 4 0 0 0-4 4v2M10 11a4 4 0 1 0 0-8 4 4 0 0 0 0 8ZM20 8v6M23 11h-6',disputes:'M4 4h16v13H8l-4 3zM8 8h8M8 12h5',overview:'M3 3h7v7H3zM14 3h7v7h-7zM3 14h7v7H3zM14 14h7v7h-7z',chat:'M3 4h18v12H9l-6 5z',tracking:'M12 3v18M3 12h18',register:'M6 3h12v18H6zM9 8h6M9 12h6',profile:'M12 12a4 4 0 1 0 0-8 4 4 0 0 0 0 8ZM4 21v-2a8 8 0 0 1 16 0v2',notifications:'M5 17h14l-2-4V8a5 5 0 0 0-10 0v5zM10 21h4',guide:'M3 4h8v16H3zM13 4h8v16h-8z',queue:'M4 4h16v16H4zM7 8h10M7 12h10M7 16h7',reviews:'M5 3h14v18H5zM8 12l3 3 5-6',lifecycle:'M5 4h14M5 12h14M5 20h14',execution:'M4 7h16v14H4zM9 7V3h6v4',coordination:'M4 4h6v6H4zM14 14h6v6h-6zM10 7h7v7',invitations:'M8 11a4 4 0 1 0 0-8 4 4 0 0 0 0 8ZM2 21v-3a6 6 0 0 1 12 0v3M18 8v8',analytics:'M3 3v18h18M7 17v-5M12 17V8M17 17V4',policy:'M12 3v18M3 12h18',helpdesk:'M3 5h18v12H9l-6 4zM7 9h10',assistance:'M12 3l8 3v6c0 5-4 8-8 10-4-2-8-5-8-10V6zM8 12l3 3 5-6',community:'M12 11a3 3 0 1 0 0-6 3 3 0 0 0 0 6ZM5 21v-3a7 7 0 0 1 14 0v3',siteEvidence:'M12 22s7-6 7-12a7 7 0 0 0-14 0c0 6 7 12 7 12zM12 7a3 3 0 1 0 0 6 3 3 0 0 0 0-6',jurisdiction:'M3 7h16l-4-4M21 17H5l4 4',communityActivities:'M12 3v18M3 12h18M5 5l14 14'};
export function TaskIcon({name}:{name:string}){return <svg width="19" height="19" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.7" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true"><path d={paths[name]||paths.overview}/></svg>}
export function taskLabel(lang:string,key:string){return tr(lang,labels[key]||key)}
export function taskDescription(lang:string,key:string){return tr(lang,descriptions[key]||'Choose a task to get started.')}
const primaryByRole=[['chat','register','tracking','notifications'],['queue','siteEvidence','notifications'],['queue','team','notifications'],['overview','invitations','notifications']];
const supportKeys=['profile','guide','overview'];
function groupMenus(menus:string[],route:number){
 const primary=(primaryByRole[route]||[]).filter(k=>menus.includes(k));
 const support=supportKeys.filter(k=>menus.includes(k)&&!primary.includes(k));
 const work=menus.filter(k=>!primary.includes(k)&&!support.includes(k));
 return {primary,work,support};
}
export default function WorkspaceNavigation({lang,menus,view,busy,onChange,route}:{lang:string;menus:string[];view:string;busy:boolean;onChange:(key:string)=>void;route:number}){
 const [collapsed,setCollapsed]=useState(false),[mobileOpen,setMobileOpen]=useState(false);
 const groups=groupMenus(menus,route);
 const ordered=[...groups.primary,...groups.work,...groups.support];
 const roleName=tr(lang,['Citizen services','Officer workspace','Department workspace','District workspace'][route]||'Workspace');
 const choose=(key:string)=>{onChange(key);setMobileOpen(false)};
 return <>
  {mobileOpen&&<button className="workspace-sidebar-backdrop" type="button" aria-label={tr(lang,'Close navigation')} onClick={()=>setMobileOpen(false)}/>}
  <aside className={`workspace-sidebar ${collapsed?'is-collapsed':''} ${mobileOpen?'is-mobile-open':''}`} aria-label={tr(lang,'Workspace navigation')}>
   <div className="workspace-sidebar-heading">
    <span className="workspace-sidebar-mark" aria-hidden="true"><TaskIcon name="overview"/></span>
    <div><strong>{roleName}</strong><small>{tr(lang,'Workspace navigation')}</small></div>
    <button className="workspace-sidebar-collapse" type="button" aria-label={tr(lang,collapsed?'Expand sidebar':'Collapse sidebar')} aria-expanded={!collapsed} onClick={()=>setCollapsed(v=>!v)} title={tr(lang,collapsed?'Expand sidebar':'Collapse sidebar')}>{collapsed?'›':'‹'}</button>
    <button className="workspace-sidebar-mobile-close" type="button" aria-label={tr(lang,'Close navigation')} onClick={()=>setMobileOpen(false)}>×</button>
   </div>
   <div className="workspace-nav">
    {ordered.map(k=><button className="workspace-nav-item" type="button" key={k} disabled={busy} aria-current={view===k?'page':undefined} onClick={()=>choose(k)} title={taskLabel(lang,k)}>
     <span className="workspace-nav-icon"><TaskIcon name={k}/></span>
     <span className="workspace-nav-copy"><strong>{k==='queue'&&route===2?tr(lang,'Department inbox'):taskLabel(lang,k)}</strong></span>
    </button>)}
   </div>
   <div className="workspace-sidebar-footer"><span>{tr(lang,'JanSahayak AI')}</span></div>
  </aside>
  <button className="workspace-mobile-menu-trigger" type="button" aria-expanded={mobileOpen} aria-label={tr(lang,'Open navigation')} onClick={()=>setMobileOpen(true)}><span aria-hidden="true">☰</span>{tr(lang,'Menu')}</button>
 </>
}

export function WorkspaceOverview({lang,menus,route,onChange}:{lang:string;menus:string[];route:number;onChange:(key:string)=>void}){
 const heading=['How can we help?','Your assigned work','Department operations','District overview'][route];
 const {primary}=groupMenus(menus,route);
 return <section className="workspace-quickstart"><div><span className="workspace-kicker">{tr(lang,'Workspace shortcuts')}</span><h2>{tr(lang,heading)}</h2><p>{tr(lang,'Choose a task to get started. Your access is determined by your account permissions.')}</p></div><div className="workspace-shortcut-grid">{primary.map(m=><button type="button" key={m} onClick={()=>onChange(m)}><span className="workspace-shortcut-icon"><TaskIcon name={m}/></span><strong>{taskLabel(lang,m)}</strong><small>{taskDescription(lang,m)}</small><span className="workspace-shortcut-arrow" aria-hidden="true">↗</span></button>)}</div></section>
}
