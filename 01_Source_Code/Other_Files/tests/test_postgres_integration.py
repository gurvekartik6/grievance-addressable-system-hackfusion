"""Run against a disposable, migrated PostgreSQL database only."""
import os
import asyncio
import pytest
from sqlalchemy import select, func, text
from datetime import datetime, timezone

@pytest.mark.skipif(os.getenv('RUN_DB_INTEGRATION') != '1', reason='Requires disposable migrated PostgreSQL/pgvector database')
def test_ingestion_twice():
    from backend.app.infrastructure.database.session import AsyncSessionFactory
    from backend.app.infrastructure.database.engine import dispose_database_engine
    from backend.app.models.registry import Department, GrievanceCategory, EvidenceRecord
    from scripts.ingest import ingest, stable_id
    from scripts.data_validation.loader import load_all_datasets
    async def run():
        try:
            async with AsyncSessionFactory() as session:
                datasets = load_all_datasets()
                await ingest(session,datasets)
                await ingest(session,datasets)
                from backend.app.services.staff_email import sync_directory, DIRECTORY_SCOPE
                from backend.app.models.registry import IdempotencyRecord
                assert await sync_directory(session) == 20
                async with session.begin():
                    contact = await session.scalar(select(IdempotencyRecord).where(
                        IdempotencyRecord.scope == DIRECTORY_SCOPE,
                        IdempotencyRecord.resource_id == stable_id("department", "D002")))
                    contact.status = "configured"
                    contact.idempotency_key = "legacy-contact"
                    contact.response_snapshot = {"email":"local@staff.local.org","operational":True}
                assert await sync_directory(session) == 0
                assert len((await session.scalars(select(IdempotencyRecord).where(
                    IdempotencyRecord.scope == DIRECTORY_SCOPE))).all()) == 20
                assert await session.scalar(select(func.count()).select_from(Department).where(Department.id.in_([stable_id("department", row["department_id"]) for row in datasets["department_directory.csv"]])))==20
                assert await session.scalar(select(func.count()).select_from(GrievanceCategory).where(GrievanceCategory.id.in_([stable_id("category", row["category_id"]) for row in datasets["grievance_category_master.csv"]])))==30
                assert await session.scalar(select(func.count()).select_from(EvidenceRecord).where(EvidenceRecord.id.in_([stable_id("history", row["grievance_id"]) for row in datasets["mock_grievance_history.csv"]])))==800
                from scripts.verify_import import compare
                assert await compare(session, datasets) == []
                assert await session.scalar(text("SELECT count(*) FROM pg_extension WHERE extname='vector'"))==1
        finally:
            await dispose_database_engine()
    asyncio.run(run())

@pytest.mark.skipif(os.getenv('RUN_DB_INTEGRATION') != '1', reason='Requires disposable migrated PostgreSQL/pgvector database')
def test_citizen_registration():
    from uuid import uuid4
    from fastapi import HTTPException
    from backend.app.infrastructure.database.session import AsyncSessionFactory
    from backend.app.infrastructure.database.engine import dispose_database_engine
    from backend.app.models.registry import User, GrievanceCategory, Grievance, OutboxEvent, GrievanceStatusHistory, PolicyVersion
    from backend.app.services.citizen_service import CitizenService
    from backend.app.schemas.citizen import Profile, DraftCreate, Confirm
    from scripts.ingest import ingest
    from scripts.data_validation.loader import load_all_datasets
    async def run():
        try:
            async with AsyncSessionFactory() as db:
                await ingest(db,load_all_datasets())
                async with db.begin():
                    user, other = User(id=uuid4(),display_name='Test'), User(id=uuid4(),display_name='Other')
                    db.add_all([user,other])
                    cat=await db.scalar(select(GrievanceCategory).where(GrievanceCategory.sla_days.is_not(None),GrievanceCategory.responsible_department_id.is_not(None)).limit(1))
                    policy=await db.scalar(select(PolicyVersion).where(PolicyVersion.policy_key==f'category:{cat.id}',PolicyVersion.status=='active').limit(1))
                    if policy is None:
                        db.add(PolicyVersion(policy_key=f'category:{cat.id}',version=1,status='active',rules={'schema_version':1,'require_human_review':True},effective_from=datetime.now(timezone.utc)))
                svc=CitizenService(db,user.id)
                await svc.save_profile(Profile(full_name='Test Citizen'))
                draft=await svc.create_draft(DraftCreate(draft_fields={'description':'Test issue','locality_reference':'Test locality','category_candidate':cat.id}))
                from uuid import UUID
                did=UUID(draft['draft_id'])
                async with db.begin():
                    with pytest.raises(HTTPException) as e: await CitizenService(db,other.id).owned_draft(did)
                    assert e.value.status_code==404
                body=Confirm(expected_draft_version=1,citizen_confirmed=True,confirmed_fields={})
                key=uuid4().hex
                result=await svc.confirm(did,body,key)
                assert result==await svc.confirm(did,body,key)
                gid=UUID(result['grievance_id'])
                async with db.begin():
                    assert await db.get(Grievance,gid) is not None
                    assert await db.scalar(select(func.count()).select_from(OutboxEvent).where(OutboxEvent.aggregate_id==gid))==1
                    assert await db.scalar(select(func.count()).select_from(GrievanceStatusHistory).where(GrievanceStatusHistory.grievance_id==gid))==1
        finally:
            await dispose_database_engine()
    asyncio.run(run())


@pytest.mark.skipif(os.getenv('RUN_DB_INTEGRATION') != '1', reason='Requires disposable migrated PostgreSQL')
def test_oidc_citizen_provisioning(monkeypatch):
    from uuid import uuid4
    from fastapi import HTTPException
    from backend.app.core import auth
    from backend.app.infrastructure.database.session import AsyncSessionFactory
    from backend.app.infrastructure.database.engine import dispose_database_engine
    from backend.app.models.registry import User, Role, Permission, RolePermission, ExternalIdentity
    monkeypatch.setattr(auth.settings, 'oidc_auto_provision_citizens', True)
    async def run():
        try:
            async with AsyncSessionFactory() as db:
                async with db.begin():
                    p = await db.scalar(select(Permission).where(Permission.code == 'citizen:self'))
                    if p is None:
                        p = Permission(code='citizen:self')
                        db.add(p)
                    role = Role(code='self_registered_citizen', name='Citizen')
                    db.add(role)
                    await db.flush()
                    db.add(RolePermission(role_id=role.id, permission_id=p.id))
            subject = 'test|' + uuid4().hex
            a, b = await asyncio.gather(auth.principal(subject), auth.principal(subject))
            assert a.user_id == b.user_id
            assert a.grants == b.grants == frozenset({('citizen:self', None)})
            async with AsyncSessionFactory() as db:
                async with db.begin():
                    assert await db.scalar(select(func.count()).select_from(ExternalIdentity).where(ExternalIdentity.subject == subject)) == 1
                    user = await db.get(User, a.user_id)
                    user.is_active = False
            with pytest.raises(HTTPException) as error:
                await auth.principal(subject)
            assert error.value.status_code == 403
        finally:
            await dispose_database_engine()
    asyncio.run(run())
