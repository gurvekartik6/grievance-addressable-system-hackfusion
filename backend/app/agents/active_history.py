"""Read current imported synthetic evidence; reject altered provenance."""
import hashlib
import json
from datetime import datetime
from statistics import median
from sqlalchemy import select, func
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
    query = select(EvidenceRecord).where(
        active_category,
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
        if not isinstance(evidence.provenance, dict):
            continue
        row = evidence.provenance.get("record")
        if not isinstance(row, dict):
            continue
        if row.get("data_origin") != "SYNTHETIC_DEMO" or row.get("grievance_id") != evidence.source_reference:
            continue
        digest = hashlib.sha256(json.dumps(row, sort_keys=True).encode()).hexdigest()
        if digest == evidence.content_hash:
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
