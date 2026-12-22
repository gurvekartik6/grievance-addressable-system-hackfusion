"""Verify external access tokens; resolve permissions from local role assignments."""
from dataclasses import dataclass
from uuid import UUID
import asyncio
import jwt
from backend.app.core.oidc import decode_access
from fastapi import Depends, HTTPException, Request
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from sqlalchemy import select, text
from backend.app.core.config import settings
from backend.app.infrastructure.database.session import AsyncSessionFactory
from backend.app.models.registry import User, ExternalIdentity, UserRole, RolePermission, Permission, Role

bearer = HTTPBearer(auto_error=False)

class VerifiedSubject(str):
    def __new__(cls,subject,email=None):
        obj=super().__new__(cls,subject);obj.email=email;return obj

@dataclass(frozen=True)
class Principal:
    grants: frozenset[tuple[str, UUID | None]]

    user_id: UUID | None = None
    verified_email: str | None = None

    def allows(self, capability, department=None):
        return (capability, None) in self.grants or (department is not None and (capability, department) in self.grants)

async def verify_token(credentials: HTTPAuthorizationCredentials | None = Depends(bearer), request: Request = None):
    if not credentials:
        raise HTTPException(401, 'Bearer token required', headers={'WWW-Authenticate': 'Bearer'})
    if len(credentials.credentials)>8192:
        raise HTTPException(401,'Invalid access token',headers={'WWW-Authenticate':'Bearer'})
    from backend.app.services.demo_identity import enabled,verified_claims,ISSUER,PROVIDER
    if enabled():
        try:
            untrusted=jwt.decode(credentials.credentials,options={'verify_signature':False})
            if untrusted.get('iss')==ISSUER:
                claims=verified_claims(credentials.credentials)
                subject=VerifiedSubject(claims['sub']);subject.provider=PROVIDER;subject.credential_version=claims['cv'];return subject
        except (jwt.InvalidTokenError,ValueError,TypeError):
            raise HTTPException(401,'Invalid access token') from None
    if not all((settings.oidc_issuer, settings.oidc_audience, settings.oidc_public_key or settings.oidc_jwks_url)):
        raise HTTPException(503, 'Identity provider not configured')
    try:
        claims = await asyncio.to_thread(decode_access, credentials.credentials, settings)
        if not isinstance(claims['sub'], str) or not claims['sub'] or len(claims['sub'])>255:
            raise jwt.InvalidTokenError('Invalid subject')
        from backend.app.services.staff_email import verified_email
        email=verified_email(claims,settings)
        # Auth0 access tokens may omit email metadata or retain the old
        # verification state until renewal. Only the configured issuer can
        # confirm a current verified email for this exact subject.
        path = request.url.path if request else ''
        enrollment = path.endswith('/workspace/enroll')
        scopes = set(str(claims.get('scope','')).split())
        aud = claims.get('aud')
        audiences = [aud] if isinstance(aud, str) else aud if isinstance(aud, list) else []
        userinfo_audience = settings.oidc_issuer.rstrip('/') + '/userinfo'
        can_query = bool(scopes.intersection({'openid','email'}) or userinfo_audience in audiences)
        if not email and (can_query or enrollment):
            from backend.app.core.verified_identity import userinfo_email
            email=await asyncio.to_thread(userinfo_email,settings.oidc_issuer,credentials.credentials,claims['sub'])
        if enrollment:
            from backend.app.core.logging import get_logger
            get_logger(__name__).info('Staff enrollment identity: verified_email=%s userinfo_capability=%s',
                                      bool(email), can_query)
        return VerifiedSubject(claims['sub'],email)
    except jwt.PyJWKClientConnectionError:
        raise HTTPException(503, "Identity provider unavailable") from None
    except (jwt.InvalidTokenError, jwt.PyJWKClientError, ValueError):
        raise HTTPException(401, 'Invalid access token', headers={'WWW-Authenticate': 'Bearer'}) from None

async def provision_citizen(session, subject):
    """Serialize first-login provisioning; never alter an existing identity."""
    if len(subject) > 255:
        raise HTTPException(403, "Invalid identity")
    await session.execute(text("SELECT pg_advisory_xact_lock(9050601)"))
    existing = await session.scalar(select(ExternalIdentity).where(
        ExternalIdentity.provider == settings.oidc_provider,
        ExternalIdentity.subject == subject))
    if existing is not None:
        return
    role = await session.scalar(select(Role).where(Role.code == "self_registered_citizen"))
    if role is None:
        raise HTTPException(503, "Citizen registration unavailable")
    codes = set((await session.scalars(select(Permission.code).join(
        RolePermission, RolePermission.permission_id == Permission.id).where(
        RolePermission.role_id == role.id))).all())
    if codes != {"citizen:self"}:
        raise HTTPException(503, "Citizen registration unavailable")
    email = getattr(subject, "email", None)
    if email:
        from backend.app.services.staff_email import normalize_email
        email = normalize_email(email)
        if email and await session.scalar(select(User.id).where(User.email == email)):
            raise HTTPException(409, "Verified email is already linked to another account")
    user = User(email=email, display_name="Citizen", preferred_language="en", is_active=True, is_service_account=False)
    session.add(user)
    await session.flush()
    session.add_all([
        ExternalIdentity(user_id=user.id, provider=settings.oidc_provider, subject=subject),
        UserRole(user_id=user.id, role_id=role.id),
    ])
    await session.commit()


