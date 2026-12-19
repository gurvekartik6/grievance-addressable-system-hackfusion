import StaffDesk from './staff-desk';
import type { WorkspaceProps } from './workspace-shared';
export default function DepartmentWorkspace(props: WorkspaceProps) {
  return <StaffDesk {...props} department />;
}
