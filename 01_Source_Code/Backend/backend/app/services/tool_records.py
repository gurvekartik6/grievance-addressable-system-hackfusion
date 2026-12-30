"""Persist minimal tool execution evidence in the same transaction as its effects."""
from datetime import datetime, timezone
from uuid import uuid5, NAMESPACE_URL
from sqlalchemy import select
from backend.app.models.registry import AgentRun, AgentToolCall, AIActionLog, WorkflowExecution

TOOLS = {
    'assign_officer': 'Eligible officer selected after recorded human approval.',
    'dispatch_inspection': 'Inspection work order created; completion not asserted.',
    'predictive_sla': 'Historical evidence and operational context triggered an advisory SLA warning.',
    'incident_grouping': 'Related incident suggested; individual cases preserved.',
}
async def record_tool(db, *, grievance_id, event_id, tool, policy_id=None, confidence=None, started_at=None):
    if tool not in TOOLS:
        raise ValueError('Unsupported tool record')
    run_id=uuid5(NAMESPACE_URL,f'jansahayak:tool:{tool}:{event_id}:{grievance_id}')
    if await db.get(AgentRun,run_id):
        return
    workflow_id=await db.scalar(select(WorkflowExecution.id).where(
        WorkflowExecution.subject_type=='grievance',WorkflowExecution.subject_id==grievance_id,
        WorkflowExecution.workflow_type=='intake_advisory').order_by(WorkflowExecution.created_at.desc()).limit(1))
    now=datetime.now(timezone.utc)
    started_at=started_at or now
    db.add(AgentRun(id=run_id,workflow_execution_id=workflow_id,agent_name=tool,agent_version='1',
        model_provider='local',model_name='deterministic-policy',status='completed',confidence=confidence,
        input_summary={},output_summary={'outcome':'completed'},started_at=started_at,completed_at=now))
    await db.flush()
    db.add_all([AgentToolCall(agent_run_id=run_id,tool_name=tool,tool_version='1',status='completed',
        input_summary={},output_summary={'outcome':'completed'},duration_ms=max(0,int((now-started_at).total_seconds()*1000))),
        AIActionLog(agent_run_id=run_id,workflow_execution_id=workflow_id,actor_type='AI_SYSTEM',
        action_name=tool,subject_type='grievance',subject_id=grievance_id,policy_version_id=policy_id,
        confidence=confidence,policy_outcome='authorized_or_advisory',sanitized_summary=TOOLS[tool],outcome='success')])
