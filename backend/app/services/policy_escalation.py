"""Idempotent policy escalation with durable state and immutable event history."""

from datetime import UTC, datetime, timedelta

from sqlalchemy import or_, select

from backend.app.models.registry import (
    Grievance,
    GrievanceCategory,
    PolicyEscalationEvent,
    PolicyEscalationState,
    PolicyVersion,
    SLARecord,
)

OPEN_STATUSES = (
    "submitted",
    "enrichment_pending",
    "enrichment_delayed",
    "triage",
    "awaiting_clarification",
    "human_review",
    "assignment_pending",
    "assigned",
    "in_progress",
    "awaiting_dependency",
    "resolution_proposed",
    "disputed",
    "reopened",
)
LEVELS = ("none", "supervisor", "senior_officer")


def _timers(spec):
    values = [
        int(x.strip())
        for x in spec.get("escalation_hours", "24|12").split("|")
        if x.strip().isdigit()
    ]
    return values if len(values) >= 2 else [24, 12]


async def advance_due_escalations(db):
    now = datetime.now(UTC)
    changed = 0
    async with db.begin():
        rows = (
            await db.execute(
                select(Grievance, SLARecord, GrievanceCategory, PolicyVersion)
                .join(SLARecord, SLARecord.grievance_id == Grievance.id)
                .join(GrievanceCategory, GrievanceCategory.id == Grievance.category_id)
                .join(PolicyVersion, PolicyVersion.id == SLARecord.policy_version_id)
                .where(
                    Grievance.status.in_(OPEN_STATUSES),
                    or_(SLARecor¶»§q«^