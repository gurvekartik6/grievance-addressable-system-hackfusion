"""Opt-in metadata-only tracing and structured stage logs."""
import logging
import json
import os
from time import monotonic
from contextlib import contextmanager, ExitStack

logger = logging.getLogger("jansahayak.agents")
STAGES = frozenset({'retrieval','verification','risk','policy','classification','recommendation','intake_advisory','synthetic_demo','routine_fulfillment','provider_dispatch','incident_grouping','assignment_selection','inspection_dispatch','predictive_sla'})

@contextmanager
def trace_step(step, trace_id=None):
    if step not in STAGES:
        raise ValueError('Unknown step')
    started_at = monotonic()
    stack = ExitStack()
    traced = False
    observation = None
    outcome = 'completed'
    logger.info(json.dumps({'event':'agent_stage_started','stage':step}))
    try:
        if os.getenv('LANGFUSE_ENABLED') == '1':
            try:
                from langfuse import get_client
                kwargs = {'trace_context': {'trace_id':trace_id}} if trace_id else {}
                observation=stack.enter_context(get_client().start_as_current_observation(name=step,as_type='span',**kwargs))
                traced = True
            except Exception:
                try:
                    stack.close()
                except Exception:
                    pass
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
                observation.update(output={'outcome':outcome,'duration_ms':round((monotonic()-started_at)*1000)},
                    level='ERROR' if outcome=='failed' else 'DEFAULT')
            except Exception:
                logger.warning(json.dumps({'event':'agent_trace_update_failed','stage':step}))
        try:
            stack.close()
        except Exception:
            logger.warning(json.dumps({'event':'agent_trace_finalize_failed','stage':step}))
        logger.info(json.dumps({'event':'agent_stage_finished','stage':step,'outcome':outcome,
                                'duration_ms':round((monotonic()-started_at)*1000),
                                'trace_started':traced}))
