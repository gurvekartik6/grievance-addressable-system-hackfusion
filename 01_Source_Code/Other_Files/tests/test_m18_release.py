"""Disposable database acceptance: actual provision and authenticate every mock identity."""
import os,csv
from types import SimpleNamespace
import pytest

@pytest.mark.asyncio
@pytest.mark.skipif(os.getenv('RUN_ISOLATED_ACCEPTANCE')!='1',reason='Requires fresh isolated database')
async def test_provision_and_authenticate_all_accounts(tmp_path):
    from backend.app.infrastructure.database.session import AsyncSessionFactory
    from backend.app.infrastructure.database.engine import dispose_database_engine
    from backend.app.services.demo_identity import account_specs,authenticate,verify,PROVIDER
    from backend.app.core.auth import principal,verify_token
    from fastapi.security import HTTPAuthorizationCredentials
    from scripts.seed_isolated_demo import seed
    from sqlalchemy import select
    from backend.app.models.registry import Department
    from backend.app.services.field_access import field_only
    try:
        path=tmp_path/'private.csv'
        async with AsyncSessionFactory() as db:
            assert await seed(db,path)==424
        with path.open(newline='',encoding='utf-8') as handle:
            rows=list(csv.DictReader(handle))
        assert len(rows)==424
        assert len({r['password'] for r in rows})==424
        specs={x[0]:x for x in account_specs()}
        async with AsyncSessionFactory() as db:
            departments={d.source_department_id:d.id for d in (await db.scalars(select(Department))).all()}
        actors={}
        for row in rows:
            async with AsyncSessionFactory() as db:
                token=await authenticate(db,row['email'],row['password'])
            assert token is not None
            assert verify(token)
            subject=await verify_token(HTTPAuthorizationCredentials(scheme='Bearer',credentials=token))
            assert subject.provider==PROVIDER
            actor=await principal(subject)
            actors[row['email']]=actor
            _,portal,code,kind,_=specs[row['email']]
            if kind=='officer':
                assert field_only(actor)
                assert actor.allows('execution:write',departments[code])
                assert not actor.allows('review:sensitive',departments[code])
                assert not actor.allows('execution:write')
                assert all(not actor.allows('execution:write',d) for k,d in departments.items() if k!=code)
            elif kind=='supervisor':
                assert actor.allows('department:supervise',departments[code])
                assert not field_only(actor)
            elif portal=='citizen': assert actor.allows('citizen:self')
            elif portal=='officer': assert actor.allows('review:decide') and not actor.allows('execution:write')
            else: assert actor.allows('intelligence:admin')
        async with AsyncSessionFactory() as db:
            assert await authenticate(db,rows[0]['email'],'invalid-password') is None
        from backend.app.core.config import settings
        if settings.local_embedding_model_path:
            from backend.app.agents.local_vector_index import populate_active_batch
            for _ in range(160):
                if not await populate_active_batch(AsyncSessionFactory, settings.local_embedding_model_path, 32):
                    break
            else:
                pytest.fail('Synthetic vector indexing did not converge')
        await verify_case_flow(AsyncSessionFactory,actors)
    finally:
        await dispose_database_engine()

def test_message_templates_and_master_priority():
    from backend.app.services.message_templates import message_for
    from backend.app.agents.local_intelligence import master_priority,policy_signal
    category=SimpleNamespace(source_category_id='C004',sensitive=False,identity_hiding=False,auto_resolution_allowed=True)
    category.policy_metadata={'record':{'subcategory':'Irregular water supply','default_priority':'MEDIUM','sensitive':'FALSE','identity_hiding':'FALSE','auto_resolution_allowed':'TRUE'}}
    assert master_priority(category,'no water')=='medium'
    assert master_priority(category,'no water') in ('low','medium','high','critical','normal')
    assert message_for('grievance.submitted','mr')!='Complaint received.'
    assert policy_signal('no water',category,{'sensitive':'FALSE','identity_hiding':'FALSE','auto_resolution_allowed':'TRUE'})['automatic_routing_candidate']
    category.auto_resolution_allowed=False
    assert not policy_signal('no water',category,{'sensitive':'FALSE','identity_hiding':'FALSE','auto_resolution_allowed':'TRUE'})['automatic_routing_candidate']

