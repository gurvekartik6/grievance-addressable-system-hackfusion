"""Deterministic mock n8n acknowledgement; never contacts a real workflow URL."""
from hashlib import sha256

WORKFLOWS={'execution.officer_designated':'department-assignment','execution.officer_reassigned':'department-reassignment'}
def dispatch(event,payload,notification_id):
    if event not in WORKFLOWS or payload.get('simulated') is not True or not payload.get('reference'):
        raise ValueError('Unsupported mock workflow')
    return {'adapter':'n8n_mock','workflow':WORKFLOWS[event],'status':'simulated_acknowledged',
            'receipt':sha256(str(notification_id).encode()).hexdigest()[:24],'external_execution':False}
