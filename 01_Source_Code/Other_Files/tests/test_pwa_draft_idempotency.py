"""PWA draft replay contract; only run with the existing disposable database guard."""
import asyncio
import os
from uuid import uuid4, UUID
import pytest
from fastapi import HTTPException
from sqlalchemy import select, func

@pytest.mark.skipif(os.getenv('RUN_DB_INTEGRATION')!='1',reason='Disposable migrated PostgreSQL only')
def test_create_draft_replay_is_owned_and_payload_bound():
    from backend.app.infrastructure.database.session import AsyncSessionFactory
    from backend.app.infrastructure.database.engine import dispose_database_engine
    from backend.app.models.registry import User, GrievanceDraft, IdempotencyRecord
    from backend.app.schemas.citizen import DraftCreate, DraftUpdate
    from backend.app.services.citizen_service import CitizenService

    async def run():
        try:
            owner, other = uuid4(), uuid4()
            key = 'draft-create:'+uuid4().hex
            original = DraftCreate(language='en',draft_fields={'description':'Sample offline issue'})
            async with AsyncSessionFactory() as db:
                async with db.begin():
                    db.add_all([User(id=owner,display_name='PWA test'),User(id=other,display_name='Other test')])
                service = CitizenService(db,owner)
                first = await service.create_draft(original,key=key)
                assert first == await service.create_draft(original,key=key)
                with pytest.raises(HTTPException) as err:
                    await service.create_draft(DraftCreate(draft_fields={'description':'Different issue'}),key=key)
                assert err.value.status_code==409
                updated=await service.update_draft(UUID(first['draft_id']),DraftUpdate(expected_draft_version=1,draft_fields={'locality_reference':'Test locality'}))
                assert updated==await service.create_draft(original,key=key)
                different=await CitizenService(db,other).create_draft(original,key=key)
                assert different['draft_id']!=first['draft_id']
                async with db.begin():
                    assert await db.scalar(select(func.count()).select_from(GrievanceDraft).where(GrievanceDraft.citizen_user_id==owner))==1
                    record=await db.scalar(select(IdempotencyRecord).where(IdempotencyRecord.scope==f'citizen:{owner}:draft_create',IdempotencyRecord.idempotency_key==key))
                    assert record.response_snapshot=={'draft_id':first['draft_id']}
        finally:
            await dispose_database_engine()
    asyncio.run(run())
