"""Authorized local case preview and opt-in synthetic Gemini demonstration."""
import asyncio
import logging
from datetime import UTC, datetime
from backend.app.services.action_audit import provider_audit
from time import monotonic
from uuid import UUID
from fastapi import APIRouter, Depends, HTTPException, Query, Response
from pydantic import BaseModel, ConfigDict, Field, StrictBool
from backend.app.core.auth import principal
from backend.app.infrastructure.database.session import get_db_session
from backend.app.agents.orchestration import preview_case
from backend.app.agents.gemini import Gemini, GeminiFailure
from backend.app.agents.pipeline import run_synthetic
from backend.app.models.registry import Grievance, GrievanceCategory
from scripts.data_validation.loader import load_all_datasets

logger=logging.getLogger('jansahayak.coordination_analysis')
router=APIRouter()
_gate=asyncio.Lock()
_last_started=float('-inf')


def require_demo_access(actor):
    if not actor.user_id or not (actor.allows('intelligence:admin') or any(code=='review:decide' for code,_ in actor.grants)):
        raise HTTPException(403,'Officer or administrator permission required')


def eligible_rows(datasets):
    allowed={r['category_id'] for r in datasets['grievance_category_master.csv'] if r['sensitive']==r['identity_hiding']=='FALSE'}
    return [r for r in datasets['mock_grievance_history.csv'] if r['data_origin']=='SYNTHETIC_DEMO'
        and r['sensitive']==r['identity_hiding']=='FALSE' and r['category_id'] in allowed]


def matching_source(grievance, category, datasets):
    if grievance.is_sensitive or grievance.identity_hidden or category.sensitive or category.identity_hiding:
        return None
    return next((r['grievance_id'] for r in eligible_rows(datasets)
        if r['complaint_text']==grievance.description and r['category_id']==category.source_category_id),None)


class DemoRequest(BaseModel):
    model_config=ConfigDict(extra='forbid')
    source_id:str=Field(min_length=1,max_length=100)
    consent:StrictBool


class CaseDemoRequest(BaseModel):
    model_config=ConfigDict(extra='forbid')
    consent:StrictBool


async def provider_demo(db,datasets,source,consent):
    global _last_started
    if consent is not True:
        raise HTTPException(422,'Explicit consent required')
    if source not in {r['grievance_id'] for r in eligible_rows(datasets)}:
        raise HTTPException(404,'Synthetic example unavailable')
    # Bound requests per worker; never queue additional provider calls while busy.
    if _gate.locked() or monotonic()-_last_started<10:
        raise HTTPException(429,'Demo busy; retry later')
    async with _gate:
        _last_started=monotonic()
        from backend.app.services.worker_health import record_provider_observation
        from backend.app.agents.provider_router import ProviderRouter
        import os
        provider = None
        try:
            provider=ProviderRouter(Gemini()) if os.getenv('AI_MULTI_PROVIDER_ENABLED','false').lower()=='true' else Gemini()
            result=await run_synthetic(db,provider,datasets,source,external_processing_allowed=True)
        except Exception as exc:
            code=exc.code if isinstance(exc,GeminiFailure) else 'assessment_failed'
            if not isinstance(provider,ProviderRouter):
                await record_provider_observation(False,code)
            else:
                for failure in provider.failures:
                    if failure['provider']=='gemini':
                        await record_provider_observation(False,failure['code'])
            from backend.app.agents.retrieval import retrieve
            from scripts.data_validation.validate import validate
            if validate(datasets): raise HTTPException(503,'Synthetic dataset unavailable') from None
            row=next(r for r in eligible_rows(datasets) if r['grievance_id']==source)
            refs=[r for r in retrieve(row['complaint_text'],datasets['mock_grievance_history.csv'],row['category_id'],limit=6) if r.source_id!=source][:5]
            return {'source_id':source,'provider_status':'local_fallback','provider_error_code':code,'provider_diagnostics':exc.diagnostics() if isinstance(exc,GeminiFailure) else {},'classification':None,'category_agreement':None,'source_category':row['category_id'],'outcome':'human_review_required','execution_authorized':False,'semantic':{'lexical_evidence':[{'source_reference':r.source_id,'lexical_score':r.score} for r in refs],'duplicate_candidates':[r.source_id for r in refs if r.score>=.5]}}
        if not isinstance(provider,ProviderRouter) or provider.last_provider=='gemini':
            await record_provider_observation(True)
        else:
            for failure in provider.failures:
                if failure['provider']=='gemini':
                    await record_provider_observation(False,failure['code'])
        return result


@router.get('/officer/grievances/{case_id}/intelligence')
async def preview(case_id:UUID, actor=Depends(principal), db=Depends(get_db_session)):
    datasets=load_all_datasets()
    result=await preview_case(db,actor,case_id,datasets)
    g=await db.get(Grievance,case_id)
    c=await db.get(GrievanceCategory,g.category_id)
    result['gemini_demo_eligible']=False
    return result


