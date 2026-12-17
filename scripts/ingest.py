"""Atomic reference import and isolated synthetic historical evidence import."""
import asyncio
import json
import os
from itertools import groupby, islice
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy import select, func, text
from datetime import datetime, timezone
from backend.app.models.registry import Department, GrievanceCategory, EvidenceRecord, Grievance, PolicyVersion
from backend.app.infrastructure.database.session import AsyncSessionFactory
from backend.app.infrastructure.database.engine import dispose_database_engine
from scripts.data_validation.loader import load_all_datasets
from scripts.data_validation.validate import validate

from scripts.import_records import reference_records, stable_id

IMPORT_BATCH_SIZE = 100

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
        # Batch inserts, while retaining dependency order and the same conflict semantics.
        # The enclosing transaction and lock cover every batch and policy row.
        for model, group in groupby(reference_records(datasets, provenance_version=provenance_version), key=lambda pair: pair[0]):
            values = (value for _, value in group)
            while batch := list(islice(values, IMPORT_BATCH_SIZE)):
                await session.execute(insert(model).values(batch).on_conflict_do_nothing(index_elements=['id']))
        if versioned:
            # Evaluation categories need an active policy even when account seeding is not used.
            # No autonomous closure is provisioned without isolated demo mode and explicit low-risk source flags.
            from backend.app.core.config import settings
            for row in datasets['grievance_category_master.csv']:
                routine=(settings.isolated_demo_mode and row['default_priority']=='LOW' and row['auto_resolution_allowed']=='TRUE' and row['sensitive']==row['identity_hiding']=='FALSE')
                rules=({'schema_version':2,'require_human_review':False,'routine_tool':'isolated_mock_fulfillment','minimum_confidence':0.85} if routine else {'schema_version':1,'require_human_review':True})
                session.add(PolicyVersion(policy_key=f"category:{stable_id('category',row['category_id'])}",version=1,status='active',rules=rules,effective_from=datetime.now(timezone.utc)))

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
