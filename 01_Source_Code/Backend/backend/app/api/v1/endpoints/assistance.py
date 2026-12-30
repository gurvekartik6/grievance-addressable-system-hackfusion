"""Read-only contextual assistance using existing permissions and policy gates."""
import asyncio
import os
from datetime import datetime,timezone
from uuid import UUID,uuid4
from backend.app.agents.tracing import trace_step
from fastapi import APIRouter,Depends,HTTPException,Response
from pydantic import BaseModel,ConfigDict,Field,StrictBool
from sqlalchemy import select
from backend.app.core.auth import principal
from backend.app.infrastructure.database.session import get_db_session
from backend.app.models.registry import Citizen,Grievance,GrievanceCategory,Department,Assignment,WorkOrder,GrievanceDepartment,WorkflowExecution,WorkflowStep
from backend.app.agents.assistance import rank_imported_categories,next_citizen_step,plan_steps,protected_description,gemini_category_hint
from backend.app.agents.orchestration import risk,workflow_metadata,decision_receipt
from backend.app.services import execution
router=APIRouter()
class Intake(BaseModel):
    model_config=ConfigDict(extra='forbid',str_strip_whitespace=True)
    description:str=Field(default='',max_length=10000)
    locality_reference:str=Field(default='',max_length=100)
    category_candidate:UUID|None=None
    external_ai_consent:StrictBool=False
@router.post('/citizen/intake-assistance')
async def intake(data:Intake,response:Response,actor=Depends(principal),db=Depends(get_db_session)):
    if not actor.user_id or not actor.allows('citizen:self'): raise HTTPException(403,'Citizen permission required')
    response.headers['Cache-Control']='no-store'
    trace_id=uuid4().hex
    with trace_step('intake_advisory',trace_id,model='local-rule-based',provider='local',rationale='Local policy-safe intake assistance; any consented Gemini call is recorded as a nested provider span.') as traced:
        result=await intake_advisory(data,db,actor.user_id)
    return {**result,'trace_reference':trace_id if traced else None}

