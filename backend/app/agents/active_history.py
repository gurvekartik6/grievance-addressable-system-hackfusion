"""Read current imported synthetic evidence; reject altered provenance."""
import hashlib
import json
from datetime import datetime
from statistics import median
from sqlalchemy import select
from backend.app.models.registry import EvidenceRecord


async def history_rows(db, category_id=None):
    query = select(EvidenceRecord).where(
        EvidenceRecord.subject_type == "synthetic_history",
        EvidenceRecord.source_type == "SYNTHETIC_DEMO",
        EvidenceRecord.provenance["record"]["sensitive"].astext == "FALSE",
        EvidenceRecord.provenance["record"]["identity_hiding"].astext == "FALSE",
    )
    if category_id is not None:
        query=query.where(EvidenceRecord.provenance['record']['category_id'].astext==category_id)
    records=(await db.scalars(query.order_by(EvidenceRecord.id).limit(5000))).all()
    rows = []
    for evidence in records:
        row = (evidence.provenance or {}).get("record")
        if not isinstance(row, dict):
            continue
        if row.get("data_origin") != "SYNTHETIC_DEMO" or row.get("grievance_id") != evidence.source_reference:
            continue
        digest = hashlib.sha256(json.dumps(row, sort_keys=True).encode()).hexdigest()
        if digest == evidence.content_hash:
            rows.append(row)
    return rows


async def historical_duration(db, category_id):
    values = []
    for row in await history_rows(db, category_id):
        try:
            days = (datetime.strptime(row["resolution_date"], "%d-%m-%Y")
                    - datetime.strptime(row["submission_date"], "%d-%m-%Y")).days
        except (KeyError, ValueError, TypeError):
            continue
        if days >= 0:
            values.append(days)
    return (median(values) if len(values) >= 5 else None, len(values))
