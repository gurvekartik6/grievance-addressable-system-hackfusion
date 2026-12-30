"""Process submitted grievances locally through a bounded LangGraph advisory flow."""
import asyncio
import hashlib
import json
from backend.app.core.config import settings
from datetime import datetime, timezone
from uuid import uuid4
from backend.app.models.registry import (GrievanceStatusHistory, AuditLog, WorkflowExecution, WorkflowStep, AIActionLog, AgentRun)
from backend.app.services.governance import context, active_policy
from backend.app.agents.workflow import build_intake_graph
from backend.app.agents.tracing import trace_step
from backend.app.agents.active_history import history_rows
from backend.app.agents.assistance import protected_description

def assess(state,datasets):
    thread=state.get('_checkpoint_thread')
    trace_id=uuid4().hex
    checkpoint_mode='local'
    checkpoint_error_code=None
    trace_summary = {}
    with trace_step('intake_advisory',trace_id,decision=trace_summary) as traced:
        if settings.environment=='production' and settings.durable_intake_checkpoints and thread:
            try:
                from backend.app.agents.durable_intake import resume_intake
                result=resume_intake(datasets,state,thread,active_snapshot=True)
                checkpoint_mode='durable'
            except Exception as exc:
                from psycopg import Error as DatabaseError
                checkpoint_error_code='CHECKPOINT_DATABASE_UNAVAILABLE' if isinstance(exc,(DatabaseError,OSError,TimeoutError)) else 'CHECKPOINT_RESUME_FAILED'
                # If checkpoint storage is temporarily unavailable, retain local human-reviewed intake.
                result=build_intake_graph(datasets,active_snapshot=True).invoke(state)
                checkpoint_mode='local_fallback'
        else:
            result=build_intake_graph(datasets,active_snapshot=True).invoke(state)
        trace_summary.update(outcome=result['outcome'], protected=result.get('protected'),
                             evidence=result.get('evidence', []))
    return {'outcome':result['outcome'],'evidence':result.get('evidence',[]),
            'warning':result.get('warning'),'checkpoint_mode':checkpoint_mode,'checkpoint_error_code':checkpoint_error_code,'trace_reference':trace_id if traced else None,'sla':result.get('sla'),'missing_fields':result.get('missing_fields',[]),'stages':result.get('stages',[]),'execution_authorized':False}

def move(db,g,target,policy):
    old=g.status
    g.status=target
    g.version+=1
    db.add_all([GrievanceStatusHistory(grievance_id=g.id,previous_status=old,new_status=target),
        AuditLog(actor_type='system',action='enrichment.'+target,subject_type='grievance',subject_id=g.id,
            policy_reference=str(policy.id),before_snapshot={'status':old},
            after_snapshot={'status':target,'version':g.version})])

