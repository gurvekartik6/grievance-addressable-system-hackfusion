"""Validated CSV policy snapshots and atomic activation for Hackfusion Extension 1."""
from __future__ import annotations

import csv
import io
import zipfile
from datetime import UTC, datetime, timedelta
from typing import Any

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.app.models.registry import Grievance, GrievanceCategory, PolicyVersion, SLARecord

POLICY_KEY = "hackfusion_snapshot"
FILES = ("department_directory.csv", "fields.csv", "grievance_category_master.csv", "local_rules.csv")
TERMINAL = {"resolved", "closed", "rejected", "withdrawn", "cancelled"}


def _rows(raw: bytes, filename: str) -> list[dict[str, str]]:
    try:
        reader = csv.DictReader(io.StringIO(raw.decode("utf-8-sig")))
        if not reader.fieldnames or any(not h or not h.strip() for h in reader.fieldnames):
            raise ValueError("missing or invalid CSV header")
        result = []
        for row in reader:
            if None in row or any(value is None for value in row.values()):
                raise ValueError("malformed CSV row")
            result.append({str(k).strip(): str(v or "").strip() for k, v in row.items()})
        if not result:
            raise ValueError("file contains no rows")
        return result
    except (UnicodeDecodeError, csv.Error, ValueError) as exc:
        raise HTTPException(422, f"Invalid {filename}: {exc}") from exc


def _unique(rows: list[dict[str, str]], key: str, label: str) -> set[str]:
    values = [row.get(key, "") for row in rows]
    if any(not value for value in values) or len(values) != len(set(values)):
        raise HTTPException(422, f"{label} contains blank or duplicate {key}")
    return set(values)


def _bool(value: str, label: str) -> bool:
    if value.lower() not in {"true", "false"}:
        raise HTTPException(422, f"{label} must be true or false")
    return value.lower() == "true"


def parse_archive(content: bytes, version: str) -> dict[str, Any]:
    version = version.upper()
    if version not in {"V2", "V3", "V4"}:
        raise HTTPException(422, "Only V2, V3 and V4 policy releases are supported")
    try:
        archive = zipfile.ZipFile(io.BytesIO(content))
    except (zipfile.BadZipFile, OSError) as exc:
        raise HTTPException(422, "Upload a valid policy ZIP archive") from exc
    names = set(archive.namelist())
    tables: dict[str, list[dict[str, str]]] = {}
    for filename in FILES:
        matches = [name for name in names if name == filename or name.endswith("/" + filename)]
        if len(matches) != 1:
            raise HTTPException(422, f"Archive must contain exactly one {filename}")
        tables[filename] = _rows(archive.read(matches[0]), filename)

    departments = tables["department_directory.csv"]
    fields = tables["fields.csv"]
    categories = tables["grievance_category_master.csv"]
    rules = tables["local_rules.csv"]
    department_ids = _unique(departments, "department_id", "Department directory")
    field_ids = _unique(fields, "field_id", "Field definitions")
    category_ids = _unique(categories, "category_id", "Category master")

    for field in fields:
        field_type = field.get("type", field.get("field_type", "")).lower()
        if field_type not in {"text", "integer", "boolean", "enum"}:
            raise HTTPException(422, f"Unsupported field type for {field['field_id']}")
    for category in categories:
        department = category.get("responsible_department_id", category.get("department_id", ""))
        if department not in department_ids:
            raise HTTPException(422, f"Unknown department in category {category['category_id']}")
        required = [item for item in category.get("required_fields", "").split("|") if item]
        if any(item not in field_ids for item in required):
            raise HTTPException(422, f"Unknown required field in category {category['category_id']}")
        try:
            sla = int(category.get("sla_days", ""))
        except ValueError as exc:
            raise HTTPException(422, f"Invalid SLA for category {category['category_id']}") from exc
        if sla <= 0:
            raise HTTPException(422, f"SLA must be positive for category {category['category_id']}")
        protected = any(_bool(category.get(key, "false"), key) for key in ("sensitive", "identity_hiding"))
        auto_allowed = _bool(category.get("auto_resolution_allowed", "false"), "auto_resolution_allowed")
        if protected and auto_allowed:
            raise HTTPException(422, f"Protected category {category['category_id']} cannot allow automatic resolution")

    seen_rules: set[tuple[str, str]] = set()
    for rule in rules:
        category_id = rule.get("category_id", "")
        taluka = rule.get("taluka", "")
        if category_id not in category_ids or not taluka:
            raise HTTPException(422, "Local rule references an unknown category or blank taluka")
        key = (category_id, taluka.casefold())
        if key in seen_rules:
            raise HTTPException(422, f"Duplicate local rule for {category_id}/{taluka}")
        seen_rules.add(key)
        try:
            if int(rule.get("sla_days", "")) <= 0:
                raise ValueError
        except ValueError as exc:
            raise HTTPException(422, f"Local rule for {category_id}/{taluka} has invalid SLA") from exc
        if "require_review" in rule:
            _bool(rule["require_review"], "require_review")

    return {"version": version, "tables": tables}


