import StaffDesk from './staff-desk';
import type { WorkspaceProps } from './workspace-shared';
export default function OfficerWorkspace(props: WorkspaceProps) {
  return <StaffDesk {...props} department={false} />;
}