async def enrich(db,event):
    # The outbox transaction and case lock prevent duplicate effects.
    g,c,d=await context(db,event.aggregate_id)
    if g.status not in ('submitted','enrichment_pending'):
        return
    extra=g.extra_data if isinstance(g.extra_data,dict) else {}
    if extra.get('jurisdiction_transferred'):
        if event.event_type!='jurisdiction.transferred' or (event.payload or {}).get('version')!=g.version:return
    p=await active_policy(db,c.id)
    if g.status=='submitted':
        move(db,g,'enrichment_pending',p)
    now=datetime.now(timezone.utc)
    workflow=WorkflowExecution(id=uuid4(),workflow_type='intake_advisory',subject_type='grievance',
        subject_id=g.id,status='running',correlation_id=str(event.id),started_at=now,created_at=now)
    db.add(workflow)
    await db.flush()
    independently_protected=protected_description(g.description)
    state={'category_id':c.source_category_id or '', 'description':g.description,
           'locality':g.locality_code or '', 'sensitive':bool(g.is_sensitive or c.sensitive or independently_protected),
           'identity_hidden':bool(g.identity_hidden or c.identity_hiding or independently_protected),'policy_rules':p.rules,'due_at':g.due_at.isoformat() if g.due_at else ''}
    state['_checkpoint_thread']='intake-v3-'+hashlib.sha256(json.dumps([str(event.id),str(g.id),g.version,str(p.id),p.version,p.rules],sort_keys=True).encode()).hexdigest()
    category={'sensitive':'TRUE','identity_hiding':'TRUE'}
    rows=[]
    try:
        # Bound the database transaction even if advisory/checkpoint IO is slow.
        # The thread only performs advisory work; it cannot commit grievance state.
        record=(c.policy_metadata or {}).get('record') or {}
        if not isinstance(record,dict):record={}
        # Protection flags are enforced from both current database fields and imported policy.
        category={**record,'category_id':c.source_category_id or '',
                  'sensitive':'TRUE' if c.sensitive or record.get('sensitive')!='FALSE' else 'FALSE',
                  'identity_hiding':'TRUE' if c.identity_hiding or record.get('identity_hiding')!='FALSE' else 'FALSE'}
        async with db.begin_nested():
            rows=[] if not c.source_category_id or state['sensitive'] or state['identity_hidden'] or category['sensitive']=='TRUE' or category['identity_hiding']=='TRUE' else await history_rows(db,c.source_category_id)
        datasets={'grievance_category_master.csv':[category],'mock_grievance_history.csv':rows}
        state['_checkpoint_thread']+='-'+hashlib.sha256(json.dumps(datasets,sort_keys=True).encode()).hexdigest()[:24]
        result=await asyncio.wait_for(asyncio.to_thread(assess,state,datasets),timeout=45)
        if result['outcome'] not in ('human_review_required','clarification_required'):
            raise ValueError('Advisory policy blocked')
    except Exception as exc:
        result={'outcome':'manual_review_required','execution_authorized':False,'warning':'Advisory unavailable'}
        workflow.status='failed'
        workflow.last_error_code='ADVISORY_TIMEOUT' if isinstance(exc,TimeoutError) else 'ADVISORY_UNAVAILABLE'
        move(db,g,'enrichment_delayed',p)
    else:
        workflow.status='completed'
        move(db,g,'triage',p)
    protected_case=bool(state['sensitive'] or state['identity_hidden'] or category['sensitive']=='TRUE' or category['identity_hiding']=='TRUE')
    if not protected_case and workflow.status=='completed' and result['outcome']=='human_review_required':
        from backend.app.agents.local_intelligence import policy_signal
        master=category
        result['policy_signal']=policy_signal(g.description,c,master)
        result['semantic_evidence_status']='not_configured'
        result['retrieval_mode']='lexical_fallback'
        if settings.local_embedding_model_path and c.source_category_id and result['policy_signal'].get('protected') is False:
            from backend.app.agents.local_vector_index import indexed_evidence
            try:
                async with db.begin_nested():
                    result['semantic_evidence']=await asyncio.wait_for(indexed_evidence(db,g.description,c.source_category_id,settings.local_embedding_model_path,limit=10,rows=rows),timeout=20)
                result['semantic_evidence_status']='indexed' if result['semantic_evidence'] else 'index_empty'
            except Exception:
                result['semantic_evidence_status']='index_unavailable'
        from backend.app.agents.hybrid_retrieval import hybrid_rank
        if result['policy_signal'].get('protected') is False:
            ranking_summary = {'protected': False, 'outcome': result['outcome'],
                               'policy_signal': result['policy_signal']}
            with trace_step('retrieval',result.get('trace_reference'),decision=ranking_summary):
                try:
                    result['hybrid_evidence']=hybrid_rank(result.get('evidence',[]),result.get('semantic_evidence',[]))
                    if result.get('semantic_evidence'):
                        result['retrieval_mode']='hybrid' if result.get('evidence') else 'semantic_only'
                except ValueError:
                    result['semantic_evidence']=[]
                    result['semantic_evidence_status']='verification_failed'
                    result['hybrid_evidence']=hybrid_rank(result.get('evidence',[]),[])
                ranking_summary['hybrid_evidence'] = result['hybrid_evidence']
        else:
            result['retrieval_mode']='withheld'
            result['semantic_evidence_status']='withheld'
            result['evidence']=[]
        if settings.incident_grouping_enabled and workflow.status=='completed' and not result.get('missing_fields') and result['policy_signal'].get('protected') is False:
            from backend.app.services.demo_agents import group
            try:
                async with db.begin_nested():
                    with trace_step('incident_grouping',result.get('trace_reference')):
                        await group(db,g,c)
                    await db.flush()
                result['incident_analysis_status']='completed'
            except Exception:
                result['incident_analysis_status']='unavailable'
    from backend.app.agents.local_intelligence import advisory_sentiment
    from backend.app.agents.intake_hints import population_advisory, impact_priority
    from backend.app.agents.local_intelligence import master_priority
    from backend.app.agents.read_only_tools import ReadTool, execute_read_plan
    description, language = g.description, g.language
    async def sentiment_tool(_):
        return await asyncio.to_thread(advisory_sentiment, description, language, protected=protected_case)
    async def population_tool(_):
        return await asyncio.to_thread(population_advisory, description, protected=protected_case)
    tools = {'sentiment': ReadTool(sentiment_tool), 'population': ReadTool(population_tool)}
    outcomes = await execute_read_plan(tools, tuple(tools), permitted=frozenset(tools))
    # Preserve existing behavior if an advisory adapter fails; no database writes in adapters.
    sentiment = outcomes['sentiment']['value'] if outcomes['sentiment']['status']=='completed' else advisory_sentiment(description,language,protected=True)
    g.sentiment_label=sentiment['label']
    result['sentiment']=sentiment
    result['population_advisory']=outcomes['population']['value'] if outcomes['population']['status']=='completed' else population_advisory(description,protected=True)
    result['read_only_tool_status']={name: outcome['status'] for name,outcome in outcomes.items()}
    base_priority=master_priority(c,g.description)
    result['population_advisory']['priority_changed']=bool(not protected_case and impact_priority(base_priority, g.description) != base_priority and g.priority=='high')
    stages=result.pop('stages',[])
    for stage in stages:
        db.add(WorkflowStep(workflow_execution_id=workflow.id,step_key=stage['key'],step_type='langgraph',status=stage['status'],attempt_count=1,started_at=datetime.fromisoformat(stage['started_at']),completed_at=datetime.fromisoformat(stage['completed_at'])))
    confidence = (result.get('policy_signal') or {}).get('confidence_heuristic')
    agent_id=uuid4()
    db.add(AgentRun(id=agent_id,workflow_execution_id=workflow.id,agent_name='intake_advisory',agent_version='2',model_provider='local',model_name='langgraph-rule-based',confidence=confidence,status=workflow.status,trace_id=result.get('trace_reference'),input_summary={'protected':protected_case},output_summary={'outcome':result['outcome'],'execution_authorized':False},started_at=now,completed_at=datetime.now(timezone.utc)))
    # Persist the parent before inserting its foreign-key dependent audit record.
    await db.flush()
    db.add(AIActionLog(agent_run_id=agent_id,workflow_execution_id=workflow.id,actor_type='AI_SYSTEM',action_name='intake_advisory',subject_type='grievance',subject_id=g.id,policy_version_id=p.id,policy_outcome=result['outcome'],confidence=confidence,
        sanitized_summary='Protected case. Retrieval and routine fulfillment withheld.' if protected_case
        else 'Local advisory workflow. No autonomous closure authorized.',outcome=workflow.status))
    from backend.app.services.intake_audit import record_stages
    record_stages(db, stages, result, workflow.id, agent_id, g.id, p.id, protected_case, confidence)
    from backend.app.services.routine_resolution import try_resolve
    resolution=None
    if not protected_case and workflow.status=='completed' and result['outcome']=='human_review_required' and not (g.extra_data or {}).get('jurisdiction_transferred'):
        try:
            async with db.begin_nested():
                resolution=await try_resolve(db,g,c,d,p,result,workflow.id,agent_id)
                await db.flush()
        except Exception:
            # Failed fulfillment rolls back all tool effects, but preserves the triage and audit.
            await db.refresh(g)
            result['routine_resolution_status']='manual_review_required'
            db.add(AIActionLog(agent_run_id=agent_id,workflow_execution_id=workflow.id,actor_type='AI_SYSTEM',
                action_name='routine.fulfillment_failed',subject_type='grievance',subject_id=g.id,
                policy_version_id=p.id,policy_outcome='human_review_required',
                sanitized_summary='Routine tool failed; no resolution committed.',outcome='failed'))
    if resolution:
        result['routine_resolution']=resolution
        result['outcome']='routine_simulated_resolved'
        result['execution_authorized']=True
        run=await db.get(AgentRun,agent_id)
        run.output_summary={'outcome':result['outcome'],'execution_authorized':True,'simulated':True}
    if not protected_case and workflow.status=='completed':
        from sqlalchemy import select
        from backend.app.models.registry import GrievanceCategory
        from backend.app.agents.assistance import rank_imported_categories
        async with db.begin_nested():
            catalog=(await db.scalars(select(GrievanceCategory).where(
                GrievanceCategory.sensitive.is_(False),GrievanceCategory.identity_hiding.is_(False)
            ).order_by(GrievanceCategory.id).limit(500))).all()
            candidates={str(item.id):item for item in catalog}
            ranked=rank_imported_categories(g.description,candidates)
        result['decision_explanation']={
            'assessment_candidates':[candidates[key].name for key in ranked],
            'candidate_basis':'Local lexical ranking at enrichment time; not original intake alternatives',
            'selected_category':c.name,
            'routing_basis':'Category master responsible department at assessment',
            'responsible_department_id':str(c.responsible_department_id) if c.responsible_department_id else None,
            'classification_basis':'Previously selected category checked by local advisory rules',
            'policy_outcome':result['outcome'],
            'missing_fields':result.get('missing_fields',[]),
            'recommendation':('Review missing intake details' if result['outcome']=='clarification_required' else
                'Review grievance and authorize appropriate action' if result['outcome']=='human_review_required' else
                'Review recorded simulated fulfillment' if resolution else 'Manual review required'),
            'priority_at_assessment':g.priority,
            'due_at_assessment':g.due_at.isoformat() if g.due_at else None,
        }
    workflow.trace_id=result.get('trace_reference')
    workflow.checkpoint={**result,'version':g.version,'policy_id':str(p.id),'policy_version':p.version}
    workflow.completed_at=datetime.now(timezone.utc)
    db.add(WorkflowStep(workflow_execution_id=workflow.id,step_key='advisory',
        step_type='langgraph',status=workflow.status,attempt_count=1,output_summary=workflow.checkpoint,
        started_at=now,completed_at=workflow.completed_at))
