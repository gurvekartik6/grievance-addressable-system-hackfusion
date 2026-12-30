"""Additional restrictions for the least-privilege field role.
Existing scoped staff roles retain their existing grants; no implicit promotion."""
from fastapi import HTTPException
from sqlalchemy import select
from backend.app.models.registry import Assignment

def field_only(actor):
    return any(code=='field:assigned_only' for code,_ in actor.grants)

def require_supervisor(actor):
    if field_only(actor):
        raise HTTPException(403,'Department administrator required')

def assigned_cases(actor):
    return select(Assignment.grievance_id).where(Assignment.assignee_user_id==actor.user_id,Assignment.status=='assigned')

async def require_assigned(db,actor,gid):
    if field_only(actor) and not await db.scalar(select(Assignment.id).where(Assignment.grievance_id==gid,Assignment.assignee_user_id==actor.user_id,Assignment.status=='assigned').limit(1)):
        raise HTTPException(404,'Case unavailable')
