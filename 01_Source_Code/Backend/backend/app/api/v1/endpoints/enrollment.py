"""Verified staff enrollment and administrator-confirmed account migration."""
from hashlib import sha256
from datetime import datetime, timezone, timedelta
from hmac import compare_digest
from secrets import token_urlsafe
from typing import Literal
from uuid import UUID
from fastapi import APIRouter, Depends, HTTPException, Response
from pydantic import BaseModel, ConfigDict, Field, SecretStr
from sqlalchemy import func, select, text
from sqlalchemy.dialects.postgresql import insert
from backend.app.core.config import settings
from backend.app.core.auth import principal
from backend.app.infrastructure.database.session import get_db_session
from backend.app.models.registry import IdempotencyRecord, Role, RolePermission, Permission, UserRole, User, Citizen, AuditLog, Department, DepartmentMembership, Assignment, HumanReview, Grievance, GrievanceCategory, ExternalIdentity, OfficerProfile, OutboxEvent

from backend.app.services.staff_email import has_pending_invite, normalize_email
from backend.app.services.staff_roles import (
    GRANTS, MANAGED, LEGACY, OFFICERS, check_slot, set_membership, record_email,
)

router = APIRouter()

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
    email: str | None = Field(default=None, min_length=3, max_length=254)


async def enrollment_lock(db):
    await db.execute(text("SELECT pg_advisory_xact_lock(9050602)"))


async def ensure_demo_role(db, portal):
    code = 'demo_admin' if portal=='admin' else 'staff_'+portal
    grants_for_role=GRANTS.get(portal)
    # Keep the historic 424-account regression fixture isolated from real staff.
    if settings.isolated_demo_mode and portal=='fixture_reviewer':
        grants_for_role={'review:decide','review:sensitive'}
    if settings.isolated_demo_mode and portal in ('field','supervisor'):
        portal='officer' if portal=='field' else 'department'
        code='demo_field' if portal=='officer' else 'demo_supervisor'
        grants_for_role=GRANTS[portal] | ({'department:supervise'} if portal=='department' else set())
    if not grants_for_role:
        raise HTTPException(422,'Invalid staff role')
    created = await db.scalar(insert(Role).values(code=code, name='JanSahayak ' + portal)
        .on_conflict_do_nothing(index_elements=['code']).returning(Role.id))
    role = await db.scalar(select(Role).where(Role.code == code))
    if created is not None:
        names = sorted(grants_for_role)
        await db.execute(insert(Permission).values([dict(code=name) for name in names])
                         .on_conflict_do_nothing(index_elements=['code']))
        ids = (await db.scalars(select(Permission.id).where(Permission.code.in_(names)))).all()
        db.add_all([RolePermission(role_id=role.id, permission_id=pid) for pid in ids])
        await db.flush()
    grants = set((await db.scalars(select(Permission.code).join(RolePermission, RolePermission.permission_id == Permission.id).where(RolePermission.role_id == role.id))).all())
    if grants != grants_for_role:
        raise HTTPException(503, 'Staff enrollment unavailable')
    return role


