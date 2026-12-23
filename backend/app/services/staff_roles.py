"""One staff grant per identity. All provisioning paths share enrollment_lock."""

from datetime import UTC, datetime
from fastapi import HTTPException
from sqlalchemy import func, select
from backend.app.models.registry import (
    Assignment,
    AuditLog,
    Department,
    DepartmentMembership,
    Grievance,
    IdempotencyRecord,
    OfficerProfile,
    OutboxEvent,
    Role,
    User,
    UserRole,
)

LEGACY = {"demo_department", "demo_officer", "demo_supervisor", "demo_field"}
OFFICERS = {"staff_officer", "staff_restricted_officer"}
MANAGED = LEGACY | OFFICERS | {"demo_admin", "staff_department"}
GRANTS = {
    "department": {"execution:write", "department:manage", "review:decide", "review:sensitive"},
    "officer": {"execution:write", "field:assigned_only"},
    "admin": {"intelligence:admin", "outbox:recover", "review:decide", "review:sensitive"},
}
# Restricted-case clearance is an explicit system administrator decision.
GRANTS["restricted_officer"] = GRANTS["officer"] | {"review:sensitive"}


def department_scope(actor):
    scopes = [d for code, d in actor.grants if code == "department:manage" and d]
    if not actor.user_id or len(scopes) != 1:
        raise HTTPException(403, "Department administrator required")
    return scopes[0]


async def check_slot(db, portal, department_id, *, exclude=None, consuming=None):
    if portal == "admin":
        raise HTTPException(409, "Only the initial administrator can be enrolled")
    dept = await db.get(Department, department_id) if department_id else None
    if not dept or not dept.is_active:
        raise HTTPException(422, "Active staff department required")
    if portal != "department":
        return
    existing = await db.scalar(
        select(User.id)
        .join(UserRole, UserRole.user_id == User.id)
        .join(Role, Role.id == UserRole.role_id)
        .where(
            Role.code == "staff_department",
            UserRole.scope_department_id == department_id,
            User.is_active.is_(True),
            User.id != exclude,
        )
        .limit(1)
    )
    r = IdempotencyRecord
    pending = await db.scalar(
        select(r.id)
        .where(
            r.scope.in_(["staff_email_approval", "staff_enrollment"]),
            r.response_snapshot["portal"].astext == "department",
            r.response_snapshot["department_id"].astext == str(department_id),
            r.response_snapshot["model"].astext == "43",
            r.status == "pending",
            r.id != consuming,
            (r.scope == 'staff_email_approval') | (r.expires_at > datetime.now(UTC)),
        )
        .limit(1)
    )
    if existing or pending:
        raise HTTPException(409, "Department administrator already active or pending")


async def record_email(db, user, email):
    from backend.app.services.staff_email import normalize_email

    email = normalize_email(email)
    if not email:
        raise HTTPException(403, "Verified sign-in email required")
    if user.email and user.email.lower() != email:
        raise HTTPException(409, "Staff email changed. Contact your administrator.")
    if await db.scalar(
        select(User.id).where(func.lower(User.email) == email, User.id != user.id).limit(1)
    ):
        raise HTTPException(409, "Staff email already assigned")
    user.email = email


async def sync_email(db, subject, provider, email):
    """Backfill by exact issuer binding only. Never merge by email."""
    from backend.app.models.registry import ExternalIdentity

    q = (
        select(User)
        .join(ExternalIdentity, ExternalIdentity.user_id == User.id)
        .join(UserRole, UserRole.user_id == User.id)
        .join(Role, Role.id == UserRole.role_id)
        .where(
            ExternalIdentity.subject == subject,
            ExternalIdentity.provider == provider,
            Role.code.in_(MANAGED | {"self_registered_citizen"}),
            User.is_active.is_(True),
            User.is_service_account.is_(False),
        )
    )
    user = await db.scalar(q)
    if user is None or user.email == email:
        return
    from backend.app.api.v1.endpoints.enrollment import enrollment_lock

    await enrollment_lock(db)
    user = await db.scalar(q.with_for_update(of=User).execution_options(populate_existing=True))
    if user is None or user.email == email:
        return
    is_citizen = await db.scalar(
        select(UserRole.id).join(Role, Role.id == UserRole.role_id)
        .where(UserRole.user_id == user.id, Role.code == "self_registered_citizen")
        .limit(1)
    )
    if is_citizen:
        if await db.scalar(
            select(User.id).where(func.lower(User.email) == email, User.id != user.id).limit(1)
        ):
            raise HTTPException(409, "Verified email already belongs to another account")
        user.email = email
    else:
        await record_email(db, user, email)
    db.add(
        AuditLog(
            actor_user_id=user.id,
            actor_type="user",
            action="identity.verified_email_synced",
            subject_type="user",
            subject_id=user.id,
        )
    )
    await db.commit()


