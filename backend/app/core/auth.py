"""Verify external access tokens; resolve permissions from local role assignments."""
from dataclasses import dataclass
from uuid import UUID
import asyncio
import jwt
from backend.app.core.oidc import decode_access
from fastapi import Depends, HTTPException
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from sqlalchemy import select
from backend.app.core.config import settings
from backend.app.infrastructure.database.session import AsyncSessionFactory
from backend.app.models.registry import User, ExternalIdentity, UserRole, RolePermission, Permission

bearer = HTTPBearer(auto_error=False)

@dataclass(frozen=True)
class Principal:
    grants: frozenset[tuple[str, UUID | None]]

    user_id: UUID | None = None

    def allows(self, capability, department=None):
        return (capability, None) in self.grants or (department is not None and (capability, department) in self.grants)

async def verify_token(credentials: HTTPAuthorizationCredentials | None = Depends(bearer)):
    if not credentials:
        raise HTTPException(401, 'Bearer token required', headers={'WWW-Authenticate': 'Bearer'})
    if not all((settings.oidc_issuer, settings.oidc_audience, settings.oidc_public_key or settings.oidc_jwks_url)):
        raise HTTPException(503, 'Identity provider not configured')
    try:
        claims = await asyncio.to_thread(decode_access, credentials.credentials, settings)
        if not isinstance(claims['sub'], str) or not claims['sub']:
            raise jwt.InvalidTokenError('Invalid subject')
        return claims['sub']
    except jwt.PyJWKClientConnectionError:
        raise HTTPException(503, "Identity provider unavailable") from None
    except (jwt.InvalidTokenError, jwt.PyJWKClientError, ValueError):
        raise HTTPException(401, 'Invalid access token', headers={'WWW-Authenticate': 'Bearer'}) from None

async def principal(subject=Depends(verify_token)):
    # Separate short-lived read session avoids autobegin conflicts with write services.
    if AsyncSessionFactory is None:
        raise HTTPException(503, "Identity store unavailable")
    async with AsyncSessionFactory() as session:
        query = select(Permission.code, UserRole.scope_department_id).select_from(User).join(
            ExternalIdentity, ExternalIdentity.user_id == User.id).join(UserRole, UserRole.user_id == User.id).join(
            RolePermission, RolePermission.role_id == UserRole.role_id).join(Permission, Permission.id == RolePermission.permission_id).where(
            User.is_active.is_(True), ExternalIdentity.provider == settings.oidc_provider, ExternalIdentity.subject == subject)
        user_id = await session.scalar(select(User.id).join(ExternalIdentity, ExternalIdentity.user_id == User.id).where(User.is_active.is_(True), User.is_service_account.is_(False), ExternalIdentity.provider == settings.oidc_provider, ExternalIdentity.subject == subject))
        if user_id is None:
            raise HTTPException(403, "Identity not provisioned")
        return Principal(frozenset(tuple(row) for row in (await session.execute(query.where(User.id == user_id))).all()), user_id)
    raise HTTPException(503, 'Identity store unavailable')

def require(capability):
    async def check(actor: Principal = Depends(principal)):
        if not actor.allows(capability):
            raise HTTPException(403, 'Permission denied')
    return check

async def department_write(department_id: UUID, actor: Principal = Depends(principal)):
    if not actor.allows('department:write', department_id):
        raise HTTPException(403, 'Permission denied')
