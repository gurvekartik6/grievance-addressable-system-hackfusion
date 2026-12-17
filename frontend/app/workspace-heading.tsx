import {TaskIcon,taskLabel,taskDescription} from './workspace-navigation';
export default function WorkspaceHeading({lang,view,role}:{lang:string;view:string;role:string}){
 return <div className="service-task-heading"><span className="task-icon"><TaskIcon name={view}/></span><div><small>{role}</small><h2>{taskLabel(lang,view)}</h2><p>{taskDescription(lang,view)}</p></div></div>
}
