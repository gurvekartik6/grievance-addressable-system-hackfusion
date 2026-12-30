"""Disposable PostgreSQL acceptance for activities, volunteers and ratings."""
import os
from datetime import datetime, timedelta, timezone
from uuid import UUID, uuid4
import pytest
from sqlalchemy import select
from fastapi import HTTPException
from backend.app.core.auth import Principal
from backend.app.models.registry import (Citizen, Department, Grievance, GrievanceCategory,
    GrievanceStatusHistory, Permission, Role, RolePermission, User, UserRole)
from backend.app.services import community_participation as svc

@pytest.mark.skipif(os.getenv("RUN_DB_INTEGRATION") != "1", reason="Disposable PostgreSQL only")
@pytest.mark.asyncio
async def test_activity_volunteer_and_rating_lifecycle():
    from backend.app.infrastructure.database.engine import dispose_database_engine
    from backend.app.infrastructure.database.session import AsyncSessionFactory
    ids=[uuid4() for _ in range(9)]
    manager_id,a_id,b_id,dep_id,role_id,perm_id,cat_id,person_id,gid=ids
    person_b_id=uuid4()
    manager=Principal(frozenset({("department:manage",dep_id)}),manager_id)
    a=Principal(frozenset({("citizen:self",None)}),a_id)
    b=Principal(frozenset({("citizen:self",None)}),b_id)
    now=datetime.now(timezone.utc)
    try:
        async with AsyncSessionFactory() as db:
            async with db.begin():
                db.add_all([User(id=u,display_name="QA "+u.hex) for u in (manager_id,a_id,b_id)])
                db.add_all([Department(id=dep_id,code=dep_id.hex,name="QA department "+dep_id.hex),
                    Role(id=role_id,code=role_id.hex,name="QA citizen role"),])
                await db.flush()
                permission=await db.scalar(select(Permission).where(Permission.code=="citizen:self"))
                if permission is None:
                    permission=Permission(id=perm_id,code="citizen:self")
                    db.add(permission)
                    await db.flush()
                db.add_all([RolePermission(role_id=role_id,permission_id=permission.id),UserRole(user_id=a_id,role_id=role_id),
                    UserRole(user_id=b_id,role_id=role_id),Citizen(id=person_id,user_id=a_id),Citizen(id=person_b_id,user_id=b_id),
                    GrievanceCategory(id=cat_id,code=cat_id.hex,name="QA category",responsible_department_id=dep_id,sla_days=3)])
                await db.flush()
                db.add_all([Grievance(id=gid,public_reference="QA-"+gid.hex,citizen_id=person_id,category_id=cat_id,
                    title="Resolved QA issue",description="Synthetic QA issue",status="resolved"),
                    GrievanceStatusHistory(grievance_id=gid,new_status="resolved",changed_by_user_id=manager_id)])
            data={"department_id":dep_id,"title":"QA cleanliness drive","description":"Synthetic database acceptance activity.",
                "activity_type":"cleanliness_drive","locality":"QA Ward","starts_at":now+timedelta(hours=2),
                "ends_at":now+timedelta(hours=4),"capacity":1}
            with pytest.raises(HTTPException) as denied: await svc.create_activity(db,a,data)
            assert denied.value.status_code==403
            activity=UUID((await svc.create_activity(db,manager,data))["id"])
            assert (await svc.volunteer(db,a,activity,True))["status"]=="registered"
            with pytest.raises(HTTPException) as full: await svc.volunteer(db,b,activity,True)
            assert full.value.status_code==409
            assert (await svc.volunteer(db,a,activity,False))["status"]=="cancelled"
            assert (await svc.volunteer(db,b,activity,True))["status"]=="registered"
            assert (await svc.verify_volunteer(db,manager,activity,b_id,True))["status"]=="verified"
            assert (await svc.complete_activity(db,manager,activity,"Department verified completion."))["status"]=="completed"
            with pytest.raises(HTTPException) as missing: await svc.rate_service(db,a,gid,{"rating_type":"resolution","rating":4})
            assert missing.value.status_code==422
            await svc.rate_service(db,a,gid,{"rating_type":"resolution","rating":4,"resolution_state":"partially_resolved"})
            await svc.rate_service(db,a,gid,{"rating_type":"interaction","rating":5,"resolution_state":None})
            options=await svc.rating_options(db,a,gid)
            assert options["resolution_available"] and options["interaction_available"]
            assert {r["rating_type"] for r in options["ratings"]}=={"resolution","interaction"}
            public_activities = (await svc.list_activities(db))["activities"]
            completed_activity = next(x for x in public_activities if x["id"] == str(activity))
            assert completed_activity["status"] == "completed"
            assert completed_activity["department_name"] == "QA department " + dep_id.hex
            profile_a=await svc.contribution_profile(db,a)
            profile_b=await svc.contribution_profile(db,b)
            assert profile_a["counts"]["resolved_grievances"] == 1
            assert profile_a["counts"]["activities_joined"] == 0
            assert profile_b["counts"]["activities_joined"] == 1
            assert profile_b["counts"]["improvements_verified"] == 1
            visibility={"public":True,"resolved_grievances":True,"issues_supported":False,
                "activities_joined":True,"improvements_verified":True}
            await db.commit()
            await svc.set_profile_visibility(db,b,visibility)
            public_profile=await svc.public_contribution_profile(db,b_id)
            assert public_profile["counts"]["activities_joined"] == 1
            assert public_profile["counts"]["issues_supported"] is None
            await db.commit()
            await svc.set_profile_visibility(db,b,{**visibility,"public":False})
            with pytest.raises(HTTPException) as hidden:
                await svc.public_contribution_profile(db,b_id)
            assert hidden.value.status_code == 404
    finally:
        await dispose_database_engine()
