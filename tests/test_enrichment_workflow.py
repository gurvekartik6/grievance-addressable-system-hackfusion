import os
import asyncio
from uuid import uuid4
from datetime import datetime, timezone
import pytest
from sqlalchemy import select
from backend.app.services.enrichment import assess

def test_graph_advisory_protected_input():
    from scripts.data_validation.loader import load_all_datasets
    datasets=load_all_datasets()
    row=next(iter(datasets['grievance_category_master.csv']))
    result=assess({'category_id':row['category_id'],'description':'Synthetic water complaint',
        'locality':'Demo','sensitive':True,'identity_hidden':True,
        'policy_rules':{'schema_version':1,'require_human_review':True}},datasets)
    assert result['outcome']=='human_review_required'
    assert result['evidence']==[] and result['execution_authorized'] is False

@pytest.mark.skipif(os.getenv('RUN_DB_INTEGRATION')!='1',reason='Disposable PostgreSQL only')
def test_submitted_event_advances_once():
    from backend.app.core.config import settings
    from backend.app.infrastructure.database.session import AsyncSessionFactory
    from backend.app.infrastructure.database.engine import dispose_database_engine
    from backend.app.models.registry import Department,GrievanceCategory,Grievance,GrievanceDepartment,PolicyVersion,OutboxEvent,WorkflowExecution
    from backend.app.services.enrichment import enrich
    from scripts.isolated_target import require_isolated_target
    from scripts.data_validation.loader import load_all_datasets
    require_isolated_target(settings.database_url)
    source=next(iter(load_all_datasets()['grievance_category_master.csv']))
    async def run():
        try:
            async with AsyncSessionFactory() as db:
                d,c,g,e=[uuid4() for _ in range(4)]
                async with db.begin():
                    db.add(Department(id=d,code=d.hex,name=f'Synthetic {d.hex}'))
                    await db.flush()
                    db.add(GrievanceCategory(id=c,code=c.hex,name='Synthetic',responsible_department_id=d,sensitive=True))
                    await db.flush()
                    db.add_all([Grievance(id=g,public_reference=g.hex,category_id=c,title='Synthetic',description='Synthetic issue',locality_code='Demo',status='submitted',version=1,is_sensitive=True),PolicyVersion(policy_key=f'category:{c}',version=1,status='active',rules={'schema_version':1,'require_human_review':True},effective_from=datetime.now(timezone.utc))])
                    await db.flush()
                    db.add_all([GrievanceDepartment(grievance_id=g,department_id=d,involvement_type='primary'),OutboxEvent(id=e,aggregate_type='grievance',aggregate_id=g,event_type='grievance.submitted',payload={'version':1})])
                async with db.begin():
                    category=await db.get(GrievanceCategory,c)
                    # A unique source id is not necessary to verify safe clarification handling.
                    event=await db.get(OutboxEvent,e)
                    await enrich(db,event)
                async with db.begin():
                    record=await db.get(Grievance,g)
                    assert record.status=='triage' and record.version==3
                    workflow=(await db.scalars(select(WorkflowExecution).where(WorkflowExecution.subject_id==g))).all()
                    assert len(workflow)==1 and workflow[0].checkpoint['execution_authorized'] is False
                    assert workflow[0].checkpoint['evidence']==[]
                    await enrich(db,await db.get(OutboxEvent,e))
                async with db.begin():
                    assert (await db.get(Grievance,g)).version==3
                    assert len((await db.scalars(select(WorkflowExecution).where(WorkflowExecution.subject_id==g))).all())==1
        finally:
            await dispose_database_engine()
    asyncio.run(run())


def test_checkpoint_fallback_records_safe_reason(monkeypatch):
    from backend.app.core.config import settings
    from backend.app.agents import durable_intake
    from scripts.data_validation.loader import load_all_datasets
    datasets=load_all_datasets()
    row=datasets['grievance_category_master.csv'][0]
    monkeypatch.setattr(settings,'environment','production')
    monkeypatch.setattr(settings,'durable_intake_checkpoints',True)
    def fail(*args, **kwargs):
        raise OSError('sensitive connection details must not appear')
    monkeypatch.setattr(durable_intake,'resume_intake',fail)
    result=assess({'category_id':row['category_id'],'description':'Synthetic issue','locality':'Demo','sensitive':False,'identity_hidden':False,'policy_rules':{'schema_version':1,'require_human_review':True},'_checkpoint_thread':'synthetic'},datasets)
    assert result['checkpoint_mode']=='local_fallback'
    assert result['checkpoint_error_code']=='CHECKPOINT_DATABASE_UNAVAILABLE'
    assert 'sensitive connection details' not in str(result)
    assert result['execution_authorized'] is False
