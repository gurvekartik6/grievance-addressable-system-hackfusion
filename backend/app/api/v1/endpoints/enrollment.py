"""Single-use enrollment for explicitly invited demonstration staff."""
from hashlib import sha256
from datetime import datetime, timezone, timedelta
from hmac import compare_digest
from secrets import token_urlsafe
from typing import Literal
from uuid import UUID
from fastapi import APIRouter, Depends, HTTPException, Response
from pydantic import BaseModel, ConfigDict, Field, SecretStr
from sqlalchemy import select, text, func
from sqlalchemy.dialects.postgresql import insert
from backend.app.core.config import settings
from backend.app.core.auth import principal
from backend.app.infrastructure.database.session import get_db_session
from backend.app.models.registry import IdempotencyRecord, Role, RolePermission, Permission, UserRole, User, Citizen, AuditLog, OfficerProfile, Department, DepartmentMembership, Assignment, HumanReview, Grievance, GrievanceCategory

router = APIRouter()
GRANTS = {
    'officer': {'review:decide', 'review:sensitive'},
    'department': {'execution:write', 'review:sensitive'},
    'field': {'execution:write', 'field:assigned_only'},
    'supervisor': {'execution:write', 'review:sensitive', 'department:supervise'},
    'admin': {'intelligence:admin', 'outbox:recover', 'review:decide', 'review:sensitive'},
}

class Enrollment(BaseModel):
    model_config = ConfigDict(extra='forbid')
    portal: Literal['officer', 'department', 'admin']
    invitation: SecretStr
    display_name: str = Field(min_length=1, max_length=160)


class InvitationRequest(BaseModel):
    model_config = ConfigDict(extra='forbid')
    portal: Literal['officer', 'department', 'admin']
    expires_hours: int = Field(default=24, ge=1, le=72)
    department_id: UUID | None = None


async def enrollment_lock(db):
    await db.execute(text("SELECT pg_advisory_xact_lock(9050602)"))


async def ensure_demo_role(db, portal):
    code = 'demo_' + portal
    created = await db.scalar(insert(Role).values(code=code, name='Demonstration ' + portal)
        .on_conflict_do_nothing(index_elements=['code']).returning(Role.id))
    role = await db.scalar(select(Role).where(Role.code == code))
    if created is not None:
        for name in sorted(GRANTS[portal]):
            await db.execute(insert(Permission).values(code=name).on_conflict_do_nothing(index_elements=['code']))
            permission_id = await db.scalar(select(Permission.id).where(Permission.code == name))
            db.add(RolePermission(role_id=role.id, permission_id=permission_id))
        await db.flush()
    grants = set((await db.scalars(select(Permission.code).join(RolePermission, RolePermission.permission_id == Permission.id).where(RolePermission.role_id == role.id))).all())
    if grants != GRANTS[portal]:
        raise HTTPException(503, 'Staff enrollment unavailable')
    return role


@router.post('/admin/staff-invitations', status_code=201)
async def issue_invitation(data: InvitationRequest, response: Response, actor=Depends(principal), db=Depends(get_db_session)):
    if not actor.user_id or not actor.allows('intelligence:admin'):
        raise HTTPException(403, 'Administrator permission required')
    code = token_urlsafe(32)
    digest = sha256(code.encode()).hexdigest()
    expires = datetime.now(timezone.utc) + timedelta(hours=data.expires_hours)
    async with db.begin():
        await enrollment_lock(db)
        if data.portal!='admin' and data.department_id is None:
            raise HTTPException(422,'Active staff department required')
        if data.department_id is not None:
            department=await db.get(Department,data.department_id)
            if data.portal=='admin' or not department or not department.is_active:
                raise HTTPException(422,'Active staff department required')
        await ensure_demo_role(db, data.portal)
        invite = IdempotencyRecord(scope='staff_enrollment', idempotency_key=digest,
            request_hash=digest, status='pending', response_snapshot={'portal': data.portal, **({'department_id':str(data.department_id)} if data.department_id else {})}, expires_at=expires)
        db.add(invite)
        await db.flush()
        db.add(AuditLog(actor_user_id=actor.user_id, actor_type='user', action='identity.staff_invitation_issued',
            subject_type='staff_invitation', subject_id=invite.id, after_snapshot={'portal': data.portal, 'department_id':str(data.department_id) if data.department_id else None, 'expires_at': expires.isoformat()}))
    response.headers['Cache-Control'] = 'no-store'
    return {'invitation': code, 'portal': data.portal, 'expires_at': expires}