async def intake_advisory(data,db,owner=None):
    catalog=select(GrievanceCategory,Department.name).join(Department,Department.id==GrievanceCategory.responsible_department_id).where(Department.is_active.is_(True),GrievanceCategory.sla_days.is_not(None))
    rows=list((await db.execute(catalog.order_by(GrievanceCategory.code,GrievanceCategory.id).limit(501))).all())
    truncated=len(rows)>500
    rows=rows[:500]
    # An explicitly chosen valid category must remain selectable beyond the advisory cap.
    if data.category_candidate and not any(c.id==data.category_candidate for c,_ in rows):
        chosen=(await db.execute(catalog.where(GrievanceCategory.id==data.category_candidate))).first()
        if chosen:rows.append(chosen)
    by_code={str(c.id):(c,name) for c,name in rows}
    candidates=[{'id':str(by_code[code][0].id),'name':by_code[code][0].name,'department':by_code[code][1],'sla_days':by_code[code][0].sla_days,'protected':bool(by_code[code][0].sensitive or by_code[code][0].identity_hiding)} for code in rank_imported_categories(data.description,{code:item[0] for code,item in by_code.items()})]
    valid=any(c.id==data.category_candidate for c,_ in rows)
    from backend.app.agents.local_intelligence import urgency,master_priority
    selected=next((c for c,_ in rows if c.id==data.category_candidate),None)
    from backend.app.agents.intake_hints import hints,review_priority
    from backend.app.agents.adaptive_intake import resolved_locality
    with trace_step('classification'):
        locality,location_source=resolved_locality(data.description,data.locality_reference)
        extracted=hints(data.description,locality)
    protected=bool(protected_description(data.description) or (selected and (selected.sensitive or selected.identity_hiding)) or any(item['protected'] for item in candidates))
    # Optional private semantic ranking: never transmit citizen text externally.
    mode='local_adaptive_assistance'
    ai_provider='local'
    ai_model='local-rule-based'
    gemini_hint=None
    if data.external_ai_consent and not protected and not data.category_candidate and not data.locality_reference:
        gemini_hint=await gemini_category_hint(data.description,candidates,consent=True,protected=protected)
        if gemini_hint:
            ai_provider='google-gemini'
            ai_model=gemini_hint['model']
            mode='gemini_assisted'
            candidates.sort(key=lambda item:item['id'] != gemini_hint['category_id'])
    model_path=os.getenv('LOCAL_EMBEDDING_MODEL_PATH','').strip()
    if model_path and data.description and not protected and not selected and rows:
        from backend.app.agents.private_semantic import rank_categories
        try:
            with trace_step('retrieval'):
                ranked=await asyncio.wait_for(asyncio.to_thread(rank_categories,model_path,data.description,[(str(c.id),c.name,name) for c,name in rows if not c.sensitive and not c.identity_hiding],owner),timeout=3)
            existing={item['id']:item for item in candidates}
            for code in ranked:
                c,name=by_code[code]
                existing.setdefault(code,{'id':code,'name':c.name,'department':name,'sla_days':c.sla_days,'protected':False})
            candidates=list(existing.values())[:5]
            if ai_provider != 'google-gemini':mode='private_semantic_assistance'
        except Exception:
            pass
    if not locality and data.description and not protected:
        from backend.app.agents.active_history import history_rows
        from backend.app.agents.locality_catalog import locality_from_description
        try:
            async with db.begin_nested():
                proposal=await asyncio.to_thread(locality_from_description,data.description,await history_rows(db))
            if proposal and len(proposal)<=100:
                locality,location_source=proposal,'explicit_text_proposal'
                extracted=hints(data.description,locality)
        except Exception:
            pass
    locality_match={'status':'not_checked','requires_confirmation':True}
    if locality and selected and selected.source_category_id and not protected:
        from backend.app.agents.active_history import history_rows
        from backend.app.agents.locality_catalog import match_locality
        try:
            async with db.begin_nested():
                locality_match=await asyncio.to_thread(match_locality,locality,await history_rows(db,selected.source_category_id))
        except Exception:
            locality_match={'status':'unavailable','requires_confirmation':True}
    return {
        'structured_draft': {
            'description':data.description,'locality':locality,'locality_source':location_source,'locality_match':locality_match,
            'category':str(selected.id) if selected else None,
            'department':next((name for c,name in rows if c.id==data.category_candidate),None),
            'sla_days':selected.sla_days if selected else None,
            'priority':review_priority(master_priority(selected,data.description),data.description,protected=protected) if selected else None,
            'urgency':urgency(data.description),'protected':protected,**extracted,
            'missing_details':[k for k,v in [('description',data.description),('locality',locality),('category',valid)] if not v],
        },
        'mode':mode,'candidates':candidates,'catalog_truncated':truncated,
        'next_prompt':next_citizen_step(data.description,locality,valid),
        'ai_provider':ai_provider,'ai_model':ai_model,
        'provider_status':'completed' if gemini_hint else ('local_fallback' if data.external_ai_consent else 'local_only'),
        'external_processing':bool(gemini_hint),'submission_authorized':False,
    }
@router.get('/citizen/grievances/{gid}/agent-progress')
async def citizen_progress(gid:UUID,response:Response,actor=Depends(principal),db=Depends(get_db_session)):
    if not actor.user_id or not actor.allows('citizen:self'): raise HTTPException(404,'Case unavailable')
    row=(await db.execute(select(Grievance,GrievanceCategory).join(Citizen,Citizen.id==Grievance.citizen_id).join(GrievanceCategory,GrievanceCategory.id==Grievance.category_id).where(Grievance.id==gid,Citizen.user_id==actor.user_id))).first()
    if not row: raise HTTPException(404,'Case unavailable')
    g,c=row
    response.headers['Cache-Control']='no-store'
    protected=bool(g.is_sensitive or g.identity_hidden or c.sensitive or c.identity_hiding or protected_description(g.description))
    from backend.app.agents.orchestration import current_intake_query
    saved=await db.scalar(current_intake_query(g).order_by(WorkflowExecution.created_at.desc(),WorkflowExecution.id.desc()).limit(1))
    steps=[] if not saved or protected else (await db.scalars(select(WorkflowStep).where(WorkflowStep.workflow_execution_id==saved.id).order_by(WorkflowStep.started_at,WorkflowStep.id).limit(50))).all()
    return {'reference':g.public_reference,'status':g.status,'version':g.version,'protected':protected,'sla':risk(g.due_at,datetime.now(timezone.utc)),'decision_receipt':decision_receipt(saved,protected),'workflow_execution':None if protected else workflow_metadata(saved,steps)}
