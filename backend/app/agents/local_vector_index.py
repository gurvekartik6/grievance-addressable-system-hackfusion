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
    def embed(self,query,task=None):
        # Same symmetric representation for documents and queries.
        vector=[float(v) for v in embedding_model(self.path).encode([query],normalize_embeddings=True)[0]]
        if len(vector)!=768 or not all(math.isfinite(v) for v in vector) or not any(vector):
            raise ValueError('Local model must provide a finite 768-dimensional embedding')
        return vector

async def indexed_evidence(db,description,category,path,limit=5):
    def encode():
        model=LocalEmbedder(path)
        return model.embedding_model,model.embed(description)
    model,vector=await asyncio.to_thread(encode)
    refs=await search(db,vector,category,model,limit=limit)
    from backend.app.agents.orchestration import verify_refs
    from backend.app.agents.active_history import history_rows
    rows=await history_rows(db,category)
    verified=verify_refs(refs,rows,category)
    lookup={row['grievance_id']:row for row in rows}
    return [{'source_reference':r['source_reference'],'similarity':round(float(r['similarity']),4),
             'historical_resolution':lookup[r['source_reference']]['resolution_text'],
             'historical_status':lookup[r['source_reference']]['status'],
             'basis':'local_pgvector_verified','content_hash':r['content_hash']}
            for r in verified]
