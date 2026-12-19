"""Single registration point for transactional grievance and communication events."""
from backend.app.services.action_audit import automated_event
from backend.app.services.enrichment import enrich
from backend.app.services.demo_agents import auto_assign, simulate_delivery
from backend.app.services.event_notifications import notify
from backend.app.services.community_incidents import dispatch_update
from fastapi import HTTPException

async def optional_dispatch(db,event,action,stage):
    """Stale approval must not block ordinary case-event notification fan-out."""
    from backend.app.agents.tracing import trace_step
    try:
        async with db.begin_nested():
            with trace_step(stage):
                await action(db,event)
            await db.flush()
    except HTTPException as exc:
        if exc.status_code not in (403,404,409):raise
        db.add(automated_event(actor_type='AI_SYSTEM',action_name='execution.'+stage+'_blocked',
            subject_type='grievance',subject_id=event.aggregate_id,policy_outcome='current_approval_required',
            sanitized_summary='Optional automation blocked by current case or permission state; staff notification retained.',outcome='blocked'))

async def enrich_and_notify(db,event):
    await enrich(db,event)
    await notify(db,event)


async def approved_dispatch(db,event):
    await optional_dispatch(db,event,auto_assign,'assignment_selection')
    await notify(db,event)


async def acknowledged_dispatch(db,event):
    from backend.app.services.routine_dispatch import dispatch
    await optional_dispatch(db,event,dispatch,'inspection_dispatch')
    await notify(db,event)

async def order_progress(db,event):
    from backend.app.services.incident_coordination import publish_progress
    await notify(db,event)
    await publish_progress(db,event)

NOTIFICATION_EVENTS = (
    'execution.assigned',
    'execution.started',
    'execution.sla_alert',
    'lifecycle.clarification_requested',
    'lifecycle.clarification_answered',
    'review.requested',
    'grievance.status_changed',
    'enrichment.started',
    'enrichment.manual_fallback',
    'enrichment.manual_triage',
    'lifecycle.resolution_proposed',
    'lifecycle.resolved',
    'lifecycle.closed',
    'lifecycle.disputed',
    'lifecycle.reopened',
    'lifecycle.dispute_reviewed',
    'execution.support_confirmed',
    'execution.officer_designated',
    'execution.officer_reassigned',
    'execution.dependency_escalated',
    'execution.support_requested',
    'execution.support_cancelled',
    'execution.assignment_unavailable',
)

HANDLERS = {
    **{name: notify for name in NOTIFICATION_EVENTS},
    'execution.order_created': order_progress,
    'execution.order_updated': order_progress,
    'grievance.submitted': enrich_and_notify,
    'jurisdiction.transferred': enrich_and_notify,
    'community.update': dispatch_update,
    'review.decision_recorded': approved_dispatch,
    'communication.simulate': simulate_delivery,
    'execution.assignment_acknowledged': acknowledged_dispatch,
}
