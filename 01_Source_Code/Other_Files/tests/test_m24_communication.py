import pytest
from uuid import uuid4
from pydantic import ValidationError
from backend.app.schemas.simulation import SimulatedMessage
from backend.app.services.mock_n8n import dispatch
from backend.app.services.agent_tools import TOOLS

def test_restricted_command_schema():
    data={'event_id':str(uuid4()),'channel':'email','command':{'action':'track','reference':'sample'}}
    assert SimulatedMessage.model_validate(data).command.action=='track'
    data['command']['action']='assign_officer'
    with pytest.raises(ValidationError):SimulatedMessage.model_validate(data)
    assert set(TOOLS)=={'create_draft','confirm_draft','track','clarify'}

def test_confirmation_cannot_be_implicit():
    data={'event_id':str(uuid4()),'channel':'whatsapp','command':{'action':'confirm_draft','draft_id':str(uuid4()),'confirmation':{'expected_draft_version':1,'citizen_confirmed':False,'confirmed_fields':{}}}}
    with pytest.raises(ValidationError):SimulatedMessage.model_validate(data)

def test_mock_n8n():
    nid=uuid4()
    payload={'simulated':True,'reference':'sample'}
    first=dispatch('execution.officer_designated',payload,nid)
    assert first==dispatch('execution.officer_designated',payload,nid)
    assert first['external_execution'] is False
    with pytest.raises(ValueError):dispatch('arbitrary',payload,nid)
    with pytest.raises(ValueError):dispatch('execution.officer_designated',{'simulated':False},nid)
