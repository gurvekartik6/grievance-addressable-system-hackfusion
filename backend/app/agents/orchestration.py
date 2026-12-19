"""Read-only proposals. Live complaint text never leaves the application."""
from datetime import datetime, timezone
from hashlib import sha256
import json
from fastapi import HTTPException
from sqlalchemy import select
from backend.app.models.registry import Grievance, GrievanceCategory, GrievanceDepartment, WorkflowExecution, WorkflowStep, AgentRun, AgentToolCall
from backend.app.services.governance import active_policy
from backend.app.domain.policy import evaluate
from backend.app.agents.retrieval import retrieve
from backend.app.agents.vector_search import search
from backend.app.agents.tracing import trace_step
from backend.app.services.worker_isolation import case_filter
from backend.app.agents.assistance import protected_description


def risk(due, now):
    if due is None or due.tzinfo is None:
        return 'unknown'
    seconds = (due-now).total_seconds()
    return 'overdue' if seconds <= 0 else 'due_soon' if seconds <= 86400 else 'within_sla'


def verify_refs(refs, rows, category):
    allowed = {r['grievance_id']: sha256(json.dumps(r,sort_keys=True).encode()).hexdigest() for r in rows if r['category_id']==category and r['data_origin']=='SYNTHETIC_DEMO' and r['sensitive']==r['identity_hiding']=='FALSE'}
    return [r for r in refs if isinstance(r,dict) and isinstance(r.get('source_reference'),str) and r['source_reference'] in allowed and allowed[r['source_reference']]==r.get('content_hash')]


def workflow_metadata(saved, steps):
    """Project recorded metadata, excluding raw inputs, outputs and errors."""
    if saved is None:
        return None
    return {'type':saved.workflow_type,'status':saved.status,'error_code':getattr(saved,'last_error_code',None),'started_at':saved.started_at,
            'completed_at':saved.completed_at,'steps':[
                {'key':step.step_key,'type':step.step_type,'status':step.status,
                 'attempts':step.attempt_count,'started_at':step.started_at,'completed_at':step.completed_at}
                for step in steps]}


def decision_receipt(saved, protected):
    """Allowlisted citizen projection; never expose checkpoint text, IDs or traces."""
    if protected or saved is None:
        return None
    checkpoint = saved.checkpoint or {}
    outcome = checkpoint.get('outcome')
    simulated = outcome == 'routine_simulated_resolved'
    if outcome not in ('human_review_required', 'clarification_required', 'manual_review_required', 'routine_simulated_resolved'):
        return None
    if simulated and (saved.status != 'completed' or checkpoint.get('execution_authorized') is not True or (checkpoint.get('routine_resolution') or {}).get('status') != 'simulated_completed' or (checkpoint.get('routine_resolution') or {}).get('external_execution') is not False):
        return None
    version = checkpoint.get('policy_version')
    if type(version) is not int or version < 1:
        version = None
    return {
        'outcome': outcome,
        'policy_version': version,
        'execution_authorized': simulated,
        'completed_at': saved.completed_at,
        'status': saved.status if saved.status in ('completed', 'failed', 'running') else 'unknown',
        'evidence_status': 'simulated_tool_receipt' if simulated else 'historical_only',
    }