async def principal(subject=Depends(verify_token)):
    from backend.app.core.rate_limits import take_quota
    await take_quota(subject,'authenticated',120)
    # Separate short-lived read session avoids autobegin conflicts with write services.
    if AsyncSessionFactory is None:
        raise HTTPException(503, "Identity store unavailable")
    provider=getattr(subject,'provider',settings.oidc_provider)
    async with AsyncSessionFactory() as session:
        from backend.app.services.staff_email import APPROVAL_SCOPE, bind_approved_email, key
        from backend.app.models.registry import IdempotencyRecord
        identity = select(User.id).join(ExternalIdentity, ExternalIdentity.user_id == User.id).where(
            User.is_active.is_(True), User.is_service_account.is_(False),
            ExternalIdentity.provider == provider, ExternalIdentity.subject == subject)
        email = getattr(subject, 'email', None)
        from backend.app.services.demo_identity import PROVIDER, credential_current
        from backend.app.services.staff_roles import LEGACY
        from backend.app.models.registry import Department
        # Common path: resolve identity and scoped grants in one round trip.
        if provider != PROVIDER:
            fast = identity.add_columns(Permission.code, UserRole.scope_department_id, Role.code).outerjoin(UserRole, UserRole.user_id == User.id).outerjoin(Role, Role.id == UserRole.role_id).outerjoin(RolePermission, RolePermission.role_id == Role.id).outerjoin(Permission, Permission.id == RolePermission.permission_id)
            if email:
                pending = select(IdempotencyRecord.id).where(IdempotencyRecord.scope == APPROVAL_SCOPE, IdempotencyRecord.idempotency_key == key(email), IdempotencyRecord.status == 'pending').exists()
                fast = fast.where(User.email == email, ~pending)
            fast = fast.add_columns((UserRole.scope_department_id.is_(None) | UserRole.scope_department_id.in_(select(Department.id).where(Department.is_active.is_(True)))).label('scope_active'))
            resolved = (await session.execute(fast)).all()
            if resolved:
                uid = resolved[0][0]
                grants = frozenset((code, scope) for _, code, scope, role, active in resolved if code is not None and active and role not in LEGACY)
                return Principal(grants, uid, email)
        if email:
            # Resolve the usual unchanged identity and pending enrollment check together.
            # The locked enrollment path remains authoritative for any change.
            pending = select(IdempotencyRecord.id).where(
                IdempotencyRecord.scope == APPROVAL_SCOPE,
                IdempotencyRecord.idempotency_key == key(email),
                IdempotencyRecord.status == 'pending').exists()
            user_id = await session.scalar(identity.where(User.email == email, ~pending))
            if user_id is None:
                from backend.app.services.staff_roles import sync_email
                await sync_email(session,str(subject),provider,email)
                await bind_approved_email(session,str(subject),email,provider)
                user_id = await session.scalar(identity)
        else:
            user_id = await session.scalar(identity)
        query = select(Permission.code, UserRole.scope_department_id).select_from(User).join(
            ExternalIdentity, ExternalIdentity.user_id == User.id).join(UserRole, UserRole.user_id == User.id).join(
            RolePermission, RolePermission.role_id == UserRole.role_id).join(Permission, Permission.id == RolePermission.permission_id).where(
            User.is_active.is_(True), ExternalIdentity.provider == provider, ExternalIdentity.subject == subject)
        if user_id is None and provider==settings.oidc_provider and settings.oidc_auto_provision_citizens:
            await provision_citizen(session, subject)
            user_id = await session.scalar(identity)
        if user_id is None:
            raise HTTPException(403, "Identity not provisioned")
        from backend.app.services.demo_identity import PROVIDER, credential_current
        if provider==PROVIDER and not await credential_current(session,user_id,getattr(subject,'credential_version',None)):
            raise HTTPException(401,'Session expired; sign in again')
        from backend.app.services.staff_roles import LEGACY
        from backend.app.models.registry import Department
        rows=(await session.execute(query.add_columns(Role.code).join(Role,Role.id==UserRole.role_id)
            .where(User.id == user_id, UserRole.scope_department_id.is_(None) |
                   UserRole.scope_department_id.in_(select(Department.id).where(Department.is_active.is_(True)))))).all()
        # Unmapped legacy grants stay in the audit trail until explicitly confirmed.
        grants=frozenset((code,scope) for code,scope,role in rows if provider==PROVIDER or role not in LEGACY)
        return Principal(grants, user_id, getattr(subject, 'email', None))
    raise HTTPException(503, 'Identity store unavailable')

def require(capability):
    async def check(actor: Principal = Depends(principal)):
        if not actor.allows(capability):
            raise HTTPException(403, 'Permission denied')
    return check

async def department_write(department_id: UUID, actor: Principal = Depends(principal)):
    if not actor.allows('department:write', department_id):
        raise HTTPException(403, 'Permission denied')
