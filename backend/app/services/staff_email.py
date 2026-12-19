"""Verified staff access and non-operational source directory import."""
import csv
import re
from hashlib import sha256
from pathlib import Path
from uuid import UUID
from sqlalchemy import select,text
from sqlalchemy.dialects.postgresql import insert
from fastapi import HTTPException
from backend.app.models.registry import User,ExternalIdentity,UserRole,Department,DepartmentMembership,OfficerProfile,IdempotencyRecord,AuditLog

APPROVAL_SCOPE='staff_email_approval'
DIRECTORY_SCOPE='department_contact_directory'

def normalize_email(value):
    if not isinstance(value,str): return None
    value=value.strip().lower()
    if len(value)>254 or not re.fullmatch(r"[a-z0-9.!#$%&'*+/=?^_~-]+@[a-z0-9.-]+\.[a-z]{2,}",value): return None
    domain=value.rsplit('@',1)[1]
    if domain.endswith(('.invalid','.test','.example','.localhost')) or domain in ('example.com','example.org','example.net'): return None
    return value

def verified_email(claims,settings):
    return normalize_email(claims.get(settings.oidc_email_claim)) if claims.get(settings.oidc_email_verified_claim) is True else None

def key(value): return sha256(value.encode()).hexdigest()

async def sync_directory(db):
    path=Path(__file__).resolve().parents[3]/'data'/'source'/'department_directory.csv'
    with path.open(encoding='utf-8-sig',newline='') as handle: entries=list(csv.DictReader(handle))
    count=0
    async with db.begin():
        for row in entries:
            if row['is_real_contact'].upper()!='FALSE': continue
            department=await db.scalar(select(Department).where(Department.source_department_id==row['department_id']))
            if department is None: continue
            digest=key(row['department_id'])
            await db.execute(insert(IdempotencyRecord).values(scope=DIRECTORY_SCOPE,idempotency_key=digest,request_hash=digest,status='reference_only',resource_type='department',resource_id=department.id,response_snapshot={'email':row['contact_email_demo'],'source_id':row['department_id'],'operational':False}).on_conflict_do_nothing(index_elements=['scope','idempotency_key']))
            count+=1
    return count

async def bind_approved_email(db,subject,email,provider):
    # A profile-free registration may finish a pending verified enrollment.
    if not email: return False
    q=select(IdempotencyRecord).where(IdempotencyRecord.scope==APPROVAL_SCOPE,IdempotencyRecord.idempotency_key==key(email),IdempotencyRecord.status=='pending')
    if not await db.scalar(q): return False
    await db.execute(text('SELECT pg_advisory_xact_lock(9050602)'))
    await db.execute(text('SELECT pg_advisory_xact_lock(9050601)'))
    approval=await db.scalar(q.with_for_update().execution_options(populate_existing=True))
    if not approval: return False
    data=approval.response_snapshot or {}
    portal=data.get('portal')
    if data.get('model')!=43 or data.get('email')!=email or portal not in ('officer','department'):
        return False
    from backend.app.services.staff_roles import check_slot, set_membership, record_email
    from backend.app.models.registry import Citizen,Role
    from backend.app.api.v1.endpoints.enrollment import ensure_demo_role
    scope=UUID(data['department_id']) if data.get('department_id') else None
    await check_slot(db,portal,scope,consuming=approval.id)
    role=await ensure_demo_role(db,'restricted_officer' if portal=='officer' and data.get('protected') else portal)
    user=await db.scalar(select(User).join(ExternalIdentity,ExternalIdentity.user_id==User.id).where(
        ExternalIdentity.provider==provider,ExternalIdentity.subject==subject).with_for_update(of=User))
    if user:
        grants=(await db.execute(select(UserRole,Role.code).join(Role,Role.id==UserRole.role_id)
            .where(UserRole.user_id==user.id))).all()
        if (not user.is_active or user.is_service_account or len(grants)!=1 or
            grants[0][1]!='self_registered_citizen' or
            await db.scalar(select(Citizen.id).where(Citizen.user_id==user.id))):
            return False
        await record_email(db,user,email)
        await db.delete(grants[0][0])
        user.display_name=data['name']
    else:
        user=User(display_name=data['name'],preferred_language='en',is_active=True,is_service_account=False)
        await record_email(db,user,email)
        db.add(user)
        await db.flush()
        db.add(ExternalIdentity(user_id=user.id,provider=provider,subject=subject))
    db.add(UserRole(user_id=user.id,role_id=role.id,scope_department_id=scope))
    await set_membership(db,user,scope,portal)
    approval.status='completed';approval.resource_type='user';approval.resource_id=user.id
    db.add(AuditLog(actor_user_id=user.id,actor_type='user',action='identity.staff_email_bound',subject_type='user',subject_id=user.id,after_snapshot={'portal':portal}))
    await db.commit()
    return True
