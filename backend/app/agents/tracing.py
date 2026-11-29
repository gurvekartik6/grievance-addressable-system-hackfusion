"""Opt-in metadata-only trace; never pass text, identities or evidence payloads."""
import os
from contextlib import contextmanager
@contextmanager
def trace_step(step):
    if step not in {'retrieval','verification','risk','policy','classification'}: raise ValueError('Unknown step')
    if os.getenv('LANGFUSE_ENABLED')!='1':
        yield
        return
    from langfuse import get_client
    with get_client().start_as_current_observation(name=step,as_type='span'):
        yield