async def verify_case_flow(factory,actors):
    from sqlalchemy import select
    from uuid import UUID
    from fastapi import HTTPException
    from backend.app.models.registry import GrievanceCategory,Grievance,Assignment,GrievanceRelation,Notification,OutboxEvent
    from backend.app.services.citizen_service import CitizenService
    from backend.app.schemas.citizen import Profile,DraftCreate,DraftFields,Confirm
    from backend.app.services.governance import open_review,decide
    from backend.app.services.execution import HANDLERS
    from backend.app.services.outbox import process_one
    from backend.app.services.field_access import require_assigned
    citizen=actors['citizen@jansahayak.example']
    reviewer=actors['reviewer01@jansahayak.example']
    async with factory() as db:
        await CitizenService(db,citizen.user_id).save_profile(Profile(full_name='Synthetic citizen',preferred_language='mr'))
    async def submit(code,description):
        async with factory() as db:
            cid=await db.scalar(select(GrievanceCategory.id).where(GrievanceCategory.source_category_id==code))
        fields=DraftFields(description=description,locality_reference='Synthetic locality',category_candidate=cid)
        async with factory() as db:
            d=await CitizenService(db,citizen.user_id).create_draft(DraftCreate(language='mr',draft_fields=fields))
        async with factory() as db:
            return await CitizenService(db,citizen.user_id).confirm(UUID(d['draft_id']),Confirm(expected_draft_version=d['version'],citizen_confirmed=True,confirmed_fields=fields),'test-'+d['draft_id'])
    async def drain():
        for _ in range(200):
            async with factory() as db:
                if not await process_one(db,HANDLERS):
                    # Fail with event types/status only, not private payloads.
                    from sqlalchemy import select
                    pending=(await db.execute(select(OutboxEvent.event_type,OutboxEvent.status,OutboxEvent.attempt_count).where(OutboxEvent.event_type.in_(list(HANDLERS)),OutboxEvent.status.in_(['pending','dead_letter'])))).all()
                    assert not pending, f'Unprocessed handled events: {pending}'
                    return
        pytest.fail('Outbox did not drain')
    routine=await submit('C016','Public park maintenance near the north gate is needed.')
    first=await submit('C004','no water')
    second=await submit('C004','no water')
    sensitive=await submit('C010','exposed wire')
    assert len({x['tracking_reference'] for x in (first,second,sensitive)})==3
    await drain()
    from backend.app.models.registry import AIActionLog, AgentRun, WorkOrder, WorkflowExecution
    from backend.app.api.v1.endpoints.lifecycle import citizen_lifecycle
    from backend.app.services.resolution import operate
    routine_id = UUID(routine['grievance_id'])
    async with factory() as db:
        automatic = await db.get(Grievance, routine_id)
        assert automatic.status == 'resolved'
        assert await db.scalar(select(WorkOrder.id).where(WorkOrder.grievance_id == routine_id, WorkOrder.status == 'completed'))
        manual = await db.get(Grievance, UUID(sensitive['grievance_id']))
        assert manual.status == 'triage'
        assert not await db.scalar(select(WorkOrder.id).where(WorkOrder.grievance_id == manual.id))
        for case in (automatic, manual, await db.get(Grievance, UUID(second['grievance_id']))):
            workflow = await db.scalar(select(WorkflowExecution).where(WorkflowExecution.subject_id == case.id, WorkflowExecution.workflow_type == 'intake_advisory'))
            assert workflow.status == 'completed'
            actions = (await db.execute(select(AIActionLog, AgentRun.model_name)
                .join(AgentRun, AgentRun.id == AIActionLog.agent_run_id)
                .where(AIActionLog.subject_id == case.id))).all()
            names = {log.action_name for log, model in actions}
            assert {'intake.'+key for key in ('classification','policy','risk','recommendation')} <= names
            assert all(log.actor_type == 'AI_SYSTEM' and model and log.created_at and log.sanitized_summary for log, model in actions)
            if case.id == automatic.id:
                assert 'routine.simulated_resolution' in names
                from backend.app.core.config import settings
                if settings.local_embedding_model_path:
                    assert workflow.checkpoint['retrieval_mode'] == 'hybrid'
                    assert workflow.checkpoint['semantic_evidence'][0]['similarity'] > 0
                assert any(log.confidence is not None for log, model in actions)
            elif case.id == manual.id:
                assert workflow.checkpoint['evidence'] == [] and not workflow.checkpoint['execution_authorized']
            else:
                assert 'incident_grouping' in names
            print('Synthetic workflow', case.status, workflow.checkpoint['outcome'], sorted(names))
        version = automatic.version
    async with factory() as db:
        reopened = await operate(db, routine_id, SimpleNamespace(version=version, text='The simulated request still needs attention.'), citizen, 'dispute')
        assert reopened['status'] == 'reopened'
    async with factory() as db:
        view = await citizen_lifecycle(routine_id, citizen, db)
        assert view['updates']['disputes'][0]['reviewed_at'] is None
        assert view['updates']['confirmed'] is False
        assert 'attention' not in str(view['updates'])
        with pytest.raises(HTTPException) as denied:
            await citizen_lifecycle(routine_id, reviewer, db)
        assert denied.value.status_code == 404
    from backend.app.services.incident_coordination import decide_relation
    gid=UUID(first['grievance_id']);gid2=UUID(second['grievance_id'])
    async with factory() as db:
        relation=await db.scalar(select(GrievanceRelation).where(GrievanceRelation.source_grievance_id==gid2,GrievanceRelation.target_grievance_id==gid))
        assert relation.confirmation_status=='suggested'
        rid=relation.id
    async with factory() as db:
        with pytest.raises(HTTPException) as denied:
            await decide_relation(db,gid2,rid,citizen,'confirmed','suggested')
        assert denied.value.status_code==404
    async with factory() as db:
        assert (await decide_relation(db,gid2,rid,reviewer,'confirmed','suggested'))['confirmation_status']=='confirmed'
    async with factory() as db:
        with pytest.raises(HTTPException) as stale:
            await decide_relation(db,gid2,rid,reviewer,'confirmed','suggested')
        assert stale.value.status_code==409
    async def approve(receipt):
        gid=UUID(receipt['grievance_id'])
        async with factory() as db:
            g=await db.get(Grievance,gid);version=g.version
            assert g.status=='triage'
        async with factory() as db:
            review=await open_review(db,gid,version,reviewer)
        async with factory() as db:
            await decide(db,UUID(review['review_id']),SimpleNamespace(expected_grievance_version=review['version'],decision='approve_for_assignment',reason_code='evidence_sufficient',reason_summary='Synthetic verification'),reviewer)
    for receipt in (first,second,sensitive):
        await approve(receipt)
        await drain()
    async with factory() as db:
        gid=UUID(first['grievance_id']);gid2=UUID(second['grievance_id']);sid=UUID(sensitive['grievance_id'])
        assert not await db.scalar(select(AIActionLog.id).where(
            AIActionLog.actor_type=='AI_SYSTEM', AIActionLog.agent_run_id.is_(None)).limit(1))
        assert (await db.get(Grievance,gid)).status=='assigned'
        assert (await db.get(Grievance,gid2)).status=='assigned'
        assert (await db.get(Grievance,sid)).status=='assignment_pending'
        assert await db.scalar(select(GrievanceRelation.id).where(GrievanceRelation.source_grievance_id==gid2,GrievanceRelation.target_grievance_id==gid))
        assignment=await db.scalar(select(Assignment).where(Assignment.grievance_id==gid))
        assert assignment.assignee_user_id in {a.user_id for e,a in actors.items() if e.startswith('officer') and e.endswith('waterdept@jansahayak.example')}
        field=next(a for a in actors.values() if a.user_id==assignment.assignee_user_id)
        related_assignment=await db.scalar(select(Assignment).where(Assignment.grievance_id==gid2))
        assert related_assignment.assignee_user_id==assignment.assignee_user_id
        first_version=(await db.get(Grievance,gid)).version
        await require_assigned(db,field,gid)
        with pytest.raises(HTTPException):await require_assigned(db,field,sid)
        deliveries=(await db.scalars(select(Notification).where(Notification.channel=='whatsapp',Notification.status=='simulated_delivered'))).all()
        assert any(n.recipient_user_id==field.user_id and n.payload.get('reference')==first['tracking_reference'] for n in deliveries)
        assert not any(n.payload.get('reference')==sensitive['tracking_reference'] for n in deliveries)

    from backend.app.agents.orchestration import preview_case
    async with factory() as db:
        advisory = await preview_case(db, reviewer, gid, {})
        assert advisory['review_notes'][0]['note'] == 'Synthetic verification'
        assert advisory['workflow_execution']['status'] == 'completed'
        assert advisory['policy_gate']['review_required']
        assert len(await CitizenService(db, citizen.user_id).grievances()) == 4
    from backend.app.services.execution import acknowledge
    from backend.app.services.incident_coordination import publish_progress
    async with factory() as db:
        await acknowledge(db,gid,first_version,field)
    await drain()
    async with factory() as db:
        # A real inspection dispatch must create the lead-case event, not resolve its member.
        event=await db.scalar(select(OutboxEvent).where(OutboxEvent.aggregate_id==gid,OutboxEvent.event_type=='execution.order_created'))
        assert event is not None
        event_id=event.id
        assert (await db.get(Grievance,gid2)).status=='assigned'
    async with factory() as db, db.begin():
        await publish_progress(db,await db.get(OutboxEvent,event_id))
    async with factory() as db:
        notices=(await db.scalars(select(Notification).where(Notification.template_key=='incident.work_planned'))).all()
        assert len(notices)==1
        assert notices[0].payload=={'reference':second['tracking_reference']}
        assert (await db.get(Grievance,gid2)).status=='assigned'

    # Incident projections are authorization-scoped and never return raw descriptions or identities.
    from backend.app.api.v1.endpoints.workspace import incident_relationships
    from fastapi import Response
    async with factory() as db:
        result=await incident_relationships(gid2,Response(),mode='officer',actor=reviewer,db=db)
        assert {m['reference'] for m in result['members']}=={first['tracking_reference'],second['tracking_reference']}
        assert len(result['relationships'])==1
        assert result['relationships'][0]['confirmation_status']=='confirmed'
        assert result['coordination']['visible_confirmed_cases']==2
        assert result['connections']['department']
        assert result['connections']['area'] is None
        assert 'Synthetic locality' not in str(result['connections'])
        assert set(result['members'][0])=={'reference','status','submitted_at','due_at'}
        restricted=await incident_relationships(sid,Response(),mode='officer',actor=reviewer,db=db)
        assert restricted['protected'] and not restricted['members'] and not restricted['relationships']
        with pytest.raises(HTTPException) as denied:
            await incident_relationships(gid,Response(),mode='officer',actor=citizen,db=db)
        assert denied.value.status_code==404
        other=next(a for email,a in actors.items() if email.startswith('officer') and not email.endswith('waterdept@jansahayak.example'))
        with pytest.raises(HTTPException) as denied:
            await incident_relationships(gid,Response(),mode='department',actor=other,db=db)
        assert denied.value.status_code==404

    # Advance one synthetic deadline into the warning window, before any breach.
    from datetime import UTC, datetime, timedelta
    from backend.app.models.registry import SLARecord
    from backend.app.services.sla_monitor import monitor_one
    from backend.app.services.citizen_updates import public_deadline

    now = datetime.now(UTC)
    async with factory() as db, db.begin():
        sla = await db.scalar(select(SLARecord).where(SLARecord.grievance_id == gid))
        sla.target_at = now + timedelta(hours=2)
        sla.warning_at = now - timedelta(minutes=1)
    async with factory() as db:
        assert await monitor_one(db)
    async with factory() as db:
        sla = await db.scalar(select(SLARecord).where(SLARecord.grievance_id == gid))
        assert now <= sla.warning_at < sla.target_at and sla.breached_at is None
        assert public_deadline(await db.get(Grievance, gid), sla, now)['state'] == 'warning'
        assert await db.scalar(select(OutboxEvent.id).where(
            OutboxEvent.aggregate_id == gid, OutboxEvent.event_type == 'execution.sla_alert'
        ))
