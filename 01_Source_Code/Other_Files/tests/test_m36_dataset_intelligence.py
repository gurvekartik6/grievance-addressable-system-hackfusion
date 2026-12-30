from backend.app.agents.hybrid_retrieval import hybrid_rank
from backend.app.agents.locality_catalog import match_locality,jurisdiction_report
from backend.app.services.demo_account_specs import account_specs
import pytest

def test_dynamic_provisioning_preserves_legacy_names():
    assert len(list(account_specs()))==424
    assert list(account_specs(['D002']))[0][0]=='waterdept@jansahayak.example'
    specs=list(account_specs(['NEW-REGION','जिल्हा'],legacy_names=False))
    assert len(specs)==46
    assert len({x[0] for x in specs})==46
    assert {x[2] for x in specs if x[2]}=={'NEW-REGION','जिल्हा'}
    with pytest.raises(ValueError):list(account_specs(['A','A']))

def test_hybrid_ranking_and_hash_conflict():
    h='a'*64
    lexical=[{'source_id':'a','score':.8,'content_hash':h},{'source_id':'b','score':.7,'content_hash':h}]
    semantic=[{'source_reference':'b','similarity':.9,'content_hash':h},{'source_reference':'c','similarity':.8,'content_hash':h}]
    result=hybrid_rank(lexical,semantic)
    assert [r['source_reference'] for r in result]==['b','a','c']
    assert result[0]['lexical_rank']==2 and result[0]['semantic_rank']==1
    assert hybrid_rank(lexical,[])[0]['source_reference']=='a'
    with pytest.raises(ValueError):hybrid_rank(lexical,[{'source_reference':'a','content_hash':'b'*64}])

def test_geography_uses_source_not_fixed_talukas():
    rows=[{'broad_location_locality':'New Ward','broad_location_taluka':'North'},
          {'broad_location_locality':'Shared','broad_location_taluka':'North'},
          {'broad_location_locality':'Shared','broad_location_taluka':'South'}]
    assert match_locality(' NEW   Ward ',rows)['taluka']=='North'
    assert match_locality('Shared',rows)['status']=='ambiguous'
    assert match_locality('Unknown',rows)['status']=='not_matched'
    report=jurisdiction_report([{'department_id':'X','jurisdiction_mapping':'Areas: North; South'}],rows)
    assert report['talukas']==2 and report['ambiguous_locality_names']==1
    assert report['departments'][0]['status']=='matched'