async def preview_case(db, actor, case_id, datasets):
    g = await db.scalar(select(Grievance).where(Grievance.id==case_id,case_filter()))
    if actor.user_id is None: raise HTTPException(403,'Review permission required')
    if g is None: raise HTTPException(404,'Case unavailable')
    c = await db.get(GrievanceCategory,g.category_id)
    if c is None or c.responsible_department_id is None: raise HTTPException(404,'Case unavailable')
    dept = c.responsible_department_id
    if not actor.allows('review:decide',dept) or not await db.scalar(select(GrievanceDepartment.id).where(GrievanceDepartment.grievance_id==g.id,GrievanceDepartment.department_id==dept,GrievanceDepartment.involvement_type=='primary')): raise HTTPException(404,'Case unavailable')
    metadata = c.policy_metadata if isinstance(c.policy_metadata, dict) else {}
    record = metadata.get('record')
    record = record if isinstance(record, dict) else {}
    master_veto = bool(c.source_category_id and (
        record.get('sensitive') != 'FALSE' or record.get('identity_hiding') != 'FALSE'))
    protected = bool(master_veto or g.is_sensitive or g.identity_hidden or c.sensitive
                     or c.identity_hiding or protected_description(g.description))
    if protected and not actor.allows('review:sensitive',dept): raise HTTPException(404,'Case unavailable')
    p = await active_policy(db,c.id)
    try: decision = evaluate(p.rules,g,c)
    except ValueError: raise HTTPException(409,'Unsupported policy') from None
    from backend.app.agents.active_history import history_rows
    rows = [] if protected or not c.source_category_id else await history_rows(db,c.source_category_id)
    refs = [] if protected else retrieve(g.description,rows,c.source_category_id)
    saved=await db.scalar(current_intake_query(g).order_by(WorkflowExecution.created_at.desc(),WorkflowExecution.id.desc()).limit(1))
    steps=[] if saved is None or protected else (await db.scalars(select(WorkflowStep).where(WorkflowStep.workflow_execution_id==saved.id).order_by(WorkflowStep.started_at,WorkflowStep.id).limit(50))).all()
    execution=workflow_metadata(saved,steps) if not protected else None
    tools=[]
    if saved and not protected:
        recorded=(await db.execute(select(AgentToolCall.tool_name,AgentToolCall.status,AgentToolCall.duration_ms).join(AgentRun,AgentRun.id==AgentToolCall.agent_run_id).where(AgentRun.workflow_execution_id==saved.id).order_by(AgentToolCall.created_at.desc()).limit(30))).all()
        allowed={'assign_officer','dispatch_inspection','predictive_sla','incident_grouping','isolated_mock_fulfillment'}
        tools=[{'name':name,'status':status,'duration_ms':duration} for name,status,duration in recorded if name in allowed and status in ('completed','failed')]
    reviews = []
    if not protected:
        from backend.app.models.registry import HumanReview
        from backend.app.services.field_access import field_only
        if not field_only(actor):
            notes = (await db.scalars(select(HumanReview).where(
                HumanReview.subject_type=='grievance', HumanReview.subject_id==g.id,
                HumanReview.review_type=='assignment', HumanReview.status=='completed'
            ).order_by(HumanReview.reviewed_at.desc()).limit(5))).all()
            for note in notes:
                snapshot = note.evidence_snapshot or {}
                if snapshot.get('department_id') != str(dept):
                    continue
                summary = snapshot.get('decision_reason_summary')
                if isinstance(summary, str) and summary.strip():
                    reviews.append({'at':note.reviewed_at, 'note':summary[:1000]})
    analysis=None
    if saved and not protected and saved.checkpoint:
        analysis={k:saved.checkpoint.get(k) for k in ('outcome','evidence','warning','execution_authorized','policy_version','version','checkpoint_mode','checkpoint_error_code','trace_reference','policy_signal','semantic_evidence','semantic_evidence_status','hybrid_evidence','retrieval_mode','population_advisory','sentiment','routine_resolution','routine_resolution_status','incident_analysis_status')}
    # Resolve text from the current, verified snapshot, never a prior checkpoint.
    source_rows = {row['grievance_id']: row for row in rows}
    # Revalidate persisted evidence against the current master and content hashes.
    if analysis:
        analysis.pop('evidence', None)
        for key in ('semantic_evidence','hybrid_evidence'):
            records=analysis.get(key)
            verified=verify_refs(records,rows,c.source_category_id) if isinstance(records,list) else []
            analysis[key] = [
                {**{k:ref[k] for k in ('source_reference','content_hash','similarity','semantic_rank',
                    'lexical_rank','fusion_score','semantic_score','lexical_score','basis') if k in ref},
                 'historical_resolution': source_rows[ref['source_reference']].get('resolution_text') or None,
                 'historical_status': source_rows[ref['source_reference']].get('status')}
                for ref in verified
            ]
        if analysis.get('retrieval_mode') in ('hybrid','semantic_only') and not analysis.get('semantic_evidence'):
            analysis['retrieval_mode']='lexical_fallback'
    return {'case_summary':{'reference':g.public_reference,'description':g.description,'category':c.name,'locality':g.locality_code,'language':g.language,'status':g.status},'review_notes':reviews,'workflow_analysis':analysis,'workflow_execution':execution,'tool_executions':tools,'protected':protected,'case_id':str(g.id),'version':g.version,'policy_id':str(p.id),'policy_version':p.version,'policy_gate':{
        'review_required':decision['outcome']=='human_review_required',
        'master_allows_routine':bool(c.auto_resolution_allowed and not protected and record.get('auto_resolution_allowed')=='TRUE'),
        'minimum_confidence':p.rules.get('minimum_confidence') if not protected else None,
        'isolated_only':True},'outcome':decision['outcome'],'sla':risk(g.due_at,datetime.now(timezone.utc)),'missing_fields':[k for k,v in [('description',g.description),('locality',g.locality_code)] if not v or not v.strip()],'evidence':[{'source_reference':r.source_id,'content_hash':r.content_hash,'lexical_score':r.score,'historical_resolution':source_rows[r.source_id].get('resolution_text') or None,'historical_status':source_rows[r.source_id].get('status')} for r in refs],'duplicate_candidates':[r.source_id for r in refs if r.score>=.5],'verification':'historical references only; current conditions unverified'}


