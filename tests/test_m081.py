from uuid import uuid4
from backend.app.core.auth import Principal
from backend.app.api.v1.endpoints.workspace import capabilities, scope_filter, PUBLIC_STATES
from sqlalchemy.dialects import postgresql

def test_navigation_uses_local_grants():
    d=uuid4(); actor=Principal(frozenset({('execution:write',d),('intelligence:admin',d)}),uuid4())
    assert capabilities(actor)=={'citizen':False,'officer':False,'department':True,'admin':False}
    assert scope_filter(actor,'execution:write').compile(dialect=postgresql.dialect()).params

def test_global_and_empty_scope():
    assert scope_filter(Principal(frozenset({('execution:write',None)})),'execution:write') is True
    assert not any(capabilities(Principal(frozenset())).values())
    assert 'submitted' in PUBLIC_STATES and 'draft' not in PUBLIC_STATES
