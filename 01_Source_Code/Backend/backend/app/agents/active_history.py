"""Read current imported synthetic evidence; reject altered provenance."""
import asyncio
import hashlib
import json
from datetime import datetime
from statistics import median
from sqlalchemy import select, func
from sqlalchemy.orm import load_only
from backend.app.models.registry import EvidenceRecord, GrievanceCategory


async def history_rows(db, category_id=None):
    # The current master also governs historical retrieval, even if old evidence flags differ.
    active_category=select(GrievanceCategory.id).where(
        GrievanceCategory.source_category_id==EvidenceRecord.provenance['record']['category_id'].astext,
        GrievanceCategory.sensitive.is_(False),GrievanceCategory.identity_hiding.is_(False),
        GrievanceCategory.policy_metadata['record']['sensitive'].astext=='FALSE',
        GrievanceCategory.policy_metadata['record']['identity_hiding'].astext=='FALSE',
        func.coalesce(GrievanceCategory.policy_metadata['dataset_version'].astext,'')==func.coalesce(EvidenceRecord.provenance['dataset_version'].astext,''),
    ).exists()
    query = select(EvidenceRecord).options(load_only(
        EvidenceRecord.provenance,EvidenceRecord.source_reference,EvidenceRecord.content_hash
    )).where(
        active_category,
        EvidenceRecord.subject_type == "synthetic_history",
        EvidenceRecord.source_type == "SYNTHETIC_DEMO",
        EvidenceRecord.provenance["record"]["sensitive"].astext == "FALSE",
        EvidenceRecord.provenance["record"]["identity_hiding"].astext == "FALSE",
    )
    if category_id is not None:
        query=query.where(EvidenceRecord.provenance['record']['category_id'].astext==category_id)
    records=(await db.scalars(query.order_by(EvidenceRecord.id).limit(5000))).all()
    # Hash large evidence snapshots off the event loop. Never share a session with a thread.
    snapshot=[(r.provenance,r.source_reference,r.content_hash) for r in records]
    if len(snapshot)>50:
        return await asyncio.to_thread(verified_rows,snapshot)
    return verified_rows(snapshot)


def verified_rows(snapshot):
    rows = []
    for provenance,reference,expected in snapshot:
        if not isinstance(provenance, dict):
            continue
        row = provenance.get("record")
        if not isinstance(row, dict):
            continue
        if row.get("data_origin") != "SYNTHETIC_DEMO" or row.get("grievance_id") != reference:
            continue
        digest = hashlib.sha256(json.dumps(row, sort_keys=True).encode()).hexdigest()
        if digest == expected:
            rows.append(row)
    return rows


async def historical_duration(db, category_id):
    if not category_id:
        return None, 0
    return duration_from_rows(await history_rows(db, category_id))


def duration_from_rows(rows):
    """Calculate an advisory median from an explicitly supplied evidence snapshot."""
    values = []
    for row in rows:
        try:
            days = (datetime.strptime(row["resolution_date"], "%d-%m-%Y")
                    - datetime.strptime(row["submission_date"], "%d-%m-%Y")).days
        except (KeyError, ValueError, TypeError):
            continue
        if days >= 0:
            values.append(days)
    return (median(values) if len(values) >= 5 else None, len(values))
