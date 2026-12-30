"""Local multilingual embeddings for approved public summaries."""
import asyncio
from functools import lru_cache
import os
MODEL_NAME = os.getenv('JANSAHAYAK_EMBEDDING_MODEL', 'sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2')
@lru_cache(maxsize=1)
def _model():
    from sentence_transformers import SentenceTransformer
    return SentenceTransformer(MODEL_NAME, device='cpu')
def _encode_many(values):
    vectors = _model().encode(values, normalize_embeddings=True, convert_to_numpy=True)
    return [[float(value) for value in vector] for vector in vectors]
async def embed_public_texts(values):
    cleaned = [value.strip() for value in values if isinstance(value, str) and value.strip()]
    if len(cleaned) != len(values) or not cleaned:
        raise ValueError('Non-empty text values are required')
    return await asyncio.to_thread(_encode_many, cleaned)
async def embed_public_text(value):
    if not value or not value.strip():
        raise ValueError('Text is required')
    return (await embed_public_texts([value.strip()]))[0]
