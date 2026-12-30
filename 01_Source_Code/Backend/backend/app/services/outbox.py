"""Transactional local handlers only. External effects require separate idempotency."""
from datetime import datetime, timezone, timedelta
from sqlalchemy import select
from backend.app.services.citizen_receipt import recoverable, queue_recovery
from backend.app.models.registry import OutboxEvent
from backend.app.services.worker_isolation import event_filter

async def process_one(db, handlers, max_attempts=5, *, quarantine_unknown=False):
    if not handlers: return False
    async with db.begin():
        now=datetime.now(timezone.utc)
        query=select(OutboxEvent).where(event_filter(),OutboxEvent.status=='pending',OutboxEvent.available_at<=now,OutboxEvent.event_type.not_in(('communication.live','citizen.email_receipt')))
        if not quarantine_unknown:
            query=query.where(OutboxEvent.event_type.in_(list(handlers)))
        event=await db.scalar(query.order_by(OutboxEvent.available_at,OutboxEvent.id).limit(1).with_for_update(skip_locked=True))
        if event is None: return False
        if event.event_type not in handlers:
            event.status='dead_letter'
            event.last_error='Unsupported event type'
            return True
        event.attempt_count+=1
        try:
            async with db.begin_nested():
                await handlers[event.event_type](db,event)
                await db.flush()
        except Exception as exc:
            # Stable diagnostic classes only; do not store private message text or raw exception details.
            event.last_error='Handler timeout' if isinstance(exc,TimeoutError) else 'Handler validation failed' if isinstance(exc,ValueError) else 'Handler failed'
            event.status='dead_letter' if event.attempt_count>=max_attempts else 'pending'
            event.available_at=now+timedelta(seconds=min(3600,2**min(event.attempt_count,12)))
            if event.event_type=='communication.simulate':
                from backend.app.models.registry import Notification
                n=await db.get(Notification,event.aggregate_id)
                if n and n.status!='simulated_delivered':
                    n.attempt_count=int((event.payload or {}).get('prior_attempts',0))+event.attempt_count
                    n.status='failed' if event.status=='dead_letter' else 'pending'
                    n.last_error=event.last_error
        else:
            event.status='published'; event.published_at=now; event.last_error=None
        return True


def authorize_recovery(actor):
    from fastapi import HTTPException
    if not actor.user_id or not actor.allows('outbox:recover'):
        raise HTTPException(403,'Recovery permission required')

async def dead_letters(db,actor,offset=0,limit=50):
    authorize_recovery(actor)
    from backend.app.services.execution_events import HANDLERS
    rows=(await db.scalars(select(OutboxEvent).where(event_filter(),OutboxEvent.status=='dead_letter').order_by(OutboxEvent.created_at,OutboxEvent.id).offset(offset).limit(limit))).all()
    return [{'id':str(e.id),'event_type':e.event_type,'attempt_count':e.attempt_count,'retryable':recoverable(e) or e.event_type in HANDLERS and e.published_at is None} for e in rows]

async def retry_dead_letter(db,event_id,expected_attempts,actor):
    from fastapi import HTTPException
    from uuid import uuid4
    from backend.app.models.registry import AuditLog
    from backend.app.services.execution_events import HANDLERS
    authorize_recovery(actor)
    async with db.begin():
        e=await db.scalar(select(OutboxEvent).where(event_filter(),OutboxEvent.id==event_id).with_for_update())
        if e is None:
            raise HTTPException(404,'Event unavailable')
        if e.event_type=='citizen.email_receipt':
            if e.attempt_count!=expected_attempts or not await queue_recovery(db,e,approved=True):
                raise HTTPException(409,'Receipt cannot be safely retried')
            db.add(AuditLog(actor_user_id=actor.user_id,actor_type='user',action='receipt.retry',
                subject_type='outbox_event',subject_id=e.id,correlation_id=str(uuid4())))
            return {'id':str(e.id),'status':e.status}
        if e.status!='dead_letter' or e.published_at is not None or e.attempt_count!=expected_attempts or e.event_type not in HANDLERS:
            raise HTTPException(409,'Event cannot be retried')
        db.add(AuditLog(actor_user_id=actor.user_id,actor_type='user',action='outbox.retry',subject_type='outbox_event',subject_id=e.id,correlation_id=str(uuid4()),before_snapshot={'status':e.status,'attempt_count':e.attempt_count},after_snapshot={'status':'pending','attempt_count':0}))
        if e.event_type=='communication.simulate':
            e.payload={**(e.payload or {}),'prior_attempts':int((e.payload or {}).get('prior_attempts',0))+e.attempt_count}
        e.status='pending'
        e.attempt_count=0
        e.available_at=datetime.now(timezone.utc)
        e.last_error=None
        if e.event_type=='communication.simulate':
            from backend.app.models.registry import Notification
            n=await db.get(Notification,e.aggregate_id)
            if n and n.status!='simulated_delivered': n.status='pending';n.last_error=None
        return {'id':str(e.id),'status':e.status}