@router.get('/staff/grievances/{reference}/decision-passport')
@router.get('/admin/grievances/{reference}/decision-passport')
async def admin_decision_passport(reference:str,response:Response,actor=Depends(principal),db=Depends(get_db_session)):
    if not actor.user_id:
        raise HTTPException(404,'Case unavailable')
    row=(await db.execute(select(Grievance,GrievanceCategory).join(GrievanceCategory,GrievanceCategory.id==Grievance.category_id).where(Grievance.public_reference==reference))).first()
    if not row:
        raise HTTPException(404,'Case unavailable')
    g,c=row
    district=actor.allows('intelligence:admin')
    if not district:
        from backend.app.services.field_access import require_assigned
        dept=c.responsible_department_id
        if not dept or not actor.allows('review:decide',dept):
            raise HTTPException(404,'Case unavailable')
        if not await db.scalar(select(GrievanceDepartment.id).where(GrievanceDepartment.grievance_id==g.id,GrievanceDepartment.department_id==dept,GrievanceDepartment.involvement_type=='primary')):
            raise HTTPException(404,'Case unavailable')
        await require_assigned(db,actor,g.id)
    if g.is_sensitive or g.identity_hidden or c.sensitive or c.identity_hiding or protected_description(g.description):
        raise HTTPException(404,'Case unavailable')
    from backend.app.agents.orchestration import current_intake_query
    saved=await db.scalar(current_intake_query(g).order_by(WorkflowExecution.created_at.desc(),WorkflowExecution.id.desc()).limit(1))
    steps=[] if not saved else (await db.scalars(select(WorkflowStep).where(WorkflowStep.workflow_execution_id==saved.id).order_by(WorkflowStep.started_at,WorkflowStep.id).limit(50))).all()
    response.headers['Cache-Control']='no-store'
    from backend.app.models.registry import AIActionLog, AgentRun, HumanReview
    from backend.app.agents.orchestration import verify_refs
    from backend.app.agents.active_history import history_rows
    from backend.app.services.worker_isolation import case_filter
    if not await db.scalar(select(Grievance.id).where(Grievance.id==g.id,case_filter())):
        raise HTTPException(404,'Case unavailable')
    record=(c.policy_metadata or {}).get('record') or {}
    if c.source_category_id and (record.get('sensitive')!='FALSE' or record.get('identity_hiding')!='FALSE'):
        raise HTTPException(404,'Case unavailable')
    checkpoint=saved.checkpoint or {} if saved else {}
    signal=checkpoint.get('policy_signal') or {}
    department=await db.get(Department,c.responsible_department_id) if c.responsible_department_id else None
    audits=[]; runs=[]; evidence=[]
    if saved:
        audits=(await db.scalars(select(AIActionLog).where(AIActionLog.workflow_execution_id==saved.id,AIActionLog.subject_id==g.id).limit(50))).all()
        runs=(await db.scalars(select(AgentRun).where(AgentRun.workflow_execution_id==saved.id).limit(20))).all()
        rows=await history_rows(db,c.source_category_id) if c.source_category_id else []
        sources={row['grievance_id']:row for row in rows}
        for kind in ('evidence','semantic_evidence','hybrid_evidence'):
            refs=checkpoint.get(kind)
            for ref in verify_refs(refs,rows,c.source_category_id)[:10] if isinstance(refs,list) else []:
                source=sources[ref['source_reference']]
                evidence.append({'kind':kind,'source_reference':ref['source_reference'],'historical_status':source.get('status'),'provenance':'synthetic_historical_dataset',**{key:ref[key] for key in ('similarity','semantic_score','lexical_score','score','fusion_score') if isinstance(ref.get(key),(int,float))}})
    reviews=(await db.scalars(select(HumanReview).where(HumanReview.subject_type=='grievance',HumanReview.subject_id==g.id,HumanReview.status=='completed').order_by(HumanReview.reviewed_at.desc()).limit(20))).all()
    # Include execution and incident actions outside the latest intake workflow.
    audits=(await db.scalars(select(AIActionLog).where(
        AIActionLog.subject_type=='grievance',AIActionLog.subject_id==g.id,
        AIActionLog.actor_type=='AI_SYSTEM'
    ).order_by(AIActionLog.created_at.desc(),AIActionLog.id.desc()).limit(201))).all()
    audit_truncated=len(audits)>200
    audits=audits[:200]
    run_ids={a.agent_run_id for a in audits if a.agent_run_id}
    audit_runs=(await db.scalars(select(AgentRun).where(AgentRun.id.in_(run_ids)))).all() if run_ids else []
    run_by_id={run.id:run for run in audit_runs}
    return {'reference':g.public_reference,'status':g.status,'version':g.version,'category':c.name,
        'sla':risk(g.due_at,datetime.now(timezone.utc)),
        'decision_receipt':decision_receipt(saved,False),'workflow_execution':workflow_metadata(saved,steps),
        'classification':{'confidence_heuristic':signal.get('confidence_heuristic'),'alternatives':(checkpoint.get('decision_explanation') or {}).get('assessment_candidates'),'basis':'recorded local rule-based assessment' if signal else None},
        'routing':{'current_category_master_department':department.name if department else None,'basis':'current category master, not a historical routing explanation'},
        'policy':{key:signal.get(key) for key in ('urgent','automatic_routing_candidate','auto_close_allowed','human_review_required')},
        'priority_assessment':{'current_priority':g.priority,'current_due_at':g.due_at,'recorded_sla':checkpoint.get('sla'),'master_default_priority':record.get('default_priority')},
        'assessment_explanation':{key:value for key,value in (checkpoint.get('decision_explanation') or {}).items() if key in ('selected_category','routing_basis','classification_basis','candidate_basis','assessment_candidates','policy_outcome','missing_fields','recommendation','priority_at_assessment','due_at_assessment')},'historical_evidence':evidence,'retrieval_mode':checkpoint.get('retrieval_mode'),
        'audit_truncated':audit_truncated,
        'recorded_actions':[{'actor':a.actor_type,'model':run_by_id[a.agent_run_id].model_name if a.agent_run_id in run_by_id else None,'provider':run_by_id[a.agent_run_id].model_provider if a.agent_run_id in run_by_id else None,'timestamp':a.created_at.isoformat(),'reasoning':a.sanitized_summary,'action':a.action_name,'summary':a.sanitized_summary,'outcome':a.outcome,'policy_outcome':a.policy_outcome,'confidence':a.confidence,'confidence_basis':'recorded_score_not_calibrated' if a.confidence is not None else 'not_scored'} for a in audits],
        'human_reviews':[{'type':review.review_type,'status':review.status,'reviewed_at':review.reviewed_at} for review in reviews],
        'agent_runs':[{'agent':run.agent_name,'provider':run.model_provider,'model':run.model_name,'confidence':run.confidence,'trace_reference':run.trace_id if district else None,'status':run.status} for run in runs],
        'limitations':['Historical evidence does not verify current conditions.','Confidence is heuristic, not calibrated.','Unrecorded alternatives and decision reasons are unavailable.']}

