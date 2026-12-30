from types import SimpleNamespace as NS
from uuid import uuid4

import pytest

from backend.app.domain.policy import LEGACY, evaluate, routine_gate, supported
from backend.app.services.mock_n8n import fulfill_routine


RULES = {"schema_version":2,"require_human_review":False,
         "routine_tool":"isolated_mock_fulfillment","minimum_confidence":0.85}


def inputs():
    g=NS(is_sensitive=False,identity_hidden=False,priority="low")
    c=NS(sensitive=False,identity_hiding=False,auto_resolution_allowed=True,
         policy_metadata={"record":{"default_priority":"LOW","sensitive":"FALSE","identity_hiding":"FALSE","auto_resolution_allowed":"TRUE"}})
    signal={"automatic_routing_candidate":True,"protected":False,"urgent":False,
            "confidence_heuristic":0.9}
    return g,c,signal


def test_routine_policy_remains_separate_from_advisory():
    g,c,s=inputs()
    assert supported(RULES)
    assert routine_gate(RULES,g,c,s,isolated=True,missing_fields=[])
    assert not evaluate(RULES,g,c)["auto_close_allowed"]
    assert not routine_gate(LEGACY,g,c,s,isolated=True,missing_fields=[])
    assert not routine_gate(RULES,g,c,s,isolated=False,missing_fields=[])
    assert not routine_gate(RULES,g,c,s,isolated=True,missing_fields=["locality"])


@pytest.mark.parametrize("field", ["is_sensitive","identity_hidden"])
def test_protected_grievance_never_passes(field):
    g,c,s=inputs()
    setattr(g,field,True)
    assert not routine_gate(RULES,g,c,s,isolated=True,missing_fields=[])


@pytest.mark.parametrize("field", ["sensitive","identity_hiding"])
def test_protected_category_never_passes(field):
    g,c,s=inputs()
    setattr(c,field,True)
    assert not routine_gate(RULES,g,c,s,isolated=True,missing_fields=[])


def test_risk_and_threshold_fail_closed():
    g,c,s=inputs()
    assert not routine_gate({**RULES,"minimum_confidence":0.95},g,c,s,isolated=True,missing_fields=[])
    assert not supported({**RULES,"minimum_confidence":float("nan")})
    assert not supported({**RULES,"minimum_confidence":0.1})
    assert not routine_gate(RULES,g,c,{**s,"urgent":True},isolated=True,missing_fields=[])
    g.priority="critical"
    assert not routine_gate(RULES,g,c,s,isolated=True,missing_fields=[])


def test_mock_fulfillment_is_bound_and_clearly_simulated():
    ids=dict(grievance_id=uuid4(),order_id=uuid4(),department_id=uuid4(),policy_id=uuid4())
    receipt=fulfill_routine(**ids)
    assert receipt["status"]=="simulated_completed"
    assert receipt["external_execution"] is False
    assert receipt==fulfill_routine(**ids)
    assert receipt["receipt"]!=fulfill_routine(**{**ids,"order_id":uuid4()})["receipt"]


@pytest.mark.parametrize("field,unsafe", [
    ("identity_hiding","TRUE"), ("sensitive","TRUE"), ("auto_resolution_allowed","FALSE"),
    ("identity_hiding",None), ("sensitive",None), ("auto_resolution_allowed",None),
])
def test_master_veto_overrides_cached_positive_signal(field,unsafe):
    g,c,s=inputs()
    c.policy_metadata["record"][field]=unsafe
    assert not routine_gate(RULES,g,c,s,isolated=True,missing_fields=[])


@pytest.mark.parametrize("bad_signal", [{"protected":None},{"confidence_heuristic":True},
                                        {"automatic_routing_candidate":"false"},{"urgent":None}])
def test_ambiguous_signal_never_allows_automatic_resolution(bad_signal):
    g,c,s=inputs()
    assert not routine_gate(RULES,g,c,{**s,**bad_signal},isolated=True,missing_fields=[])
