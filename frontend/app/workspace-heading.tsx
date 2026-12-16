import {tr} from '../lib/i18n';
import {TaskIcon,taskLabel} from './workspace-navigation';
const subtitles:Record<string,string>={chat:'Describe your problem',tracking:'Follow your complaint',register:'Complete the form',profile:'Manage your details',notifications:'Read service updates',guide:'Step-by-step guidance',overview:'Your tasks at a glance',queue:'Open assigned cases',intelligence:'Review AI evidence',reviews:'Make authorized decisions',lifecycle:'Review case history',execution:'Manage work orders',coordination:'Coordinate officers and support',operations:'Monitor service health',invitations:'Manage staff and departments',analytics:'Explore historical trends',simulation:'Explore planning scenarios',recovery:'Review failed events'};
export default function WorkspaceHeading({lang,view,role}:{lang:string;view:string;role:string}){
 return <div className="service-task-heading"><span className="task-icon"><TaskIcon name={view}/></span><div><small>{role}</small><strong>{taskLabel(lang,view)}</strong><p>{tr(lang,subtitles[view]||'Choose a task to get started.')}</p></div></div>
}
