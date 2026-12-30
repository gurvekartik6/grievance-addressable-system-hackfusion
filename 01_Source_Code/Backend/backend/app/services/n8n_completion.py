"""Signed external workflow completion evidence, not civic resolution evidence."""
from datetime import datetime,timezone
from hashlib import sha256
import hmac
import re
from uuid import UUID
from fastapi import HTTPException
from sqlalchemy import select
from backend.app.services.action_audit import automated_event
from backend.app.core.config import settings
from backend.app.models.registry import Notification,OutboxEvent
from backend.app.services.provider_callbacks import json_object
from backend.app.services.live_communication import EVENT,WORKFLOW_EVENTS

TERMINAL={'workflow_completed','workflow_failed'}

def verify(raw,headers):
    secret=settings.n8n_callback_secret
    if not settings.live_channels or len(secret)<32:raise HTTPException(404,'Unavailable')
    stamp=headers.get('x-jansahayak-timestamp','')
    sig=headers.get('x-jansahayak-signature','')
    if not re.fullmatch(r'[0-9]{1,12}',stamp) or abs(datetime.now(timezone.utc).timestamp()-int(stamp))>300:
        raise HTTPException(403,'Invalid webhook signature')
    expected='sha256='+hmac.new(secret.encode(),stamp.encode()+b'.'+raw,sha256).hexdigest()
    if not hmac.compare_digest(expected,sig):raise HTTPException(403,'Invalid webhook signature')
    data=json_object(raw)
    if set(data)!={'dispatch_id','event_id','status'} or data.get('status') not in ('completed','failed'):
        raise HTTPException(400,'Invalid workflow callback')
    try:return UUID(str(data['dispatch_id'])),UUID(str(data['event_id'])),data['status']
    except (ValueError,TypeError):raise HTTPException(400,'Invalid workflow callback') from None

async def observe(db,dispatch_id,source_id,status):
    # Same lock order as outbound worker. Never mutate a grievance or work order.
    e=await db.scalar(select(OutboxEvent).where(OutboxEvent.aggregate_type=='notification',
        OutboxEvent.aggregate_id==dispatch_id,OutboxEvent.event_type==EVENT).limit(1).with_for_update())
    if not e:return
    n=await db.scalar(select(Notification).where(Notification.id==dispatch_id).with_for_update())
    if not n or n.channel!='n8n' or n.template_key not in WORKFLOW_EVENTS or n.recipient_user_id or n.citizen_id:return
    p=n.payload or {}
    if p.get('simulated') is not False or p.get('event_id')!=str(source_id):return
    source=await db.get(OutboxEvent,source_id)
    if not source or source.aggregate_type!='grievance' or source.event_type!=n.template_key or str(source.aggregate_id)!=p.get('grievance_id'):return
    if n.status in TERMINAL:return
    if n.attempt_count<1:return
    if n.status not in ('provider_accepted','delivery_unknown') and not (
            settings.n8n_outbox_mode and n.status=='pending' and e.status=='pending'):
        return
    n.status='workflow_completed' if status=='completed' else 'workflow_failed'
    if status=='completed' and settings.n8n_coordinate_notifications:
        from sqlalchemy import update
        pending = select(Notification.id).where(Notification.channel.in_(('email','sms','whatsapp')),
            Notification.status=='pending',Notification.payload['event_id'].as_string()==str(source_id),
            Notification.payload['grievance_id'].as_string()==str(source.aggregate_id))
        await db.execute(update(OutboxEvent).where(OutboxEvent.event_type==EVENT,
            OutboxEvent.aggregate_type=='notification',OutboxEvent.aggregate_id.in_(pending),
            OutboxEvent.status=='pending',OutboxEvent.attempt_count==0).values(
            available_at=datetime.now(timezone.utc)).execution_options(synchronize_session=False))
    if status=='failed':await alert_admins(db,dispatch_id)
    n.provider_reference=str(dispatch_id)
    n.sent_at=n.sent_at or datetime.now(timezone.utc)
    n.last_error=None if status=='completed' else 'Workflow reported failure'
    e.status='published';e.published_at=e.published_at or datetime.now(timezone.utc);e.last_error=None
    db.add(automated_event(actor_type='AI_SYSTEM',action_name='communication.n8n_'+status,
        subject_type='notification',subject_id=n.id,policy_outcome='signed_workflow_evidence',
        sanitized_summary='External workflow reported terminal status; no civic work completion inferred.',
        outcome='success' if status=='completed' else 'failed'))


