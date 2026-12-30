"""Shared deterministic reference rows for database imports and offline SQL exports."""
import hashlib
import json
from uuid import uuid5, NAMESPACE_URL
from backend.app.models.registry import Department, GrievanceCategory, EvidenceRecord

def stable_id(kind, key):
    return uuid5(NAMESPACE_URL, f'jansahayak:synthetic:{kind}:{key}')

def reference_records(datasets, *, provenance_version=None):
    """Yield table models and insert values in dependency order; perform no I/O."""
    version = provenance_version or {}
    for row in datasets['department_directory.csv']:
        key = row['department_id']
        yield Department, dict(id=stable_id('department', key), source_department_id=key,
            code=key, name=row['department_name'], description=row['service_scope'],
            is_real_contact=False, is_active=True)
    for row in datasets['grievance_category_master.csv']:
        key = row['category_id']
        yield GrievanceCategory, dict(id=stable_id('category', key), source_category_id=key,
            code=key, name=row['subcategory'], description=row['category'],
            responsible_department_id=stable_id('department', row['responsible_department_id']),
            sla_days=int(row['sla_days']), sensitive=row['sensitive']=='TRUE',
            identity_hiding=row['identity_hiding']=='TRUE',
            auto_resolution_allowed=row['auto_resolution_allowed']=='TRUE',
            policy_metadata={'source':'grievance_category_master.csv','record':row,**version})
    for row in datasets['mock_grievance_history.csv']:
        key = row['grievance_id']
        digest = hashlib.sha256(json.dumps(row, sort_keys=True).encode()).hexdigest()
        yield EvidenceRecord, dict(id=stable_id('history', key), subject_type='synthetic_history',
            subject_id=stable_id('history', key), evidence_type='historical_grievance',
            source_type='SYNTHETIC_DEMO', source_reference=key, content_hash=digest,
            summary=row['complaint_text'], provenance={'file':'mock_grievance_history.csv','record':row,**version},
            verification_status='unverified')
