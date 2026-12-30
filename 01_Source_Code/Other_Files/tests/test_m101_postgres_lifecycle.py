"""Full resolution/reopening transaction test against disposable PostgreSQL."""
import os
import asyncio
from datetime import datetime, timezone
from types import SimpleNamespace as NS
from uuid import uuid4, UUID
import pytest
from fastapi import HTTPException
from sqlalchemy import select

@pytest.mark.skipif(os.getenv("RUN_DB_INTEGRATION")!="1",reason="Disposable PostgreSQL only")
def test_resolution_reopening_cycle():
    from backend.app.core.config import settings
    from backend.app.core.auth import Principal
    from backend.app.infrastructure.database.session import AsyncSessionFactory
    from backend.app.infrastructure.database.engine import dispose_database_engine
    from backend.app.models.registry import Department, GrievanceCategory, Grievance, GrievanceDepartment, PolicyVersion, User, Citizen, ResolutionRecord, CitizenDispute, GrievanceStatusHistory, AuditLog, OutboxEvent, Assignment
    from backend.app.services import governance, execution, resolution
    from scripts.isolated_target import require_isolated_target
    require_isolated_target(settings.database_url)
    async def run():
        try:
            async with AsyncSessionFactory() as db:
                d,c,g,owner,worker,reviewer,arbiter,cit,p=[uuid4() for _ in range(9)]
                async with db.begin():
                    db.add_all([Department(id=d,code=d.hex,name=f"Synthetic {d.hex}"),*[User(id=u,display_name="Synthetic") for u in (owner,worker,reviewer,arbiter)]])
                    await db.flush()
                    db.add_all([Citizen(id=cit,user_id=owner),GrievanceCategory(id=c,code=c.hex,name="Synthetic",responsible_department_id=d)])
                    await db.flush()
                    db.add_all([Grievance(id=g,public_reference=g.hex,category_id=c,citizen_id=cit,title="Synthetic",description="Synthetic issue",status="submitted",version=1),PolicyVersion(id=p,policy_key=f"category:{c}",version=1,status="active",rules={"schema_version":1,"require_human_review":True},effective_from=datetime.now(timezone.utc))])
                    await db.flush()
                    db.add(GrievanceDepartment(grievance_id=g,department_id=d,involvement_type="primary"))
                citizen=Principal(frozenset({("citizen:self",None)}),owner)
                operator=Principal(frozenset({("execution:write",d)}),worker)
                officer=Principal(frozenset({("review:decide",d)}),reviewer)
                independent=Principal(frozenset({("review:decide",d)}),arbiter)
                async def work(version):
                    opened=await governance.open_review(db,g,version,officer)
                    decided=await governance.decide(db,UUID(opened["review_id"]),NS(expected_grievance_version=opened["version"],decision="approve_for_assignment",reason_code="EVIDENCE_SUFFICIENT"),officer)
                    assigned=await execution.assign(db,g,decided["version"],operator)
                    # Assign through the actual stored assignment, then acknowledge.
                    async with db.begin():
                        assignment=await db.scalar(select(Assignment).where(Assignment.id==UUID(assigned['assignment_id'])))
                        assignment.assignee_user_id=worker
                    ack=await execution.acknowledge(db,g,assigned['version'],operator)
                    order=await execution.create_order(db,g,NS(version=ack["version"],department_id=d,title="Synthetic repair",instructions="Verify synthetic issue",dependencies=[]),operator)
                    oid=UUID(order["order_id"])
                    started=await execution.update_order(db,g,oid,NS(version=1,status="in_progress"),operator)
                    await execution.update_order(db,g,oid,NS(version=started["version"],status="completed"),operator)
                    return order["version"]+2,oid
                with pytest.raises(HTTPException) as err:
                    await governance.prepare_review(db,g,1,citizen)
                assert err.value.status_code==403
                prepared=await governance.prepare_review(db,g,1,officer)
                assert prepared["status"]=="triage" and prepared["version"]==4
                v,oid=await work(prepared["version"])
                with pytest.raises(HTTPException) as err:
                    await resolution.operate(db,g,NS(version=v,text='Invalid evidence',evidence_items=[NS(order_id=uuid4(),observation='Synthetic')]),operator,'propose')
                assert err.value.status_code==422
                proposal=await resolution.operate(db,g,NS(version=v,text="Initial repair",evidence_items=[NS(order_id=oid,observation="First observation")]),operator,"propose")
                resolved=await resolution.operate(db,g,NS(version=proposal["version"],text=""),officer,"approve")
                disputed=await resolution.operate(db,g,NS(version=resolved["version"],text="Issue remains"),citizen,"dispute")
                assert disputed["status"]=="reopened"
                with pytest.raises(HTTPException) as blocked:
                    await governance.open_review(db,g,disputed["version"],officer)
                assert blocked.value.status_code==409
                data=NS(version=disputed["version"],outcome="reopen",text="Further work required")
                with pytest.raises(HTTPException) as err:
                    await resolution.review_dispute(db,g,data,officer)
                assert err.value.status_code==403
                with pytest.raises(HTTPException) as blocked:
                    await resolution.review_dispute(db,g,NS(version=disputed["version"],outcome="uphold",text="Reject reopening"),independent)
                assert blocked.value.status_code==409
                reopened=await resolution.review_dispute(db,g,data,independent)
                assert reopened["status"]=="reopened"
                v,oid=await work(reopened["version"])
                proposal=await resolution.operate(db,g,NS(version=v,text="Second repair",evidence_items=[NS(order_id=oid,observation="Second observation")]),operator,"propose")
                resolved=await resolution.operate(db,g,NS(version=proposal["version"],text=""),officer,"approve")
                closed=await resolution.operate(db,g,NS(version=resolved["version"],text=""),citizen,"accept")
                assert closed["status"]=="closed"
                async with db.begin():
                    r=await db.scalar(select(ResolutionRecord).where(ResolutionRecord.grievance_id==g))
                    assert r.citizen_confirmed and r.resolution_summary=="Second repair"
                    assert r.evidence["revisions"][0]["summary"]=="Initial repair"
                    assert r.evidence["revisions"][0]["evidence"]["observations"][0]["observation"]=="First observation"
                    assert r.evidence["observations"][0]["observation"]=="Second observation"
                    assert r.evidence["revisions"][0]["evidence"]["dispute_reviews"][0]["outcome"]=="reopen"
                    dispute=await db.scalar(select(CitizenDispute).where(CitizenDispute.grievance_id==g))
                    assert dispute.status=="reviewed" and dispute.reviewed_by_user_id==arbiter
                    states=(await db.scalars(select(GrievanceStatusHistory.new_status).where(GrievanceStatusHistory.grievance_id==g))).all()
                    assert states.count("resolved")==2 and "reopened" in states and "closed" in states
                    assert await db.scalar(select(AuditLog.id).where(AuditLog.subject_id==g,AuditLog.action=="lifecycle.closed"))
                    assert await db.scalar(select(OutboxEvent.id).where(OutboxEvent.aggregate_id==g,OutboxEvent.event_type=="lifecycle.closed"))
        finally:
            await dispose_database_engine()
    asyncio.run(run())