@router.get('/officer/grievances/{gid}/action-plan')
async def action_plan(gid:UUID,response:Response,actor=Depends(principal),db=Depends(get_db_session)):
    async with db.begin():
        g,c,d=await execution.context(db,gid)
        execution.authorize(actor,d,g,c)
        from backend.app.services.field_access import require_assigned
        await require_assigned(db,actor,gid)
        if g.status not in ('assignment_pending','assigned','in_progress','awaiting_dependency'): raise HTTPException(409,'Assignment not ready')
        await execution.approved(db,g,c,d)
        a=await db.scalar(select(Assignment).where(Assignment.grievance_id==gid,Assignment.department_id==d,Assignment.status=='assigned').order_by(Assignment.assigned_at.desc()).limit(1))
        orders=(await db.scalars(select(WorkOrder).where(WorkOrder.grievance_id==gid,execution.cycle_order_filter(a)).limit(100))).all() if a else []
        routes=(await db.scalars(select(GrievanceDepartment).where(GrievanceDepartment.grievance_id==gid,GrievanceDepartment.involvement_type=='supporting'))).all()
        support=execution.unfinished_support(routes,orders)
        completed=sum(o.status=='completed' for o in orders)
        steps=plan_steps(g.status,bool(a and a.assignee_user_id),bool(a and a.accepted_at),len(orders),completed,support)
        response.headers['Cache-Control']='no-store'
        return {'reference':g.public_reference,'version':g.version,'status':g.status,'sla':risk(g.due_at,datetime.now(timezone.utc)),'steps':steps,'completed':completed,'total':len(orders),'support_blocked':support,'proposal':{'department_id':str(d),'title':'Inspect and verify reported issue','instructions':'Review the approved grievance, verify the reported conditions using authorized procedures, record findings and provide evidence for independent resolution review.'} if g.status in ('assigned','in_progress') and not orders and not support and a and a.assignee_user_id and a.accepted_at else None,'execution_authorized':False,'mode':'policy_and_state_based'}


