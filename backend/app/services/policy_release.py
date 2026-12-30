"""Validated policy snapshots and atomic activation."""

import csv
import io
import re
import zipfile
from datetime import UTC, datetime, timedelta

from fastapi import HTTPException
from sqlalchemy import func, or_, select

from backend.app.models.registry import (
    AuditLog,
    Department,
    Grievance,
    GrievanceCategory,
    PolicyEscalationState,
    PolicyVersion,
    SLARecord,
)

KEY = "hackfusion_snapshot"
FILES = (
    "department_directory.csv",
    "fields.csv",
    "grievance_category_master.csv",
    "local_rules.csv",
)
OPEN = {
    "submitted",
    "enrichment_pending",
    "enrichment_delayed",
    "triage",
    "awaiting_clarification",
    "human_review",
    "assignment_pending",
    "assigned",
    "in_progress",
    "awaiting_dependency",
    "resolution_proposed",
    "disputed",
    "reopened",
}


def _csv(data, name):
    rows = list(csv.DictReader(io.StringIO(data.decode("utf-8-sig"))))
    if not rows:
        raise ValueError(f"{name}: no rows")
    return [{str(k).strip(): str(v or "").strip() for k, v in row.items()} for row in rows]


def parse_archive(raw, version):
    if version not in {"V2", "V3", "V4"}:
        raise ValueError("Version must be V2, V3 or V4")
    try:
        z = zipfile.ZipFile(io.BytesIO(raw))
    except zipfile.BadZipFile as exc:
        raise ValueError("Upload a valid policy ZIP archive") from exc
    result = {}
    for name in FILES:
        path = next(
            (
                p
                for p¶»§q«^