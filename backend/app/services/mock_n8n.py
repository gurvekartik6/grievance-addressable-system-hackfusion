"""Deterministic mock n8n acknowledgement; never contacts a real workflow URL."""
from hashlib import sha256

WORKFLOWS={'execution.officer_designated':'department-assignment','execution.officer_reassigned':'department-reassignment'}
def dispatch(event,payload,notification_id):
    if event not in WORKFLOWS or payload.get('simulated') is not True or not payload.get('reference'):
        raise ValueError('Unsupported mock workflow')
    return {'adapter':'n8n_mock','workflow':WORKFLOWS[event],'status':'simulated_acknowledged',
            'receipt':sha256(str(notification_id).encode()).hexdigest()[:24],'external_execution':False}


def fulfill_routine(*, grievance_id, order_id, department_id, policy_id):
    """Mock service completion, not evidence of real civic work."""
    from uuid import UUID
    ids=[str(UUID(str(value))) for value in (grievance_id,order_id,department_id,policy_id)]
    return {
        'adapter':'n8n_mock','status':'simulated_completed',
        'grievance_id':ids[0],'order_id':ids[1],'department_id':ids[2],
        'policy_id':ids[3],'receipt':sha256(':'.join(ids).encode()).hexdigest(),
        'external_execution':False,
    }
