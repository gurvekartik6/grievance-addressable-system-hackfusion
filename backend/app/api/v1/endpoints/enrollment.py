"""Single-use enrollment for explicitly invited demonstration staff."""
from hashlib import sha256
from datetime import datetime, timezone, timedelta
from hmac import compare_digest
from secrets import token_urlsafe
from typing import Literal
from fastapi import APIRouter, Depends, HTTPException, Response
from pydantic import BaseModel, ConfigDict, Field, SecretStr
from sqlalchemy import select, text
from sqlalchemy.dialects.postgresql import insert
from backend.app.core.config import settings
from backend.app.core.auth import principal
from backend.app.infrastructure.database.session import get_db_session
from backend.app.models.registry import IdempotencyRecord, Role, RolePermission, Permission, UserRole, User, Citizen, AuditLog, OfficerProfile

router = APIRouter()
GRANTS = {
    'officer': {'review:decide', 'review:sensitive'},
    'department': {'execution:write', 'review:sensitive'},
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
        await ensure_demo_role(db, data.portal)
        invite = IdempotencyRecord(scope='staff_enrollment', idempotency_key=digest,
            request_hash=digest, status='pending', response_snapshot={'portal': data.portal}, expires_at=expires)
        db.add(invite)
        await db.flush()
        db.add(AuditLog(actor_user_id=actor.user_id, actor_type='user', action='identity.staff_invitation_issued',
            subject_type='staff_invitation', subject_id=invite.id, after_snapshot={'portal': data.portal, 'expires_at': expires.isoformat()}))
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
        if not invite or invite.status != 'pending' or not invite.expires_at or invite.expires_at <= datetime.now(timezone.utc) or invite.response_snapshot != {'portal': data.portal}:
            raise HTTPException(403, 'Invalid or expired invitation')
        roles = (await db.scalars(select(Role.code).join(UserRole, UserRole.role_id == Role.id).where(UserRole.user_id == user.id))).all()
        if set(roles) != {'self_registered_citizen'} or await db.scalar(select(Citizen.id).where(Citizen.user_id == user.id)):
            raise HTTPException(409, 'Use a separate account without a citizen profile')
        role = await ensure_demo_role(db, data.portal)
        user.display_name = data.display_name.strip()
        # Replace only this fresh account's bootstrap grant; preserve existing citizen accounts.
        bootstrap = await db.scalar(select(UserRole).join(Role, UserRole.role_id == Role.id).where(UserRole.user_id == user.id, Role.code == 'self_registered_citizen'))
        if not bootstrap:
            raise HTTPException(409, 'Enrollment unavailable')
        await db.delete(bootstrap)
        db.add(UserRole(user_id=user.id, role_id=role.id))
        if data.portal in ('officer','department'):
            db.add(OfficerProfile(user_id=user.id, designation='Demonstration '+data.portal))
        invite.status = 'completed'
        invite.resource_type = 'user'
        invite.resource_id = user.id
        db.add(AuditLog(actor_user_id=user.id, actor_type='user', action='identity.staff_enrolled', subject_type='user', subject_id=user.id, after_snapshot={'portal':data.portal, 'role':role.code}))
        return {'portal':data.portal, 'status':'enrolled'}
