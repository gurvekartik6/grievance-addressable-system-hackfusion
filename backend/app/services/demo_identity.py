"""Isolated demonstration identities. Never accepted in production."""
from datetime import datetime,timezone,timedelta
from hashlib import scrypt,sha256
from hmac import compare_digest
from secrets import token_bytes
from uuid import UUID
import jwt
from sqlalchemy import select
from backend.app.models.registry import IdempotencyRecord, User, ExternalIdentity
from backend.app.core.config import settings

PROVIDER='isolated_mock'
ISSUER='urn:jansahayak:isolated-demo'
SCOPE='isolated_mock_credential'
DOMAIN='jansahayak.example'
SLUGS=('pwd','waterdept','sanitationdept','healthdept','electricaldept','revenuedept','ruraldept','municipal','wcd','socialjustice','educationdept','transportdept','agriculturedept','animaldept','fooddept','safetydept','womensupport','childprotection','disasterdept','grievancedept')

def enabled():
    return settings.environment=='testing' and settings.isolated_demo_mode

def account_specs(department_codes=None, *, legacy_names=True):
    """Derive isolated staff identities from the supplied master, never real contacts."""
    legacy={f'D{i:03}':slug for i,slug in enumerate(SLUGS,1)}
    codes=list(legacy) if department_codes is None else sorted(department_codes)
    if not codes or len(codes)>100 or len(set(codes))!=len(codes):
        raise ValueError('Expected 1–100 unique source departments')
    for code in codes:
        if not isinstance(code,str) or not code.strip() or len(code)>80:
            raise ValueError('Invalid department identifier')
        slug=legacy.get(code) if legacy_names else None
        slug=slug or 'dept'+sha256(code.encode()).hexdigest()[:24]
        yield (f'{slug}@{DOMAIN}','department',code,'supervisor',f'{slug} supervisor')
        for n in range(1,21):
            yield (f'officer{n:02}{slug}@{DOMAIN}','department',code,'officer',f'{slug} officer {n:02}')
    yield (f'admin@{DOMAIN}','admin',None,'admin','Demo administrator')
    for n in (1,2):
        yield (f'reviewer{n:02}@{DOMAIN}','officer',None,'reviewer',f'Independent reviewer {n:02}')
    yield (f'citizen@{DOMAIN}','citizen',None,'citizen','Demo citizen')

def password_hash(password,salt=None):
    salt=salt or token_bytes(16)
    return salt.hex()+':'+scrypt(password.encode(),salt=salt,n=16384,r=8,p=1,dklen=32,maxmem=64*1024*1024).hex()

def matches(password,stored):
    try:
        salt,_=stored.split(':',1)
        return compare_digest(password_hash(password,bytes.fromhex(salt)),stored)
    except (ValueError,TypeError,AttributeError): return False

def credential_key(email): return sha256(email.encode()).hexdigest()

def issue(user_id, *, credential_hash=None, session_end=None):
    if not enabled(): raise ValueError('Demo disabled')
    now=datetime.now(timezone.utc)
    end=int((now+timedelta(hours=8)).timestamp()) if session_end is None else session_end
    expiry=min(int((now+timedelta(hours=2)).timestamp()),end)
    claims={'sub':str(user_id),'iss':ISSUER,'aud':ISSUER,'iat':now,'exp':expiry,'session_end':end}
    if credential_hash:claims['cv']=sha256(credential_hash.encode()).hexdigest()
    return jwt.encode(claims,settings.demo_signing_key,algorithm='HS256')

def verified_claims(token):
    if not enabled(): raise jwt.InvalidTokenError('Demo disabled')
    data=jwt.decode(token,settings.demo_signing_key,algorithms=['HS256'],issuer=ISSUER,audience=ISSUER,
                    options={'require':['sub','iss','aud','exp','iat','session_end','cv']})
    now=int(datetime.now(timezone.utc).timestamp())
    end=data['session_end']
    version=data['cv']
    if type(end) is not int or end<=now or end>now+8*3600 or data['exp']>end:
        raise jwt.InvalidTokenError('Invalid session lifetime')
    if not isinstance(version,str) or len(version)!=64 or any(c not in '0123456789abcdef' for c in version):
        raise jwt.InvalidTokenError('Invalid credential binding')
    data['sub']=str(UUID(data['sub']))
    return data

def verify(token):
    return verified_claims(token)['sub']

async def credential_current(db, user_id, version):
    if not enabled() or not isinstance(version,str):
        return False
    user=await db.get(User,user_id)
    if not user or not user.is_active or user.is_service_account or not user.email or not user.email.endswith('@'+DOMAIN):
        return False
    row=await db.scalar(select(IdempotencyRecord).where(
        IdempotencyRecord.scope==SCOPE,IdempotencyRecord.idempotency_key==credential_key(user.email),
        IdempotencyRecord.resource_id==user.id,IdempotencyRecord.status=='completed'))
    stored=(row.response_snapshot or {}).get('hash') if row else None
    return isinstance(stored,str) and compare_digest(sha256(stored.encode()).hexdigest(),version)

async def authenticate(db,email,password):
    import asyncio
    email=email.strip().lower()
    row=await db.scalar(select(IdempotencyRecord).where(IdempotencyRecord.scope==SCOPE,IdempotencyRecord.idempotency_key==credential_key(email),IdempotencyRecord.status=='completed'))
    # Equal-cost check for absent accounts.
    stored=(row.response_snapshot or {}).get('hash','') if row else '00'*16+':'+'00'*32
    ok=await asyncio.to_thread(matches,password,stored)
    user=await db.get(User,row.resource_id) if row and ok else None
    if not user or not user.is_active or user.is_service_account or user.email!=email or not email.endswith('@'+DOMAIN):
        return None
    identity=await db.scalar(select(ExternalIdentity.id).where(ExternalIdentity.user_id==user.id,
        ExternalIdentity.provider==PROVIDER,ExternalIdentity.subject==str(user.id)))
    return issue(user.id,credential_hash=stored) if identity and isinstance(stored,str) else None


async def renew(db, token):
    """Renew only a still-valid local login, with an absolute eight-hour lifetime."""
    if not enabled():
        return None
    try:
        data=verified_claims(token)
        uid=UUID(data['sub'])
        now=int(datetime.now(timezone.utc).timestamp())
        end=data['session_end']
        if type(end) is not int or end<=now+60 or end>now+8*3600 or data['exp']>end or data['exp']-now>900:
            return None
    except (jwt.InvalidTokenError,ValueError,TypeError,KeyError):
        return None
    user=await db.get(User,uid)
    if not user or not user.is_active or user.is_service_account or not user.email or not user.email.endswith('@'+DOMAIN):
        return None
    identity=await db.scalar(select(ExternalIdentity.id).where(ExternalIdentity.user_id==uid,
        ExternalIdentity.provider==PROVIDER,ExternalIdentity.subject==str(uid)))
    row=await db.scalar(select(IdempotencyRecord).where(IdempotencyRecord.scope==SCOPE,
        IdempotencyRecord.idempotency_key==credential_key(user.email),IdempotencyRecord.resource_id==uid,
        IdempotencyRecord.status=='completed'))
    stored=(row.response_snapshot or {}).get('hash') if row else None
    if not identity or not isinstance(stored,str) or not isinstance(data['cv'],str) or not compare_digest(sha256(stored.encode()).hexdigest(),data['cv']):
        return None
    return issue(uid,credential_hash=stored,session_end=end)
