"""Idempotent case-event notification fan-out and recipient authorization."""
from sqlalchemy import select, or_
from backend.app.models.registry import Assignment, Grievance, GrievanceCategory, Notification
from backend.app.services.worker_isolation import staff_filter
from backend.app.agents.assistance import protected_description

async def notify(db,event):
    from uuid import uuid5, NAMESPACE_URL
    from sqlalchemy.dialects.postgresql import insert
    async def in_app(*, citizen_id=None, user_id=None, template, payload):
        nid=uuid5(NAMESPACE_URL,f'jansahayak:in_app:{event.id}:{citizen_id or user_id}')
        await db.execute(insert(Notification).values(id=nid,citizen_id=citizen_id,recipient_user_id=user_id,channel='in_app',template_key=template,payload=payload,status='pending').on_conflict_do_nothing(index_elements=['id']))
    g=await db.get(Grievance,event.aggregate_id)
    c=await db.get(GrievanceCategory,g.category_id) if g else None
    from backend.app.services.demo_agents import enqueue_simulated
    from backend.app.services.live_communication import enqueue_live,enqueue_n8n
    from backend.app.core.config import settings
    if g and c and g.citizen_id:
        protected_case=bool(g.is_sensitive or g.identity_hidden or c.sensitive or c.identity_hiding or protected_description(g.description))
        await in_app(citizen_id=g.citizen_id,template=event.event_type,payload={} if protected_case else {'reference':g.public_reference})
        if not protected_case and settings.live_channels:
            await enqueue_live(db,event,g,c,citizen_id=g.citizen_id)
        if not protected_case and (settings.isolated_demo_mode or settings.simulated_channels):
            for channel in ('email','whatsapp','sms'):
                if channel == 'email' and settings.live_channels and not settings.isolated_demo_mode:
                    continue
                await enqueue_simulated(db,event,channel,citizen_id=g.citizen_id)
    from backend.app.services.community_incidents import enqueue_update
    await enqueue_update(db,event)
    if not g or not c or not c.responsible_department_id: return
    from backend.app.models.registry import User, UserRole, RolePermission, Permission
    from backend.app.core.auth import Principal
    d=c.responsible_department_id
    if settings.live_channels:await enqueue_n8n(db,event,g,c)
    if event.event_type in ('grievance.submitted','jurisdiction.transferred','review.requested','lifecycle.resolution_proposed','lifecycle.disputed','lifecycle.reopened','lifecycle.clarification_answered','enrichment.manual_triage'):
        capabilities={'intelligence:admin'} if event.event_type in ('lifecycle.reopened','lifecycle.disputed') else {'department:manage'}
    elif event.event_type in ('review.decision_recorded','execution.officer_designated','execution.officer_reassigned','execution.dependency_escalated','execution.support_confirmed','execution.support_requested','execution.support_cancelled'):
        capabilities={'execution:write'} if event.event_type in ('execution.officer_designated','execution.officer_reassigned') else {'department:manage'}
    elif event.event_type in ('execution.assignment_acknowledged','lifecycle.dispute_reviewed'):
        capabilities={'department:manage'}
    elif event.event_type=='execution.assignment_unavailable':
        capabilities={'review:decide','department:manage','intelligence:admin'}
    elif event.event_type=='execution.sla_alert':
        capabilities={'review:decide','execution:write','intelligence:admin'}
    else: return
    departments={d}
    if event.event_type=='execution.dependency_escalated':
        from uuid import UUID
        departments.update(UUID(value) for value in event.payload.get('department_ids',[]))
    if event.event_type in ('execution.support_requested','execution.support_confirmed','execution.support_cancelled'):
        from uuid import UUID
        target=event.payload.get('department_id')
        if target: departments.add(UUID(target))
    rows=(await db.execute(select(UserRole.user_id,Permission.code,UserRole.scope_department_id).join(User,User.id==UserRole.user_id).join(RolePermission,RolePermission.role_id==UserRole.role_id).join(Permission,Permission.id==RolePermission.permission_id).where(staff_filter(User.id),User.is_active.is_(True),User.is_service_account.is_(False),Permission.code.in_(capabilities|{'review:sensitive','field:assigned_only'}),or_(UserRole.scope_department_id.is_(None),UserRole.scope_department_id.in_(departments))))).all()
    if not settings.isolated_demo_mode:
        from backend.app.models.registry import Role
        from backend.app.services.staff_roles import LEGACY
        legacy=set((await db.scalars(select(UserRole.user_id).join(Role,Role.id==UserRole.role_id)
            .where(Role.code.in_(LEGACY),UserRole.user_id.in_({uid for uid,_,_ in rows})))).all())
        rows=[row for row in rows if row[0] not in legacy]
    grants={}
    for uid,code,scope in rows: grants.setdefault(uid,set()).add((code,scope))
    protected=bool(g.is_sensitive or g.identity_hidden or c.sensitive or c.identity_hiding or protected_description(g.description))
    assigned=set((await db.scalars(select(Assignment.assignee_user_id).where(Assignment.grievance_id==g.id,Assignment.status=='assigned',Assignment.assignee_user_id.is_not(None)))).all())
    initial_routing = event.event_type in ('grievance.submitted','jurisdiction.transferred')
    assignment_review = event.event_type in ('review.decision_recorded','enrichment.manual_triage','lifecycle.reopened','lifecycle.clarification_answered')
    if (initial_routing or assignment_review) and not settings.isolated_demo_mode and g.status in ('submitted','enrichment_pending','enrichment_delayed','triage','human_review','assignment_pending','reopened'):
        from backend.app.services.staff_roles import roster
        staffed = not initial_routing or any(('department:manage',d) in ps for ps in grants.values())
        if not staffed or not any(u['available'] for u in await roster(db,d,protected)):
            from backend.app.services.governance import active_policy
            from backend.app.services.demo_agents import no_officer
            await no_officer(db,g,await active_policy(db,c.id))
    selected=None
    if settings.isolated_demo_mode and event.event_type in ('execution.officer_designated','execution.officer_reassigned','execution.sla_alert','review.decision_recorded','execution.assignment_unavailable'):
        from backend.app.models.registry import DepartmentMembership
        selected=set((await db.scalars(select(DepartmentMembership.user_id).where(DepartmentMembership.department_id==d,DepartmentMembership.membership_role=='supervisor'))).all())
        selected.update(assigned)
    for uid,permissions in grants.items():
        if selected is not None and uid not in selected and not any(code=='intelligence:admin' for code,_ in permissions):continue
        target=Principal(frozenset(permissions),uid)
        if any(code=='field:assigned_only' for code,_ in permissions) and uid not in assigned:continue
        if event.event_type in ('execution.officer_designated','execution.officer_reassigned') and uid not in assigned:continue
        if any(target.allows(cap,department) and (not protected or target.allows('review:sensitive',department)) for cap in capabilities for department in departments):
            await in_app(user_id=uid,template='execution.assignment_unavailable' if event.event_type=='execution.assignment_unavailable' else 'staff.queue_updated',payload={})
            if not protected and settings.live_channels:
                await enqueue_live(db,event,g,c,user_id=uid)
            if not protected and (settings.isolated_demo_mode or settings.simulated_channels):
                for channel in ('email','whatsapp','sms'):
                    if channel == 'email' and settings.live_channels and not settings.isolated_demo_mode:
                        continue
                    await enqueue_simulated(db,event,channel,user_id=uid)
                if event.event_type in ('execution.officer_designated','execution.officer_reassigned'):
                    await enqueue_simulated(db,event,'mock_webhook',user_id=uid)