@router.post('/admin/staff-invitations', status_code=201)
async def issue_invitation(data: InvitationRequest, response: Response, actor=Depends(principal), db=Depends(get_db_session)):
    if not actor.user_id or not actor.allows('intelligence:admin'):
        raise HTTPException(403, 'Administrator permission required')
    email = None
    if data.portal != 'admin':
        email = normalize_email(data.email)
        if not email:
            raise HTTPException(422, 'Valid operational email required')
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
        await check_slot(db,data.portal,data.department_id)
        if email:
            if await db.scalar(select(User.id).where(func.lower(User.email) == email)):
                raise HTTPException(409, 'Staff email already assigned')
            pending_email = await db.scalar(select(IdempotencyRecord.id).where(
                IdempotencyRecord.scope == 'staff_email_approval',
                IdempotencyRecord.status == 'pending',
                IdempotencyRecord.response_snapshot['email'].astext == email,
            ).limit(1))
            if pending_email or await has_pending_invite(db,email):
                raise HTTPException(409, 'Staff email already approved')
        await ensure_demo_role(db, data.portal)
        invite = IdempotencyRecord(scope='staff_enrollment', idempotency_key=digest,
            request_hash=digest, status='pending', response_snapshot={
                'model':43,
                'portal': data.portal,
                **({'department_id':str(data.department_id)} if data.department_id else {}),
                **({'email':email} if email else {}),
            }, expires_at=expires)
        db.add(invite)
        await db.flush()
        db.add(AuditLog(actor_user_id=actor.user_id, actor_type='user', action='identity.staff_invitation_issued',
            subject_type='staff_invitation', subject_id=invite.id, after_snapshot={'portal': data.portal, 'department_id':str(data.department_id) if data.department_id else None, 'expires_at': expires.isoformat()}))
    response.headers['Cache-Control'] = 'no-store'
    return {'id':str(invite.id), 'invitation': code, 'portal': data.portal, 'expires_at': expires}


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
    code = data.invitation.get_secret_value().strip()
    if not 24 <= len(code) <= 128 or not data.display_name.strip():
        raise HTTPException(403, 'Invalid, expired, already used, or wrong-role invitation. Ask your administrator for a new code.')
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
        if not invite or invite.status != 'pending' or not invite.expires_at or invite.expires_at <= datetime.now(timezone.utc):
            raise HTTPException(403, 'Invalid, expired, already used, or wrong-role invitation. Ask your administrator for a new code.')
        snapshot = invite.response_snapshot or {}
        if snapshot.get('portal') != data.portal:
            # A role hint is only for the verified recipient of a valid code.
            email = normalize_email(actor.verified_email)
            if email and email == snapshot.get('email') and snapshot.get('model')==43:
                if snapshot.get('portal')=='department':
                    raise HTTPException(403, 'Use the Department administrator portal for this code.')
                if snapshot.get('portal')=='officer':
                    raise HTTPException(403, 'Use the Officer portal for this code.')
            raise HTTPException(403, 'Invalid, expired, already used, or wrong-role invitation. Ask your administrator for a new code.')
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
        if data.portal=='admin':
            if invite.scope!='staff_bootstrap':
                raise HTTPException(403,'Only initial administrator setup is supported')
        else:
            if invite.response_snapshot.get('model')!=43:
                raise HTTPException(409,'Reissue the invitation for the new staff role')
            invited_email=normalize_email((invite.response_snapshot or {}).get('email'))
            if not invited_email:
                raise HTTPException(409,'Reissue the invitation for the new staff role')
            if not normalize_email(actor.verified_email):
                raise HTTPException(403,'Verified sign-in email required')
            if normalize_email(actor.verified_email)!=invited_email:
                raise HTTPException(403,'Sign in with the verified email used for this invitation.')
            await check_slot(db,data.portal,department_id,consuming=invite.id)
        await record_email(db,user,actor.verified_email)
        # Close a conflicting pre-fix direct approval without granting it.
        stale = await db.scalar(select(IdempotencyRecord).where(
            IdempotencyRecord.scope=='staff_email_approval',
            IdempotencyRecord.status=='pending',
            IdempotencyRecord.response_snapshot['email'].astext==user.email,
        ).with_for_update().limit(1))
        if stale:
            stale.status='revoked'
            db.add(AuditLog(actor_user_id=user.id,actor_type='user',action='identity.staff_email_superseded',
                subject_type='staff_email_approval',subject_id=stale.id))
        role = await ensure_demo_role(db, data.portal)
        user.display_name = data.display_name.strip()
        # Replace only this fresh account's bootstrap grant; preserve existing citizen accounts.
        bootstrap = await db.scalar(select(UserRole).join(Role, UserRole.role_id == Role.id).where(UserRole.user_id == user.id, Role.code == 'self_registered_citizen'))
        if not bootstrap:
            raise HTTPException(409, 'Enrollment unavailable')
        await db.delete(bootstrap)
        db.add(UserRole(user_id=user.id, role_id=role.id,scope_department_id=department_id))
        if department_id:
            await set_membership(db,user,department_id,data.portal)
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
    r = IdempotencyRecord
    current = (r.status=='pending') & r.expires_at.is_not(None) & (r.expires_at>now)
    # Keep every active code manageable, even when expired history exceeds the page size.
    removed = select(AuditLog.subject_id).where(AuditLog.action=='identity.staff_invitation_hidden', AuditLog.subject_id.is_not(None))
    recent = select(r.id).where(r.scope=='staff_enrollment', r.id.not_in(removed)).order_by(r.created_at.desc(), r.id).limit(500)
    rows = (await db.scalars(select(r).where(r.scope=='staff_enrollment', r.id.not_in(removed), current | r.id.in_(recent))
            .order_by(current.desc(), r.created_at.desc(), r.id))).all()
    return [{'id':str(x.id),'model':(x.response_snapshot or {}).get('model'),'portal':(x.response_snapshot or {}).get('portal'),
        'department_id':(x.response_snapshot or {}).get('department_id'),
        'email':(x.response_snapshot or {}).get('email'),
        'status':'expired' if x.status=='pending' and (not x.expires_at or x.expires_at<=now) else x.status,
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


@router.post('/admin/staff-invitations/{invitation_id}/remove-from-history')
async def remove_invitation_history(invitation_id:UUID,actor=Depends(principal),db=Depends(get_db_session)):
    require_admin(actor)
    async with db.begin():
        await enrollment_lock(db)
        invite=await db.scalar(select(IdempotencyRecord).where(IdempotencyRecord.scope=='staff_enrollment',IdempotencyRecord.id==invitation_id).with_for_update())
        now=datetime.now(timezone.utc)
        if not invite or not (invite.status=='revoked' or (invite.status=='pending' and (not invite.expires_at or invite.expires_at<=now))):
            raise HTTPException(409,'Only revoked or expired invitations can be removed')
        existing=await db.scalar(select(AuditLog.id).where(AuditLog.action=='identity.staff_invitation_hidden',AuditLog.subject_id==invite.id).limit(1))
        if not existing:
            db.add(AuditLog(actor_user_id=actor.user_id,actor_type='user',action='identity.staff_invitation_hidden',subject_type='staff_invitation',subject_id=invite.id))
        return {'status':'removed'}


@router.get('/admin/staff-accounts')
async def staff_accounts(actor=Depends(principal),db=Depends(get_db_session)):
    require_admin(actor)
    hidden=select(AuditLog.subject_id).where(AuditLog.action=='identity.inactive_staff_hidden',AuditLog.subject_id.is_not(None))
    rows=(await db.execute(select(User,UserRole,Role).join(UserRole,UserRole.user_id==User.id).join(Role,Role.id==UserRole.role_id).where(Role.code.in_(MANAGED),User.is_service_account.is_(False),User.is_active.is_(True) | User.id.not_in(hidden)).order_by(User.display_name,User.id))).all()
    accounts={}
    for u,grant,role in rows:
        entry=accounts.setdefault(u.id,{'id':str(u.id),'name':u.display_name,'active':u.is_active,'email':u.email,'legacy':role.code in LEGACY,'protected':role.code=='staff_restricted_officer','portal':'admin' if role.code=='demo_admin' else 'department' if role.code=='staff_department' else 'officer' if role.code in OFFICERS else 'pending','department_id':str(grant.scope_department_id) if grant.scope_department_id else None,'department_ids':[],'global_scope':False,'self':u.id==actor.user_id})
        if grant.scope_department_id: entry['department_ids'].append(str(grant.scope_department_id))
        else: entry['global_scope']=True
    identities=(await db.execute(select(ExternalIdentity.user_id,ExternalIdentity.provider,ExternalIdentity.subject)
        .where(ExternalIdentity.user_id.in_(accounts)))).all() if accounts else []
    for uid,provider,subject in identities:
        if accounts[uid]['legacy']:
            accounts[uid].setdefault('identities',[]).append({'provider':provider,'subject':subject})
    return list(accounts.values())


@router.post('/admin/staff-accounts/{user_id}/remove-from-list')
async def remove_inactive_staff(user_id:UUID,actor=Depends(principal),db=Depends(get_db_session)):
    require_admin(actor)
    if actor.user_id==user_id:
        raise HTTPException(403,'Cannot modify your own administrator account')
    async with db.begin():
        await enrollment_lock(db)
        user=await db.scalar(select(User).where(User.id==user_id,User.is_service_account.is_(False)).with_for_update())
        roles=set((await db.scalars(select(Role.code).join(UserRole,UserRole.role_id==Role.id).where(UserRole.user_id==user_id))).all())
        if not user or user.is_active or not roles or not roles.issubset(MANAGED - {'demo_admin'}) or await db.scalar(select(Citizen.id).where(Citizen.user_id==user_id)):
            raise HTTPException(409,'Only inactive staff accounts can be removed')
        existing=await db.scalar(select(AuditLog.id).where(AuditLog.action=='identity.inactive_staff_hidden',AuditLog.subject_id==user_id).limit(1))
        if not existing:
            db.add(AuditLog(actor_user_id=actor.user_id,actor_type='user',action='identity.inactive_staff_hidden',subject_type='user',subject_id=user_id))
        return {'status':'removed'}


@router.post('/admin/staff-accounts/{user_id}/retire-legacy')
async def retire_legacy(user_id:UUID,actor=Depends(principal),db=Depends(get_db_session)):
    require_admin(actor)
    if actor.user_id==user_id:
        raise HTTPException(403,'Cannot modify your own administrator account')
    async with db.begin():
        await enrollment_lock(db)
        # Match the case-before-user lock ordering used by assignment changes.
        cases=(await db.execute(select(Grievance,Assignment).join(Assignment,Assignment.grievance_id==Grievance.id)
            .where(Assignment.assignee_user_id==user_id,Assignment.status=='assigned')
            .order_by(Grievance.id,Assignment.id).with_for_update())).all()
        user=await db.scalar(select(User).where(User.id==user_id,User.is_service_account.is_(False)).with_for_update())
        roles=(await db.scalars(select(Role.code).join(UserRole,UserRole.role_id==Role.id)
            .where(UserRole.user_id==user_id))).all()
        if not user or not roles or not set(roles).issubset(LEGACY) or await db.scalar(select(Citizen.id).where(Citizen.user_id==user_id)):
            raise HTTPException(404,'Managed staff account unavailable')
        if not user.is_active:
            return {'status':'inactive','returned':0,'preserved_resolutions':0,'released_reviews':0}
        current=(await db.scalars(select(Assignment.id).where(Assignment.assignee_user_id==user_id,Assignment.status=='assigned'))).all()
        if set(current)!={a.id for _,a in cases}:
            raise HTTPException(409,'Version conflict')
        returned=preserved=0
        for g,a in cases:
            if g.status in ('assigned','in_progress','awaiting_dependency'):
                a.assignee_user_id=None
                a.accepted_at=None
                a.version+=1
                g.version+=1
                returned+=1
                db.add(OutboxEvent(aggregate_type='grievance',aggregate_id=g.id,event_type='execution.assignment_unavailable',payload={'version':g.version}))
                db.add(AuditLog(actor_user_id=actor.user_id,actor_type='user',action='execution.officer_released',subject_type='grievance',subject_id=g.id,after_snapshot={'assignment_id':str(a.id),'version':g.version,'previous_assignee':str(user_id)}))
            else:
                # Historical and proposed resolutions retain attribution and their lifecycle.
                preserved+=1
        reviews=(await db.scalars(select(HumanReview).where(HumanReview.assigned_reviewer_id==user_id,HumanReview.status=='pending').with_for_update())).all()
        for review in reviews:
            review.assigned_reviewer_id=None
        user.is_active=False
        profile=await db.scalar(select(OfficerProfile).where(OfficerProfile.user_id==user_id).with_for_update())
        if profile:
            profile.is_available=False
        db.add(AuditLog(actor_user_id=actor.user_id,actor_type='user',action='identity.legacy_staff_retired',subject_type='user',subject_id=user_id,after_snapshot={'returned':returned,'preserved_resolutions':preserved,'released_reviews':len(reviews)}))
        return {'status':'inactive','returned':returned,'preserved_resolutions':preserved,'released_reviews':len(reviews)}


class StaffUpdate(BaseModel):
    model_config=ConfigDict(extra='forbid')
    active: bool
    portal: Literal["officer","department"] | None = None
    protected: bool = False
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
        if not user or not grants or len({role.code for _,role in grants})!=1 or grants[0][1].code not in MANAGED or await db.scalar(select(Citizen.id).where(Citizen.user_id==user_id)):
            raise HTTPException(404,'Managed staff account unavailable')
        role=grants[0][1]
        requested=list(dict.fromkeys(data.department_ids if data.department_ids is not None else ([data.department_id] if data.department_id else [])))
        if role.code=='demo_admin':
            raise HTTPException(403,'Administrator access cannot be changed here')
        if len(requested)!=1:
            raise HTTPException(422,'Choose exactly one department')
        if role.code in LEGACY and not data.portal:
            raise HTTPException(422,'Confirm the new staff role')
        portal=data.portal or ('department' if role.code=='staff_department' else 'officer')
        if not data.active:
            department = await db.get(Department, requested[0])
            if not department or not department.is_active:
                raise HTTPException(422,'Active staff department required')
        if data.active:
            if not user.email: raise HTTPException(409,'Verified sign-in email required')
            await check_slot(db,portal,requested[0],exclude=user.id)
        if portal=='officer' and (data.protected or (not data.portal and role.code=='staff_restricted_officer')):
            portal='restricted_officer'
        new_role=await ensure_demo_role(db,portal)
        # A scope change cannot strand a designated officer or an assigned pending reviewer.
        active_assignments=(await db.scalars(select(Assignment).where(Assignment.assignee_user_id==user_id,Assignment.status=='assigned'))).all()
        review_departments=(await db.scalars(select(GrievanceCategory.responsible_department_id).select_from(HumanReview).join(Grievance,Grievance.id==HumanReview.subject_id).join(GrievanceCategory,GrievanceCategory.id==Grievance.category_id).where(HumanReview.subject_type=='grievance',HumanReview.assigned_reviewer_id==user_id,HumanReview.status=='pending'))).all()
        required={a.department_id for a in active_assignments}|set(review_departments)
        if (required and (not data.active or not required.issubset(set(requested)))) or (active_assignments and portal=='department') or (review_departments and portal!='department'):

            raise HTTPException(409,'Reassign active work or pending reviews before changing staff access')
        if active_assignments and portal=='officer':
            # A permission change must never strand protected work.
            protected=await db.scalar(select(Grievance.id).join(GrievanceCategory,GrievanceCategory.id==Grievance.category_id)
                .where(Grievance.id.in_([a.grievance_id for a in active_assignments]),
                    Grievance.is_sensitive | Grievance.identity_hidden | GrievanceCategory.sensitive | GrievanceCategory.identity_hiding).limit(1))
            if protected:
                raise HTTPException(409,'Reassign active work or pending reviews before changing staff access')
        before={'role':role.code,'active':user.is_active,'department_ids':[str(grant.scope_department_id) for grant,_ in grants if grant.scope_department_id]}
        user.is_active=data.active
        for grant,_ in grants: await db.delete(grant)
        memberships=(await db.scalars(select(DepartmentMembership).where(DepartmentMembership.user_id==user_id))).all()
        for membership in memberships: await db.delete(membership)
        await db.flush()
        db.add(UserRole(user_id=user_id,role_id=new_role.id,scope_department_id=requested[0]))
        await set_membership(db,user,requested[0],portal)
        db.add(AuditLog(actor_user_id=actor.user_id,actor_type='user',action='identity.staff_account_updated',subject_type='user',subject_id=user_id,before_snapshot=before,after_snapshot={'role':new_role.code,'active':data.active,'department_ids':[str(d) for d in requested]}))
        return {'status':'updated'}