# Provisional synthetic candidate threshold; not a confirmed duplicate decision.
SEMANTIC_DUPLICATE_THRESHOLD = 0.98


async def semantic_demo(db, gemini, source_id, datasets):
    rows=datasets['mock_grievance_history.csv']
    row=next((r for r in rows if r['grievance_id']==source_id),None)
    if not row or row['data_origin']!='SYNTHETIC_DEMO' or row['sensitive']!='FALSE' or row['identity_hiding']!='FALSE': raise ValueError('Source unavailable')
    import asyncio
    from backend.app.agents.gemini import GeminiFailure
    from sqlalchemy import text
    count=await db.scalar(text('SELECT count(*) FROM synthetic_evidence_embeddings WHERE model=:model AND vector_dims(embedding)=768'),{'model':gemini.embedding_model})
    if not count: raise GeminiFailure('embedding_index_missing')
    try:
        vector=await asyncio.to_thread(gemini.embed,row['complaint_text'])
    except ValueError:
        raise GeminiFailure('embedding_mismatch') from None
    with trace_step("retrieval"):
        try:
            raw = await search(db,vector,row['category_id'],gemini.embedding_model,limit=6)
        except Exception:
            raise GeminiFailure('retrieval_unavailable') from None
    with trace_step("verification"):
        refs=[r for r in verify_refs(raw,rows,row['category_id']) if r['source_reference']!=source_id]
    lexical = retrieve(row['complaint_text'], rows, row['category_id'], limit=10)
    hybrid = fuse_refs(refs, lexical, source_id)
    return {'hybrid_evidence':hybrid,'evidence':refs,'duplicate_candidates':[r['source_reference'] for r in refs if r['source_reference']!=source_id and r['similarity']>=SEMANTIC_DUPLICATE_THRESHOLD],'verification':'synthetic historical references only'}


def fuse_refs(semantic, lexical, source_id, limit=5):
    """Reciprocal rank fusion of verified references; exclude the query itself."""
    if not 1 <= limit <= 10:
        raise ValueError('Invalid retrieval limit')
    merged = {}
    for ranking in (semantic, [{'source_reference':r.source_id,'content_hash':r.content_hash} for r in lexical]):
        seen = set()
        for rank, ref in enumerate(ranking, 1):
            key = ref['source_reference']
            if key == source_id or key in seen:
                continue
            seen.add(key)
            entry = merged.setdefault(key, {'source_reference':key,'content_hash':ref['content_hash'],'fusion_score':0.0})
            if entry['content_hash'] != ref['content_hash']:
                raise ValueError('Conflicting evidence hashes')
            entry['fusion_score'] += 1 / (60 + rank)
    return sorted(merged.values(), key=lambda r:(-r['fusion_score'],r['source_reference']))[:limit]


def current_intake_query(g):
    """Historical decisions remain retained but are not current after a routing correction."""
    query=select(WorkflowExecution).where(WorkflowExecution.subject_id==g.id,WorkflowExecution.subject_type=='grievance',WorkflowExecution.workflow_type=='intake_advisory')
    extra=g.extra_data if isinstance(g.extra_data,dict) else {}
    if extra.get('jurisdiction_transferred'):
        try:
            stamp=datetime.fromisoformat(extra['jurisdiction_transfer_at'])
            if stamp.tzinfo is None:raise ValueError()
        except (KeyError,ValueError,TypeError):
            return query.where(False)
        query=query.where(WorkflowExecution.started_at>=stamp)
    return query
