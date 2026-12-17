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

NOTIFICATION_EVENTS = (
    'execution.assigned',
    'execution.started',
    'execution.order_created',
    'execution.order_updated',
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
    'grievance.submitted': enrich_and_notify,
    'review.decision_recorded': approved_dispatch,
    'communication.simulate': simulate_delivery,
    'execution.assignment_acknowledged': acknowledged_dispatch,
}
