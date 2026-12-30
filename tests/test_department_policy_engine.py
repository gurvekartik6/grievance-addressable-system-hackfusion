from types import SimpleNamespace as NS
from unittest.mock import AsyncMock
from uuid import uuid4

import pytest
from fastapi import HTTPException

from backend.app.api.v1.endpoints.department_policies import CategoryPolicy, validate_policy
from backend.app.domain.policy import category_policy, evaluate, routine_gate, supported
from backend.app.services.governance import require_policy_evidence


def category_config(**overrides):
    values = {
        "code": "C001",
        "name": "Road repair",
        "description": "Road damage",
        "sla_days": 5,
        "warning_hours": 24,
        "priority": "high",
        "required_documents": ["Before photo", "Location proof"],
        "sensitive": False,
        "identity_hiding": False,
        "auto_resolution_allowed": False,
        "require_human_review": True,
        "escalation_days": 2,
    }
    return values | overrides


def policy_rules(categories=None):
    return {
        "policy_type": "department_scoped",
        "schema_version": 1,
        "department_id": "department-1",
        "department_code": "PWD",
        "categories": categories or [category_config()],
    }


def test_department_policy_is_supported_and_resolves_category_settings():
    rules = policy_rules()
    category = NS(code="C001", sensitive=False, identity_hiding=False)
    assert supported(rules)
    assert category_policy(rules, category)["sla_days"] == 5
    assert category_policy(rules, category)["required_documents"] == ["Before photo", "Location proof"]


def test_department_policy_requires_exactly_one_category_match():
    category = NS(code="C999", sensitive=False, identity_hiding=False)
    with pytest.raises(ValueError, match="does not contain"):
        category_policy(policy_rules(), category)


def test_department_policy_keeps_human_review_mandatory():
    rules = policy_rules([category_config(require_human_review=False, auto_resolution_allowed=True)])
    grievance = NS(is_sensitive=False, identity_hidden=False, priority="low")
    category = NS(code="C001", sensitive=False, identity_hiding=False, auto_resolution_allowed=True)
    result = evaluate(rules, grievance, category)
    assert result["outcome"] == "human_review_required"
    assert result["require_human_review"] is True
    assert result["configured_human_review"] is False
    assert result["auto_close_allowed"] is False
    assert not routine_gate(rules, grievance, category, {}, isolated=True, missing_fields=[])


@pytest.mark.parametrize("field", ["sensitive", "identity_hiding"])
def test_protected_department_policy_cannot_enable_automatic_resolution(field):
    with pytest.raises(HTTPException) as error:
        validate_policy([CategoryPolicy.model_validate(category_config(**{field: True, "auto_resolution_allowed": True}))])
    assert error.value.status_code == 422


def test_department_policy_only_allows_isolated_mock_routine_gate_when_explicitly_enabled():
    rules = policy_rules([category_config(
        priority="low", required_documents=[], auto_resolution_allowed=True,
        require_human_review=False,
    )])
    grievance = NS(is_sensitive=False, identity_hidden=False, priority="low")
    category = NS(
        code="C001", sensitive=False, identity_hiding=False, auto_resolution_allowed=True,
        policy_metadata={"record": {
            "default_priority": "LOW", "sensitive": "FALSE",
            "identity_hiding": "FALSE", "auto_resolution_allowed": "TRUE",
        }},
    )
    signal = {
        "automatic_routing_candidate": True, "protected": False,
        "urgent": False, "confidence_heuristic": 0.9,
    }
    assert routine_gate(rules, grievance, category, signal, isolated=True, missing_fields=[])
    assert not routine_gate(rules, grievance, category, signal, isolated=False, missing_fields=[])

@pytest.mark.asyncio
async def test_required_evidence_gate_blocks_missing_types_and_accepts_uploaded_types():
    grievance = NS(id=uuid4())
    category = NS(code="C001")
    policy = NS(rules=policy_rules([category_config(required_documents=["Before photo", "Location proof"])]))
    missing_db = NS(scalars=AsyncMock(return_value=NS(all=lambda: ["Before photo"])))
    with pytest.raises(HTTPException) as error:
        await require_policy_evidence(missing_db, grievance, category, policy)
    assert error.value.status_code == 409
    assert "location proof" in str(error.value.detail).lower()

    complete_db = NS(scalars=AsyncMock(return_value=NS(all=lambda: ["Before photo", "Location proof"])))
    await require_policy_evidence(complete_db, grievance, category, policy)

def test_warning_period_cannot_exceed_the_sla():
    with pytest.raises(HTTPException):
        validate_policy([CategoryPolicy.model_validate(category_config(sla_days=1, warning_hours=25))])

def test_department_policy_rejects_duplicate_codes_and_document_types():
    with pytest.raises(HTTPException):
        validate_policy([
            CategoryPolicy.model_validate(category_config()),
            CategoryPolicy.model_validate(category_config(name="Second category")),
        ])
    with pytest.raises(HTTPException):
        validate_policy([CategoryPolicy.model_validate(category_config(required_documents=["Photo", "photo"]))])


def test_department_policy_rejects_more_evidence_types_than_upload_limit():
    with pytest.raises(Exception):
        CategoryPolicy.model_validate(category_config(required_documents=["A", "B", "C", "D"]))
