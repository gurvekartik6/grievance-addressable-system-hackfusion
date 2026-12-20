"""Authorized local case preview and opt-in synthetic Gemini demonstration."""
import asyncio
from datetime import UTC, datetime
from backend.app.services.action_audit import provider_audit
from time import monotonic
from uuid import UUID
from fastapi import APIRouter, Depends, HTTPException, Response
from pydantic import BaseModel, ConfigDict, Field, StrictBool
from backend.app.core.auth import principal
from backend.app.infrastructure.database.session import get_db_session
from backend.app.agents.orchestration import preview_case
from backend.app.agents.gemini import Gemini, GeminiFailure
from backend.app.agents.pipeline import run_synthetic
from backend.app.models.registry import Grievance, GrievanceCategory
from scripts.data_validation.loader import load_all_datasets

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
    result['gemini_demo_eligible']=matching_source(g,c,datasets) is not None
    return result


@router.get('/intelligence/synthetic-examples')
async def examples(actor=Depends(principal)):
    require_demo_access(actor)
    datasets=load_all_datasets()
    # No identities or real citizen data. Use a bounded sample for the UI.
    return [{'source_id':r['grievance_id'],'category_id':r['category_id'],'description':r['complaint_text']}
            for r in eligible_rows(datasets)[:30]]


@router.post('/intelligence/synthetic-demo')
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


@router.post('/officer/grievances/{case_id}/gemini-advisory')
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
