import pytest

def test_reference_graph_interrupt_and_resume():
    pytest.importorskip('langgraph')
    from langgraph.checkpoint.memory import MemorySaver
    from langgraph.types import Command
    from backend.app.agents.workflow import build_reference_graph
    graph=build_reference_graph(MemorySaver())
    config={'configurable':{'thread_id':'synthetic-m097'}}
    result=graph.invoke({'case_id':'synthetic-reference','version':1},config)
    assert result['__interrupt__'][0].value=={'case_id':'synthetic-reference','version':1}
    assert set(graph.get_state(config).values)=={'case_id','version'}
    result=graph.invoke(Command(resume={'approved':True}),config)
    assert result['outcome']=='manual_reconciliation_required'
