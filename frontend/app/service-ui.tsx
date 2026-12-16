import type {ReactNode,ButtonHTMLAttributes} from 'react';
import {TaskIcon} from './workspace-navigation';
export function ServiceButton({variant='primary',className='',...props}:ButtonHTMLAttributes<HTMLButtonElement>&{variant?:'primary'|'secondary'}){return <button {...props} className={`experience-button ${variant==='secondary'?'civic-outline':''} ${className}`}/>}
export function ServiceCard({title,children,className=''}:{title?:string;children:ReactNode;className?:string}){return <section className={`experience-card ${className}`}>{title&&<h2>{title}</h2>}{children}</section>}
export function EmptyState({message,icon='queue'}:{message:string;icon?:string}){return <div className="experience-empty"><span className="task-icon"><TaskIcon name={icon}/></span><p>{message}</p></div>}
export function Skeleton(){return <div className="experience-skeleton" aria-hidden="true"><span/><span/><span/></div>}
