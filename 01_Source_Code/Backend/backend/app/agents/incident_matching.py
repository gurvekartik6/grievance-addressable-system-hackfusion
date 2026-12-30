"""Conservative candidate matching. Scores are not calibrated probabilities."""
from sqlalchemy import func, literal_column
from backend.app.agents.local_intelligence import similarity,embedding_model

def locality_key(column):
    # Same SQL projection on both stored and selected locality values.
    # Do not infer aliases, coordinates or jurisdiction from free-form addresses.
    return func.lower(func.btrim(func.regexp_replace(func.normalize(column,literal_column('NFKC')),r'\s+',' ','g')))

def lexical_scores(description,others):
    return [similarity(description,value) for value in others]

def semantic_scores(path,description,others):
    if not others:return []
    model=embedding_model(path)
    vectors=model.encode([description,*others],normalize_embeddings=True)
    query=vectors[0]
    return [max(0.0,min(1.0,float(query@vector))) for vector in vectors[1:]]
