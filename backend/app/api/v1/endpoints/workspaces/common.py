"""Shared workspace capability and SQL scope projections."""
from backend.app.models.registry import WorkOrder

def capabilities(actor):
    codes = {code for code, scope in actor.grants}
    return {'citizen': actor.allows('citizen:self'), 'officer': 'field:assigned_only' in codes,
            'department': 'execution:write' in codes and 'field:assigned_only' not in codes, 'admin': actor.allows('intelligence:admin')}

def scope_filter(actor, capability):
    if actor.allows(capability):
        return True
    return WorkOrder.department_id.in_([scope for code, scope in actor.grants if code == capability and scope is not None])

def department_scope(actor, capability, column):
    return True if actor.allows(capability) else column.in_([scope for code,scope in actor.grants if code==capability and scope is not None])
