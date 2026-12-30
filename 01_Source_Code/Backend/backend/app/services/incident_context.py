"""Enrich an authorized group without broadening the previously checked visibility set."""

from sqlalchemy import select

from backend.app.agents.active_history import history_rows
from backend.app.agents.locality_catalog import match_locality
from backend.app.agents.orchestration import current_intake_query, verify_refs
from backend.app.models.registry import Department, OutboxEvent, WorkflowExecution


async def relationship_context(db, case, category, refs):
    department = await db.get(Department, category.responsible_department_id)
    alerts = await db.execute(
        select(OutboxEvent.aggregate_id, OutboxEvent.event_type)
        .where(
            OutboxEvent.aggregate_type == "grievance",
            OutboxEvent.aggregate_id.in_(list(refs)),
            OutboxEvent.event_type.in_(("execution.sla_alert", "execution.dependency_escalated")),
        )
        .distinct()
    )
    signals = [
        {
            "reference": refs[gid],
            "kind": "deadline" if kind == "execution.sla_alert" else "dependency",
        }
        for gid, kind in alerts
    ]
    history = (
        await history_rows(db, category.source_category_id) if category.source_category_id else []
    )
    area = match_locality(case.locality_code, history)
    saved = await db.scalar(
        current_intake_query(case)
        .order_by(WorkflowExecution.created_at.desc(), WorkflowExecution.id.desc())
        .limit(1)
    )
    checkpoint = saved.checkpoint if saved and isinstance(saved.checkpoint, dict) else {}
    ranked = checkpoint.get("hybrid_evidence")
    if not isinstance(ranked, list):
        ranked = []
    verified = verify_refs(ranked, history, category.source_category_id)
    return {
        "department": department.name if department else None,
        "category": category.name,
        "area": area.get("taluka"),
        "alerts": sorted(signals, key=lambda item: (item["reference"], item["kind"])),
        "history": [row["source_reference"] for row in verified[:5]],
    }
