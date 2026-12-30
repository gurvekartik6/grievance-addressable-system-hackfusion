"""Local inference: calibrated labels are not claimed for heuristic scores."""
from functools import lru_cache
from math import sqrt
from backend.app.agents.assistance import protected_description,normalize_label,LABEL_ALIASES
from backend.app.agents.retrieval import tokens

def policy_signal(description,category,source_row):
    metadata=getattr(category,'policy_metadata',None)
    record=metadata.get('record') if isinstance(metadata,dict) else None
    if not isinstance(record,dict) or not record:
        record=source_row if isinstance(source_row,dict) else {}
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
    metadata=getattr(category,'policy_metadata',None)
    record=metadata.get('record') if isinstance(metadata,dict) else None
    if not isinstance(record,dict):return 'normal'
    value=str(record.get('default_priority','normal')).lower()
    return value if value in ('low','medium','high','critical','normal') else 'normal'

def urgency(description):
    from unicodedata import normalize
    value=normalize('NFKC',description or '').casefold()
    terms=('urgent','immediately','emergency','तातडी','तात्काळ','तुरंत','आपातकाल','तत्काल','tatkal','turant','jaldi','તાત્કાલિક','તાત્કાળ','తక్షణం','అత్యవసరం')
    return 'urgent_review' if protected_description(description) or any(t in value for t in terms) else 'routine_review'

def similarity(a,b):
    x,y=tokens(a),tokens(b)
    return len(x&y)/sqrt(len(x)*len(y)) if x and y else 0.0

from threading import Lock

_model_lock = Lock()


def embedding_model(path):
    # Serialize first load across the index worker and interactive inference.
    with _model_lock:
        return _load_embedding_model(path)


@lru_cache(maxsize=1)
def _load_embedding_model(path):
    # Optional operator-installed multilingual model; offline only.
    from sentence_transformers import SentenceTransformer
    from pathlib import Path
    if not Path(path).is_dir(): raise ValueError('Local embedding model directory required')
    return SentenceTransformer(path,local_files_only=True,trust_remote_code=False)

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
