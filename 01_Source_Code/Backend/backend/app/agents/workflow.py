"""Bounded recommendation graph. Human outcomes are never accepted as execution authorization."""
from dataclasses import asdict
from typing import TypedDict, NotRequired
from backend.app.agents.retrieval import retrieve
from backend.app.domain.policy import supported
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
        if not supported(s['policy_rules']):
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


def build_intake_graph(datasets,checkpointer=None,local_context=None, *, active_snapshot=False):
    """Policy-gated conditional advisory. Atomic outbox replay is the durable recovery boundary."""
    from datetime import datetime, timezone
    from backend.app.agents.tracing import trace_step
    from langgraph.graph import StateGraph, START, END
    from backend.app.agents.orchestration import risk
    if not active_snapshot and validate(datasets):
        raise ValueError('Invalid source datasets')
    categories={r['category_id']:r for r in datasets['grievance_category_master.csv']}
    rows=datasets['mock_grievance_history.csv']
    class IntakeState(State, total=False):
        due_at: str
        protected: bool
        missing_fields: list[str]
        sla: str
        stages: list[dict]
        verified_count: int
        retrieval_attempt: int
        retrieval_tool: str
        retrieval_reason: str

    def stage(name, action):
        def execute(s):
            started=datetime.now(timezone.utc).isoformat()
            explanations={
                'classification':'Check category master and required intake fields.',
                'policy':'Evaluate supported policy and whether clarification is required.',
                'retrieval':'Retrieve synthetic history only when policy and privacy permit.',
                'verification':'Verify evidence category, origin and content hashes.',
                'risk':'Assess SLA against recorded due date.',
                'recommendation':'Produce advisory warning without authorizing execution.',
            }
            decision={}
            with trace_step(name,decision=decision,model='langgraph-rule-based',provider='local',rationale=explanations[name]):
                result=action({**(local_context or {}),**s})
                decision.update(result)
            return {**result,'stages':[*s.get('stages',[]),{'key':name,'started_at':started,'completed_at':datetime.now(timezone.utc).isoformat(),'status':'completed',**({'tool':result['retrieval_tool'],'attempt':result['retrieval_attempt'],'reason':result['retrieval_reason']} if name=='retrieval' and 'retrieval_tool' in result else {})}]}
        return execute

    def classify(s):
        category=categories.get(s['category_id'])
        missing=[k for k in ('description','locality') if not s[k].strip()]
        if not category: missing.append('category')
        return {'missing_fields':missing,'protected':bool(s['sensitive'] or s['identity_hidden'] or (category and (category['sensitive']=='TRUE' or category['identity_hiding']=='TRUE')))}

    def policy(s):
        if not supported(s['policy_rules']):
            return {'outcome':'policy_blocked','evidence':[],'verified_count':0,'retrieval_attempt':0}
        return {'outcome':'clarification_required' if s['missing_fields'] else 'human_review_required','evidence':[],'verified_count':0,'retrieval_attempt':0}

    def fallback_retrieve(query, rows, category):
        from backend.app.agents.retrieval import Evidence, tokens
        from hashlib import sha256
        import json
        def grams(value):
            return {word[i:i+3] for word in tokens(value) for i in range(max(1,len(word)-2))}
        q=grams(query)
        results=[]
        for row in rows:
            if row.get('category_id')!=category or row.get('data_origin')!='SYNTHETIC_DEMO' or row.get('sensitive')!='FALSE' or row.get('identity_hiding')!='FALSE':
                continue
            t=grams(row.get('complaint_text',''))
            score=len(q & t)/len(q | t) if q | t else 0
            if score>=0.15:
                results.append(Evidence(row['grievance_id'],score,sha256(json.dumps(row,sort_keys=True).encode()).hexdigest()))
        return sorted(results,key=lambda e:(-e.score,e.source_id))[:5]

    retrieval_tools = {
        'lexical_description': retrieve,
        'lexical_character_similarity': fallback_retrieve,
    }

    def retrieval(s):
        if s['protected'] or s['outcome']!='human_review_required':
            return {'evidence':[]}
        attempt=s.get('retrieval_attempt',0)+1
        if attempt>2:
            return {'evidence':[], 'retrieval_attempt':attempt}
        tool='lexical_description' if attempt==1 else 'lexical_character_similarity'
        query=s['description'] if attempt==1 else s['description']+' '+s['locality']
        reason='initial_selection' if attempt==1 else s.get('retrieval_reason','no_evidence')
        try:
            evidence=[asdict(e) for e in retrieval_tools[tool](query,rows,s['category_id'])]
        except (TimeoutError, ConnectionError):
            return {'evidence':[],'retrieval_attempt':attempt,'retrieval_tool':tool,'retrieval_reason':'transient_failure'}
        return {'evidence':evidence,'retrieval_attempt':attempt,'retrieval_tool':tool,'retrieval_reason':reason if attempt==2 or evidence else 'no_evidence'}

    def verification(s):
        from hashlib import sha256
        import json
        allowed={r['grievance_id']:sha256(json.dumps(r,sort_keys=True).encode()).hexdigest() for r in rows if r['category_id']==s['category_id'] and r['data_origin']=='SYNTHETIC_DEMO' and r['sensitive']==r['identity_hiding']=='FALSE'}
        verified=[e for e in s.get('evidence',[]) if e['source_id'] in allowed and allowed[e['source_id']]==e['content_hash']]
        return {'evidence':verified,'verified_count':len(verified), 'retrieval_reason':s.get('retrieval_reason','initial_selection') if verified else 'integrity_rejected'}

    def sla(s):
        due=datetime.fromisoformat(s['due_at']) if s.get('due_at') else None
        return {'sla':risk(due,datetime.now(timezone.utc))}

    def recommend(s):
        return {'warning':'Protected case; retrieval suppressed' if s['protected'] else 'Synthetic historical evidence only; not proof of current conditions' if s.get('evidence') else 'Insufficient data'}

    graph=StateGraph(IntakeState)
    stages=[('classification',classify),('policy',policy),('retrieval',retrieval),('verification',verification),('risk',sla),('recommendation',recommend)]
    for name,action in stages:
        graph.add_node(name,stage(name,action))
    graph.add_edge(START,'classification')
    graph.add_edge('classification','policy')

    def after_policy(s):
        if s['outcome'] != 'human_review_required':
            return 'recommendation'
        if s['protected']:
            return 'risk'
        return 'retrieval'

    def after_retrieval(s):
        if s.get('evidence'):
            return 'verification'
        return 'retrieval' if s.get('retrieval_attempt',0)==1 else 'risk'

    graph.add_conditional_edges('policy',after_policy,{
        'recommendation':'recommendation','risk':'risk','retrieval':'retrieval'})
    graph.add_conditional_edges('retrieval',after_retrieval,{
        'verification':'verification','risk':'risk','retrieval':'retrieval'})
    graph.add_conditional_edges('verification',lambda s: 'retrieval' if not s.get('evidence') and s.get('retrieval_attempt')==1 else 'risk',{'retrieval':'retrieval','risk':'risk'})
    graph.add_edge('risk','recommendation')
    graph.add_edge('recommendation',END)
    return graph.compile(checkpointer=checkpointer)
