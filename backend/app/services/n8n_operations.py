"""Daily, staff-only operational notices. No case content leaves the API."""
from datetime import datetime, timedelta, timezone
from uuid import uuid5, NAMESPACE_URL

IST = timezone(timedelta(hours=5, minutes=30))


def notices(cases, recipients, now):
    day = now.astimezone(IST).date().isoformat()
    departments, officers, breached = {}, {}, set()
    for gid, department, due, officer, assigned in cases:
        departments.setdefault(department, set()).add(gid)
        if due and due <= now:
            breached.add(gid)
        if officer and assigned and assigned <= now - timedelta(hours=24):
            officers.setdefault((department, officer), set()).add(gid)
    for uid, scope, role in recipients:
        if role == 'staff_department' and scope:
            pending = departments.get(scope, set())
            template = 'operations.daily_department'
            counts = dict(pending=len(pending), overdue=len(pending & breached))
        elif role in ('staff_officer', 'staff_restricted_officer') and (scope, uid) in officers:
            template = 'operations.pending_reminder'
            counts = dict(pending=len(officers[scope, uid]))
        elif role == 'demo_admin' and scope is None and breached:
            template = 'operations.sla_escalation'
            counts = dict(overdue=len(breached))
        else:
            continue
        key = uuid5(NAMESPACE_URL, f'jansahayak:{template}:{day}:{uid}:{scope}')
        yield dict(id=key, recipient_user_id=uid, channel='in_app', template_key=template,
                   status='pending', payload=dict(day=day, **counts))


async def daily(db):
    from sqlalchemy import select, and_
    from sqlalchemy.dialects.postgresql import insert
    from backend.app.models.registry import (Assignment as A, Grievance as G, GrievanceCategory as C,
                                              Notification, UserRole, Role, User, SLARecord as S)
    from backend.app.agents.assistance import protected_description
    now = datetime.now(timezone.utc)
    query = select(G.id, C.responsible_department_id, S.target_at, A.assignee_user_id,
                   A.assigned_at, G.description).select_from(G).join(C, C.id == G.category_id).outerjoin(
        S, S.grievance_id == G.id).outerjoin(A, and_(A.grievance_id == G.id,
        A.department_id == C.responsible_department_id, A.status == 'assigned')).where(
        G.status.in_(['submitted','enrichment_pending','enrichment_delayed','triage','awaiting_clarification',
                      'human_review','assignment_pending','assigned','in_progress','awaiting_dependency',
                      'resolution_proposed','disputed','reopened']),
        C.responsible_department_id.is_not(None), G.is_sensitive.is_(False), G.identity_hidden.is_(False),
        C.sensitive.is_(False), C.identity_hiding.is_(False))
    rows = await db.stream(query.execution_options(yield_per=250))
    safe = [row[:5] async for row in rows if not protected_description(row[5] or '')]
    staff = await db.execute(select(UserRole.user_id, UserRole.scope_department_id, Role.code)
        .select_from(UserRole).join(User, User.id == UserRole.user_id).join(Role, Role.id == UserRole.role_id)
        .where(User.is_active.is_(True), User.is_service_account.is_(False),
               Role.code.in_(['staff_department','staff_officer','staff_restricted_officer','demo_admin'])))
    batch = list(notices(safe, staff, now))
    if batch:
        await db.execute(insert(Notification).on_conflict_do_nothing(index_elements=['id']), batch)
