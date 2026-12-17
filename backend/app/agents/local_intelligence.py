"""Local inference: calibrated labels are not claimed for heuristic scores."""
from functools import lru_cache
from datetime import datetime
from statistics import median
from math import sqrt
from backend.app.agents.assistance import protected_description,normalize_label,LABEL_ALIASES,imported_terms
from backend.app.agents.retrieval import tokens
from backend.app.core.config import settings
from scripts.data_validation.loader import load_all_datasets

@lru_cache(maxsize=1)
def source():
    return load_all_datasets()

def policy_signal(description,category,source_row):
    record=(getattr(category,'policy_metadata',None) or {}).get('record') or source_row or {}
    critical=str(record.get('default_priority','')).lower()=='critical'
    urgent=urgency(description)=='urgent_review'
    protected=bool(category.sensitive or category.identity_hiding or protected_description(description) or not record or str(record.get('sensitive','')).upper()!='FALSE' or str(record.get('identity_hiding','')).upper()!='FALSE')
    value=normalize_label(description)
    label=normalize_label(record.get('subcategory') or getattr(category,'name',''))
    terms=LABEL_ALIASES.get(label,())
    matches=any(term and term in value for term in terms) or bool(label and label in value)
    conflicting=any(other!=label and any(term in value for term in aliases) for other,aliases in LABEL_ALIASES.items())
    confidence=0.9 if matches and label in LABEL_ALIASES and not conflicting else 0.5 if matches else 0.0
    return {'confidence_heuristic':confidence,'protected':protected,'urgent':urgent,'automatic_routing_candidate':bool(not protected and not critical and not urgent and confidence>=0.85 and getattr(category,'auto_resolution_allowed',False) and str(record.get('auto_resolution_allowed','')).upper()=='TRUE'),'auto_close_allowed':False,'human_review_required':True}

def master_priority(category,description):
    if category.sensitive or category.identity_hiding or protected_description(description): return 'critical'
    metadata=getattr(category,'policy_metadata',None) or {}
    record=metadata.get('record') or {}
    value=str(record.get('default_priority','normal')).lower()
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


def advisory_sentiment(description, language, *, protected=False):
    """Explicit phrase signals only, not a calibrated emotion or credibility model."""
    from unicodedata import normalize
    import re
    if protected:
        return {'label': None, 'basis': 'protected_case', 'calibrated': False}
    phrases = {
        'en': (('frustrated', 'disappointed', 'unhappy'), ('satisfied', 'thank you', 'grateful')),
        'hi': (('निराश', 'असंतुष्ट', 'परेशान'), ('संतुष्ट हूँ', 'धन्यवाद', 'आभारी')),
        'mr': (('निराश', 'असमाधानी', 'त्रस्त'), ('समाधानी आहे', 'धन्यवाद', 'आभारी')),
        'gu': (('નિરાશ', 'અસંતુષ્ટ', 'પરેશાન'), ('સંતુષ્ટ છું', 'આભાર')),
        'te': (('నిరాశ', 'అసంతృప్తి', 'విసుగు'), ('సంతృప్తిగా ఉన్నాను', 'ధన్యవాదాలు')),
    }
    lang = (language or '').lower().split('-')[0]
    if lang not in phrases:
        return {'label': None, 'basis': 'unsupported_language', 'calibrated': False}
    value = normalize('NFKC', description or '').casefold()
    negative, positive = phrases[lang]
    def contains(phrase):
        # Unicode letter/mark boundaries avoid matching embedded words.
        import unicodedata
        for match in re.finditer(re.escape(normalize('NFKC', phrase).casefold()), value):
            left = value[match.start()-1] if match.start() else ''
            right = value[match.end()] if match.end() < len(value) else ''
            if not any(ch and (ch.isalnum() or unicodedata.category(ch).startswith('M')) for ch in (left, right)):
                return True
        return False
    neg, pos = any(map(contains, negative)), any(map(contains, positive))
    # Negation, sarcasm and mixed-language inference are not supported.
    label = 'mixed_signal' if neg and pos else 'negative_signal' if neg else 'positive_signal' if pos else None
    return {'label': label, 'basis': 'unvalidated_phrase_signal', 'calibrated': False}
