"""Offline synthetic-only lexical retrieval; no live citizen data or writes."""
import re
from dataclasses import dataclass
from hashlib import sha256
import json

@dataclass(frozen=True)
class Evidence:
    source_id: str
    score: float
    content_hash: str
    source: str = 'SYNTHETIC_DEMO'

def tokens(text: str) -> set[str]:
    return set(re.findall(r'[^\W_]+', text.casefold()))

def retrieve(query: str, rows: list[dict[str, str]], category: str, limit: int = 5) -> list[Evidence]:
    if not 1 <= limit <= 10:
        raise ValueError('Invalid retrieval limit')
    q = tokens(query)
    results = []
    for row in rows:
        if row.get('data_origin') != 'SYNTHETIC_DEMO' or row.get('category_id') != category:
            continue
        if row.get('sensitive') != 'FALSE' or row.get('identity_hiding') != 'FALSE':
            continue
        t = tokens(row['complaint_text'])
        score = len(q & t) / len(q | t) if q | t else 0
        if score:
            results.append(Evidence(row['grievance_id'], score, sha256(json.dumps(row, sort_keys=True).encode()).hexdigest()))
    return sorted(results, key=lambda r: (-r.score, r.source_id))[:limit]
