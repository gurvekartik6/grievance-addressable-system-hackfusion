"""Single-use enrollment for explicitly invited demonstration staff."""
from hashlib import sha256
from datetime import datetime, timezone
from typing import Literal
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, ConfigDict, Field, SecretStr
from sqlalchemy import select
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

@router.post('/workspace/enroll')
async def enroll(data: Enrollment, actor=Depends(principal), db=Depends(get_db_session)):
    if not actor.user_id or not actor.allows('citizen:self'):
        raise HTTPException(403, 'Enrollment unavailable')
    code = data.invitation.get_secret_value()
    if not 24 <= len(code) <= 128 or not data.display_name.strip():
        raise HTTPException(403, 'Invalid invitation')
    digest = sha256(code.encode()).hexdigest()
    async with db.begin():
        user = await db.scalar(select(User).where(User.id == actor.user_id).with_for_update())
        if not user or not user.is_active or user.is_service_account:
            raise HTTPException(403, 'Enrollment unavailable')
        invite = await db.scalar(select(IdempotencyRecord).where(
            IdempotencyRecord.scope == 'staff_enrollment',
            IdempotencyRecord.idempotency_key == digest).with_for_update())
        if not invite or invite.status != 'pending' or not invite.expires_at or invite.expires_at <= datetime.now(timezone.utc) or invite.response_snapshot != {'portal': data.portal}:
            raise HTTPException(403, 'Invalid or expired invitation')
        roles = (await db.scalars(select(Role.code).join(UserRole, UserRole.role_id == Role.id).where(UserRole.user_id == user.id))).all()
        if set(roles) != {'self_registered_citizen'} or await db.scalar(select(Citizen.id).where(Citizen.user_id == user.id)):
            raise HTTPException(409, 'Use a separate account without a citizen profile')
        role = await db.scalar(select(Role).where(Role.code == 'demo_' + data.portal))
        if not role:
            raise HTTPException(503, 'Staff enrollment unavailable')
        grants = set((await db.scalars(select(Permission.code).join(RolePermission, RolePermission.permission_id == Permission.id).where(RolePermission.role_id == role.id))).all())
        if grants != GRANTS[data.portal]:
            raise HTTPException(503, 'Staff enrollment unavailable')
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
