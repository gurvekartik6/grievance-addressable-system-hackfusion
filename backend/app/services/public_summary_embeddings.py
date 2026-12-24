"""Local multilingual embeddings for approved public summaries."""
import asyncio
from functools import lru_cache
import os
MODEL_NAME = os.getenv('JANSAHAYAK_EMBEDDING_MODEL', 'sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2')
@lru_cache(maxsize=1)
def _model():
    from sentence_transformers import SentenceTransformer
    return SentenceTransformer(MODEL_NAME, device='cpu')
def _encode(value):
    return [float(x) for x in _model().encode([value], normalize_embeddings=True, convert_to_numpy=True)[0]]
async def embed_public_text(value):
    if not value or not value.strip(): raise ValueError('Text is required')
    return await asyncio.to_thread(_encode, value.strip())
