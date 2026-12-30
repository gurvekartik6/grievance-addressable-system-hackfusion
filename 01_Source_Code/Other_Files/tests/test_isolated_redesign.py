from types import SimpleNamespace as NS
from backend.app.services.demo_identity import account_specs,password_hash,matches
from backend.app.agents.local_intelligence import policy_signal,similarity
from backend.app.agents.active_history import duration_from_rows
from scripts.data_validation.loader import load_all_datasets
def test_mock_account_structure():
    rows=list(account_specs())
    assert len(rows)==424 and len({r[0] for r in rows})==424
    for code in {r[2] for r in rows if r[2]}:
        assert sum(r[2]==code and r[3]=='officer' for r in rows)==20
    assert all(r[0].endswith('@jansahayak.example') for r in rows)
def test_password_hash():
    digest=password_hash('sample-only-password')
    assert matches('sample-only-password',digest) and not matches('wrong',digest)
def test_protected_policy():
    c=NS(sensitive=False,identity_hiding=False,source_category_id='C004',auto_resolution_allowed=True)
    row={'subcategory':'Irregular water supply','sensitive':'FALSE','identity_hiding':'FALSE','auto_resolution_allowed':'TRUE'}
    assert policy_signal('no water',c,row)['automatic_routing_candidate']
    assert not policy_signal('no water',c,None)['automatic_routing_candidate']
    c.sensitive=True
    assert not policy_signal('no water',c,row)['automatic_routing_candidate']
    assert not policy_signal('no water',c,row)['auto_close_allowed']
def test_local_matching_and_history():
    assert similarity('no water supply','no water supply')>.99
    assert similarity('road damage','water supply')==0
    rows=[r for r in load_all_datasets()['mock_grievance_history.csv'] if r['category_id']=='C004' and r['sensitive']==r['identity_hiding']=='FALSE' and r['data_origin']=='SYNTHETIC_DEMO']
    days,n=duration_from_rows(rows)
    assert n>=0 and (days is None or days>=0)