async def list_releases(session: AsyncSession) -> list[dict[str, Any]]:
    rows = (await session.scalars(select(PolicyVersion).where(
        PolicyVersion.policy_key == POLICY_KEY
    ).order_by(PolicyVersion.version))).all()
    return [{"version": f"V{row.version}", "status": row.status,
             "effective_from": row.effective_from.isoformat() if row.effective_from else None}
            for row in rows]


async def active_snapshot(session: AsyncSession) -> dict[str, Any]:
    row = await session.scalar(select(PolicyVersion).where(
        PolicyVersion.policy_key == POLICY_KEY, PolicyVersion.status == "active"
    ).order_by(PolicyVersion.version.desc()))
    if row is None:
        return {"version": "legacy", "fields": [], "categories": []}
    tables = row.rules["tables"]
    return {"version": f"V{row.version}", "fields": tables["fields.csv"],
            "categories": tables["grievance_category_master.csv"]}


async def import_snapshot(session: AsyncSession, content: bytes, version: str, actor_id) -> PolicyVersion:
    parsed = parse_archive(content, version)
    number = int(version[1:])
    existing = await session.scalar(select(PolicyVersion).where(
        PolicyVersion.policy_key == POLICY_KEY, PolicyVersion.version == number
    ).with_for_update())
    if existing is not None:
        if existing.status == "active":
            raise HTTPException(409, "An active policy release cannot be overwritten")
        existing.rules = parsed
        existing.status = "draft"
        existing.created_by_user_id = actor_id
        return existing
    row = PolicyVersion(policy_key=POLICY_KEY, version=number, status="draft",
                        rules=parsed, created_by_user_id=actor_id)
    session.add(row)
    await session.flush()
    return row


async def deactivate_active_snapshot(session: AsyncSession) -> dict[str, Any]:
    """Retire the active Extension 1 snapshot and restore baseline category SLAs."""
    now = datetime.now(UTC)
    active = (await session.scalars(select(PolicyVersion).where(
        PolicyVersion.policy_key == POLICY_KEY, PolicyVersion.status == "active"
    ).with_for_update())).all()
    if not active:
        return {"version": "legacy", "status": "active", "message": "Baseline policy is already active"}

    grievances = (await session.scalars(select(Grievance).where(
        Grievance.status.notin_(tuple(TERMINAL))
    ).with_for_update())).all()
    for grievance in grievances:
        category = await session.get(GrievanceCategory, grievance.category_id)
        if category is None or category.sla_days is None or int(category.sla_days) <= 0:
            continue
        submitted = grievance.submitted_at
        target_at = submitted + timedelta(days=int(category.sla_days))
        grievance.due_at = target_at
        record = await session.scalar(select(SLARecord).where(
            SLARecord.grievance_id == grievance.id
        ).with_for_update())
        if record is None:
            record = SLARecord(grievance_id=grievance.id, target_at=target_at,
                               warning_at=target_at - timedelta(hours=24),
                               status="breached" if target_at <= now else "on_track",
                               policy_version_id=None,
                               calculation_snapshot={"policy_version": "legacy", "sla_days": int(category.sla_days),
                                                     "source": "baseline_category", "submission_date_preserved": submitted.isoformat()})
            session.add(record)
        else:
            record.target_at = target_at
            record.warning_at = target_at - timedelta(hours=24)
            record.policy_version_id = None
            record.calculation_snapshot = {"policy_version": "legacy", "sla_days": int(category.sla_days),
                                           "source": "baseline_category", "submission_date_preserved": submitted.isoformat()}
            record.status = "breached" if record.breached_at or target_at <= now else "on_track"
            if target_at <= now and record.breached_at is None:
                record.breached_at = now

    for row in active:
        row.status = "retired"
        row.effective_until = now
    await session.flush()
    return {"version": "legacy", "status": "active", "deactivated": [f"V{row.version}" for row in active]}