def completion_headers(dispatch_id, event_id):
    """One-use, short-lived acknowledgement. The signing key stays in FastAPI."""
    import json
    stamp = str(int(datetime.now(timezone.utc).timestamp()))
    body = json.dumps(dict(dispatch_id=str(dispatch_id), event_id=str(event_id),
                           status='completed'), separators=(',', ':'))
    mac = hmac.new(settings.n8n_callback_secret.encode(), (stamp+'.'+body).encode(), sha256)
    return {'X-Jansahayak-Timestamp': stamp, 'X-Jansahayak-Signature': 'sha256='+mac.hexdigest()}


async def alert_admins(db, dispatch_id):
    from uuid import uuid5
    from sqlalchemy.dialects.postgresql import insert
    from backend.app.models.registry import User, UserRole, Permission, RolePermission
    from backend.app.services.worker_isolation import staff_filter
    admins = select(UserRole.user_id).join(User, User.id==UserRole.user_id).join(
        RolePermission, RolePermission.role_id==UserRole.role_id).join(
        Permission, Permission.id==RolePermission.permission_id).where(
        staff_filter(User.id), User.is_active.is_(True), User.is_service_account.is_(False),
        UserRole.scope_department_id.is_(None), Permission.code=='intelligence:admin').distinct()
    for uid in (await db.scalars(admins)).all():
        await db.execute(insert(Notification).values(id=uuid5(dispatch_id,'alert:'+str(uid)),
            recipient_user_id=uid,channel='in_app',template_key='communication.workflow_failed',
            payload={'dispatch_id':str(dispatch_id)},status='pending').on_conflict_do_nothing(index_elements=['id']))


async def recover_workflows(factory):
    """Replay only idempotent coordination requests. Never replay citizen sends."""
    from datetime import timedelta
    from backend.app.services.live_communication import n8n_ready
    if not (settings.live_channels and settings.n8n_outbox_mode and n8n_ready()):
        return
    now=datetime.now(timezone.utc)
    async with factory() as db, db.begin():
        rows=await db.scalars(select(OutboxEvent).join(Notification,
            Notification.id==OutboxEvent.aggregate_id).where(
            OutboxEvent.event_type==EVENT,OutboxEvent.aggregate_type=='notification',
            OutboxEvent.status=='dead_letter',OutboxEvent.published_at.is_(None),
            OutboxEvent.created_at>=now-timedelta(hours=24),
            OutboxEvent.available_at<=now-timedelta(minutes=2),
            Notification.channel=='n8n',Notification.status=='delivery_unknown',
            Notification.payload.contains({'simulated':False}),
            Notification.template_key.in_(WORKFLOW_EVENTS),
            Notification.recipient_user_id.is_(None),Notification.citizen_id.is_(None)
        ).order_by(OutboxEvent.available_at).limit(10).with_for_update(of=OutboxEvent,skip_locked=True))
        for e in rows:
            n=await db.get(Notification,e.aggregate_id,with_for_update=True)
            if n is None or n.status!='delivery_unknown' or (n.payload or {}).get('simulated') is not False:
                continue
            if e.attempt_count>=4:
                n.status='failed'
                e.last_error=n.last_error=n.last_error or 'Workflow acknowledgement missing'
                await alert_admins(db,n.id)
                continue
            n.status=e.status='pending'
            e.available_at=now
            e.last_error=n.last_error
