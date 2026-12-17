"""Compare all source IDs and persisted fields, without modifying database rows."""
import asyncio
import hashlib
import json
import os
from sqlalchemy import select
from scripts.ingest import stable_id
from scripts.data_validation.loader import load_all_datasets
from scripts.data_validation.validate import validate
from backend.app.models.registry import Department, GrievanceCategory, EvidenceRecord

async def compare(session, datasets, *, versioned=False):
    if validate(datasets):
        raise ValueError('Invalid source dataset')
    from scripts.data_validation.manifest import manifest
    provenance_version={'dataset_version':manifest(datasets)['dataset_version']} if versioned else {}
    issues = []
    for file, model, kind, key in [('department_directory.csv', Department, 'department', 'department_id'), ('grievance_category_master.csv', GrievanceCategory, 'category', 'category_id'), ('mock_grievance_history.csv', EvidenceRecord, 'history', 'grievance_id')]:
        rows = datasets[file]
        ids = [stable_id(kind, r[key]) for r in rows]
        actual = {r.id:r for r in (await session.scalars(select(model).where(model.id.in_(ids)))).all()}
        for row, uid in zip(rows, ids):
            obj = actual.get(uid)
            if kind == 'history':
                expected = dict(subject_type='synthetic_history', subject_id=uid, evidence_type='historical_grievance', source_type='SYNTHETIC_DEMO', source_reference=row[key], content_hash=hashlib.sha256(json.dumps(row, sort_keys=True).encode()).hexdigest(), summary=row['complaint_text'], provenance={'file':file,'record':row,**provenance_version})
            elif kind == 'department':
                expected = dict(source_department_id=row[key], code=row[key], name=row['department_name'], description=row['service_scope'], is_real_contact=False, is_active=True)
            else:
                expected = dict(source_category_id=row[key], code=row[key], name=row['subcategory'], description=row['category'], responsible_department_id=stable_id('department', row['responsible_department_id']), sla_days=int(row['sla_days']), sensitive=row['sensitive']=='TRUE', identity_hiding=row['identity_hiding']=='TRUE', auto_resolution_allowed=row['auto_resolution_allowed']=='TRUE', policy_metadata={'source':file,'record':row,**provenance_version})
            if obj is None:
                issues.append(f'{kind}:{uid}:missing')
            else:
                issues.extend(f'{kind}:{uid}:{field}:mismatch' for field,value in expected.items() if getattr(obj,field)!=value)
    return issues

async def main():
    import argparse
    from pathlib import Path
    parser=argparse.ArgumentParser()
    parser.add_argument('--source-dir',type=Path)
    args=parser.parse_args()
    from backend.app.core.config import settings
    from scripts.isolated_target import require_isolated_target
    from backend.app.infrastructure.database.session import AsyncSessionFactory
    from backend.app.infrastructure.database.engine import dispose_database_engine
    require_isolated_target(settings.database_url)
    try:
        async with AsyncSessionFactory() as session:
            datasets=load_all_datasets(args.source_dir)
            issues = await compare(session, datasets, versioned=bool(args.source_dir or os.getenv('JANSAHAYAK_EVALUATION_DATA_DIR')))
        print('\n'.join(issues) if issues else f'All {sum(len(rows) for rows in datasets.values())} source records match')
        if issues: raise SystemExit(1)
    finally:
        await dispose_database_engine()

if __name__ == '__main__': asyncio.run(main())
