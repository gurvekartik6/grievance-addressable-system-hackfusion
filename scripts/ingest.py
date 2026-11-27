"""Atomic reference import and isolated synthetic historical evidence import."""
import asyncio
import hashlib
import json
from uuid import uuid5, NAMESPACE_URL
from sqlalchemy.dialects.postgresql import insert
from backend.app.models.registry import Department, GrievanceCategory, EvidenceRecord
from backend.app.infrastructure.database.session import AsyncSessionFactory
from backend.app.infrastructure.database.engine import dispose_database_engine
from scripts.data_validation.loader import load_all_datasets
from scripts.data_validation.validate import validate

def stable_id(kind, key):
    return uuid5(NAMESPACE_URL, f'jansahayak:synthetic:{kind}:{key}')

async def ingest(session, datasets):
    errors = validate(datasets)
    if errors:
        raise ValueError('Dataset validation failed: ' + '; '.join(errors[:10]))
    async with session.begin():
        for row in datasets['department_directory.csv']:
            key = row['department_id']
            await session.execute(insert(Department).values(id=stable_id('department', key), source_department_id=key, code=key, name=row['department_name'], description=row['service_scope'], is_real_contact=False, is_active=True).on_conflict_do_nothing(index_elements=['id']))
        for row in datasets['grievance_category_master.csv']:
            key = row['category_id']
            await session.execute(insert(GrievanceCategory).values(id=stable_id('category', key), source_category_id=key, code=key, name=row['subcategory'], description=row['category'], responsible_department_id=stable_id('department', row['responsible_department_id']), sla_days=int(row['sla_days']), sensitive=row['sensitive']=='TRUE', identity_hiding=row['identity_hiding']=='TRUE', auto_resolution_allowed=row['auto_resolution_allowed']=='TRUE', policy_metadata={'source': 'grievance_category_master.csv', 'record': row}).on_conflict_do_nothing(index_elements=['id']))
        for row in datasets['mock_grievance_history.csv']:
            key = row['grievance_id']
            digest = hashlib.sha256(json.dumps(row, sort_keys=True).encode()).hexdigest()
            await session.execute(insert(EvidenceRecord).values(id=stable_id('history', key), subject_type='synthetic_history', subject_id=stable_id('history', key), evidence_type='historical_grievance', source_type='SYNTHETIC_DEMO', source_reference=key, content_hash=digest, summary=row['complaint_text'], provenance={'file': 'mock_grievance_history.csv', 'record': row}, verification_status='unverified').on_conflict_do_nothing(index_elements=['id']))

async def main():
    from backend.app.core.config import settings
    from scripts.isolated_target import require_isolated_target
    require_isolated_target(settings.database_url)
    if AsyncSessionFactory is None:
        raise RuntimeError('DATABASE_URL required')
    try:
        async with AsyncSessionFactory() as session:
            await ingest(session, load_all_datasets())
    finally:
        await dispose_database_engine()

if __name__ == '__main__':
    asyncio.run(main())
