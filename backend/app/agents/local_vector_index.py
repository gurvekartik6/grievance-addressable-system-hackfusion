"""Private, offline query embeddings with a content-addressed model identity.
No citizen text leaves the process; only approved synthetic records enter the index.
"""
from functools import lru_cache
from pathlib import Path
from hashlib import sha256
import asyncio
import math
from backend.app.agents.local_intelligence import embedding_model
from backend.app.agents.vector_search import search

@lru_cache(maxsize=2)
def model_identity(path):
    root=Path(path).resolve(strict=True)
    if not root.is_dir():
        raise ValueError('Local model directory required')
    digest=sha256()
    for file in sorted(root.rglob('*')):
        if not file.is_file():continue
        digest.update(str(file.relative_to(root)).encode())
        digest.update(b'\0')
        content=sha256()
        with file.open('rb') as stream:
            for block in iter(lambda:stream.read(1024*1024),b''):
                content.update(block)
        digest.update(content.digest())
    return 'local:'+digest.hexdigest()

class LocalEmbedder:
    def __init__(self,path):
        self.path=path
        self.embedding_model=model_identity(path)
    def embed_many(self,queries):
        if not 1<=len(queries)<=32 or any(not isinstance(q,str) or not q.strip() for q in queries):
            raise ValueError('Invalid embedding batch')
        vectors=[[float(v) for v in vector] for vector in embedding_model(self.path).encode(queries,normalize_embeddings=True,batch_size=min(8,len(queries)))]
        if len(vectors)!=len(queries) or any(len(v)!=768 or not all(math.isfinite(x) for x in v) or not any(v) for v in vectors):
            raise ValueError('Local model must provide finite 768-dimensional embeddings')
        return vectors
    def embed(self,query,task=None):
        return self.embed_many([query])[0]

async def indexed_evidence(db,description,category,path,limit=5,*,rows=None):
    def encode():
        model=LocalEmbedder(path)
        return model.embedding_model,model.embed(description)
    model,vector=await asyncio.to_thread(encode)
    refs=await search(db,vector,category,model,limit=limit)
    from backend.app.agents.orchestration import verify_refs
    from backend.app.agents.active_history import history_rows
    if rows is None:
        rows=await history_rows(db,category)
    verified=verify_refs(refs,rows,category)
    lookup={row['grievance_id']:row for row in rows}
    return [{'source_reference':r['source_reference'],'similarity':round(float(r['similarity']),4),
             'historical_resolution':lookup[r['source_reference']]['resolution_text'],
             'historical_status':lookup[r['source_reference']]['status'],
             'basis':'local_pgvector_verified','content_hash':r['content_hash']}
            for r in verified]


async def populate_active_batch(factory, path, limit=8):
    """Incremental offline indexing of hash-verified synthetic imports."""
    import json
    from sqlalchemy import text
    if not 1 <= limit <= 32:
        raise ValueError("Invalid index batch size")
    model = await asyncio.to_thread(LocalEmbedder, path)
    async with factory() as db:
        pending = (await db.execute(text("""
            SELECT e.id, e.source_reference, e.content_hash, e.provenance
            FROM evidence_records e
            WHERE e.source_type='SYNTHETIC_DEMO' AND e.subject_type='synthetic_history'
              AND e.provenance->'record'->>'data_origin'='SYNTHETIC_DEMO'
              AND e.provenance->'record'->>'sensitive'='FALSE'
              AND e.provenance->'record'->>'identity_hiding'='FALSE'
              AND EXISTS (SELECT 1 FROM grievance_categories c WHERE c.source_category_id=e.provenance->'record'->>'category_id'
                AND NOT c.sensitive AND NOT c.identity_hiding
                AND c.policy_metadata->'record'->>'sensitive'='FALSE' AND c.policy_metadata->'record'->>'identity_hiding'='FALSE'
                AND coalesce(c.policy_metadata->>'dataset_version','')=coalesce(e.provenance->>'dataset_version',''))
              AND NOT EXISTS (SELECT 1 FROM synthetic_evidence_embeddings v
                WHERE v.evidence_id=e.id AND v.model=:model AND v.content_hash=e.content_hash)
            ORDER BY e.id LIMIT 1000
        """), {"model": model.embedding_model})).mappings().all()
    accepted=[]
    for item in pending:
        row = (item["provenance"] or {}).get("record")
        if not isinstance(row, dict) or row.get("data_origin") != "SYNTHETIC_DEMO":
            continue
        if row.get("grievance_id") != item["source_reference"] or row.get("sensitive") != "FALSE" or row.get("identity_hiding") != "FALSE":
            continue
        if sha256(json.dumps(row, sort_keys=True).encode()).hexdigest() != item["content_hash"]:
            continue
        description = row.get("complaint_text")
        if not isinstance(description, str) or not description.strip():
            continue
        accepted.append((item,description))
        if len(accepted)>=limit:break
    if not accepted:return 0
    vectors=await asyncio.to_thread(model.embed_many,[description for _,description in accepted])
    batch=[dict(id=str(row["id"]), digest=row["content_hash"], embedding=str(vector))
           for (row,_),vector in zip(accepted,vectors,strict=True)]
    async with factory() as db, db.begin():
        inserted = await db.execute(text("""
                INSERT INTO synthetic_evidence_embeddings(evidence_id,model,content_hash,embedding)
                SELECT e.id,:model,e.content_hash,CAST(b.embedding AS vector)
                FROM evidence_records e
                JOIN jsonb_to_recordset(CAST(:batch AS jsonb))
                  AS b(id uuid, digest text, embedding text) ON e.id=b.id
                WHERE e.content_hash=b.digest AND source_type='SYNTHETIC_DEMO'
                  AND subject_type='synthetic_history'
                  AND provenance->'record'->>'sensitive'='FALSE'
                  AND provenance->'record'->>'identity_hiding'='FALSE'
                AND EXISTS (SELECT 1 FROM grievance_categories c WHERE c.source_category_id=e.provenance->'record'->>'category_id'
                    AND NOT c.sensitive AND NOT c.identity_hiding
                    AND c.policy_metadata->'record'->>'sensitive'='FALSE' AND c.policy_metadata->'record'->>'identity_hiding'='FALSE'
                    AND coalesce(c.policy_metadata->>'dataset_version','')=coalesce(e.provenance->>'dataset_version',''))
                ON CONFLICT(evidence_id,model) DO UPDATE
                SET content_hash=excluded.content_hash, embedding=excluded.embedding
                WHERE synthetic_evidence_embeddings.content_hash<>excluded.content_hash
                RETURNING evidence_id
            """), {"batch":json.dumps(batch),"model":model.embedding_model})
        return len(inserted.all())
