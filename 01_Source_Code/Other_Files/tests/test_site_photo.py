import asyncio
import base64
import os
from io import BytesIO
from uuid import uuid4, UUID

import pytest
from PIL import Image
from backend.app.services.photo_evidence import sanitize_photo


def jpeg():
    buf = BytesIO()
    Image.new("RGB", (800, 600), "blue").save(buf, "JPEG", quality=68)
    return base64.b64encode(buf.getvalue()).decode()


@pytest.mark.skipif(os.getenv("RUN_DB_INTEGRATION") != "1", reason="Disposable database only")
def test_site_photo_retry():
    from backend.app.infrastructure.database.session import AsyncSessionFactory
    from backend.app.infrastructure.database.engine import dispose_database_engine
    from backend.app.models.registry import User, Citizen, Department, GrievanceCategory, Grievance, GrievanceDepartment
    from backend.app.core.auth import Principal
    from backend.app.api.v1.endpoints.civic_access import Evidence
    from backend.app.services.civic_access import add_evidence, evidence_view

    async def run():
        uid, cid, dept, cat, gid = [uuid4() for _ in range(5)]
        actor = Principal(frozenset({("citizen:self", None)}), uid)
        try:
            async with AsyncSessionFactory() as db:
                async with db.begin():
                    db.add_all([User(id=uid, display_name="Test"), Department(id=dept, code=dept.hex, name=dept.hex)])
                    await db.flush()
                    db.add_all([Citizen(id=cid, user_id=uid), GrievanceCategory(id=cat, code=cat.hex, name="Road", responsible_department_id=dept, sla_days=3)])
                    await db.flush()
                    db.add(Grievance(id=gid, citizen_id=cid, public_reference=gid.hex, category_id=cat, title="Road", description="Broken public road", status="submitted"))
                    await db.flush()
                    db.add(GrievanceDepartment(grievance_id=gid, department_id=dept, involvement_type="primary"))
                payload = Evidence(photo=jpeg(), consent=True, latitude=19.151, longitude=77.306, landmark="Park")
                for _ in range(2):
                    assert await add_evidence(db, gid, actor, payload) == {"status": "saved"}
                result = await evidence_view(db, gid, actor)
                assert len(result["photos"]) == 1 and result["location"]["landmark"] == "Park"
                photo = await evidence_view(db, gid, actor, UUID(result["photos"][0]["id"]))
                assert photo["image_base64"] == sanitize_photo(payload.photo)[0]
        finally:
            await dispose_database_engine()
    asyncio.run(run())


def test_sanitized_photo_stays_within_limit():
    import random
    raw = BytesIO()
    Image.frombytes("L", (530, 530), random.Random(8).randbytes(530 ** 2)).save(raw, "JPEG", quality=68)
    source = base64.b64encode(raw.getvalue()).decode()
    assert len(source) <= 200000
    encoded, _ = sanitize_photo(source)
    assert len(encoded) <= 200000
    with Image.open(BytesIO(base64.b64decode(encoded))) as image:
        assert image.format == "JPEG" and not image.getexif()
