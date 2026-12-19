"""One-time local seed. Passwords are generated privately; never run on production."""
import asyncio,csv,os,secrets
from pathlib import Path
from datetime import datetime,timezone
from hashlib import sha256
from sqlalchemy import select,text
from backend.app.core.config import settings
from backend.app.infrastructure.database.session import AsyncSessionFactory
from backend.app.infrastructure.database.engine import dispose_database_engine
from backend.app.models.registry import User,ExternalIdentity,UserRole,Role,Permission,RolePermission,Department,DepartmentMembership,OfficerProfile,IdempotencyRecord,PolicyVersion,GrievanceCategory
from backend.app.services.demo_identity import account_specs,enabled,PROVIDER,SCOPE,password_hash,credential_key
from backend.app.api.v1.endpoints.enrollment import ensure_demo_role
from scripts.ingest import ingest
from scripts.data_validation.loader import load_all_datasets
from scripts.isolated_target import require_isolated_target

async def seed(db,output, *, source_dir=None):
    if not enabled(): raise ValueError('Isolated demo mode required')
    require_isolated_target(settings.database_url)
    staff_password=os.getenv('JANSAHAYAK_DEMO_STAFF_PASSWORD','')
    if staff_password and len(staff_password)<12: raise ValueError('Shared isolated staff password must contain at least 12 characters')
    datasets=load_all_datasets(source_dir)
    versioned=bool(source_dir or os.getenv('JANSAHAYAK_EVALUATION_DATA_DIR'))
    codes=[row['department_id'] for row in datasets['department_directory.csv']]
    specs=list(account_specs(codes,legacy_names=not versioned))
    await ingest(db,datasets,versioned=versioned)
    # Exclusive private output; never overwrite previous credentials.
    path=Path(output)
    fd=os.open(path,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
    try:
        with os.fdopen(fd,'w',encoding='utf-8',newline='') as handle:
            writer=csv.writer(handle);writer.writerow(['email','password','role','department'])
            async with db.begin():
                await db.execute(text('SELECT pg_advisory_xact_lock(9050610)'))
                departments={d.source_department_id:d for d in (await db.scalars(select(Department).where(Department.source_department_id.in_(codes)))).all()}
                if set(departments)!=set(codes) or any(not d.is_active or d.is_real_contact for d in departments.values()): raise ValueError('All imported synthetic departments must be active')
                roles={k:await ensure_demo_role(db,k) for k in ('admin','fixture_reviewer','department','field','supervisor')}
                citizen=await db.scalar(select(Role).where(Role.code=='self_registered_citizen'))
                if not citizen:
                    citizen=Role(code='self_registered_citizen',name='Citizen');db.add(citizen);await db.flush()
                    perm=await db.scalar(select(Permission).where(Permission.code=='citizen:self'))
                    if not perm: perm=Permission(code='citizen:self');db.add(perm);await db.flush()
                    db.add(RolePermission(role_id=citizen.id,permission_id=perm.id))
                    # AsyncSessionFactory disables autoflush. Validate the persisted grant.
                    await db.flush()
                codes=set((await db.scalars(select(Permission.code).join(RolePermission,RolePermission.permission_id==Permission.id).where(RolePermission.role_id==citizen.id))).all())
                if codes!={'citizen:self'}: raise ValueError('Unsafe citizen role')
                roles['citizen']=citizen
                cats=(await db.scalars(select(GrievanceCategory).where(GrievanceCategory.source_category_id.is_not(None)))).all()
                for cat in cats:
                    if not await db.scalar(select(PolicyVersion.id).where(PolicyVersion.policy_key==f'category:{cat.id}').limit(1)):
                        record=(cat.policy_metadata or {}).get('record') or {}
                        routine=(cat.auto_resolution_allowed and not cat.sensitive and not cat.identity_hiding
                                 and record.get('sensitive')=='FALSE' and record.get('identity_hiding')=='FALSE'
                                 and record.get('auto_resolution_allowed')=='TRUE'
                                 and str(record.get('default_priority','')).upper()=='LOW')
                        rules=({'schema_version':2,'require_human_review':False,
                                'routine_tool':'isolated_mock_fulfillment','minimum_confidence':0.85}
                               if routine else {'schema_version':1,'require_human_review':True})
                        db.add(PolicyVersion(policy_key=f'category:{cat.id}',version=1,status='active',rules=rules,effective_from=datetime.now(timezone.utc)))
                count=0
                # Reject all collisions before writing any credentials or identities.
                if await db.scalar(select(User.id).where(User.email.in_([spec[0] for spec in specs])).limit(1)):
                    raise ValueError('Demo account already exists; refusing to overwrite')
                for email,portal,code,kind,name in specs:
                    pwd=staff_password if portal!='citizen' and staff_password else secrets.token_urlsafe(24)
                    user=User(email=email,display_name=name,preferred_language='en');db.add(user);await db.flush()
                    dep=departments[code].id if code else None
                    db.add_all([ExternalIdentity(user_id=user.id,provider=PROVIDER,subject=str(user.id)),UserRole(user_id=user.id,role_id=roles[kind if kind in ('field','supervisor') else 'field' if kind=='officer' else 'fixture_reviewer' if kind=='reviewer' else portal].id,scope_department_id=dep)])
                    if dep:
                        db.add(DepartmentMembership(user_id=user.id,department_id=dep,membership_role=kind,is_primary=True))
                        if kind=='officer': db.add(OfficerProfile(user_id=user.id,designation='Demo field officer',max_active_workload=20))
                        elif kind=='supervisor': db.add(OfficerProfile(user_id=user.id,designation='Demo supervisor',max_active_workload=0))
                    digest=credential_key(email)
                    encoded=await asyncio.to_thread(password_hash,pwd)
                    db.add(IdempotencyRecord(scope=SCOPE,idempotency_key=digest,request_hash=digest,status='completed',resource_type='user',resource_id=user.id,response_snapshot={'hash':encoded}))
                    writer.writerow([email,pwd,portal,code or '']);count+=1
                handle.flush();os.fsync(handle.fileno())
        return count
    except BaseException:
        path.unlink(missing_ok=True)
        raise

async def main():
    if not enabled() or AsyncSessionFactory is None: raise RuntimeError('Isolated demo database required')
    import argparse
    parser=argparse.ArgumentParser()
    parser.add_argument('--source-dir',type=Path)
    args=parser.parse_args()
    try:
        async with AsyncSessionFactory() as db:
            count=await seed(db,os.getenv('DEMO_CREDENTIALS_FILE','demo-credentials.local.csv'),source_dir=args.source_dir)
        print(f'Created {count} isolated accounts; credentials written to private local file')
    finally: await dispose_database_engine()
if __name__=='__main__': asyncio.run(main())
