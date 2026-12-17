"""Compare all source IDs and persisted fields, without modifying database rows."""
import asyncio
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
    from itertools import groupby,islice
    from scripts.import_records import reference_records
    issues=[]
    for model,group in groupby(reference_records(datasets,provenance_version=provenance_version),key=lambda pair:pair[0]):
        kind={Department:'department',GrievanceCategory:'category',EvidenceRecord:'history'}[model]
        records=(values for _,values in group)
        while batch:=list(islice(records,250)):
            ids=[values['id'] for values in batch]
            actual={row.id:row for row in (await session.scalars(select(model).where(model.id.in_(ids)))).all()}
            for values in batch:
                uid=values['id']
                obj=actual.get(uid)
                if obj is None:
                    issues.append(f'{kind}:{uid}:missing')
                else:
                    issues.extend(f'{kind}:{uid}:{field}:mismatch' for field,value in values.items() if getattr(obj,field)!=value)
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
