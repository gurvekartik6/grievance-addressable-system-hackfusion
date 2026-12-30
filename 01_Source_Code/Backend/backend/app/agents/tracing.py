"""Opt-in metadata-only tracing and structured stage logs."""
import logging
import json
import os
from time import monotonic, sleep
from datetime import datetime, timezone
from contextlib import contextmanager, ExitStack
from threading import Lock, Thread

_flush_lock = Lock()

def flush_pending_traces(trace_id=None):
    if not langfuse_enabled() or not _flush_lock.acquire(blocking=False):
        return
    try:
        from langfuse import get_client
        client=get_client()
        logger.info('langfuse_auth_check: %s', 'passed' if client.auth_check() else 'failed')
        client.flush()
        if trace_id:
            try:
                from backend.app.services.langfuse_visibility import trace_visible
                for delay in (0, 2, 5, 10):
                    if delay:
                        sleep(delay)
                    if trace_visible(trace_id):
                        break
                else:
                    raise LookupError('Observation not visible')
                logger.info('langfuse_remote_trace_verified: %s',trace_id)
            except Exception as exc:
                logger.warning('langfuse_remote_trace_unconfirmed: %s status=%s error=%s',trace_id,getattr(exc,'status_code',None),type(exc).__name__)
        logger.info('langfuse_flush_completed')
    except Exception as exc:
        logger.warning('langfuse_flush_failed: %s', type(exc).__name__)
    finally:
        _flush_lock.release()

logger = logging.getLogger("jansahayak.agents")
STAGES = frozenset({'retrieval','verification','risk','policy','classification','recommendation','intake_advisory','synthetic_demo','routine_fulfillment','provider_dispatch','whatsapp_dispatch','sms_dispatch','email_dispatch','whatsapp_intake','sms_intake','email_intake','n8n_dispatch','n8n_completion','n8n_operations','exotel_intake','call_stt','call_tts','offline_sync','sla_escalation','incident_grouping','assignment_selection','inspection_dispatch','predictive_sla','gemini_generate','gemini_embedding','ai_classification','ai_provider_attempt','sms_agent','whatsapp_agent','email_agent','calling_agent','sms_agent_compose','whatsapp_agent_compose'})

def langfuse_enabled():
    return os.getenv("LANGFUSE_ENABLED", "").strip().lower() in {"1", "true", "yes", "on"}

def langfuse_configured():
    return langfuse_enabled() and all(
        os.getenv(k, '').strip() for k in ('LANGFUSE_PUBLIC_KEY', 'LANGFUSE_SECRET_KEY')
    )

def decision_metadata(result):
    """External spans receive only policy enums, numeric scores and synthetic references."""
    import re

    decision = result.get("outcome")
    if decision not in {"human_review_required", "clarification_required", "manual_review_required",
                        "routine_simulated_resolved", "policy_blocked"}:
        return {}
    fields = {"decision": decision}
    signal = result.get("policy_signal")
    if isinstance(signal, dict):
        score = signal.get("confidence_heuristic")
        if type(score) in (int, float) and 0 <= score <= 1:
            fields["routing_heuristic"] = score
    if result.get("protected") is False:
        evidence = result.get("hybrid_evidence") or result.get("evidence") or []
        fields["synthetic_references"] = [
            ref for item in evidence[:10] if isinstance(item, dict)
            and isinstance(ref := item.get("source_reference") or item.get("source_id"), str)
            and re.fullmatch(r"GRV-[0-9]{1,12}", ref)
        ]
    return fields


@contextmanager
def trace_step(step, trace_id=None, *, decision=None, model=None, provider=None, rationale=None):
    if step not in STAGES:
        raise ValueError('Unknown step')
    started_at = monotonic()
    audit_timestamp = datetime.now(timezone.utc).isoformat()
    stack = ExitStack()
    traced = False
    observation = None
    outcome = 'completed'
    logger.info(json.dumps({'event':'agent_stage_started','stage':step}))
    try:
        if langfuse_enabled():
            try:
                from langfuse import get_client
                kwargs = {'trace_context': {'trace_id':trace_id}} if trace_id else {}
                observation=stack.enter_context(get_client().start_as_current_observation(name=step,as_type='span',**kwargs))
                traced = bool(getattr(observation,'trace_id',None))
                if trace_id and getattr(observation,'trace_id',None)!=trace_id:
                    traced=False
                    logger.warning(json.dumps({'event':'langfuse_trace_id_mismatch','stage':step}))
            except Exception:
                try:
                    stack.close()
                except Exception:
                    logger.warning(json.dumps({"event":"agent_trace_cleanup_failed","stage":step}))
                logger.warning(json.dumps({'event':'agent_trace_unavailable','stage':step}))
        try:
            yield traced
        except BaseException:
            outcome = 'failed'
            raise
    finally:
        if observation is not None:
            try:
                # Fixed metadata only. Never attach complaint text, identity or exception messages.
                details = decision_metadata(decision) if isinstance(decision, dict) and outcome=='completed' else {}
                if step == 'retrieval' and isinstance(decision, dict):
                    tool = decision.get('retrieval_tool')
                    attempt = decision.get('retrieval_attempt')
                    reason = decision.get('retrieval_reason')
                    if (tool in ('lexical_description', 'lexical_character_similarity')
                            and type(attempt) is int and attempt in (1, 2)
                            and reason in ('initial_selection', 'no_evidence', 'transient_failure', 'integrity_rejected')):
                        details.update(tool=tool, attempt=attempt, replanning_reason=reason)
                observation.update(output={**details,'actor':'AI_SYSTEM','timestamp':audit_timestamp,
                    'model':model,'provider':provider,'confidence':details.get('routing_heuristic'),
                    'reasoning':rationale or 'Recorded stage execution; detailed decision rationale unavailable.',
                    'outcome':outcome,'duration_ms':round((monotonic()-started_at)*1000)},
                    level='ERROR' if outcome=='failed' else 'DEFAULT')
            except Exception:
                logger.warning(json.dumps({'event':'agent_trace_update_failed','stage':step}))
        try:
            stack.close()
        except Exception:
            logger.warning(json.dumps({'event':'agent_trace_finalize_failed','stage':step}))
        if traced and step=='intake_advisory':
            try:
                Thread(target=flush_pending_traces, args=(getattr(observation,'trace_id',None),), daemon=True).start()
            except RuntimeError:
                logger.warning(json.dumps({'event':'agent_trace_flush_unavailable','stage':step}))
        logger.info(json.dumps({'event':'agent_stage_finished','stage':step,'outcome':outcome,
                                'duration_ms':round((monotonic()-started_at)*1000),
                                'trace_started':traced}))
