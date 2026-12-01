"""Bounded synthetic pipeline. Provider failures stop the proposal; no domain writes."""
import asyncio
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
            proposal = await asyncio.to_thread(assess_demo, row['complaint_text'], datasets, gemini, external_processing_allowed=True)
        # Retrieval remains anchored to the trusted source category, never a model-selected route.
        semantic = await semantic_demo(db, gemini, source_id, datasets)
        with trace_step('policy'):
            return {'source_id':source_id, 'classification':proposal, 'semantic':semantic,
                'provider_status':'completed','trace_reference':trace_id if traced else None,
                'category_agreement': proposal['draft']['category_id']==row['category_id'],
                'outcome':'human_review_required', 'execution_authorized':False}
