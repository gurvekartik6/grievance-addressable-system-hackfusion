"""Model attribution for non-scoring automation and restricted synthetic previews."""

import os
import re
from datetime import UTC, datetime
from uuid import NAMESPACE_URL, uuid5

from backend.app.models.registry import AgentRun, AIActionLog


def automated_event(**fields):
    """Link the local rule engine without inventing a probabilistic confidence."""
    action = fields["action_name"]
    kind = "notification_adapter" if action.startswith("communication.") else "execution_policy"
    status = {"success": "completed", "pending": "claimed"}.get(
        fields["outcome"], fields["outcome"]
    )
    now = datetime.now(UTC)
    return AIActionLog(
        **fields,
        run=AgentRun(
            agent_name=kind,
            agent_version="1",
            model_provider="local",
            model_name="deterministic-policy",
            status=status,
            started_at=now,
            completed_at=now,
            output_summary={"action": action, "confidence_basis": "not_scored"},
        ),
    )


def provider_audit(source, result, started, case_id=None):
    """Allowlist metadata. Raw provider output and text never enter the audit."""
    fallback = result.get("provider_status") == "local_fallback"
    model = os.getenv("GEMINI_MODEL", "gemini-flash-latest")
    if not re.fullmatch(r"[a-zA-Z0-9._-]{1,120}", model):
        model = "invalid-configuration"
    status = "failed" if fallback else "completed"
    return AIActionLog(
        actor_type="AI_SYSTEM",
        action_name="synthetic.provider_assessment",
        subject_type="grievance" if case_id else "synthetic_history",
        subject_id=case_id or uuid5(NAMESPACE_URL, "synthetic-history:" + source),
        policy_outcome="human_review_required",
        sanitized_summary=(
            "External assessment unavailable. Returned local lexical evidence only."
            if fallback
            else "Synthetic assessment recorded for review. No execution authorized."
        ),
        outcome=status,
        run=AgentRun(
            agent_name="synthetic_demo",
            agent_version="1",
            model_provider="google",
            model_name=model,
            status=status,
            started_at=started,
            completed_at=datetime.now(UTC),
            trace_id=result.get("trace_reference"),
            output_summary={
                "execution_authorized": False,
                "fallback": fallback,
                "confidence_basis": "not_scored",
            },
        ),
    )