async def activate_snapshot(session: AsyncSession, version: str) -> PolicyVersion:
    version = version.upper()
    if version not in {"V2", "V3", "V4"}:
        raise HTTPException(422, "Only V2, V3 and V4 can be activated")
    number = int(version[1:])
    target = await session.scalar(select(PolicyVersion).where(
        PolicyVersion.policy_key == POLICY_KEY, PolicyVersion.version == number
    ).with_for_update())
    if target is None:
        raise HTTPException(404, f"{version} has not been imported")
    now = datetime.now(UTC)
    tables = target.rules["tables"]
    category_rows = tables["grievance_category_master.csv"]
    category_map = {row["category_id"]: row for row in category_rows}
    local_map = {(r["category_id"], r["taluka"].casefold()): r for r in tables["local_rules.csv"]}

    grievances = (await session.scalars(select(Grievance).where(
        Grievance.status.notin_(tuple(TERMINAL))
    ).with_for_update())).all()
    for grievance in grievances:
        category = await session.get(GrievanceCategory, grievance.category_id)
        if category is None:
            continue
        policy = category_map.get(getattr(category, "source_category_id", None)) or category_map.get(category.code)
        if policy is None:
            continue
        sla_days = int(policy["sla_days"])
        taluka = (grievance.locality_code or "").casefold()
        local = local_map.get((policy["category_id"], taluka))
        if local:
            sla_days = int(local["sla_days"])
        submitted = grievance.submitted_at or grievance.created_at
        target_at = submitted + timedelta(days=sla_days)
        grievance.due_at = target_at
        record = await session.scalar(select(SLARecord).where(
            SLARecord.grievance_id == grievance.id
        ).with_for_update())
        if record is None:
            record = SLARecord(grievance_id=grievance.id, target_at=target_at,
                               warning_at=target_at - timedelta(hours=24),
                               status="breached" if target_at <= now else "on_track",
                               policy_version_id=target.id,
                               calculation_snapshot={"policy_version": version, "sla_days": sla_days,
                                                     "source": "local_rule" if local else "category",
                                                     "submission_date_preserved": submitted.isoformat()})
            session.add(record)
        else:
            record.target_at = target_at
            record.warning_at = target_at - timedelta(hours=24)
            record.policy_version_id = target.id
            record.calculation_snapshot = {"policy_version": version, "sla_days": sla_days,
                                           "source": "local_rule" if local else "category",
                                           "submission_date_preserved": submitted.isoformat()}
            if record.breached_at or target_at <= now:
                record.status = "breached"
                record.breached_at = record.breached_at or now
            else:
                record.status = "on_track"

    previous = (await session.scalars(select(PolicyVersion).where(
        PolicyVersion.policy_key == POLICY_KEY, PolicyVersion.status == "active",
        PolicyVersion.id != target.id
    ).with_for_update())).all()
    for row in previous:
        row.status = "retired"
        row.effective_until = now
    target.status = "active"
    target.effective_from = now
    target.effective_until = None
    await session.flush()
    return target
