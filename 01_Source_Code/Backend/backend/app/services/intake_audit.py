"""Record explanations of executed nodes without storing text or private reasoning."""

from backend.app.models.registry import AIActionLog


def record_stages(db, stages, result, workflow_id, agent_id, gid, policy_id, protected, confidence):
    count = len(result.get("evidence") or [])
    withheld = protected or bool(result.get("missing_fields"))
    explanations = {
        "classification": "Checked category, description and locality for completeness.",
        "policy": "Applied current category flags and versioned review rules.",
        "retrieval": (
            "Retrieval withheld by policy or incomplete intake."
            if withheld
            else f"Retrieved {count} verified lexical references in the selected category."
        ),
        "verification": "Checked historical references against the active source snapshot.",
        "risk": "Compared the configured deadline with the assessment time.",
        "recommendation": "Returned an advisory decision. Tool execution requires a separate gate.",
    }
    for stage in stages:
        key = stage["key"]
        summary = explanations[key]
        if key == "retrieval":
            tool = stage.get("tool")
            attempt = stage.get("attempt")
            reason = stage.get("reason")
            if (tool in ("lexical_description", "lexical_character_similarity")
                    and type(attempt) is int and attempt in (1, 2)
                    and reason in ("initial_selection", "no_evidence", "transient_failure", "integrity_rejected")):
                summary = f"Retrieval attempt {attempt}: {tool}; decision: {reason}."
        db.add(
            AIActionLog(
                workflow_execution_id=workflow_id,
                agent_run_id=agent_id,
                actor_type="AI_SYSTEM",
                action_name=f"intake.{key}",
                subject_type="grievance",
                subject_id=gid,
                policy_version_id=policy_id,
                policy_outcome=result["outcome"],
                confidence=confidence
                if key in ("classification", "policy", "recommendation")
                else None,
                sanitized_summary=summary,
                outcome=stage["status"],
            )
        )
