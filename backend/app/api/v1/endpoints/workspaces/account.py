"""Caller role, citizen timeline and owned notifications."""
from uuid import UUID
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select, or_, and_
from backend.app.core.auth import principal
from backend.app.infrastructure.database.session import get_db_session
from backend.app.models.registry import Citizen, Grievance, GrievanceStatusHistory, Notification
from backend.app.services.field_access import field_only
from backend.app.api.v1.endpoints.workspaces.common import capabilities

router = APIRouter()

@router.get('/workspace/access')
async def access(actor=Depends(principal)):
    return capabilities(actor)

@router.get('/workspace/role-context')
async def role_context(actor=Depends(principal)):
    # Only return the caller's own role category, not grants, identities or other accounts.
    role = None
    if capabilities(actor)['department']:
        role = 'field' if field_only(actor) else 'supervisor' if any(code=='department:supervise' for code,_ in actor.grants) else 'department'
    return {'department_role': role}

PUBLIC_STATES = {'submitted','enrichment_pending','enrichment_delayed','triage','awaiting_clarification','human_review','assignment_pending','assigned','in_progress','awaiting_dependency','resolution_proposed','resolved','disputed','reopened','closed'}

@router.get('/citizen/grievances/{reference}/timeline')
async def timeline(reference: str, actor=Depends(principal), db=Depends(get_db_session)):
    if not actor.user_id or not actor.allows('citizen:self'):
        raise HTTPException(403, 'Forbidden')
    gid = await db.scalar(select(Grievance.id).join(Citizen, Grievance.citizen_id == Citizen.id).where(Citizen.user_id == actor.user_id, Grievance.public_reference == reference))
    if gid is None:
        raise HTTPException(404, 'Grievance not found')
    rows = (await db.execute(select(GrievanceStatusHistory.new_status, GrievanceStatusHistory.created_at).where(GrievanceStatusHistory.grievance_id == gid, GrievanceStatusHistory.new_status.in_(PUBLIC_STATES)).order_by(GrievanceStatusHistory.created_at, GrievanceStatusHistory.id).limit(200))).all()
    return [{'status': s, 'at': at} for s, at in rows]

@router.get('/workspace/notifications')
async def notifications(actor=Depends(principal), db=Depends(get_db_session), offset:int=Query(0,ge=0),limit:int=Query(100,ge=1,le=100)):
    if not actor.user_id:
        raise HTTPException(403, 'Forbidden')
    citizen_ids = select(Citizen.id).where(Citizen.user_id == actor.user_id)
    owned = Notification.recipient_user_id == actor.user_id
    if actor.allows('citizen:self'):
        owned = or_(owned, and_(Notification.recipient_user_id.is_(None), Notification.citizen_id.in_(citizen_ids)))
    rows = (await db.scalars(select(Notification).where(owned, Notification.channel.in_(['in_app','email','whatsapp','sms','mock_webhook'])).order_by(Notification.created_at.desc(), Notification.id).offset(offset).limit(limit))).all()
    return [{'id': str(n.id), 'event': n.template_key, 'channel':n.channel, 'status': n.status, 'attempts':n.attempt_count, 'at': n.created_at,'reference':(n.payload or {}).get('reference'),'message':(n.payload or {}).get('message') if (n.payload or {}).get('simulated') else None,'simulated':bool((n.payload or {}).get('simulated')),'workflow_result':(n.payload or {}).get('workflow_result') if n.channel=='mock_webhook' and (n.payload or {}).get('simulated') else None} for n in rows]

@router.post('/workspace/notifications/{notification_id}/read')
async def read_notification(notification_id: str,actor=Depends(principal),db=Depends(get_db_session)):
    from uuid import UUID
    try: nid=UUID(notification_id)
    except ValueError: raise HTTPException(404,'Notification unavailable') from None
    if not actor.user_id: raise HTTPException(403,'Forbidden')
    async with db.begin():
        citizen_ids=select(Citizen.id).where(Citizen.user_id==actor.user_id)
        owned=Notification.recipient_user_id==actor.user_id
        if actor.allows('citizen:self'):
            owned=or_(owned,and_(Notification.recipient_user_id.is_(None),Notification.citizen_id.in_(citizen_ids)))
        row=await db.scalar(select(Notification).where(Notification.id==nid,owned,Notification.channel=='in_app').with_for_update())
        if not row: raise HTTPException(404,'Notification unavailable')
        row.status='read'
        return {'status':'read'}