async def examples(actor=Depends(principal)):
    require_demo_access(actor)
    datasets=load_all_datasets()
    # No identities or real citizen data. Use a bounded sample for the UI.
    return [{'source_id':r['grievance_id'],'category_id':r['category_id'],'description':r['complaint_text']}
            for r in eligible_rows(datasets)[:30]]


async def synthetic_demo(data:DemoRequest,response:Response,actor=Depends(principal),db=Depends(get_db_session)):
    require_demo_access(actor)
    from backend.app.core.rate_limits import take_quota
    await take_quota(actor.user_id,'gemini',3,60)
    started=datetime.now(UTC)
    result=await provider_demo(db,load_all_datasets(),data.source_id,data.consent)
    db.add(provider_audit(data.source_id,result,started))
    await db.commit()
    response.headers['Cache-Control']='no-store'
    return result


async def case_demo(case_id:UUID,data:CaseDemoRequest,response:Response,actor=Depends(principal),db=Depends(get_db_session)):
    datasets=load_all_datasets()
    preview_result=await preview_case(db,actor,case_id,datasets)
    g=await db.get(Grievance,case_id)
    c=await db.get(GrievanceCategory,g.category_id)
    source=matching_source(g,c,datasets)
    if source is None:
        raise HTTPException(403,'External assessment restricted to matching nonprotected synthetic examples')
    from backend.app.core.rate_limits import take_quota
    await take_quota(actor.user_id,'gemini',3,60)
    started=datetime.now(UTC)
    result=await provider_demo(db,datasets,source,data.consent)
    db.add(provider_audit(source,result,started,case_id))
    await db.commit()
    response.headers['Cache-Control']='no-store'
    return {**result,'case_version':preview_result['version'],'case_id':str(case_id)}


@router.get('/admin/grievances')
async def admin_all_grievances(
    response: Response,
    actor=Depends(principal),
    db=Depends(get_db_session),
):
    """Return the complete authorized grievance register without citizen identifiers."""
    if not actor.user_id or not actor.allows('intelligence:admin'):
        raise HTTPException(403, 'Administrator permission required')

    from sqlalchemy import select
    from backend.app.models.registry import Department
    from backend.app.services.worker_isolation import case_filter

    # Preserve deployment/demo isolation while returning every grievance in scope.
    scope = case_filter()
    rows = (await db.execute(
        select(
            Grievance,
            GrievanceCategory.name,
            Department.name,
            GrievanceCategory.sensitive,
            GrievanceCategory.identity_hiding,
        )
        .outerjoin(GrievanceCategory, GrievanceCategory.id == Grievance.category_id)
        .outerjoin(Department, Department.id == GrievanceCategory.responsible_department_id)
        .where(scope)
        .order_by(Grievance.submitted_at.desc(), Grievance.id.desc())
    )).all()

    items = []
    for grievance, category_name, department_name, category_sensitive, category_identity_hiding in rows:
        protected = bool(
            grievance.is_sensitive
            or grievance.identity_hidden
            or category_sensitive
            or category_identity_hiding
        )
        items.append({
            'id': str(grievance.id),
            'reference': grievance.public_reference or 'Reference unavailable',
            'title': None if protected else grievance.title,
            'category': category_name,
            'department': department_name,
            'status': grievance.status,
            'priority': grievance.priority,
            'submitted_at': grievance.submitted_at,
            'due_at': grievance.due_at,
            'protected': protected,
        })

    response.headers['Cache-Control'] = 'no-store'
    return {'items': items, 'total': len(items), 'limit': len(items), 'offset': 0}

