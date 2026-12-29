"""Policy snapshot lifecycle tests; DB test requires an explicitly pinned test Neon host."""

import os
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest
from fastapi import HTTPException
from sqlalchemy import func, select, text
from sqlalchemy.exc import DBAPIError
from sqlalchemy.ext.asyncio import async_sessionmaker

from backend.app.schemas.citizen import DraftFields
from backend.app.services.policy_release import (
    evidence_requirement,
    parse_policy_archive,
    validate_answers,
)

ARCHIVE = Path(__file__).resolve().parents[1] / "HackFusion_Policy_Updates.zip"


def test_all_snapshots_parse_and_have_expected_growth():
    raw = ARCHIVE.read_bytes()
    snapshots = {v: parse_policy_archive(raw, v) for v in ("V2", "V3", "V4")}
    assert [len(snapshots[v]["tables"]["fields.csv"]) for v in ("V2", "V3", "V4")] == [4, 6, 8]
    assert [
        len(snapshots[v]["tables"]["grievance_category_master.csv"]) for v in ("V2", "V3", "V4")
    ] == [40, 50, 60]
    assert evidence_requirement(snapshots["V3"], "C001") == "before_after"


@pytest.mark.parametrize(
    "variant", ["duplicate_id", "unknown_department", "unknown_field", "unsafe_closure"]
)
def test_invalid_v3_variants_are_rejected(variant):
    with pytest.raises(HTTPException):
        parse_policy_archive(ARCHIVE.read_bytes(), "V3", variant)


def test_citizen_draft_schema_accepts_policy_versioned_answers():
    draft = DraftFields(
        description="Pothole near bus stop",
        locality_reference="Nanded main road",
        policy_answers={
            "affected_sites": 12,
            "recurring": False,
            "impact": "street",
            "time_band": "morning",
            "access_blocked": True,
        },
    )
    assert draft.model_dump()["policy_answers"]["affected_sites"] == 12


def test_v3_answer_validation_rejects_missing_and_bad_types():
    snapshot = parse_policy_archive(ARCHIVE.read_bytes(), "V3")
    assert (
        validate_answers...[truncated]