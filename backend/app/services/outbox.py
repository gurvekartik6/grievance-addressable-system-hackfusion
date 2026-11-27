"""Transactional local handlers only. External effects require separate idempotency."""
from datetime import datetime, timezone, timedelta
from sqlalchemy import select
from backend.app.models.registry import OutboxEvent

async def process_one(db, handlers, max_attempts=5):
    if not handlers: return False
    async with db.begin():
        now=datetime.now(timezone.utc)
        event=await db.scalar(select(OutboxEvent).where(OutboxEvent.status=='pending',OutboxEvent.available_at<=now,OutboxEvent.event_type.in_(list(handlers))).order_by(OutboxEvent.available_at,OutboxEvent.id).limit(1).with_for_update(skip_locked=True))
        if event is None: return False
        event.attempt_count+=1
        try:
            async with db.begin_nested():
                await handlers[event.event_type](db,event)
                await db.flush()
        except Exception:
            event.last_error='Handler failed'
            event.status='dead_letter' if event.attempt_count>=max_attempts else 'pending'
            event.available_at=now+timedelta(seconds=min(3600,2**min(event.attempt_count,12)))
        else:
            event.status='published'; event.published_at=now; event.last_error=None
        return True
