import pytest
from backend.app.agents.workflow import preview, build_graph
from scripts.data_validation.loader import load_all_datasets

@pytest.fixture(scope='module')
def data(): return load_all_datasets()

def state():
    return dict(category_id='C021', description='The bus shelter near Bhokar Town has a damaged roof and no seating.', locality='Bhokar', sensitive=False, identity_hidden=False, policy_rules={'schema_version':1,'require_human_review':True})

def test_retrieval(data):
    r=preview(state(),data)
    assert r['outcome']=='human_review_required'
    assert r['evidence'][0]['source_id']=='GRV-00001'
    assert all(e['source']=='SYNTHETIC_DEMO' for e in r['evidence'])

@pytest.mark.parametrize('change,outcome', [({'sensitive':True},'human_review_required'),({'identity_hidden':True},'human_review_required'),({'policy_rules':{}},'policy_blocked'),({'locality':''},'clarification_required')])
def test_gates(data,change,outcome):
    r=preview({**state(),**change},data)
    assert r['outcome']==outcome and not r['evidence']

def test_graph(data):
    pytest.importorskip('langgraph')
    from langgraph.checkpoint.memory import MemorySaver
    from langgraph.types import Command
    g=build_graph(data,MemorySaver()); config={'configurable':{'thread_id':'synthetic-test'}}
    result=g.invoke(state(),config)
    assert result['__interrupt__']
    assert g.invoke(Command(resume='approved'),config)['outcome']=='manual_reconciliation_required'
