"""Read bounded operational signals using the current department and case scope."""
from sqlalchemy import select,func
from sqlalchemy.orm import aliased
from backend.app.models.registry import (User,UserRole,RolePermission,Permission,OfficerProfile,DepartmentMembership,
    Assignment,Grievance,GrievanceStatusHistory,WorkOrder,WorkOrderDependency)
from backend.app.services.worker_isolation import case_filter,staff_filter

async def workload(db,department):
    grants=select(UserRole.user_id).join(RolePermission,RolePermission.role_id==UserRole.role_id).join(Permission,Permission.id==RolePermission.permission_id).where(Permission.code=='field:assigned_only',UserRole.scope_department_id==department)
    members=select(DepartmentMembership.user_id).where(DepartmentMembership.department_id==department,DepartmentMembership.membership_role=='officer')
    capacity=await db.scalar(select(func.coalesce(func.sum(OfficerProfile.max_active_workload),0)).join(User,User.id==OfficerProfile.user_id).where(
        User.id.in_(members),User.id.in_(grants),staff_filter(User.id),User.is_active.is_(True),User.is_service_account.is_(False),OfficerProfile.is_available.is_(True)))
    active=await db.scalar(select(func.count()).select_from(Assignment).join(Grievance,Grievance.id==Assignment.grievance_id).where(
        case_filter(),Assignment.department_id==department,Assignment.status=='assigned',Assignment.assignee_user_id.is_not(None)))
    return int(active or 0),int(capacity or 0)

async def case_context(db,g,now):
    last=await db.scalar(select(func.max(GrievanceStatusHistory.created_at)).where(GrievanceStatusHistory.grievance_id==g.id))
    age=max(0,(now-g.submitted_at).total_seconds()/86400)
    stage_age=max(0,(now-(last or g.submitted_at)).total_seconds()/86400)
    prerequisite=aliased(WorkOrder)
    blocked=await db.scalar(select(func.count(func.distinct(WorkOrder.id))).join(Assignment,Assignment.id==WorkOrder.assignment_id)
        .join(WorkOrderDependency,WorkOrderDependency.work_order_id==WorkOrder.id)
        .join(prerequisite,prerequisite.id==WorkOrderDependency.depends_on_work_order_id).where(
        WorkOrder.grievance_id==g.id,Assignment.grievance_id==g.id,Assignment.status=='assigned',
        WorkOrder.created_at>=Assignment.assigned_at,WorkOrder.status!='completed',
        prerequisite.grievance_id==g.id,prerequisite.status!='completed'))
    return age,stage_age,int(blocked or 0)
