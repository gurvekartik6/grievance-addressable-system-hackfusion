"""Bounded recommendation graph. Human outcomes are never accepted as execution authorization."""
from dataclasses import asdict
from typing import TypedDict, NotRequired
from backend.app.agents.retrieval import retrieve
from scripts.data_validation.validate import validate

class State(TypedDict):
    category_id: str
    description: str
    locality: str
    identity_hidden: bool
    sensitive: bool
    policy_rules: dict
    evidence: NotRequired[list[dict]]
    outcome: NotRequired[str]
    warning: NotRequired[str]

def nodes(datasets):
    if validate(datasets):
        raise ValueError('Invalid source datasets')
    categories = {r['category_id']: r for r in datasets['grievance_category_master.csv']}
    def assess(s: State):
        c = categories.get(s['category_id'])
        if not c or not s['description'].strip() or not s['locality'].strip():
            return {'outcome':'clarification_required', 'evidence':[]}
        if s['policy_rules'] != {'schema_version':1,'require_human_review':True}:
            return {'outcome':'policy_blocked', 'evidence':[]}
        if s['sensitive'] or s['identity_hidden'] or c['sensitive']=='TRUE' or c['identity_hiding']=='TRUE':
            return {'outcome':'human_review_required', 'evidence':[], 'warning':'Protected case; retrieval suppressed'}
        evidence = retrieve(s['description'], datasets['mock_grievance_history.csv'], s['category_id'])
        return {'outcome':'human_review_required','evidence':[asdict(e) for e in evidence], 'warning':'Synthetic historical evidence only; not proof of current conditions' if evidence else 'Insufficient data'}
    return assess

def preview(state: State, datasets):
    return {**nodes(datasets)(state)}

def build_graph(datasets, checkpointer):
    if checkpointer is None:
        raise ValueError('Explicit checkpointer required')
    from langgraph.graph import StateGraph, START, END
    from langgraph.types import interrupt
    def review(s: State):
        interrupt({'outcome':s['outcome'], 'evidence':s.get('evidence',[])})
        return {'outcome':'manual_reconciliation_required'}
    graph = StateGraph(State)
    graph.add_node('assess', nodes(datasets))
    graph.add_node('review', review)
    graph.add_edge(START,'assess')
    graph.add_conditional_edges('assess', lambda s: 'review' if s['outcome']=='human_review_required' else 'end', {'review':'review','end':END})
    graph.add_edge('review',END)
    return graph.compile(checkpointer=checkpointer)


def build_reference_graph(checkpointer):
    """Checkpoint only opaque case reference and version; no complaint data or resume API."""
    if checkpointer is None: raise ValueError('Explicit checkpointer required')
    from langgraph.graph import StateGraph, START, END
    from langgraph.types import interrupt
    class ReferenceState(TypedDict):
        case_id: str
        version: int
        outcome: NotRequired[str]
    def pause(s):
        interrupt({'case_id':s['case_id'],'version':s['version']})
        return {'outcome':'manual_reconciliation_required'}
    graph=StateGraph(ReferenceState)
    graph.add_node('review',pause); graph.add_edge(START,'review'); graph.add_edge('review',END)
    return graph.compile(checkpointer=checkpointer)
