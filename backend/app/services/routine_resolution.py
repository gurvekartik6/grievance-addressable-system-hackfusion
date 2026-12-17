"""Policy-gated fulfillment for isolated synthetic grievances only."""
from datetime import datetime, timezone
from hashlib import sha256
from uuid import uuid5, NAMESPACE_URL

from sqlalchemy import select
from backend.app.core.config import settings
from backend.app.domain.policy import routine_gate
from backend.app.models.registry import (
    AIActionLog, AgentToolCall, AuditLog, Citizen, Department, ExternalIdentity,
    GrievanceDepartment, GrievanceStatusHistory, OutboxEvent, ResolutionRecord, User, WorkOrder, WorkflowStep,
)
from backend.app.services.demo_identity import PROVIDER
from backend.app.services.mock_n8n import fulfill_routine
from backend.app.agents.tracing import trace_step


async def try_resolve(db, g, c, department_id, policy, result, workflow_id, agent_id):
    # Called within the existing locked-grievance/outbox transaction.
    if not settings.isolated_demo_mode or g.status != "triage" or g.source_grievance_id is not None:
        return None
    if result.get("outcome") != "human_review_required" or result.get("missing_fields") != []:
        return None
    signal = result.get("policy_signal") or {}
    if not routine_gate(policy.rules, g, c, signal, isolated=True, missing_fields=result["missing_fields"]):
        return None

    # Do not simulate fulfillment for real users copied from a production database.
    owner = await db.get(Citizen, g.citizen_id) if g.citizen_id else None
    user = await db.get(User, owner.user_id) if owner and owner.user_id else None
    if not user or user.email != "citizen@jansahayak.example" or not user.is_active or user.is_service_account:
        return None
    identity = await db.scalar(select(ExternalIdentity.id).where(
        ExternalIdentity.user_id == user.id, ExternalIdentity.provider == PROVIDER,
        ExternalIdentity.subject == str(user.id)))
    if not identity:
        return None
    department = await db.get(Department, department_id)
    if not department or not department.is_active or department.is_real_contact:
        return None
    route = await db.scalar(select(GrievanceDepartment).where(
        GrievanceDepartment.grievance_id == g.id, GrievanceDepartment.department_id == department_id,
        GrievanceDepartment.involvement_type == "primary"))
    if not route or route.confirmation_status not in ("suggested", "confirmed"):
        return None
    if await db.scalar(select(ResolutionRecord.id).where(ResolutionRecord.grievance_id == g.id)):
        return None
    if await db.scalar(select(WorkOrder.id).where(WorkOrder.grievance_id == g.id).limit(1)):
        return None
    if await db.scalar(select(GrievanceDepartment.id).where(
        GrievanceDepartment.grievance_id == g.id,
        GrievanceDepartment.involvement_type == "supporting",
        GrievanceDepartment.confirmation_status.in_(["suggested", "confirmed"])).limit(1)):
        return None

    order_id = uuid5(NAMESPACE_URL, f"jansahayak:isolated-fulfillment:{g.id}:{policy.id}")
    started=datetime.now(timezone.utc)
    with trace_step('routine_fulfillment',result.get('trace_reference')):
        receipt = fulfill_routine(grievance_id=g.id, order_id=order_id,
                                  department_id=department_id, policy_id=policy.id)
    ids = [str(x) for x in (g.id, order_id, department_id, policy.id)]
    expected = sha256(":".join(ids).encode()).hexdigest()
    if (receipt.get("adapter") != "n8n_mock" or receipt.get("status") != "simulated_completed"
            or receipt.get("external_execution") is not False or receipt.get("receipt") != expected
            or [receipt.get(k) for k in ("grievance_id","order_id","department_id","policy_id")] != ids):
        raise ValueError("Mock fulfillment receipt failed validation")

    now = datetime.now(timezone.utc)
    route.confirmation_status = "confirmed"
    db.add(WorkOrder(id=order_id, grievance_id=g.id, department_id=department_id,
        work_order_number=str(order_id), title="Isolated routine fulfillment",
        instructions="Simulated service operation only; no external civic work performed.",
        status="completed", due_at=g.due_at, completed_at=now,
        external_reference=expected))
    db.add(ResolutionRecord(grievance_id=g.id, resolution_code="isolated_mock_fulfilled",
        resolution_summary="The isolated mock department workflow completed. No real civic service was performed.",
        resolved_at=now, citizen_confirmed=False,
        evidence={"policy_id":str(policy.id),"policy_version":policy.version,
                  "order_ids":[str(order_id)],"simulated":True,"tool_receipt":receipt}))
    previous = g.status
    g.status = "resolved"
    g.version += 1
    db.add_all([
        GrievanceStatusHistory(grievance_id=g.id, previous_status=previous,new_status=g.status,
            reason="Isolated mock fulfillment; citizen acceptance or dispute available."),
        AgentToolCall(agent_run_id=agent_id,tool_name="isolated_mock_fulfillment",tool_version="1",
            status="completed",duration_ms=max(0,int((now-started).total_seconds()*1000)),input_summary={"policy_version":policy.version},
            output_summary={"simulated":True,"receipt":expected}),
        WorkflowStep(workflow_execution_id=workflow_id,step_key='routine_fulfillment',step_type='tool',status='completed',attempt_count=1,started_at=started,completed_at=now,output_summary={'simulated':True}),
        AIActionLog(agent_run_id=agent_id,workflow_execution_id=workflow_id,
            actor_type="AI_SYSTEM",action_name="routine.simulated_resolution",
            subject_type="grievance",subject_id=g.id,policy_version_id=policy.id,
            policy_outcome="isolated_routine_allowed",confidence=signal['confidence_heuristic'],
            sanitized_summary="Validated simulated fulfillment; heuristic confidence is not calibrated; citizen confirmation pending.",
            outcome="success"),
        AuditLog(actor_type="system",action="routine.simulated_resolution",subject_type="grievance",
            subject_id=g.id,policy_reference=str(policy.id),before_snapshot={"status":previous},
            after_snapshot={"status":g.status,"version":g.version,"simulated":True}),
        OutboxEvent(aggregate_type="grievance",aggregate_id=g.id,event_type="lifecycle.resolved",
            payload={"grievance_id":str(g.id),"version":g.version,"status":g.status,"simulated":True}),
    ])
    return {"status":"simulated_completed","order_id":str(order_id),"receipt":expected,"external_execution":False}
