"""Local inference: calibrated labels are not claimed for heuristic scores."""
from functools import lru_cache
from datetime import datetime
from statistics import median
from math import sqrt
from backend.app.agents.assistance import rank_categories,protected_description,TERMS
from backend.app.agents.retrieval import tokens
from backend.app.core.config import settings
from scripts.data_validation.loader import load_all_datasets

@lru_cache(maxsize=1)
def source():
    return load_all_datasets()

def policy_signal(description,category,source_row):
    ranked=rank_categories(description,TERMS)
    record=(getattr(category,'policy_metadata',None) or {}).get('record') or source_row or {}
    critical=str(record.get('default_priority','')).lower()=='critical'
    urgent=urgency(description)=='urgent_review'
    protected=bool(category.sensitive or category.identity_hiding or protected_description(description) or not source_row or source_row.get('sensitive')=='TRUE' or source_row.get('identity_hiding')=='TRUE')
    confidence=0.9 if len(ranked)==1 and ranked[0]==category.source_category_id else 0.5 if ranked and ranked[0]==category.source_category_id else 0.0
    return {'confidence_heuristic':confidence,'protected':protected,'automatic_routing_candidate':bool(not protected and not critical and not urgent and confidence>=0.85 and getattr(category,'auto_resolution_allowed',False) and source_row and source_row.get('auto_resolution_allowed')=='TRUE'),'auto_close_allowed':False,'human_review_required':True}

def master_priority(category,description):
    if category.sensitive or category.identity_hiding or protected_description(description): return 'critical'
    row=next((r for r in source()['grievance_category_master.csv'] if r['category_id']==category.source_category_id),None)
    # The active imported record takes precedence over the original CSV fallback.
    metadata=getattr(category,'policy_metadata',None) or {}
    record=metadata.get('record') or row or {}
    value=record.get('default_priority','normal').lower()
    return value if value in ('low','medium','high','critical','normal') else 'normal'

def urgency(description):
    from unicodedata import normalize
    value=normalize('NFKC',description).casefold()
    terms=('urgent','immediately','emergency','तातडी','तात्काळ','तुरंत','आपातकाल','तत्काल')
    return 'urgent_review' if protected_description(description) or any(t in value for t in terms) else 'routine_review'

@lru_cache(maxsize=128)
def historical_duration(category):
    values=[]
    for row in source()['mock_grievance_history.csv']:
        if row['category_id']!=category or row['data_origin']!='SYNTHETIC_DEMO' or row['sensitive']!='FALSE' or row['identity_hiding']!='FALSE': continue
        try: days=(datetime.strptime(row['resolution_date'],'%d-%m-%Y')-datetime.strptime(row['submission_date'],'%d-%m-%Y')).days
        except ValueError: continue
        if days>=0: values.append(days)
    return (median(values),len(values)) if len(values)>=5 else (None,len(values))

def similarity(a,b):
    x,y=tokens(a),tokens(b)
    return len(x&y)/sqrt(len(x)*len(y)) if x and y else 0.0

@lru_cache(maxsize=1)
def embedding_model(path):
    # Optional operator-installed multilingual model; offline only.
    from sentence_transformers import SentenceTransformer
    from pathlib import Path
    if not Path(path).is_dir(): raise ValueError('Local embedding model directory required')
    return SentenceTransformer(path,local_files_only=True,trust_remote_code=False)

@lru_cache(maxsize=128)
def historical_vectors(path,category):
    rows=[r for r in source()['mock_grievance_history.csv'] if r['category_id']==category and r['data_origin']=='SYNTHETIC_DEMO' and r['sensitive']==r['identity_hiding']=='FALSE']
    if not rows:return rows,[]
    return rows,embedding_model(path).encode([r['complaint_text'] for r in rows],normalize_embeddings=True)

def semantic_evidence(description,category,limit=5):
    if not settings.local_embedding_model_path: return []
    rows,vectors=historical_vectors(settings.local_embedding_model_path,category)
    if not rows:return []
    query=embedding_model(settings.local_embedding_model_path).encode([description],normalize_embeddings=True)[0]
    scores=[float(query@v) for v in vectors]
    return [{'source_reference':rows[i]['grievance_id'],'similarity':round(scores[i],4),'historical_resolution':rows[i]['resolution_text'],'basis':'local_semantic_embedding'} for i in sorted(range(len(rows)),key=lambda i:-scores[i])[:limit]]
