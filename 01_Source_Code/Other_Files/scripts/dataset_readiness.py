"""Isolated evaluation readiness: compare imported data, policy and actual vector coverage.

Read-only by default. --build-index writes only verified synthetic embeddings
to the explicitly pinned isolated database, never grievance or identity records.
"""
import argparse
import asyncio
import json
import os
from pathlib import Path
from datetime import datetime,timezone
from hashlib import sha256
from sqlalchemy import select,text
from backend.app.core.config import settings
from backend.app.models.registry import GrievanceCategory,PolicyVersion
from backend.app.domain.policy import supported
from scripts.isolated_target import require_isolated_target
from scripts.data_validation.loader import load_all_datasets
from scripts.data_validation.manifest import manifest
from scripts.verify_import import compare
from scripts.import_records import stable_id
from backend.app.agents.locality_catalog import jurisdiction_report

def eligible_history(datasets):
    allowed={r['category_id'] for r in datasets['grievance_category_master.csv'] if r['sensitive']==r['identity_hiding']=='FALSE'}
    return [r for r in datasets['mock_grievance_history.csv'] if r['data_origin']=='SYNTHETIC_DEMO' and r['category_id'] in allowed and r['sensitive']==r['identity_hiding']=='FALSE']

async def policy_issues(db,datasets):
    from sqlalchemy import or_
    keys=['category:'+str(stable_id('category',row['category_id'])) for row in datasets['grievance_category_master.csv']]
    now=datetime.now(timezone.utc)
    policies=(await db.scalars(select(PolicyVersion).where(PolicyVersion.policy_key.in_(keys),PolicyVersion.status=='active',PolicyVersion.effective_from<=now,or_(PolicyVersion.effective_until.is_(None),PolicyVersion.effective_until>now)))).all()
    grouped={}
    for p in policies:grouped.setdefault(p.policy_key,[]).append(p)
    return sum(len(grouped.get(k,[]))!=1 or not supported(grouped[k][0].rules) for k in keys)

async def index_coverage(db,datasets,model):
    rows=eligible_history(datasets)
    expected={str(stable_id('history',r['grievance_id'])):sha256(json.dumps(r,sort_keys=True).encode()).hexdigest() for r in rows}
    actual=(await db.execute(text("""
        SELECT v.evidence_id,v.content_hash FROM synthetic_evidence_embeddings v
        JOIN evidence_records e ON e.id=v.evidence_id
        WHERE v.model=:model AND v.content_hash=e.content_hash AND vector_dims(v.embedding)=768
          AND e.source_type='SYNTHETIC_DEMO' AND e.subject_type='synthetic_history'
          AND e.provenance->'record'->>'sensitive'='FALSE'
          AND e.provenance->'record'->>'identity_hiding'='FALSE'
          AND EXISTS (SELECT 1 FROM grievance_categories c
            WHERE c.source_category_id=e.provenance->'record'->>'category_id'
              AND NOT c.sensitive AND NOT c.identity_hiding
              AND c.policy_metadata->'record'->>'sensitive'='FALSE'
              AND c.policy_metadata->'record'->>'identity_hiding'='FALSE'
              AND coalesce(c.policy_metadata->>'dataset_version','')=coalesce(e.provenance->>'dataset_version',''))
    """),{'model':model})).all()
    indexed=sum(expected.get(str(uid))==digest for uid,digest in actual if str(uid) in expected)
    return {'eligible':len(expected),'indexed':indexed,'missing':len(expected)-indexed}

async def readiness(factory,datasets,*,versioned=False,path='',build=False,max_batches=100,batch_size=16):
    if build:
        require_isolated_target(settings.database_url)
        if not settings.isolated_demo_mode:raise ValueError('Isolated demo mode required')
    report=manifest(datasets)
    if not report['valid']:
        return {'dataset':report,'ready':False,'semantic_status':'invalid_dataset'}
    geography=jurisdiction_report(datasets['department_directory.csv'],datasets['mock_grievance_history.csv'])
    from backend.app.agents.local_vector_index import LocalEmbedder,populate_active_batch
    async with factory() as db:
        issues=await compare(db,datasets,versioned=versioned)
        missing_policies=await policy_issues(db,datasets)
    result={'dataset':report,'import_issue_count':len(issues),'policy_issue_count':missing_policies,'geography':geography,
            'retrieval_mode':'lexical_fallback','semantic_status':'not_configured','indexed_this_run':0,
            'coverage':{'eligible':len(eligible_history(datasets)),'indexed':0,'missing':len(eligible_history(datasets))}}
    result['data_ready']=not issues and not missing_policies
    if not result['data_ready']:
        result['semantic_status']='import_or_policy_incomplete'
    elif path:
        try:
            embedder=await asyncio.to_thread(LocalEmbedder,path)
            # Actually load the model and verify shape using non-private synthetic text.
            await asyncio.to_thread(embedder.embed,'Synthetic water service complaint')
            if build:
                for _ in range(max_batches):
                    count=await populate_active_batch(factory,path,limit=batch_size)
                    result['indexed_this_run']+=count
                    if not count:break
            async with factory() as db:
                result['coverage']=await index_coverage(db,datasets,embedder.embedding_model)
            coverage=result['coverage']
            result['semantic_status']='no_eligible_evidence' if not coverage['eligible'] else 'ready' if not coverage['missing'] else 'partial_index'
            if coverage['indexed']:result['retrieval_mode']='hybrid_available'
        except Exception:
            result['semantic_status']='model_or_index_unavailable'
    result['ready']=result['data_ready'] and result['semantic_status'] in ('ready','no_eligible_evidence')
    return result

async def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source-dir',type=Path)
    parser.add_argument('--build-index',action='store_true')
    parser.add_argument('--max-batches',type=int,default=100)
    parser.add_argument('--batch-size',type=int,default=16)
    args=parser.parse_args()
    if not 1<=args.max_batches<=500 or not 1<=args.batch_size<=32:
        parser.error('max-batches must be 1–500 and batch-size 1–32')
    require_isolated_target(settings.database_url)
    if not settings.isolated_demo_mode:raise ValueError('Isolated demo mode required')
    from backend.app.infrastructure.database.session import AsyncSessionFactory
    from backend.app.infrastructure.database.engine import dispose_database_engine
    if AsyncSessionFactory is None:raise RuntimeError('Database unavailable')
    try:
        result=await readiness(AsyncSessionFactory,load_all_datasets(args.source_dir),
            versioned=bool(args.source_dir or os.getenv('JANSAHAYAK_EVALUATION_DATA_DIR')),
            path=settings.local_embedding_model_path,build=args.build_index,max_batches=args.max_batches,batch_size=args.batch_size)
        print(json.dumps(result,ensure_ascii=False,indent=2))
        return 0 if result['ready'] else 1
    finally:
        await dispose_database_engine()

if __name__=='__main__':
    raise SystemExit(asyncio.run(main()))
