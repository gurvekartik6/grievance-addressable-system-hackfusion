"""Isolated inbox: authenticated identity, atomic replay protection, no external I/O."""
import hashlib
import json
from datetime import datetime,timezone
from time import monotonic
from uuid import uuid4
from fastapi import HTTPException
from fastapi.encoders import jsonable_encoder
from sqlalchemy import select,func,text
from sqlalchemy.dialects.postgresql import insert
from backend.app.models.registry import IdempotencyRecord,ExternalIdentity,AgentRun,AgentToolCall,AIActionLog
from backend.app.services.demo_identity import enabled,PROVIDER
from backend.app.services.agent_tools import execute_citizen_tool

def scope(actor):
    return 'sim_inbox:'+str(actor.user_id)

async def require_identity(db,actor):
    if not enabled() or not actor.user_id or not actor.allows('citizen:self'):
        raise HTTPException(404,'Unavailable')
    if not await db.scalar(select(ExternalIdentity.id).where(ExternalIdentity.user_id==actor.user_id,ExternalIdentity.provider==PROVIDER).limit(1)):
        raise HTTPException(404,'Unavailable')

async def receive(db,actor,message):
    digest=hashlib.sha256(json.dumps(message.model_dump(mode='json'),sort_keys=True,ensure_ascii=False).encode()).hexdigest()
    async with db.begin():
        await require_identity(db,actor)
        # Serialize a single account, including rate checks. All effects and the replay receipt commit together.
        await db.execute(text('SELECT pg_advisory_xact_lock(hashtext(:scope))'),{'scope':scope(actor)})
        key=str(message.event_id)
        existing=await db.scalar(select(IdempotencyRecord).where(IdempotencyRecord.scope==scope(actor),IdempotencyRecord.idempotency_key==key))
        if existing:
            if existing.request_hash!=digest or existing.status!='completed':
                raise HTTPException(409,'Idempotency conflict')
            return existing.response_snapshot
        from datetime import timedelta
        now=datetime.now(timezone.utc)
        recent=await db.scalar(select(func.count()).select_from(IdempotencyRecord).where(IdempotencyRecord.scope==scope(actor),IdempotencyRecord.created_at>=now-timedelta(minutes=1)))
        if recent>=20:raise HTTPException(429,'Retry later')
        started=monotonic()
        result=jsonable_encoder(await execute_citizen_tool(db,actor,message.command,message.event_id))
        rid=uuid4()
        receipt={'event_id':key,'channel':message.channel,'action':message.command.action,'simulated':True,'external_delivery':False,'result':result}
        db.add_all([
            IdempotencyRecord(scope=scope(actor),idempotency_key=key,request_hash=digest,status='completed',resource_type='simulation_inbox',response_snapshot=receipt),
            AgentRun(id=rid,agent_name='communication_simulator',agent_version='1',model_provider='local',model_name='typed-command-router',status='completed',input_summary={'channel':message.channel,'action':message.command.action},output_summary={'outcome':'completed','external_delivery':False},started_at=now,completed_at=datetime.now(timezone.utc)),
            AgentToolCall(agent_run_id=rid,tool_name=message.command.action,tool_version='1',status='completed',input_summary={'channel':message.channel},output_summary={'outcome':'completed'},duration_ms=max(0,int((monotonic()-started)*1000))),
            AIActionLog(agent_run_id=rid,actor_type='AI_SYSTEM',action_name='simulation.'+message.command.action,subject_type='communication',policy_outcome='authenticated_citizen',sanitized_summary='Typed isolated command executed under the signed-in citizen permission. No external message sent.',outcome='success')
        ])
        return receipt

async def history(db,actor,offset,limit):
    await require_identity(db,actor)
    rows=(await db.scalars(select(IdempotencyRecord).where(IdempotencyRecord.scope==scope(actor),IdempotencyRecord.status=='completed').order_by(IdempotencyRecord.created_at.desc(),IdempotencyRecord.id.desc()).offset(offset).limit(limit))).all()
    # Only metadata; never echo message bodies or private complaint content.
    return [{'event_id':row.idempotency_key,'channel':row.response_snapshot['channel'],'action':row.response_snapshot['action'],'at':row.created_at,'simulated':True} for row in rows]