@router.get('/admin/ai-audit')
async def admin_ai_audit(response:Response,actor=Depends(principal),db=Depends(get_db_session)):
    """Bounded district-only audit metadata; no case text or recipient identifiers."""
    if not actor.user_id or not actor.allows('intelligence:admin'):
        raise HTTPException(403,'Administrator permission required')
    from backend.app.models.registry import AIActionLog,AgentRun
    from backend.app.services.worker_isolation import case_filter
    query=select(AIActionLog,AgentRun).outerjoin(AgentRun,AgentRun.id==AIActionLog.agent_run_id).where(AIActionLog.actor_type=='AI_SYSTEM')
    # Only non-protected case-linked records; do not expose arbitrary communication summaries.
    eligible=select(Grievance.id).join(GrievanceCategory,GrievanceCategory.id==Grievance.category_id).where(
        case_filter(),Grievance.is_sensitive.is_(False),Grievance.identity_hidden.is_(False),
        GrievanceCategory.sensitive.is_(False),GrievanceCategory.identity_hiding.is_(False))
    from sqlalchemy import and_,or_
    from backend.app.core.config import settings
    case_scope=and_(AIActionLog.subject_type=='grievance',AIActionLog.subject_id.in_(eligible))
    voice_scope=and_(AIActionLog.subject_type=='voice_call',AgentRun.agent_name=='calling_agent',AIActionLog.action_name.in_(('voice.started','voice.registered','voice.status_played','voice.incomplete')))
    # Isolated demo must not expose unrelated production calls.
    notification_scope=and_(AIActionLog.subject_type=='notification',
        AgentRun.agent_name.in_(('email_agent','sms_agent','whatsapp_agent')),
        AIActionLog.action_name.in_(('communication.claimed','communication.blocked','communication.rate_limited','communication.provider_accepted')))
    query=query.where(case_scope if settings.isolated_demo_mode else or_(case_scope,voice_scope,notification_scope))
    rows=(await db.execute(query.order_by(AIActionLog.created_at.desc(),AIActionLog.id.desc()).limit(201))).all()
    response.headers['Cache-Control']='no-store'
    return {'audit_truncated':len(rows)>200,'recorded_actions':[
        {'actor':a.actor_type,'model':run.model_name if run else None,
         'provider':run.model_provider if run else None,'confidence':a.confidence,
         'timestamp':a.created_at.isoformat(),'reasoning':a.sanitized_summary,
         'action':a.action_name,'outcome':a.outcome,'agent':run.agent_name if run else None,'trace_reference':run.trace_id if run else None}
        for a,run in rows[:200]]}