async def initial_admin_invitation(db, digest, portal):
    configured = settings.staff_bootstrap_sha256
    if portal != 'admin' or len(configured) != 64 or not compare_digest(digest, configured):
        return None
    # A permanent marker prevents reuse even if the original account is later removed.
    marker = await db.scalar(select(IdempotencyRecord).where(
        IdempotencyRecord.scope == 'staff_bootstrap', IdempotencyRecord.idempotency_key == 'initial-admin'))
    active_admin = await db.scalar(select(User.id).join(UserRole, UserRole.user_id == User.id)
        .join(RolePermission, RolePermission.role_id == UserRole.role_id)
        .join(Permission, Permission.id == RolePermission.permission_id).where(
            User.is_active.is_(True), User.is_service_account.is_(False),
            UserRole.scope_department_id.is_(None), Permission.code == 'intelligence:admin').limit(1))
    if marker is not None or active_admin is not None:
        return None
    invite = IdempotencyRecord(scope='staff_bootstrap', idempotency_key='initial-admin',
        request_hash=digest, status='pending', response_snapshot={'portal': 'admin'},
        expires_at=datetime.now(timezone.utc) + timedelta(minutes=5))
    db.add(invite)
    await db.flush()
    return invite


@router.post('/workspace/enroll')
async def enroll(data: Enrollment, actor=Depends(principal), db=Depends(get_db_session)):
    if not actor.user_id or not actor.allows('citizen:self'):
        raise HTTPException(403, 'Enrollment unavailable')
    code = data.invitation.get_secret_value()
    if not 24 <= len(code) <= 128 or not data.display_name.strip():
        raise HTTPException(403, 'Invalid invitation')
    digest = sha256(code.encode()).hexdigest()
    async with db.begin():
        await enrollment_lock(db)
        user = await db.scalar(select(User).where(User.id == actor.user_id).with_for_update())
        if not user or not user.is_active or user.is_service_account:
            raise HTTPException(403, 'Enrollment unavailable')
        invite = await db.scalar(select(IdempotencyRecord).where(
            IdempotencyRecord.scope == 'staff_enrollment',
            IdempotencyRecord.idempotency_key == digest).with_for_update())
        if invite is None:
            invite = await initial_admin_invitation(db, digest, data.portal)
        if not invite or invite.status != 'pending' or not invite.expires_at or invite.expires_at <= datetime.now(timezone.utc) or (invite.response_snapshot or {}).get('portal') != data.portal:
            raise HTTPException(403, 'Invalid or expired invitation')
        roles = (await db.scalars(select(Role.code).join(UserRole, UserRole.role_id == Role.id).where(UserRole.user_id == user.id))).all()
        if set(roles) != {'self_registered_citizen'} or await db.scalar(select(Citizen.id).where(Citizen.user_id == user.id)):
            raise HTTPException(409, 'Use a separate account without a citizen profile')
        scope=(invite.response_snapshot or {}).get('department_id')
        department_id=UUID(scope) if scope else None
        if data.portal!='admin' and department_id is None:
            raise HTTPException(409,'Invitation department unavailable')
        if department_id is not None:
            department=await db.get(Department,department_id)
            if data.portal=='admin' or not department or not department.is_active:
                raise HTTPException(409,'Invitation department unavailable')
        role = await ensure_demo_role(db, data.portal)
        user.display_name = data.display_name.strip()
        # Replace only this fresh account's bootstrap grant; preserve existing citizen accounts.
        bootstrap = await db.scalar(select(UserRole).join(Role, UserRole.role_id == Role.id).where(UserRole.user_id == user.id, Role.code == 'self_registered_citizen'))
        if not bootstrap:
            raise HTTPException(409, 'Enrollment unavailable')
        await db.delete(bootstrap)
        db.add(UserRole(user_id=user.id, role_id=role.id,scope_department_id=department_id))
        if department_id:
            db.add(DepartmentMembership(user_id=user.id,department_id=department_id,is_primary=True))
        if data.portal in ('officer','department'):
            db.add(OfficerProfile(user_id=user.id, designation='Demonstration '+data.portal))
        invite.status = 'completed'
        invite.resource_type = 'user'
        invite.resource_id = user.id
        db.add(AuditLog(actor_user_id=user.id, actor_type='user', action='identity.staff_enrolled', subject_type='user', subject_id=user.id, after_snapshot={'portal':data.portal, 'role':role.code}))
        return {'portal':data.portal, 'status':'enrolled'}


