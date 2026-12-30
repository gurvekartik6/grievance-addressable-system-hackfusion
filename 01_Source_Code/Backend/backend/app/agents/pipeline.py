"""Bounded synthetic pipeline. Provider failures stop the proposal; no domain writes."""
import asyncio
from contextlib import nullcontext
from backend.app.agents.provider_router import ProviderRouter
from backend.app.services.provider_cooldown import shared_backoff
from uuid import uuid4
from backend.app.agents.intelligence import assess_demo
from backend.app.agents.orchestration import semantic_demo
from scripts.data_validation.validate import validate
from backend.app.agents.tracing import trace_step

async def run_synthetic(db, gemini, datasets, source_id, *, external_processing_allowed=False):
    if external_processing_allowed is not True or validate(datasets):
        raise ValueError('Validated synthetic data and explicit consent required')
    row = next((r for r in datasets['mock_grievance_history.csv'] if r['grievance_id']==source_id), None)
    if not row or row['data_origin']!='SYNTHETIC_DEMO' or row['sensitive']!='FALSE' or row['identity_hiding']!='FALSE':
        raise ValueError('Source unavailable')
    trace_id=uuid4().hex
    with trace_step('synthetic_demo',trace_id) as traced:
        with trace_step('classification'):
            async with shared_backoff(gemini) if isinstance(gemini, ProviderRouter) else nullcontext():
                proposal = await asyncio.to_thread(assess_demo, row['complaint_text'], datasets, gemini, external_processing_allowed=True)
        # Retrieval remains anchored to the trusted source category, never a model-selected route.
        from backend.app.agents.gemini import GeminiFailure
        try:
            async with db.begin_nested():
                semantic = await semantic_demo(db, gemini, source_id, datasets)
            semantic_status='completed'
        except GeminiFailure as exc:
            from backend.app.agents.retrieval import retrieve
            refs=[r for r in retrieve(row['complaint_text'],datasets['mock_grievance_history.csv'],row['category_id'],limit=6) if r.source_id!=source_id][:5]
            semantic={'lexical_evidence':[{'source_reference':r.source_id,'lexical_score':r.score} for r in refs],'duplicate_candidates':[r.source_id for r in refs if r.score>=.5],'error_code':exc.code}
            semantic_status='local_fallback'
        with trace_step('policy'):
            return {'source_id':source_id, 'classification':proposal, 'semantic':semantic,
                'provider_status':'completed','classification_provider':getattr(gemini,'last_provider','gemini'),'semantic_status':semantic_status,'trace_reference':trace_id if traced else None,
                'category_agreement': proposal['draft']['category_id']==row['category_id'],
                'outcome':'human_review_required', 'execution_authorized':False}
