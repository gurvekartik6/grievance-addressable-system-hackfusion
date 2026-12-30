"""PostgreSQL acceptance tests for Extension 1 on an isolated Neon database."""

from __future__ import annotations

import base64
import io
import os
import uuid
import zipfile
from datetime import UTC, datetime, timedelta
from pathlib import Path
from types import SimpleNamespace

import pytest
import pytest_asyncio
from fastapi import HTTPException
from PIL import Image
from sqlalchemy import event, func, select

from backend.app.api.v1.endpoints.policy_releases import PolicyEvidence, submit_policy_evidence
from backend.app.infrastructure.database.engine import engine
from backend.app.infrastructure.database.session import AsyncSessionFactory
from backend.app.models.registry import (
    Assignment,
    Department,
    EvidenceRecord,
    Grievance,
    GrievanceCategory,
    GrievanceStatusHistory,
    HumanReview,
    PolicyEscalationEvent,
    PolicyEscalationState,
    PolicyVersion,
    SLARecord,
)
from backend.app.services.policy_escalation import advance_due_escalations
from backend.app.services.policy_release import activate_release, import_release
from scripts.isolated_target import require_isolated_target

pytestmark = pytest.mark.asyncio
ARCHIVE = Path(__file__).resolve().parents[1] / "HackFusion_Policy_Updates.zip"


@pytest_asyncio.fixture(autouse=True)
async def dispose_shared_engine_between_test_loops():
    yield
    await engine.dispose()


def _enabled() -> None:
    url = os.getenv("DATABASE_URL")
    host = os.getenv("JANSAHAYAK_TEST_DB_HOST")
    if n¶»§q«^