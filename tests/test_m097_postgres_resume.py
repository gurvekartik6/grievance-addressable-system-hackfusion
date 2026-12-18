import os
import asyncio
from datetime import datetime, timezone
from uuid import uuid4
import pytest
from fastapi import HTTPException
from sqlalchemy.engine import make_url

@pytest.mark.skipif(os.getenv("RUN_DB_INTEGRATION")!="1",reason="Disposable PostgreSQL only")
def test_persistent_authorized_resume():
    from langgraph.checkpoint.postgres import PostgresSaver
    from backend.app.core.config import settings
    from backend.app.core.auth import Principal
    from backend.app.infrastructure.database.session import AsyncSessionFactory
    from backend.app.infrastructure.database.engine import dispose_database_engine
    from backend.app.models.registry import Department, GrievanceCategory, Grievance, GrievanceDepartment, PolicyVersion, User, HumanReview
    from backend.app.services import governance, workflow_resume
    from scripts.isolated_target import require_isolated_target
    require_isolated_target(settings.database_url)
    url=make_url(settings.database_url).set(drivername="postgresql",query={"sslmode":settings.database_ssl})
    with PostgresSaver.from_conn_string(url.render_as_string(hide_password=False)) as saver:
        saver.setup()
    async def run():
        try:
            async with AsyncSessionFactory() as db:
                d,c,g,u,p=[uuid4() for _ in range(5)]
                async with db.begin():
                    db.add_all([Department(id=d,code=d.hex,name=f"Test {d.hex}"),User(id=u,display_name="Test")])
                    await db.flush()
                    db.add(GrievanceCategory(id=c,code=c.hex,name="Test",responsible_department_id=d))
                    await db.flush()
                    db.add_all([Grievance(id=g,public_reference=g.hex,category_id=c,title="Test",description="Synthetic",status="triage",version=1),PolicyVersion(id=p,policy_key=f"category:{c}",version=1,status="active",rules={"schema_version":1,"require_human_review":True},effective_from=datetime.now(timezone.utc))])
                    await db.flush()
                    db.add(GrievanceDepartment(grievance_id=g,department_id=d,involvement_type="primary"))
                actor=Principal(frozenset({("review:decide",d)}),u)
                opened=await governance.open_review(db,g,1,actor)
                from uuid import UUID
                rid=UUID(opened["review_id"])
                version=opened["version"]
                async def rejected(a,v,code):
                    with pytest.raises(HTTPException) as e:
                        await workflow_resume.operate(db,rid,v,a,True)
                    assert e.value.status_code==code
                await rejected(Principal(frozenset(),u),version,403)
                await rejected(Principal(frozenset({("review:decide",uuid4())}),u),version,403)
                await rejected(actor,version-1,409)
                await rejected(actor,version,409)
                first=await workflow_resume.operate(db,rid,version,actor,False)
                assert first["outcome"]=="human_review_required"
                final=await workflow_resume.operate(db,rid,version,actor,True)
                assert final=={"outcome":"manual_reconciliation_required","execution_authorized":False,"version":version}
                assert await workflow_resume.operate(db,rid,version,actor,True)==final
                async with db.begin():
                    grievance=await db.get(Grievance,g)
                    assert grievance.status=="human_review" and grievance.version==version
                    assert (await db.get(HumanReview,rid)).status=="pending"
                    grievance.is_sensitive=True
                await rejected(actor,version,403)
                async with db.begin():
                    (await db.get(Grievance,g)).is_sensitive=False
                    (await db.get(PolicyVersion,p)).status="retired"
                await rejected(actor,version,409)
        finally:
            await dispose_database_engine()
    asyncio.run(run())
