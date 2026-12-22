from dataclasses import dataclass
from hashlib import sha256
import json

import pytest
from backend.app.agents import workflow


@dataclass
class Evidence:
    source_id: str
    content_hash: str


@pytest.mark.parametrize("mode,expected", [
    ("blocked", ["classification", "policy", "recommendation"]),
    ("missing", ["classification", "policy", "recommendation"]),
    ("protected", ["classification", "policy", "risk", "recommendation"]),
    ("empty", ["classification", "policy", "retrieval", "risk", "recommendation"]),
    ("valid", ["classification", "policy", "retrieval", "verification", "risk", "recommendation"]),
    ("invalid", ["classification", "policy", "retrieval", "verification", "risk", "recommendation"]),
])
def test_conditional_intake(monkeypatch, mode, expected):
    monkeypatch.setattr(workflow, "supported", lambda rules: mode != "blocked")
    row = {"grievance_id": "GRV-1", "category_id": "C1", "data_origin": "SYNTHETIC_DEMO",
           "sensitive": "FALSE", "identity_hiding": "FALSE"}
    digest = sha256(json.dumps(row, sort_keys=True).encode()).hexdigest()
    calls = []

    def retrieve(*args):
        calls.append(True)
        if mode == "empty":
            return []
        return [Evidence("GRV-1", digest if mode == "valid" else "invalid")]

    monkeypatch.setattr(workflow, "retrieve", retrieve)
    data = {"grievance_category_master.csv": [{"category_id": "C1", "sensitive": "FALSE",
             "identity_hiding": "FALSE"}], "mock_grievance_history.csv": [row]}
    state = {"category_id": "C1", "description": "Water supply interruption",
             "locality": "" if mode == "missing" else "Village",
             "identity_hidden": False, "sensitive": mode == "protected",
             "policy_rules": {}, "stages": []}
    result = workflow.build_intake_graph(data, active_snapshot=True).invoke(state)
    assert [stage["key"] for stage in result["stages"]] == expected
    assert bool(calls) == ("retrieval" in expected)
    assert len(result.get("evidence", [])) == (1 if mode == "valid" else 0)
    assert result["outcome"] == {"blocked": "policy_blocked", "missing": "clarification_required"}.get(mode, "human_review_required")