async def set_membership(db, user, department_id, portal):
    officer = portal != "department"
    db.add(
        DepartmentMembership(
            user_id=user.id,
            department_id=department_id,
            is_primary=True,
            membership_role="officer" if officer else "department_admin",
        )
    )
    profile = await db.scalar(select(OfficerProfile).where(OfficerProfile.user_id == user.id))
    if not profile:
        profile = OfficerProfile(user_id=user.id)
        db.add(profile)
    profile.designation = "Officer" if officer else "Department administrator"
    profile.is_available = officer and user.is_active
    profile.max_active_workload = (profile.max_active_workload or 20) if officer else 0


async def roster(db, department_id, protected=False):
    from backend.app.services.worker_isolation import staff_filter
    from backend.app.core.config import settings

    codes = OFFICERS
    if settings.isolated_demo_mode and not protected:
        codes = codes | {"demo_field"}
    count = (
        select(func.count(Assignment.id))
        .where(Assignment.assignee_user_id == User.id, Assignment.status == "assigned")
        .correlate(User)
        .scalar_subquery()
    )
    q = (
        select(User, OfficerProfile, count.label("workload"), Role.code)
        .join(UserRole, UserRole.user_id == User.id)
        .join(Role, Role.id == UserRole.role_id)
        .join(OfficerProfile, OfficerProfile.user_id == User.id)
        .join(DepartmentMembership, DepartmentMembership.user_id == User.id)
        .where(
            UserRole.scope_department_id == department_id,
            Role.code.in_(codes),
            DepartmentMembership.department_id == department_id,
            DepartmentMembership.membership_role == "officer",
            User.is_service_account.is_(False),
            staff_filter(User.id),
        )
        .order_by(User.is_active.desc(), count, User.display_name, User.id)
    )
    rows = (await db.execute(q)).all()
    roles = {}
    officers = {}
    for u, p, n, code in rows:
        roles.setdefault(u.id, set()).add(code)
        officers[u.id] = (u, p, n)
    return [
        dict(
            id=str(u.id),
            name=u.display_name,
            email=u.email,
            active=u.is_active,
            available=bool(
                u.email and u.is_active and p.is_available and n < p.max_active_workload
                and (not protected or "staff_restricted_officer" in roles[u.id])
            ),
            restricted_clearance="staff_restricted_officer" in roles[u.id],
            active_workload=n,
            capacity=p.max_active_workload,
        )
        for u, p, n in officers.values()
    ]


async def change_status(db, actor, uid, active):
    from backend.app.api.v1.endpoints.enrollment import enrollment_lock

    d = department_scope(actor)
    await enrollment_lock(db)
    # An officer outside this department cannot be changed or locked.
    dept = await db.get(Department, d)
    if not dept or not dept.is_active:
        raise HTTPException(403, "Department unavailable")

    # Lock case rows before staff rows, as in assignment. Recheck after acquiring the user lock.
    def work():
        return (
            select(Grievance, Assignment)
            .join(Assignment, Assignment.grievance_id == Grievance.id)
            .where(
                Assignment.assignee_user_id == uid,
                Assignment.status == "assigned",
                Assignment.department_id == d,
                Grievance.status.in_(["assigned", "in_progress", "awaiting_dependency"]),
            )
        )

    cases = (await db.execute(work().order_by(Grievance.id).with_for_update())).all()
    row = (
        await db.execute(
            select(User, OfficerProfile)
            .join(UserRole, UserRole.user_id == User.id)
            .join(Role, Role.id == UserRole.role_id)
            .join(OfficerProfile, OfficerProfile.user_id == User.id)
            .where(
                User.id == uid,
                UserRole.scope_department_id == d,
                Role.code.in_(OFFICERS),
                User.is_service_account.is_(False),
            )
            .with_for_update()
        )
    ).one_or_none()
    if not row or uid == actor.user_id:
        raise HTTPException(404, "Officer unavailable")
    user, profile = row
    if active and not user.email:
        raise HTTPException(409, "Verified sign-in email required")
    if user.is_active == active:
        return {"active": active, "returned": 0}
    if len(cases) != len((await db.execute(work())).all()):
        raise HTTPException(409, "Version conflict")
    user.is_active = profile.is_available = active
    for g, a in cases if not active else ():
        a.assignee_user_id = None
        a.accepted_at = None
        a.version += 1
        g.version += 1
        details = {"assignment_id": str(a.id), "version": g.version, "previous_assignee": str(uid)}
        db.add_all(
            [
                AuditLog(
                    actor_user_id=actor.user_id,
                    actor_type="user",
                    action="execution.officer_released",
                    subject_type="grievance",
                    subject_id=g.id,
                    after_snapshot=details,
                ),
                OutboxEvent(
                    aggregate_type="grievance",
                    aggregate_id=g.id,
                    event_type="execution.assignment_unavailable",
                    payload={"version": g.version},
                ),
            ]
        )
    db.add(
        AuditLog(
            actor_user_id=actor.user_id,
            actor_type="user",
            action="identity.officer_status",
            subject_type="user",
            subject_id=uid,
            after_snapshot={"active": active, "department_id": str(d)},
        )
    )
    return {"active": active, "returned": len(cases) if not active else 0}
