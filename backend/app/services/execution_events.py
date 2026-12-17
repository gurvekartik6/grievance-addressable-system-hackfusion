"""Single registration point for transactional grievance and communication events."""
from backend.app.services.enrichment import enrich
from backend.app.services.demo_agents import auto_assign, simulate_delivery
from backend.app.services.event_notifications import notify

async def enrich_and_notify(db,event):
    await enrich(db,event)
    await notify(db,event)


async def approved_dispatch(db,event):
    from backend.app.agents.tracing import trace_step
    with trace_step('assignment_selection'):
        await auto_assign(db,event)
    await notify(db,event)


async def acknowledged_dispatch(db,event):
    from backend.app.services.routine_dispatch import dispatch
    from backend.app.agents.tracing import trace_step
    with trace_step('inspection_dispatch'):
        await dispatch(db,event)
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
    'review.decision_recorded': approved_dispatch,
    'communication.simulate': simulate_delivery,
    'execution.assignment_acknowledged': acknowledged_dispatch,
}
