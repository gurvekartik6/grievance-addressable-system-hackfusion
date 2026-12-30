"""Transactional SLA warning, breach and policy-configured escalation monitoring."""
from datetime import datetime, timedelta, timezone

from sqlalchemy import Integer, and_, cast, func, or_, select

from backend.app.models.registry import AuditLog, Grievance, OutboxEvent, SLARecord
from backend.app.services.worker_isolation import case_filter

ACTIVE_STATUSES = (
    "submitted", "enrichment_pending", "enrichment_delayed", "triage",
    "awaiting_clarification", "human_review", "assignment_pending", "assigned",
    "in_progress", "awaiting_dependency", "resolution_proposed", "disputed", "reopened",
)


async def monitor_one(db):
    """Process one due warning, breach or escalation with an idempotent DB marker."""
    now = datetime.now(timezone.utc)
    async with db.begin():
        escalation_days = func.coalesce(
            cast(SLARecord.calculation_snapshot["escalation_after_days"].astext, Integer), 0
        )
        escalation_sent_at = SLARecord.calculation_snapshot["escalation_sent_at"].astext
        escalation_due = and_(
            SLARecord.status == "breached",
            escalation_days > 0,
            escalation_sent_at.is_(None),
            SLARecord.target_at + func.make_interval(0, 0, 0, escalation_days, 0, 0, 0) <= now,
        )
        warning_due = or_(
            SLARecord.target_at <= now,
            func.coalesce(SLARecord.warning_at, SLARecord.target_at - timedelta(hours=24)) <= now,
        )
        rows = (await db.execute(
            select(Grievance, SLARecord)
            .join(SLARecord, SLARecord.grievance_id == Grievance.id)
            .where(
                case_filter(),
                Grievance.status.in_(ACTIVE_STATUSES),
                or_(
                    and_(SLARecord.status == "on_track", warning_due),
                    and_(SLARecord.status == "warning", SLARecord.target_at <= now),
                    escalation_due,
                ),
            )
            .order_by(SLARecord.target_at, Grievance.id)
            .limit(100)
            .with_for_update(skip_locked=True, of=Grievance)
        )).all()
        for grievance, sla in rows:
            snapshot = sla.calculation_snapshot if isinstance(sla.calculation_snapshot, dict) else {}
            if sla.status == "breached":
                try:
                    escalation_days = int(snapshot.get("escalation_after_days") or 0)
                except (TypeError, ValueError):
                    escalation_days = 0
                if (escalation_days <= 0 or snapshot.get("escalation_sent_at")
                        or now < sla.target_at + timedelta(days=escalation_days)):
                    continue
                snapshot = {**snapshot, "escalation_sent_at": now.isoformat()}
                sla.calculation_snapshot = snapshot
                with _trace("sla_escalation"):
                    db.add(AuditLog(
                        actor_type="system", action="execution.sla_escalated",
                        subject_type="grievance", subject_id=grievance.id,
                        policy_reference=str(sla.policy_version_id) if sla.policy_version_id else None,
                        after_snapshot={"status": "escalated", "escalation_after_days": escalation_days},
                    ))
                db.add(OutboxEvent(
                    aggregate_type="grievance", aggregate_id=grievance.id,
                    event_type="execution.sla_escalated",
                    payload={"grievance_id": str(grievance.id), "status": "escalated",
                             "escalation_after_days": escalation_days},
                ))
                return True

            if sla.status == "warning" and sla.target_at > now:
                continue
            warning_at = sla.warning_at or (sla.target_at - timedelta(hours=24))
            if sla.target_at > now and warning_at > now:
                continue

            breached = sla.target_at <= now
            if breached:
                sla.status = "breached"
                sla.breached_at = sla.breached_at or now
                event_type = "execution.sla_alert"
                payload_status = "breached"
                action = "execution.sla_breached"
            else:
                sla.status = "warning"
                sla.warning_at = now
                event_type = "execution.sla_alert"
                payload_status = "warning"
                action = "execution.sla_warning"

            with _trace("sla_escalation"):
                db.add(AuditLog(
                    actor_type="system", action=action, subject_type="grievance",
                    subject_id=grievance.id,
                    policy_reference=str(sla.policy_version_id) if sla.policy_version_id else None,
                    after_snapshot={"status": payload_status, "target_at": sla.target_at.isoformat()},
                ))
            db.add(OutboxEvent(
                aggregate_type="grievance", aggregate_id=grievance.id,
                event_type=event_type,
                payload={"grievance_id": str(grievance.id), "status": payload_status,
                         "escalation_after_days": int(snapshot.get("escalation_after_days") or 0)},
            ))
            return True
    return False


def _trace(name):
    from backend.app.agents.tracing import trace_step
    return trace_step(name)
