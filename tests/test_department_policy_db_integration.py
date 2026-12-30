"""Department policy activation against an explicitly pinned disposable PostgreSQL branch."""
import os
from datetime import datetime, timedelta, timezone
from uuid import uuid4

import pytest
from sqlalchemy import delete, select

pytestmark = pytest.mark.skipif(
    os.getenv("RUN_DB_INTEGRATION") != "1",
    reason="Disposable migrated PostgreSQL only",
)


@pytest.mark.asyncio
async def test_department_policy_activation_revises_existing_grievance_and_sla():
    from backend.app.api.v1.endpoints.department_policies import (
        CategoryPolicy,
        DepartmentPolicyInput,
        activate_department_policy,
        save_department_policy,
        validate_department_policy,
    )
    from backend.app.core.auth import Principal
    from backend.app.domain.policy import category_policy
    from backend.app.infrastructure.database.engine import dispose_database_engine
    from backend.app.infrastructure.database.session import AsyncSessionFactory
    from backend.app.models.registry import (
        AuditLog,
        Department,
        Grievance,
        GrievanceCategory,
        GrievanceDepartment,
        OutboxEvent,
        PolicyVersion,
        SLARecord,
        User,
    )
    from backend.app.services.governance import active_policy
    from backend.app.services.sla_monitor import monitor_one

    department_id, category_id, grievance_id, user_id = (uuid4() for _ in range(4))
    suffix = uuid4().hex[:12].upper()
    department_code = "TSTPOL_" + suffix
    category_code = "TSTCAT_" + suffix
    policy_key = "department:" + str(department_id)
    submitted_at = datetime.now(timezone.utc) - timedelta(days=1)
    imported_record = {
        "sensitive": "FALSE",
        "identity_hiding": "FALSE",
        "auto_resolution_allowed": "FALSE",
        "default_priority": "LOW",
        "legacy_marker": "must-survive",
    }
    actor = Principal(frozenset({("intelligence:admin", None)}), user_id)

    try:
        async with AsyncSessionFactory() as db:
            async with db.begin():
                db.add_all([
                    User(id=user_id, display_name="Department policy integration administrator"),
                    Department(id=department_id, code=department_code, name="Policy integration department"),
                    GrievanceCategory(
                        id=category_id, code=category_code, name="Policy integration category",
                        responsible_department_id=department_id, sla_days=7,
                        policy_metadata={"record": imported_record},
                    ),
                ])
                await db.flush()
                db.add_all([
                    Grievance(
                        id=grievance_id, public_reference="TEST-" + suffix,
                        category_id=category_id, title="Policy integration test",
                        description="Synthetic test grievance for department policy activation.",
                        status="triage", priority="normal", submitted_at=submitted_at,
                        due_at=submitted_at + timedelta(days=7), is_sensitive=False,
                        identity_hidden=False, version=1,
                    ),
                    GrievanceDepartment(
                        grievance_id=grievance_id, department_id=department_id,
                        involvement_type="primary", confirmation_status="confirmed",
                    ),
                    SLARecord(
                        grievance_id=grievance_id,
                        target_at=submitted_at + timedelta(days=7),
                        warning_at=submitted_at + timedelta(days=6),
                        status="on_track",
                        calculation_snapshot={"legacy_marker": "preserve until activation"},
                    ),
                ])

        payload = DepartmentPolicyInput(categories=[CategoryPolicy(
            code=category_code, name="Policy integration category",
            description="Synthetic test category",
            sla_days=3, warning_hours=12, priority="high",
            required_documents=["Before photo"],
            sensitive=False, identity_hiding=False,
            auto_resolution_allowed=False, require_human_review=True,
            escalation_days=2,
        )])
        async with AsyncSessionFactory() as db:
            saved = await save_department_policy(department_id, payload, actor=actor, session=db)
        assert saved["status"] == "draft"

        async with AsyncSessionFactory() as db:
            validated = await validate_department_policy(department_id, actor=actor, session=db)
        assert validated["valid"] is True

        async with AsyncSessionFactory() as db:
            activated = await activate_department_policy(department_id, actor=actor, session=db)
        assert activated["status"] == "active"
        assert activated["open_grievances_re_evaluated"] == 1

        async with AsyncSessionFactory() as db:
            category = await db.get(GrievanceCategory, category_id)
            grievance = await db.get(Grievance, grievance_id)
            sla = await db.scalar(select(SLARecord).where(SLARecord.grievance_id == grievance_id))
            route = await db.scalar(select(GrievanceDepartment).where(
                GrievanceDepartment.grievance_id == grievance_id,
                GrievanceDepartment.department_id == department_id,
                GrievanceDepartment.involvement_type == "primary",
            ))
            policy = await active_policy(db, category_id)
            config = category_policy(policy.rules, category)

            assert policy.policy_key == policy_key
            assert policy.status == "active"
            assert category.policy_metadata["record"]["legacy_marker"] == "must-survive"
            assert category.policy_metadata["department_policy"]["version"] == policy.version
            assert config["required_documents"] == ["Before photo"]
            assert grievance.priority == "high"
            assert grievance.due_at == submitted_at + timedelta(days=3)
            assert grievance.extra_data["department_policy"]["required_documents"] == ["Before photo"]
            assert sla.policy_version_id == policy.id
            assert sla.target_at == submitted_at + timedelta(days=3)
            assert sla.warning_at == submitted_at + timedelta(days=3, hours=-12)
            assert sla.calculation_snapshot["escalation_after_days"] == 2
            assert route is not None and route.confirmation_status == "confirmed"

        # Exercise the policy-derived escalation deadline and idempotent outbox event.
        async with AsyncSessionFactory() as db:
            async with db.begin():
                sla = await db.scalar(select(SLARecord).where(SLARecord.grievance_id == grievance_id))
                sla.target_at = datetime.now(timezone.utc) - timedelta(days=3)
                sla.breached_at = sla.target_at
                sla.status = "breached"
        async with AsyncSessionFactory() as db:
            assert await monitor_one(db) is True
        async with AsyncSessionFactory() as db:
            escalation = await db.scalar(select(OutboxEvent).where(
                OutboxEvent.aggregate_id == grievance_id,
                OutboxEvent.event_type == "execution.sla_escalated",
            ))
            sla = await db.scalar(select(SLARecord).where(SLARecord.grievance_id == grievance_id))
            assert escalation is not None
            assert sla.calculation_snapshot["escalation_sent_at"]
    finally:
        async with AsyncSessionFactory() as db:
            async with db.begin():
                await db.execute(delete(OutboxEvent).where(OutboxEvent.aggregate_id == grievance_id))
                await db.execute(delete(AuditLog).where(AuditLog.subject_id.in_([department_id, grievance_id])))
                await db.execute(delete(SLARecord).where(SLARecord.grievance_id == grievance_id))
                await db.execute(delete(GrievanceDepartment).where(GrievanceDepartment.grievance_id == grievance_id))
                await db.execute(delete(Grievance).where(Grievance.id == grievance_id))
                await db.execute(delete(PolicyVersion).where(PolicyVersion.policy_key == policy_key))
                await db.execute(delete(GrievanceCategory).where(GrievanceCategory.id == category_id))
                await db.execute(delete(Department).where(Department.id == department_id))
                await db.execute(delete(User).where(User.id == user_id))
        await dispose_database_engine()
