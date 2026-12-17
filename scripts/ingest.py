"""Atomic reference import and isolated synthetic historical evidence import."""
import asyncio
import hashlib
import json
import os
from uuid import uuid5, NAMESPACE_URL
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy import select, func, text
from datetime import datetime, timezone
from backend.app.models.registry import Department, GrievanceCategory, EvidenceRecord, Grievance, PolicyVersion
from backend.app.infrastructure.database.session import AsyncSessionFactory
from backend.app.infrastructure.database.engine import dispose_database_engine
from scripts.data_validation.loader import load_all_datasets
from scripts.data_validation.validate import validate

def stable_id(kind, key):
    return uuid5(NAMESPACE_URL, f'jansahayak:synthetic:{kind}:{key}')

async def ingest(session, datasets, *, versioned=False):
    errors = validate(datasets)
    if errors:
        raise ValueError('Dataset validation failed: ' + '; '.join(errors[:10]))
    from scripts.data_validation.manifest import manifest
    version=manifest(datasets)['dataset_version']
    provenance_version={'dataset_version':version} if versioned else {}
    async with session.begin():
        # Serialize imports and keep replacement eligibility within the same transaction.
        await session.execute(text('SELECT pg_advisory_xact_lock(9050620)'))
        existing_version=await session.scalar(select(GrievanceCategory.policy_metadata['dataset_version'].astext).where(GrievanceCategory.policy_metadata['dataset_version'].astext.is_not(None)).limit(1))
        if existing_version:
            # Never overlay bundled data on a versioned evaluation pack, including through the account seed.
            if existing_version!=version:
                raise RuntimeError('Different evaluation pack already imported; use a fresh isolated database')
            from scripts.verify_import import compare
            if await compare(session,datasets,versioned=True):
                raise RuntimeError('Imported evaluation pack does not match its manifest')
            return
        if versioned:
            from backend.app.core.config import settings
            from scripts.isolated_target import require_isolated_target
            require_isolated_target(settings.database_url)
            await session.execute(text('LOCK TABLE departments, grievance_categories, evidence_records, grievances, policy_versions IN SHARE ROW EXCLUSIVE MODE'))
            for model in (Grievance, GrievanceCategory, Department, EvidenceRecord, PolicyVersion):
                if await session.scalar(select(func.count()).select_from(model)):
                    raise RuntimeError('Replacement import requires a fresh isolated database')
        for row in datasets['department_directory.csv']:
            key = row['department_id']
            await session.execute(insert(Department).values(id=stable_id('department', key), source_department_id=key, code=key, name=row['department_name'], description=row['service_scope'], is_real_contact=False, is_active=True).on_conflict_do_nothing(index_elements=['id']))
        for row in datasets['grievance_category_master.csv']:
            key = row['category_id']
            await session.execute(insert(GrievanceCategory).values(id=stable_id('category', key), source_category_id=key, code=key, name=row['subcategory'], description=row['category'], responsible_department_id=stable_id('department', row['responsible_department_id']), sla_days=int(row['sla_days']), sensitive=row['sensitive']=='TRUE', identity_hiding=row['identity_hiding']=='TRUE', auto_resolution_allowed=row['auto_resolution_allowed']=='TRUE', policy_metadata={'source': 'grievance_category_master.csv', 'record': row,**provenance_version}).on_conflict_do_nothing(index_elements=['id']))
        if versioned:
            # Evaluation categories need an active policy even when account seeding is not used.
            # No autonomous closure is provisioned without isolated demo mode and explicit low-risk source flags.
            from backend.app.core.config import settings
            for row in datasets['grievance_category_master.csv']:
                routine=(settings.isolated_demo_mode and row['default_priority']=='LOW' and row['auto_resolution_allowed']=='TRUE' and row['sensitive']==row['identity_hiding']=='FALSE')
                rules=({'schema_version':2,'require_human_review':False,'routine_tool':'isolated_mock_fulfillment','minimum_confidence':0.85} if routine else {'schema_version':1,'require_human_review':True})
                session.add(PolicyVersion(policy_key=f"category:{stable_id('category',row['category_id'])}",version=1,status='active',rules=rules,effective_from=datetime.now(timezone.utc)))
        for row in datasets['mock_grievance_history.csv']:
            key = row['grievance_id']
            digest = hashlib.sha256(json.dumps(row, sort_keys=True).encode()).hexdigest()
            await session.execute(insert(EvidenceRecord).values(id=stable_id('history', key), subject_type='synthetic_history', subject_id=stable_id('history', key), evidence_type='historical_grievance', source_type='SYNTHETIC_DEMO', source_reference=key, content_hash=digest, summary=row['complaint_text'], provenance={'file': 'mock_grievance_history.csv', 'record': row,**provenance_version}, verification_status='unverified').on_conflict_do_nothing(index_elements=['id']))

async def main():
    import argparse
    from pathlib import Path
    from backend.app.core.config import settings
    parser=argparse.ArgumentParser()
    parser.add_argument('--source-dir',type=Path)
    args=parser.parse_args()
    from scripts.isolated_target import require_isolated_target
    require_isolated_target(settings.database_url)
    if AsyncSessionFactory is None:
        raise RuntimeError('DATABASE_URL required')
    try:
        async with AsyncSessionFactory() as session:
            datasets=load_all_datasets(args.source_dir)
            await ingest(session,datasets,versioned=bool(args.source_dir or os.getenv('JANSAHAYAK_EVALUATION_DATA_DIR')))
            from scripts.data_validation.manifest import manifest
            print(json.dumps(manifest(datasets),indent=2))
    finally:
        await dispose_database_engine()

if __name__ == '__main__':
    asyncio.run(main())
