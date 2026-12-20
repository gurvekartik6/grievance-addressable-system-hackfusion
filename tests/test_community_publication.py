"""Exercise the actual publication threshold against migrated disposable PostgreSQL."""
import os
from datetime import datetime, timedelta, timezone
from uuid import UUID, uuid4

import pytest
from fastapi import HTTPException
from sqlalchemy import select

from backend.app.core.auth import Principal
from backend.app.models.registry import (
    Citizen, Department, Grievance, GrievanceCategory, GrievanceDepartment,
    GrievanceRelation, Permission, Role, RolePermission, User, UserRole,
)
from backend.app.services import community_incidents as incidents


@pytest.mark.skipif(os.getenv("RUN_DB_INTEGRATION") != "1", reason="Disposable PostgreSQL only")
@pytest.mark.asyncio
async def test_three_citizens_publication_and_withdrawal():
    from backend.app.infrastructure.database.engine import dispose_database_engine
    from backend.app.infrastructure.database.session import AsyncSessionFactory

    try:
        async with AsyncSessionFactory() as db:
            await check_publication(db)
    finally:
        await dispose_database_engine()


async def check_publication(db):
    dept, cat, role, reviewer_id = (uuid4() for _ in range(4))
    users, people, cases = ([uuid4() for _ in range(3)] for _ in range(3))
    reviewer = Principal(frozenset({("review:decide", dept)}), reviewer_id)
    actor = Principal(frozenset({("citizen:self", None)}), users[0])
    now = datetime.now(timezone.utc)
    async with db.begin():
        perm = await db.scalar(select(Permission).where(Permission.code == "citizen:self"))
        if not perm:
            perm = Permission(id=uuid4(), code="citizen:self")
            db.add(perm)
        db.add_all(User(id=uid, display_name="Test user") for uid in users + [reviewer_id])
        db.add(Department(id=dept, code=dept.hex, name="Test "+dept.hex))
        db.add(Role(id=role, code=role.hex, name="Test resident"))
        await db.flush()
        db.add(RolePermission(role_id=role, permission_id=perm.id))
        db.add(GrievanceCategory(id=cat, code=cat.hex, name="Pipes", sla_days=3,
            responsible_department_id=dept,
            policy_metadata={"record":{"sensitive":"FALSE","identity_hiding":"FALSE"}}))
        for uid, person in zip(users, people):
            db.add(UserRole(user_id=uid, role_id=role))
            db.add(Citizen(id=person, user_id=uid))
        await db.flush()
        for gid, person in zip(cases, people):
            db.add(Grievance(id=gid, public_reference=gid.hex, citizen_id=person,
                category_id=cat, title="Pipe", description="Water pipe leak",
                locality_code="Synthetic ward", status="triage", submitted_at=now,
                due_at=now+timedelta(days=3)))
        await db.flush()
        for gid in cases:
            db.add(GrievanceDepartment(grievance_id=gid, department_id=dept, involvement_type="primary"))
    for gid in cases[1:]:
        with pytest.raises(HTTPException) as error:
            await incidents.publish(db, cases[0], reviewer, True)
        assert error.value.status_code == 409
        async with db.begin():
            db.add(GrievanceRelation(source_grievance_id=gid, target_grievance_id=cases[0],
                relation_type="related_incident", confirmation_status="confirmed"))
    publication = await incidents.publish(db, cases[0], reviewer, True)
    pid = UUID(publication["id"])
    assert (await incidents.subscribe(db, pid, actor, True, True))["status"] == "subscribed"
    async with db.begin():
        views = (await incidents.listing(db, actor, 0))["incidents"]
        view = next(v for v in views if v["id"] == str(pid))
        assert view["affected"] and view["subscribed"]
        assert "Synthetic ward" not in str(view) and cases[0].hex not in str(view)
    await incidents.publish(db, cases[0], reviewer, False)
    async with db.begin():
        assert not any(v["id"] == str(pid) for v in (await incidents.listing(db, actor, 0))["incidents"])
    assert (await incidents.subscribe(db, pid, actor, False, False))["status"] == "unsubscribed"