def require_admin(actor):
    if not actor.user_id or not actor.allows('intelligence:admin'):
        raise HTTPException(403,'Administrator permission required')


@router.get('/admin/staff-departments')
async def staff_departments(actor=Depends(principal),db=Depends(get_db_session)):
    require_admin(actor)
    rows=(await db.scalars(select(Department).where(Department.is_active.is_(True)).order_by(Department.name,Department.code))).all()
    return [{'id':str(d.id),'name':d.name,'code':d.code} for d in rows]


@router.get('/admin/staff-invitations')
async def list_invitations(actor=Depends(principal),db=Depends(get_db_session)):
    require_admin(actor)
    now=datetime.now(timezone.utc)
    rows=(await db.scalars(select(IdempotencyRecord).where(IdempotencyRecord.scope=='staff_enrollment').order_by(IdempotencyRecord.created_at.desc()).limit(100))).all()
    return [{'id':str(x.id),'portal':(x.response_snapshot or {}).get('portal'),
        'department_id':(x.response_snapshot or {}).get('department_id'),
        'status':'expired' if x.status=='pending' and x.expires_at and x.expires_at<=now else x.status,
        'expires_at':x.expires_at,'created_at':x.created_at} for x in rows]


@router.post('/admin/staff-invitations/{invitation_id}/revoke')
async def revoke_invitation(invitation_id:UUID,actor=Depends(principal),db=Depends(get_db_session)):
    require_admin(actor)
    async with db.begin():
        await enrollment_lock(db)
        invite=await db.scalar(select(IdempotencyRecord).where(IdempotencyRecord.scope=='staff_enrollment',IdempotencyRecord.id==invitation_id).with_for_update())
        if not invite or invite.status!='pending' or not invite.expires_at or invite.expires_at<=datetime.now(timezone.utc):
            raise HTTPException(409,'Invitation no longer pending')
        invite.status='revoked'
        db.add(AuditLog(actor_user_id=actor.user_id,actor_type='user',action='identity.staff_invitation_revoked',subject_type='staff_invitation',subject_id=invite.id))
        return {'status':'revoked'}


@router.get('/admin/staff-accounts')
async def staff_accounts(actor=Depends(principal),db=Depends(get_db_session)):
    require_admin(actor)
    rows=(await db.execute(select(User,UserRole,Role).join(UserRole,UserRole.user_id==User.id).join(Role,Role.id==UserRole.role_id).where(Role.code.in_(['demo_officer','demo_department','demo_admin','demo_field','demo_supervisor']),User.is_service_account.is_(False)).order_by(User.display_name,User.id).limit(200))).all()
    accounts={}
    for u,grant,role in rows:
        entry=accounts.setdefault(u.id,{'id':str(u.id),'name':u.display_name,'active':u.is_active,'portal':role.code.removeprefix('demo_'),'department_id':str(grant.scope_department_id) if grant.scope_department_id else None,'department_ids':[],'global_scope':False,'self':u.id==actor.user_id})
        if grant.scope_department_id: entry['department_ids'].append(str(grant.scope_department_id))
        else: entry['global_scope']=True
    return list(accounts.values())


