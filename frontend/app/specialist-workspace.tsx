'use client';
import {useWorkspaceController,WorkspaceFrame,type WorkspaceProps} from './workspace-shared';
import Disputes from './role-summary';
import {AssistedHelpdesk} from './civic-access';
export default function SpecialistWorkspace({access,...props}:WorkspaceProps&{access:Record<string,boolean>}){
 const tasks=[...(access.reviewer?['disputes']:[]),...(access.helpdesk?['helpdesk']:[])];
 const controller=useWorkspaceController(props,tasks[0]);
 return <WorkspaceFrame controller={controller} route={4} props={props} menus={[...tasks,'notifications','guide']}>
 {access.reviewer&&controller.show('disputes')&&<Disputes {...props}/>}
 {access.helpdesk&&controller.show('helpdesk')&&<AssistedHelpdesk {...props}/>}
 </WorkspaceFrame>
}
