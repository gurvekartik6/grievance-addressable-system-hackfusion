"""Explicit synthetic-only batch job; repeat runs skip existing content hashes."""
import asyncio, argparse, hashlib, json, os
from sqlalchemy.engine import make_url
from sqlalchemy import text
from backend.app.agents.gemini import Gemini
from scripts.data_validation.loader import load_all_datasets
from scripts.data_validation.validate import validate
from dotenv import load_dotenv

async def populate(factory, gemini, datasets, limit):
    if not 1 <= limit <= 800: raise ValueError('Invalid limit')
    if validate(datasets): raise ValueError('Invalid dataset')
    count=0
    async with factory() as db:
        result=await db.execute(text("""SELECT e.id,e.source_reference,e.content_hash FROM evidence_records e
            WHERE e.source_type='SYNTHETIC_DEMO' AND e.subject_type='synthetic_history'
            AND e.provenance->'record'->>'sensitive'='FALSE' AND e.provenance->'record'->>'identity_hiding'='FALSE'
            AND NOT EXISTS (SELECT 1 FROM synthetic_evidence_embeddings v WHERE v.evidence_id=e.id AND v.model=:model AND v.content_hash=e.content_hash)"""),{'model':gemini.embedding_model})
        pending={(r.source_reference,r.content_hash):r.id for r in result}
    for row in datasets['mock_grievance_history.csv']:
        if row['data_origin']!='SYNTHETIC_DEMO' or row['sensitive']!='FALSE' or row['identity_hiding']!='FALSE': continue
        digest=hashlib.sha256(json.dumps(row,sort_keys=True).encode()).hexdigest()
        params={'source':row['grievance_id'],'hash':digest,'model':gemini.embedding_model}
        eligible=pending.get((row['grievance_id'],digest))
        if not eligible: continue
        vector=await asyncio.to_thread(gemini.embed,row['complaint_text'],'RETRIEVAL_DOCUMENT')
        async with factory() as db, db.begin():
            await db.execute(text("INSERT INTO synthetic_evidence_embeddings(evidence_id,model,content_hash,embedding) SELECT id,:model,content_hash,CAST(:vector AS vector) FROM evidence_records WHERE id=:id AND content_hash=:hash AND source_type='SYNTHETIC_DEMO' AND subject_type='synthetic_history' AND provenance->'record'->>'sensitive'='FALSE' AND provenance->'record'->>'identity_hiding'='FALSE' ON CONFLICT(evidence_id,model) DO UPDATE SET content_hash=excluded.content_hash, embedding=excluded.embedding"),{**params,'id':eligible,'vector':str(vector)})
        count+=1
        if count>=limit: break
    return count

if __name__=='__main__':
    parser=argparse.ArgumentParser(); parser.add_argument('--allow-external-synthetic',action='store_true'); parser.add_argument('--limit',type=int,default=10); parser.add_argument('--production-main',action='store_true'); parser.add_argument('--local',action='store_true'); args=parser.parse_args()
    load_dotenv(override=False)
    from backend.app.core.config import settings
    from scripts.isolated_target import require_isolated_target
    if args.production_main:
        expected = os.getenv('JANSAHAYAK_MAIN_DB_HOST', '')
        if not settings.database_url or not expected or make_url(settings.database_url).host != expected or settings.environment != 'production' or settings.database_ssl != 'verify-full':
            parser.error('Explicit production main host and verified TLS required')
    else:
        require_isolated_target(settings.database_url)
    from backend.app.infrastructure.database.session import AsyncSessionFactory
    if not 1<=args.limit<=800 or AsyncSessionFactory is None: parser.error('Database and valid limit required')
    if args.local:
        if args.production_main or args.allow_external_synthetic or not settings.local_embedding_model_path:
            parser.error('Local indexing requires an isolated target and configured offline model')
        from backend.app.agents.local_vector_index import LocalEmbedder
        model=LocalEmbedder(settings.local_embedding_model_path)
    else:
        if not args.allow_external_synthetic: parser.error('Explicit external synthetic opt-in required')
        model=Gemini()
    print(asyncio.run(populate(AsyncSessionFactory,model,load_all_datasets(),args.limit)))