class StaffUpdate(BaseModel):
    model_config=ConfigDict(extra='forbid')
    active: bool
    department_id: UUID | None = None
    department_ids: list[UUID] | None = Field(default=None,max_length=30)


@router.post('/admin/staff-accounts/{user_id}/update')
async def update_staff(user_id:UUID,data:StaffUpdate,actor=Depends(principal),db=Depends(get_db_session)):
    require_admin(actor)
    if actor.user_id==user_id:
        raise HTTPException(403,'Cannot modify your own administrator account')
    async with db.begin():
        await enrollment_lock(db)
        user=await db.scalar(select(User).where(User.id==user_id,User.is_service_account.is_(False)).with_for_update())
        grants=(await db.execute(select(UserRole,Role).join(Role,Role.id==UserRole.role_id).where(UserRole.user_id==user_id))).all()
        if not user or not grants or len({role.code for _,role in grants})!=1 or grants[0][1].code not in ('demo_officer','demo_department','demo_admin','demo_field','demo_supervisor') or await db.scalar(select(Citizen.id).where(Citizen.user_id==user_id)):
            raise HTTPException(404,'Managed staff account unavailable')
        role=grants[0][1]
        requested=list(dict.fromkeys(data.department_ids if data.department_ids is not None else ([data.department_id] if data.department_id else [])))
        if role.code=='demo_admin':
            if requested or any(grant.scope_department_id for grant,_ in grants):
                raise HTTPException(422,'Administrators require global scope')
            if not data.active:
                other=await db.scalar(select(User.id).join(UserRole,UserRole.user_id==User.id).join(RolePermission,RolePermission.role_id==UserRole.role_id).join(Permission,Permission.id==RolePermission.permission_id).where(User.id!=user_id,User.is_active.is_(True),User.is_service_account.is_(False),UserRole.scope_department_id.is_(None),Permission.code=='intelligence:admin').limit(1))
                if other is None: raise HTTPException(409,'At least one administrator must remain active')
        if role.code!='demo_admin' and data.active and not requested:
            raise HTTPException(422,'Active staff department required')
        for department_id in requested:
            department=await db.get(Department,department_id)
            if not department or not department.is_active:
                raise HTTPException(422,'Active department required')
        # A scope change cannot strand a designated officer or an assigned pending reviewer.
        active_assignments=(await db.scalars(select(Assignment).where(Assignment.assignee_user_id==user_id,Assignment.status=='assigned'))).all()
        review_departments=(await db.scalars(select(GrievanceCategory.responsible_department_id).select_from(HumanReview).join(Grievance,Grievance.id==HumanReview.subject_id).join(GrievanceCategory,GrievanceCategory.id==Grievance.category_id).where(HumanReview.subject_type=='grievance',HumanReview.assigned_reviewer_id==user_id,HumanReview.status=='pending'))).all()
        required={a.department_id for a in active_assignments}|set(review_departments)
        if required and (not data.active or (requested and not required.issubset(set(requested)))):
            raise HTTPException(409,'Reassign active work or pending reviews before changing staff access')
        before={'active':user.is_active,'department_ids':[str(grant.scope_department_id) for grant,_ in grants if grant.scope_department_id]}
        user.is_active=data.active
        for grant,_ in grants: await db.delete(grant)
        memberships=(await db.scalars(select(DepartmentMembership).where(DepartmentMembership.user_id==user_id))).all()
        for membership in memberships: await db.delete(membership)
        await db.flush()
        # Keep a role marker for disabled legacy accounts, but never activate a global staff grant.
        for department_id in requested or [None]:
            db.add(UserRole(user_id=user_id,role_id=role.id,scope_department_id=department_id))
        for index,department_id in enumerate(requested):
            db.add(DepartmentMembership(user_id=user_id,department_id=department_id,is_primary=index==0))
        db.add(AuditLog(actor_user_id=actor.user_id,actor_type='user',action='identity.staff_account_updated',subject_type='user',subject_id=user_id,before_snapshot=before,after_snapshot={'active':data.active,'department_ids':[str(d) for d in requested]}))
        return {'status':'updated'}
