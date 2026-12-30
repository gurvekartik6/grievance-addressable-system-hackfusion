import json
from types import SimpleNamespace
from unittest.mock import AsyncMock
import pytest
from sqlalchemy import select
from sqlalchemy.dialects import postgresql
from backend.app.services import community_incidents as service


class Result:
    def __init__(self, rows):
        self.rows=rows
    def mappings(self):
        return self
    def all(self):
        return self.rows


class DuplicateDB:
    def __init__(self):
        self.rows=[{
            'grievance_id':'case-1','public_id':'public-1','category':'Water Supply',
            'locality':'Ward 3','approved_summary':'A public water pipeline leak was reported.',
            'summary_embedding':None,'embedding_model':None,
        }]
    async def execute(self, query, params=None):
        statement=str(query)
        if 'SELECT grievance_id' in statement:
            return Result([dict(row) for row in self.rows])
        if 'UPDATE public_grievance_search_documents' in statement:
            for row in self.rows:
                if row['grievance_id']==params['gid'] and row['public_id']==params['pid']:
                    row['summary_embedding']=json.loads(params['embedding'])
                    row['embedding_model']=params['model']
            return Result([])
        raise AssertionError('Unexpected SQL in duplicate-search test: '+statement[:100])


@pytest.mark.asyncio
async def test_possible_duplicates_can_be_repeated_and_backfill_embeddings_once(monkeypatch):
    monkeypatch.setattr(service,'citizen',lambda actor:None)
    monkeypatch.setattr(service,'active_citizen',AsyncMock(return_value=True))
    query_calls=[]
    document_calls=[]
    async def query_embedding(value):
        query_calls.append(value)
        return [1.0,0.0]
    async def document_embeddings(values):
        document_calls.append(list(values))
        return [[1.0,0.0] for _ in values]
    monkeypatch.setattr(service,'embed_public_text',query_embedding)
    monkeypatch.setattr(service,'embed_public_texts',document_embeddings)
    db=DuplicateDB()
    actor=SimpleNamespace(user_id='citizen-1')
    first=await service.possible_duplicates(db,actor,'Water pipeline leaking','Ward 3','Water Supply')
    second=await service.possible_duplicates(db,actor,'Water pipeline leaking','Ward 3','Water Supply')
    assert first['semantic_search'] is True and second['semantic_search'] is True
    assert first['matches'][0]['public_id']=='public-1'
    assert second['matches'][0]['public_id']=='public-1'
    assert len(query_calls)==2
    assert len(document_calls)==1
    assert db.rows[0]['embedding_model']==service.MODEL_NAME


@pytest.mark.asyncio
async def test_possible_duplicates_falls_back_to_approved_summary_lexical_match(monkeypatch):
    monkeypatch.setattr(service,'citizen',lambda actor:None)
    monkeypatch.setattr(service,'active_citizen',AsyncMock(return_value=True))
    async def fail_embedding(value):
        raise RuntimeError('model unavailable')
    monkeypatch.setattr(service,'embed_public_text',fail_embedding)
    db=DuplicateDB()
    result=await service.possible_duplicates(db,SimpleNamespace(user_id='citizen-1'),'Water pipeline leak reported','Ward 3','Water Supply')
    assert result['semantic_search'] is False
    assert result['matching_basis']=='lexical_fallback_category_locality'
    assert result['matches'][0]['public_id']=='public-1'
    assert result['matches'][0]['embedding_similarity']==0.0
    assert result['matches'][0]['lexical_similarity']>0.35


def test_radius_filter_builds_parameterized_postgres_distance_query():
    query = service._radius_filter(select(service.Grievance), 19.0760, 72.8777, 5)
    compiled = query.compile(dialect=postgresql.dialect())
    sql = str(compiled)
    assert "location_data" in sql
    assert "location_precision" in sql
    assert "BETWEEN -90 AND 90" in sql
    assert "BETWEEN -180 AND 180" in sql
    assert compiled.params["near_latitude"] == 19.0760
    assert compiled.params["near_longitude"] == 72.8777
    assert compiled.params["radius_km"] == 5


def test_haversine_distance_is_accurate_and_rejects_invalid_coordinates():
    assert service._distance_km(0, 0, 0, 0) == 0
    assert service._distance_km(0, 0, 0, 1) == pytest.approx(111.195, rel=0.002)
    assert service._distance_km(91, 0, 0, 0) is None
    assert service._distance_km(0, 181, 0, 0) is None


def test_hybrid_duplicate_similarity_uses_unicode_token_overlap():
    assert service._lexical_similarity("पानी की पाइपलाइन लीक", "पाइपलाइन में पानी लीक") > 0
    assert service._lexical_similarity("street light broken", "street light broken") == 1
    assert service._lexical_similarity("road damage", "water supply") == 0


@pytest.mark.asyncio
async def test_possible_duplicates_returns_embedding_and_lexical_scores(monkeypatch):
    monkeypatch.setattr(service,'citizen',lambda actor:None)
    monkeypatch.setattr(service,'active_citizen',AsyncMock(return_value=True))
    async def embedding(_value):
        return [1.0,0.0]
    async def embeddings(values):
        return [[1.0,0.0] for _ in values]
    monkeypatch.setattr(service,'embed_public_text',embedding)
    monkeypatch.setattr(service,'embed_public_texts',embeddings)
    db=DuplicateDB()
    result=await service.possible_duplicates(db,SimpleNamespace(user_id='citizen-1'),'A public water pipeline leak was reported','Ward 3','Water Supply')
    match=result['matches'][0]
    assert result['matching_basis']=='multilingual_embedding_plus_lexical_category_locality'
    assert match['embedding_similarity']==1.0
    assert match['lexical_similarity']==1.0
    assert match['similarity']==1.0
