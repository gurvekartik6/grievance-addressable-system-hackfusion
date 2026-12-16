"""Small allowlisted tool registry for authenticated isolated citizens.
No arbitrary tool name, external recipient, URL, SQL or command execution.
"""
from types import MappingProxyType
from uuid import UUID
from fastapi import HTTPException
from backend.app.services.citizen_service import CitizenService
from backend.app.services.lifecycle import clarify

async def create_draft(db,actor,command,event_id):
    result=await CitizenService(db,actor.user_id).create_draft(command.draft,transaction=False)
    return {key:result[key] for key in ('draft_id','version','status','missing_fields')}

async def confirm_draft(db,actor,command,event_id):
    result=await CitizenService(db,actor.user_id).confirm(command.draft_id,command.confirmation,'simulation:'+str(event_id),transaction=False)
    return {key:result[key] for key in ('grievance_id','tracking_reference','status')}

async def track(db,actor,command,event_id):
    result=await CitizenService(db,actor.user_id).grievances(reference=command.reference)
    return {key:result[key] for key in ('tracking_reference','status','version','due_at')}

async def answer_clarification(db,actor,command,event_id):
    result=await CitizenService(db,actor.user_id).grievances(reference=command.reference)
    return await clarify(db,UUID(result['grievance_id']),command.version,command.text,actor,respond=True,transaction=False)

TOOLS=MappingProxyType({'create_draft':create_draft,'confirm_draft':confirm_draft,'track':track,'clarify':answer_clarification})
async def execute_citizen_tool(db,actor,command,event_id):
    from backend.app.services.demo_identity import enabled
    if not enabled() or not actor.user_id or not actor.allows('citizen:self'):
        raise HTTPException(403,'Simulation permission required')
    handler=TOOLS.get(command.action)
    if handler is None:raise HTTPException(422,'Unsupported simulation action')
    return await handler(db,actor,command,event_id)
