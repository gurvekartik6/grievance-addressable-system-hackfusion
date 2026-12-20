"""Private multilingual category retrieval using an operator-installed model."""

from functools import lru_cache
import hmac
import json
import secrets
from time import monotonic
from threading import Lock
from backend.app.agents.local_intelligence import embedding_model

_gate = Lock()
_secret = secrets.token_bytes(32)
_recent = {}


def _cache_key(owner, path, description, catalog):
    material = json.dumps([str(owner), str(path), description, catalog], ensure_ascii=False)
    return hmac.digest(_secret, material.encode(), "sha256")


@lru_cache(maxsize=2)
def catalog_vectors(path, catalog):
    model = embedding_model(path)
    return model.encode(
        [f"{name} — {department}" for _, name, department in catalog], normalize_embeddings=True
    )


def rank_categories(path, description, catalog, owner=None):
    if not catalog or not _gate.acquire(blocking=False):
        return []
    try:
        catalog = tuple(catalog)
        # The current authorized catalog is part of the key. Never retain input text or vectors.
        key = _cache_key(owner, path, description, catalog) if owner is not None else None
        if key is not None:
            now = monotonic()
            for old in list(_recent):
                if _recent[old][0] <= now:
                    del _recent[old]
            if key in _recent:
                return list(_recent[key][1])
        model = embedding_model(path)
        vectors = catalog_vectors(path, catalog)
        query = model.encode([description], normalize_embeddings=True)[0]
        scores = vectors @ query
        order = sorted(range(len(catalog)), key=lambda i: float(scores[i]), reverse=True)
        result = [catalog[i][0] for i in order[:3] if float(scores[i]) >= 0.45]
        if key is not None:
            if len(_recent) >= 128:
                del _recent[next(iter(_recent))]
            _recent[key] = (monotonic() + 60, tuple(result))
        return result
    finally:
        _gate.release()
