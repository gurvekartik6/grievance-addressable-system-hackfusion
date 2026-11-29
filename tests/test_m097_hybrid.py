from types import SimpleNamespace
import pytest
from backend.app.agents.orchestration import fuse_refs

def ref(key, digest='hash'):
    return {'source_reference':key,'content_hash':digest}

def lexical(key, digest='hash'):
    return SimpleNamespace(source_id=key,content_hash=digest)

def test_hybrid_excludes_self_and_rewards_agreement():
    result=fuse_refs([ref('self'),ref('a'),ref('b')],[lexical('b'),lexical('c')],'self')
    assert [r['source_reference'] for r in result]==['b','a','c']
    assert len({r['source_reference'] for r in result})==3

def test_hybrid_rejects_conflicting_hashes():
    with pytest.raises(ValueError):
        fuse_refs([ref('a')],[lexical('a','different')],'self')

def test_hybrid_empty_and_bounds():
    assert fuse_refs([],[],'self')==[]
    with pytest.raises(ValueError):
        fuse_refs([],[],'self',limit=0)