@router.get('/admin/grievances/{reference}/decision-passport')
async def decision_passport(reference: str, response: Response, actor=Depends(principal), db=Depends(get_db_session)):
    """Read existing advisory evidence; never trigger external AI or execute actions."""
    from sqlalchemy import select
    from backend.app.agents.orchestration import current_intake_query, decision_receipt
    from backend.app.models.registry import WorkflowExecution, WorkflowStep, AgentRun, AIActionLog, HumanReview, Department, GrievanceStatusHistory, IntelligenceFinding, GrievanceRelation
    from backend.app.agents.orchestration import workflow_metadata
    from backend.app.services.worker_isolation import case_filter

    if not actor.user_id or not actor.allows('intelligence:admin'):
        raise HTTPException(403, 'Administrator permission required')
    reference = reference.strip()
    g = await db.scalar(select(Grievance).where(
        Grievance.public_reference == reference, case_filter()))
    if g is None:
        try:
            case_id = UUID(reference)
        except ValueError:
            raise HTTPException(404, 'Case unavailable') from None
        g = await db.scalar(select(Grievance).where(Grievance.id == case_id, case_filter()))
    if g is None:
        raise HTTPException(404, 'Case unavailable')
    result = await preview_case(db, actor, g.id, load_all_datasets())
    saved = await db.scalar(current_intake_query(g).order_by(
        WorkflowExecution.created_at.desc(), WorkflowExecution.id.desc()).limit(1))
    analysis = result.get('workflow_analysis') or {}
    # Only allowlisted operational metadata; never expose protected complaint text or raw model payloads.
    steps = [] if saved is None else (await db.scalars(select(WorkflowStep).where(WorkflowStep.workflow_execution_id == saved.id).order_by(WorkflowStep.started_at, WorkflowStep.id).limit(50))).all()
    runs = [] if saved is None else (await db.scalars(select(AgentRun).where(AgentRun.workflow_execution_id == saved.id).order_by(AgentRun.created_at.desc()).limit(50))).all()
    actions = (await db.scalars(select(AIActionLog).where(AIActionLog.subject_type == 'grievance', AIActionLog.subject_id == g.id).order_by(AIActionLog.created_at.desc()).limit(100))).all()
    reviews = (await db.scalars(select(HumanReview).where(HumanReview.subject_type == 'grievance', HumanReview.subject_id == g.id).order_by(HumanReview.created_at.desc()).limit(50))).all()
    category = await db.get(GrievanceCategory, g.category_id)
    department = await db.get(Department, category.responsible_department_id)
    sla = result['sla']
    if g.status == 'closed':
        closed_at = await db.scalar(select(GrievanceStatusHistory.created_at).where(GrievanceStatusHistory.grievance_id == g.id, GrievanceStatusHistory.new_status == 'closed').order_by(GrievanceStatusHistory.created_at.desc()).limit(1))
        sla = closed_sla(closed_at, g.due_at)
    findings = [] if result['protected'] else (await db.scalars(select(IntelligenceFinding).where(IntelligenceFinding.subject_type == 'grievance', IntelligenceFinding.subject_id == g.id).order_by(IntelligenceFinding.created_at.desc()).limit(30))).all()
    # No related case identifiers or raw evidence are exposed here.
    relations = [] if result['protected'] else (await db.scalars(select(GrievanceRelation).where((GrievanceRelation.source_grievance_id == g.id) | (GrievanceRelation.target_grievance_id == g.id)).limit(50))).all()
    response.headers['Cache-Control'] = 'no-store'
    return {
        'reference': g.public_reference,
        'category': result['case_summary']['category'],
        'status': g.status,
        'version': g.version,
        'sla': sla,
        'decision_receipt': decision_receipt(saved, result['protected']),
        'classification': {'category': result['case_summary']['category'], 'language': g.language, 'source': 'stored grievance category', 'confidence': None},
        'assessment_explanation': {'current_policy_outcome': result['outcome'], 'recorded_outcome': analysis.get('outcome'), 'warning': analysis.get('warning'), 'protected': result['protected'], 'stored_sensitive': g.is_sensitive, 'stored_identity_hidden': g.identity_hidden, 'category_sensitive': category.sensitive, 'category_identity_hidden': category.identity_hiding},
        'routing': {'department': department.name if department else None, 'department_code': department.code if department else None},
        'policy': result['policy_gate'],
        'priority_assessment': {'priority': g.priority, 'sla': sla, 'population_advisory': analysis.get('population_advisory'), 'recorded_findings': [{'type': f.finding_type, 'status': f.status, 'confidence': f.confidence} for f in findings], 'incident_relationships': [{'type': rel.relation_type, 'status': rel.confirmation_status, 'confidence': rel.confidence} for rel in relations]},
        'historical_evidence': {'lexical': result['evidence'], 'semantic': analysis.get('semantic_evidence'), 'hybrid': analysis.get('hybrid_evidence')},
        'recorded_actions': [{'action': a.action_name, 'actor_type': a.actor_type, 'outcome': a.outcome, 'policy_outcome': a.policy_outcome, 'confidence': a.confidence, 'at': a.created_at} for a in actions],
        'human_reviews': [{'type': h.review_type, 'status': h.status, 'decision': h.decision, 'reviewed_at': h.reviewed_at} for h in reviews],
        'agent_runs': [{'agent': a.agent_name, 'provider': a.model_provider, 'model': a.model_name, 'status': a.status, 'confidence': a.confidence, 'started_at': a.started_at, 'completed_at': a.completed_at, 'trace_id': None if result['protected'] else a.trace_id} for a in runs],
        'workflow_execution': workflow_metadata(saved, steps),
        'limitations': ['Historical evidence is advisory; current conditions are unverified.',
                        'Protected complaint content and historical evidence are withheld; operational audit metadata is shown.' if result['protected'] else 'Missing recorded evidence is not a completed AI assessment.'],
    }


