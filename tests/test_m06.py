from types import SimpleNamespace
from uuid import uuid4
import pytest
from fastapi import HTTPException
from backend.app.core.auth import Principal
from backend.app.services.execution import authorize,check_edges,HANDLERS
from backend.app.api.v1.endpoints.execution import Update
from pydantic import ValidationError

def test_scope():
    d=uuid4(); actor=Principal(frozenset({('execution:write',d)}),uuid4())
    g=SimpleNamespace(is_sensitive=False,identity_hidden=False); c=SimpleNamespace(sensitive=False,identity_hiding=False)
    authorize(actor,d,g,c)
    with pytest.raises(HTTPException): authorize(actor,uuid4(),g,c)
    g.identity_hidden=True
    with pytest.raises(HTTPException): authorize(actor,d,g,c)

def test_cycles():
    check_edges([(1,2),(2,3)])
    with pytest.raises(HTTPException): check_edges([(1,2),(2,1)])
    with pytest.raises(HTTPException): check_edges([(1,1)])

def test_no_closure():
    with pytest.raises(ValidationError): Update(version=1,status='closed')
    assert 'execution.assigned' in HANDLERS
