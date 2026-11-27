"""Run against a disposable, migrated PostgreSQL database only."""
import os
import asyncio
import pytest
from sqlalchemy import select, func, text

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
    from backend.app.models.registry import User, GrievanceCategory, Grievance, OutboxEvent, GrievanceStatusHistory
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
