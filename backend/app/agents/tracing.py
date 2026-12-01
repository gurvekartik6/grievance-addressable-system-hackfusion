"""Opt-in metadata-only trace; never pass text, identities or evidence payloads."""
import os
from contextlib import contextmanager
@contextmanager
def trace_step(step, trace_id=None):
    if step not in {'retrieval','verification','risk','policy','classification','recommendation','intake_advisory','synthetic_demo'}: raise ValueError('Unknown step')
    if os.getenv('LANGFUSE_ENABLED')!='1':
        yield False
        return
    from contextlib import ExitStack
    stack=ExitStack()
    started=False
    try:
        from langfuse import get_client
        kwargs={'trace_context':{'trace_id':trace_id}} if trace_id else {}
        stack.enter_context(get_client().start_as_current_observation(name=step,as_type='span',**kwargs))
        started=True
    except Exception:
        stack.close()
    try:
        yield started
    finally:
        try: stack.close()
        except Exception: pass
