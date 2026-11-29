"""Service-level checks: only run on a disposable database, never production."""
import asyncio
import os
from uuid import uuid4, UUID
from datetime import datetime, timezone, timedelta
import pytest
from sqlalchemy import select, func

pytestmark = pytest.mark.skipif(os.getenv('RUN_DB_INTEGRATION') != '1', reason='Requires disposable migrated PostgreSQL')


def test_governance_transactions():
    from fastapi import HTTPException
    from backend.app.infrastructure.database.session import AsyncSessionFactory
    from backend.app.infrastructure.database.engine import dispose_database_engine
    from backend.app.models.registry import User, GrievanceCategory, PolicyVersion, Grievance, HumanReview, AuditLog, OutboxEvent
    from backend.app.services.citizen_service import CitizenService, advance_enrichment
    from backend.app.services.governance import open_review, decide
    from backend.app.schemas.citizen import Profile, DraftCreate, Confirm
    from backend.app.api.v1.endpoints.reviews import Decision
    from backend.app.core.auth import Principal
    from scripts.ingest import ingest, stable_id
    from scripts.data_validation.loader import load_all_datasets
    async def run():
        try:
            async with AsyncSessionFactory() as db:
                await ingest(db, load_all_datasets())
                uid = uuid4(); cid = stable_id('category', 'C001')
                async with db.begin():
                    db.add(User(id=uid, display_name='Synthetic integration actor', preferred_language='en'))
                    cat = await db.get(GrievanceCategory, cid)
                    department = cat.responsible_department_id
                    existing = await db.scalar(select(PolicyVersion).where(PolicyVersion.policy_key==f'category:{cid}', PolicyVersion.status=='active'))
                    if existing is None:
                        db.add(PolicyVersion(policy_key=f'category:{cid}', version=1, status='active', rules={'schema_version':1,'require_human_review':True},effective_from=datetime.now(timezone.utc)))
                actor=Principal(frozenset({('grievance:enrich',None),('review:decide',department)}),uid)
                svc=CitizenService(db,uid)
                await svc.save_profile(Profile(full_name='Synthetic integration citizen'))
                for decision, target in [('approve_for_assignment','assignment_pending'),('reject','triage')]:
                    draft=await svc.create_draft(DraftCreate(draft_fields={'description':'Synthetic road issue','locality_reference':'Test locality','category_candidate':cid}))
                    result=await svc.confirm(UUID(draft['draft_id']),Confirm(expected_draft_version=1,citizen_confirmed=True,confirmed_fields={}),uuid4().hex)
                    gid=UUID(result['grievance_id'])
                    await advance_enrichment(db,gid,1,'enrichment_pending',actor)
                    await advance_enrichment(db,gid,2,'triage',actor)
                    review=await open_review(db,gid,3,actor)
                    rid=UUID(review['review_id'])
                    body=Decision(expected_grievance_version=4,decision=decision,reason_code='OTHER',reason_summary='Synthetic check')
                    with pytest.raises(HTTPException) as err:
                        await decide(db,rid,body,Principal(frozenset({('review:decide',uuid4())}),uid))
                    assert err.value.status_code==403
                    assert (await decide(db,rid,body,actor))['status']==target
                    with pytest.raises(HTTPException) as err:
                        await decide(db,rid,body,actor)
                    assert err.value.status_code==409
                    async with db.begin():
                        assert (await db.get(Grievance,gid)).status==target
                        assert (await db.get(HumanReview,rid)).status=='completed'
                        assert await db.scalar(select(func.count()).select_from(AuditLog).where(AuditLog.subject_id==gid,AuditLog.action=='review.decision_recorded'))==1
                        assert await db.scalar(select(func.count()).select_from(OutboxEvent).where(OutboxEvent.aggregate_id==gid,OutboxEvent.event_type=='review.decision_recorded'))==1
        finally:
            await dispose_database_engine()
    asyncio.run(run())


def test_outbox_concurrency_retry():
    from backend.app.infrastructure.database.session import AsyncSessionFactory
    from backend.app.infrastructure.database.engine import dispose_database_engine
    from backend.app.models.registry import OutboxEvent
    from backend.app.services.outbox import process_one
    async def run():
        eid=uuid4(); kind='integration.'+eid.hex; calls=[]
        async def success(db,event):
            calls.append(event.id)
            await asyncio.sleep(.1)
        async def failure(db,event):
            raise RuntimeError('synthetic failure')
        async def worker(handler):
            async with AsyncSessionFactory() as db:
                return await process_one(db,{kind:handler},max_attempts=2)
        try:
            async with AsyncSessionFactory() as db:
                async with db.begin():
                    db.add(OutboxEvent(id=eid,aggregate_id=eid,aggregate_type='test',event_type=kind,payload={}))
                assert await worker(failure)
                async with db.begin():
                    row=await db.get(OutboxEvent,eid)
                    assert row.status=='pending' and row.attempt_count==1
                    assert row.available_at>datetime.now(timezone.utc)
                    row.available_at=datetime.now(timezone.utc)-timedelta(seconds=1)
                assert sorted(await asyncio.gather(worker(success),worker(success)))==[False,True]
                assert calls==[eid]
                async with db.begin():
                    row=await db.get(OutboxEvent,eid)
                    await db.refresh(row)
                    assert row.status=='published' and row.attempt_count==2
                    dead=uuid4()
                    db.add(OutboxEvent(id=dead,aggregate_id=dead,aggregate_type='test',event_type=kind,payload={},attempt_count=1))
                assert await worker(failure)
                async with db.begin():
                    row=await db.get(OutboxEvent,dead)
                    await db.refresh(row)
                    assert row.status=='dead_letter'
        finally:
            await dispose_database_engine()
    asyncio.run(run())
