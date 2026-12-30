"""Synthetic-only proposals. Never an authorization or evidence verification."""
from backend.app.agents.retrieval import retrieve

def assess_demo(text, datasets, gemini, *, external_processing_allowed=False):
    if not external_processing_allowed:
        raise ValueError('Explicit synthetic demo processing opt-in required')
    # Restrict provider input to an exact known nonprotected synthetic source row.
    rows = datasets['mock_grievance_history.csv']
    matching = [r for r in rows if r['complaint_text']==text]
    if not matching or any(r['data_origin']!='SYNTHETIC_DEMO' or r['sensitive']!='FALSE' or r['identity_hiding']!='FALSE' for r in matching):
        raise ValueError('Only nonprotected synthetic examples allowed')
    categories = {r['category_id']:r['subcategory'] for r in datasets['grievance_category_master.csv'] if r['sensitive']=='FALSE' and r['identity_hiding']=='FALSE'}
    if any(r['category_id'] not in categories for r in matching):
        raise ValueError('Protected category')
    draft = gemini.classify(text, categories)
    candidates = retrieve(text, rows, draft.category_id)
    return {'draft':draft.model_dump(),'missing_fields':[] if draft.locality.strip() else ['locality'], 'duplicate_candidates':[{'source_id':r.source_id,'lexical_score':r.score} for r in candidates if r.score>=0.5], 'verification':'unverified','outcome':'human_review_required'}
