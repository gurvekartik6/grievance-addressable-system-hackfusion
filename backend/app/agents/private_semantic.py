"""Private multilingual category retrieval using an operator-installed model."""
from functools import lru_cache
from threading import Lock
from backend.app.agents.local_intelligence import embedding_model

_gate=Lock()

@lru_cache(maxsize=2)
def catalog_vectors(path, catalog):
    model=embedding_model(path)
    return model.encode([f'{name} — {department}' for _,name,department in catalog],normalize_embeddings=True)

def rank_categories(path, description, catalog):
    if not catalog or not _gate.acquire(blocking=False):
        return []
    try:
        catalog=tuple(catalog)
        model=embedding_model(path)
        vectors=catalog_vectors(path,catalog)
        query=model.encode([description],normalize_embeddings=True)[0]
        scores=vectors @ query
        order=sorted(range(len(catalog)),key=lambda i:float(scores[i]),reverse=True)
        return [catalog[i][0] for i in order[:3] if float(scores[i])>=0.45]
    finally:
        _gate.release()