def closed_sla(closed_at, due_at):
    if closed_at is None or due_at is None or closed_at.tzinfo is None or due_at.tzinfo is None:
        return 'closed_sla_unknown'
    return 'closed_within_sla' if closed_at <= due_at else 'closed_after_sla'


@router.post('/workspace/grievances/{case_id}/coordination-analysis')
async def coordination_analysis(case_id: UUID, data: dict, response: Response,
                                actor=Depends(principal), db=Depends(get_db_session)):
    """Coordinator-triggered advisory; it never changes grievance ownership."""
    from sqlalchemy import select
    from backend.app.models.registry import Department, AuditLog
    from backend.app.services.field_access import require_supervisor
    from backend.app.services.governance import context
    from backend.app.services.execution import authorize
    from backend.app.services.staff_roles import department_scope
    from backend.app.core.rate_limits import take_quota
    if not actor.user_id:
        raise HTTPException(403, 'Department administrator required')
    require_supervisor(actor)
    if type(data) is not dict or set(data) != {'version'} or type(data.get('version')) is not int:
        raise HTTPException(422, 'Invalid analysis request')
    g, category, primary_id = await context(db, case_id)
    authorize(actor, primary_id, g, category)
    if department_scope(actor) != primary_id:
        raise HTTPException(403, 'Department administrator required')
    if data['version'] != g.version:
        raise HTTPException(409, 'Version conflict')
    if g.status not in ('triage', 'human_review', 'assignment_pending', 'assigned', 'in_progress'):
        raise HTTPException(409, 'Case is not available for department analysis')
    if g.is_sensitive or g.identity_hidden or category.sensitive or category.identity_hiding:
        raise HTTPException(403, 'Protected grievances cannot be sent for external analysis')
    primary = await db.get(Department, primary_id)
    if primary is None or not primary.is_active:
        raise HTTPException(409, 'Department unavailable')
    departments = (await db.scalars(select(Department).where(
        Department.is_active.is_(True), Department.id != primary_id
    ).order_by(Department.name))).all()
    options = [{'id': str(d.id), 'name': d.name} for d in departments]
    if not options:
        return {'coordination_needed': False, 'recommended_department_id': None,
                'recommended_department': None, 'reason': 'No other active department is available.',
                'required_action': '', 'primary_department': primary.name, 'case_version': g.version}
    await take_quota(actor.user_id, 'gemini', 3, 60)
    try:
        result = await asyncio.to_thread(Gemini().analyze_coordination, g.description, primary.name, options)
    except GeminiFailure as exc:
        from backend.app.services.worker_health import record_provider_observation
        await record_provider_observation(False,exc.code)
        logger.error(__import__('json').dumps({'event':'coordination_analysis_failed','error_code':exc.code,**exc.diagnostics()}))
        if exc.code=='quota_exceeded':
            detail='Gemini quota limit reached. Check the AI Studio project rate limits and try again later.'
        elif exc.code in ('authentication_failed','access_denied'):
            detail='Gemini API access was denied. Check the API key and project eligibility.'
        elif exc.code=='model_unavailable':
            detail='The configured Gemini model is unavailable. Select a model enabled for this API project.'
        elif exc.code=='not_configured':
            detail='Gemini API key is not configured on the backend.'
        else:
            detail='Gemini is temporarily unavailable. Please try again later.'
        raise HTTPException(503,detail) from None
    except Exception as exc:
        logger.error(__import__('json').dumps({'event':'coordination_analysis_failed','error_code':'assessment_failed','exception_type':type(exc).__name__}))
        raise HTTPException(503, 'Problem analysis could not be completed. Please try again later.') from None
    from backend.app.services.worker_health import record_provider_observation
    await record_provider_observation(True)
    selected = next((d for d in options if d['id'] == result['recommended_department_id']), None)
    if result['coordination_needed'] and selected is None:
        raise HTTPException(503, 'Analysis returned an unavailable department.')
    db.add(AuditLog(actor_user_id=actor.user_id, actor_type='user',
        action='coordination.analysis_completed', subject_type='grievance', subject_id=g.id,
        after_snapshot={'case_version': g.version, 'coordination_needed': result['coordination_needed'],
            'recommended_department_id': selected['id'] if selected else None,
            'reason': result['reason'], 'required_action': result['required_action'] if selected else None,
            'provider': 'gemini'}))
    await db.commit()
    response.headers['Cache-Control'] = 'no-store'
    return {'coordination_needed': result['coordination_needed'],
        'recommended_department_id': selected['id'] if selected else None,
        'recommended_department': selected['name'] if selected else None,
        'reason': result['reason'], 'required_action': result['required_action'] if selected else '',
        'primary_department': primary.name, 'case_version': g.version}
