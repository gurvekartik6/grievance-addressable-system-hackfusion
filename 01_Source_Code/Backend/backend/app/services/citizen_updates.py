"""Public milestones for a case whose ownership was checked by the lifecycle endpoint."""

from datetime import UTC, datetime

from sqlalchemy import select

from backend.app.models.registry import CitizenDispute, OutboxEvent, SLARecord


def public_deadline(g, sla, now):
    target = sla.target_at if sla else g.due_at
    if g.status in {"closed", "resolved"}:
        state = "completed"
    elif not target:
        state = "unknown"
    elif target <= now:
        state = "overdue"
    elif sla and sla.status == "warning":
        state = "warning"
    else:
        state = "on_track"
    return {"due_at": target, "state": state}


async def public_updates(db, grievance, resolution):
    gid = grievance.id
    sla = await db.scalar(select(SLARecord).where(SLARecord.grievance_id == gid))
    alerts = await db.execute(
        select(OutboxEvent.event_type, OutboxEvent.created_at)
        .where(
            OutboxEvent.aggregate_type == "grievance",
            OutboxEvent.aggregate_id == gid,
            OutboxEvent.event_type.in_(("execution.sla_alert", "execution.dependency_escalated")),
        )
        .order_by(OutboxEvent.created_at.desc())
        .limit(1)
    )
    latest = alerts.first()
    disputes = await db.execute(
        select(CitizenDispute.created_at, CitizenDispute.reviewed_at)
        .where(
            CitizenDispute.grievance_id == gid, CitizenDispute.citizen_id == grievance.citizen_id
        )
        .order_by(CitizenDispute.created_at.desc())
    )
    approved = (resolution.evidence or {}).get("approved_by") if resolution else None
    # Count approved material only. No raw notes, photos or employee identifiers.
    evidence = (resolution.evidence or {}) if approved else {}
    observations = evidence.get("observations") or []
    reviewed = bool(approved and grievance.status in {"closed", "resolved"})
    return {
        "reviewed_observations": len(observations) if reviewed else None,
        "deadline": public_deadline(grievance, sla, datetime.now(UTC)),
        "alert_at": latest[1] if latest else None,
        "dependency_alert": bool(latest and latest[0] == "execution.dependency_escalated"),
        "disputes": [{"submitted_at": a, "reviewed_at": b} for a, b in disputes],
        "approved_at": resolution.resolved_at
        if approved and grievance.status in {"closed", "resolved"}
        else None,
        "confirmed": bool(
            resolution and resolution.citizen_confirmed and grievance.status == "closed"
        ),
    }
