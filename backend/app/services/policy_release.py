"""Atomic, versioned CSV policy snapshot import and activation.

Snapshots are stored in policy_versions.rules. Imports never consume policy_cases.csv;
that file is an evaluation fixture, not policy configuration or grievance history.
"""

from __future__ import annotations

import csv
import io
import zipfile
from datetime import UTC, datetime
from typing import Any

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.app.models.registry import PolicyVersion

POLICY_KEY = "hackfusion_snapshot"
CONFIG_FILES = (
    "department_directory.csv",
    "fields.csv",
    "grievance_category_master.csv",
    "local_rules.csv",
)


def _csv(data: bytes, path: str) -> list[dict[str, str]]:
    try:
        text = data.decode("utf-8-sig")
        reader = csv.DictReader(io.StringIO(text))
        if not reader.fieldnames or any(not h for h in reader.fieldnames):
            raise ValueError("missing CSV header")
        rows = list(reader)
        if any(None in row or any(v is None for v in row.values()) for row in rows):
            raise ValueError("malformed CSV row")
        return [
            {k: (v.strip() if isinstance(v, str) else v) for k, v in row.items()} for row in rows
        ]
    except (UnicodeDecodeError, csv.Error, ValueError) as exc:
        raise HTTPException(422, f"Invalid {path}: {exc}") from exc


def _bool(value: str, path: str, field: str) -> bool:
    if value.lower() not in {"true",¶»§q«^