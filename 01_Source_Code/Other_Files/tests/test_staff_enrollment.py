"""Enrollment and automatic intake regression tests on disposable PostgreSQL."""
import asyncio
import os
from datetime import datetime, timezone, timedelta
from hashlib import sha256
from uuid import uuid4
import pytest
from fastapi import HTTPException, Response
from sqlalchemy import select
from backend.app.core.auth import Principal
from backend.app.api.v1.endpoints.enrollment import Enrollment, enroll, GRANTS, InvitationRequest, issue_invitation
from backend.app.api.v1.endpoints.workspace import capabilities
from backend.app.models.registry import User, Role, Permission, RolePermission, UserRole, IdempotencyRecord, Citizen, AuditLog, Department

@pytest.mark.skipif(os.getenv('RUN_DB_INTEGRATION')!='1',reason='Disposable PostgreSQL only')
def test_staff_invitation_transaction():
    from backend.app.core.config import settings
    from backend.app.infrastructure.database.session import AsyncSessionFactory
    from backend.app.infrastructure.database.engine import dispose_database_engine
    from scripts.isolated_target import require_isolated_target
    require_isolated_target(settings.database_url)
    async def run():
        try:
            async with AsyncSessionFactory() as db:
                code=uuid4().hex
                digest=sha256(code.encode()).hexdigest()
                user,other,existing,department=uuid4(),uuid4(),uuid4(),uuid4()
                async with db.begin():
                    bootstrap=await db.scalar(select(Role).where(Role.code=='self_registered_citizen'))
                    if bootstrap is None:
                        bootstrap=Role(code='self_registered_citizen',name='Citizen')
                        db.add(bootstrap)
                        await db.flush()
                    role=Role(code='enrollment_fixture',name='Test fixture')
                    db.add(role)
                    await db.flush()
                    for name in GRANTS['officer']:
                        perm=await db.scalar(select(Permission).where(Permission.code==name))
                        if perm is None:
                            perm=Permission(code=name)
                            db.add(perm)
                            await db.flush()
                        db.add(RolePermission(role_id=role.id,permission_id=perm.id))
                    db.add(Department(id=department,code=department.hex,name=f'Synthetic staff department {department.hex}'))
                    db.add_all([User(id=u,display_name='Synthetic') for u in (user,other,existing)])
                    await db.flush()
                    db.add_all([UserRole(user_id=u,role_id=bootstrap.id) for u in (user,other,existing)])
                    db.add(Citizen(user_id=existing))
                    db.add(IdempotencyRecord(scope='staff_enrollment',idempotency_key=digest,request_hash=digest,status='pending',response_snapshot={'model':43,'portal':'officer','department_id':str(department),'email':f'{user.hex}@staff.local.org'},expires_at=datetime.now(timezone.utc)+timedelta(hours=1)))
                def actor(u): return Principal(frozenset({('citizen:self',None)}),u,f'{u.hex}@staff.local.org')
                with pytest.raises(HTTPException) as denied:
                    await issue_invitation(InvitationRequest(portal='department'),Response(),actor(user),db)
                assert denied.value.status_code==403
                admin=Principal(frozenset({('intelligence:admin',None)}),other)
                with pytest.raises(HTTPException) as unscoped:
                    await issue_invitation(InvitationRequest(portal='department'),Response(),admin,db)
                assert unscoped.value.status_code==422
                first_officer=await issue_invitation(InvitationRequest(
                    portal='officer',department_id=department,email='first@staff.local.org'),Response(),admin,db)
                second_officer=await issue_invitation(InvitationRequest(
                    portal='officer',department_id=department,email='second@staff.local.org'),Response(),admin,db)
                assert first_officer['portal']==second_officer['portal']=='officer'
                issued=await issue_invitation(InvitationRequest(portal='department',department_id=department,email='invited@staff.local.org'),Response(),admin,db)
                assert issued['portal']=='department'
                assert len(issued['invitation'])>=24
                async with db.begin():
                    stored=await db.scalar(select(IdempotencyRecord).where(IdempotencyRecord.scope=='staff_enrollment',IdempotencyRecord.idempotency_key==sha256(issued['invitation'].encode()).hexdigest()))
                    assert stored and stored.status=='pending'
                    assert stored.response_snapshot['email']=='invited@staff.local.org'
                    assert issued['invitation'] not in str(stored.response_snapshot)
                data=Enrollment(portal='officer',invitation=code,display_name='Test officer')
                with pytest.raises(HTTPException) as err:
                    await enroll(Enrollment(portal='admin',invitation=code,display_name='Test'),actor(user),db)
                assert err.value.status_code==403
                with pytest.raises(HTTPException) as err:
                    await enroll(data,actor(existing),db)
                assert err.value.status_code==409
                with pytest.raises(HTTPException) as err:
                    await enroll(data,actor(other),db)
                assert err.value.status_code==403
                assert (await enroll(data,actor(user),db))['status']=='enrolled'
                with pytest.raises(HTTPException) as err:
                    await enroll(data,actor(other),db)
                assert err.value.status_code==403
                async with db.begin():
                    roles=(await db.scalars(select(Role.code).join(UserRole,UserRole.role_id==Role.id).where(UserRole.user_id==user))).all()
                    assert roles==['staff_officer']
                    assert await db.scalar(select(AuditLog.id).where(AuditLog.subject_id==user,AuditLog.action=='identity.staff_enrolled'))
                    assert capabilities(Principal(frozenset((name,department) for name in GRANTS['officer']),user))=={'citizen':False,'officer':True,'department':False,'admin':False}
        finally:
            await dispose_database_engine()
    asyncio.run(run())
