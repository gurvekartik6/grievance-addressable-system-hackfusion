from backend.app.agents.incident_matching import lexical_scores
from backend.app.agents.local_vector_index import model_identity
from backend.app.agents.local_intelligence import policy_signal
from types import SimpleNamespace as NS

def test_model_identity_changes_with_artifacts(tmp_path):
    file=tmp_path/'config.json'
    file.write_text('{"revision":1}')
    first=model_identity(str(tmp_path))
    assert first.startswith('local:') and len(first)==70
    model_identity.cache_clear()
    file.write_text('{"revision":2}')
    assert model_identity(str(tmp_path))!=first

def test_lexical_grouping():
    assert lexical_scores('no water',['no water','damaged road'])==[1.0,0.0]

def test_critical_master_blocks_automatic_routing():
    c=NS(source_category_id='C004',sensitive=False,identity_hiding=False,auto_resolution_allowed=True,policy_metadata={'record':{'default_priority':'CRITICAL'}})
    row={'sensitive':'FALSE','identity_hiding':'FALSE','auto_resolution_allowed':'TRUE'}
    assert not policy_signal('no water',c,row)['automatic_routing_candidate']
    c.policy_metadata={'record':{'default_priority':'MEDIUM'}}
    assert not policy_signal('urgent no water',c,row)['automatic_routing_candidate']
