"""Exercise citizen consent, department publication and withdrawal on disposable PostgreSQL."""
import os
from datetime import datetime, timedelta, timezone
from uuid import UUID, uuid4

import pytest
from fastapi import HTTPException
from sqlalchemy import select

from backend.app.core.auth import Principal
from backend.app.models.registry import (
    Citizen, Department, Grievance, GrievanceCategory, GrievanceDepartment,
    Permission, Role, RolePermission, User, UserRole,
)
from backend.app.services import community_incidents as incidents
from backend.app.services import community_participation as participation


@pytest.mark.skipif(os.getenv("RUN_DB_INTEGRATION") != "1", reason="Disposable PostgreSQL only")
@pytest.mark.asyncio
async def test_consent_based_publication_and_withdrawal(monkeypatch):
    from backend.app.infrastructure.database.engine import dispose_database_engine
    from backend.app.infrastructure.database.session import AsyncSessionFactory

    try:
        async with AsyncSessionFactory() as db:
            await check_publication(db, monkeypatch)
    finally:
        await dispose_database_engine()


async def check_publication(db, monkeypatch):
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
    # One explicitly consenting citizen is sufficient; no three-citizen threshold.
    with pytest.raises(HTTPException) as missing_consent:
        await incidents.publish(db, cases[0], reviewer, True)
    assert missing_consent.value.status_code == 409
    await incidents.set_public_consent(db, cases[0], actor, True)
    publication = await incidents.publish(db, cases[0], reviewer, True, "A public water pipe issue has been reported in the approved locality.")
    pid = UUID(publication["id"])
    # Publication eligibility must not inherit the separate three-citizen grouping threshold.
    root = await db.get(Grievance, cases[0])
    category = await db.get(GrievanceCategory, cat)
    assert not await incidents.group(db, root, category)
    await db.commit()
    status = await incidents.publication_status(db, cases[0], reviewer)
    assert status["status"] == "published" and status["eligible"] is True

    # The real PostgreSQL search must retain a useful lexical fallback if the
    # multilingual model cannot load, while reading only approved public rows.
    async def unavailable_embedding(_value):
        raise RuntimeError("embedding model unavailable")
    monkeypatch.setattr(incidents, "embed_public_text", unavailable_embedding)
    duplicate_result = await incidents.possible_duplicates(
        db, actor,
        "A public water pipe issue has been reported in the approved locality.",
        "District level", "Pipes",
    )
    assert duplicate_result["semantic_search"] is False
    assert [item["public_id"] for item in duplicate_result["matches"]] == [str(pid)]

    # Exercise the actual PostgreSQL Haversine filter and projection, not only
    # SQL compilation. Approximate and out-of-radius locations must be excluded.
    root = await db.get(Grievance, cases[0])
    root.location_data = {"latitude": 19.0760, "longitude": 72.8777}
    root.location_precision = "point"
    await db.commit()
    nearby_result = await incidents.public_listing(
        db, 0, latitude=19.0760, longitude=72.8777, radius_km=1,
    )
    assert [item["id"] for item in nearby_result["incidents"]] == [str(pid)]
    assert nearby_result["incidents"][0]["distance_km"] == 0.0
    outside_result = await incidents.public_listing(
        db, 0, latitude=20.0, longitude=73.0, radius_km=1,
    )
    assert outside_result["incidents"] == []
    root.location_precision = "approximate"
    await db.commit()
    approximate_result = await incidents.public_listing(
        db, 0, latitude=19.0760, longitude=72.8777, radius_km=1,
    )
    assert approximate_result["incidents"] == []
    await db.commit()

    assert (await incidents.subscribe(db, pid, actor, True, True))["status"] == "subscribed"
    management = await incidents.public_publication_management(db, reviewer)
    managed = next(item for item in management['publications'] if item['public_id'] == str(pid))
    assert managed['publication_status'] == 'published' and managed['consent_active'] is True
    await db.commit()
    supporter = Principal(frozenset({("citizen:self", None)}), users[1])
    assert (await participation.support_issue(db, supporter, pid, True))["support_count"] == 1
    assert (await participation.support_issue(db, supporter, pid, True))["support_count"] == 1
    assert (await participation.support_issue(db, supporter, pid, False))["support_count"] == 0
    with pytest.raises(HTTPException) as own_support:
        await participation.support_issue(db, actor, pid, True)
    assert own_support.value.status_code == 409
    async with db.begin():
        views = (await incidents.listing(db, actor, 0))["incidents"]
        view = next(v for v in views if v["id"] == str(pid))
        assert view["summary"] == "A public water pipe issue has been reported in the approved locality."
        assert view["affected"] and view["subscribed"]
        assert "Synthetic ward" not in str(view) and cases[0].hex not in str(view)
    await incidents.set_public_consent(db, cases[0], actor, False)
    async with db.begin():
        indexed_status = await db.execute(__import__('sqlalchemy').text('SELECT publication_status FROM public_grievance_search_documents WHERE grievance_id=:gid'), {'gid': cases[0]})
        assert indexed_status.scalar_one() == 'withdrawn'
        from backend.app.models.registry import Notification
        notices = await db.scalar(select(__import__('sqlalchemy').func.count()).select_from(Notification).where(
            Notification.recipient_user_id == users[0],
            Notification.template_key == 'community.incident_unavailable',
        ))
        assert notices == 1
    async with db.begin():
        assert not any(v["id"] == str(pid) for v in (await incidents.listing(db, actor, 0))["incidents"])
        assert not any(v["id"] == str(pid) for v in (await incidents.public_listing(db, 0))["incidents"])
        assert await db.get(Grievance, cases[0]) is not None
    assert (await incidents.subscribe(db, pid, actor, False, False))["status"] == "unsubscribed"
    sensitive_category, sensitive_case = uuid4(), uuid4()
    async with db.begin():
        db.add(GrievanceCategory(id=sensitive_category, code=sensitive_category.hex,
            name="Sensitive QA category", responsible_department_id=dept, sensitive=True, identity_hiding=True))
        await db.flush()
        db.add(Grievance(id=sensitive_case, public_reference=sensitive_case.hex, citizen_id=people[0],
            category_id=sensitive_category, title="Private issue", description="Sensitive personal matter",
            locality_code="Synthetic ward", status="triage", submitted_at=now, due_at=now+timedelta(days=3)))
        await db.flush()
        db.add(GrievanceDepartment(grievance_id=sensitive_case, department_id=dept, involvement_type="primary"))
    with pytest.raises(HTTPException) as sensitive_consent:
        await incidents.set_public_consent(db, sensitive_case, actor, True)
    assert sensitive_consent.value.status_code == 409
