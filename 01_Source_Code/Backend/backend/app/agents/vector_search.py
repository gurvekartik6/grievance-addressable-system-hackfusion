"""Read-only pgvector query contract. Index provisioning is a separate step."""
import math
from sqlalchemy import text

async def search(session, vector, category_id, model, limit=5):
    if len(vector)!=768 or any(type(v) not in (int,float) or not math.isfinite(v) for v in vector) or not any(vector) or not 1<=limit<=10:
        raise ValueError('Invalid vector or limit')
    result = await session.execute(text("""SELECT e.source_reference, e.content_hash, 1-(v.embedding <=> CAST(:vector AS vector)) AS similarity
      FROM synthetic_evidence_embeddings v JOIN evidence_records e ON e.id=v.evidence_id
      WHERE v.model=:model AND v.content_hash=e.content_hash AND e.source_type='SYNTHETIC_DEMO' AND e.subject_type='synthetic_history'
      AND e.provenance->'record'->>'category_id'=:category
      AND e.provenance->'record'->>'sensitive'='FALSE'
      AND e.provenance->'record'->>'identity_hiding'='FALSE'
      AND EXISTS (SELECT 1 FROM grievance_categories c WHERE c.source_category_id=:category
          AND NOT c.sensitive AND NOT c.identity_hiding
          AND c.policy_metadata->'record'->>'sensitive'='FALSE'
          AND c.policy_metadata->'record'->>'identity_hiding'='FALSE'
          AND coalesce(c.policy_metadata->>'dataset_version','')=coalesce(e.provenance->>'dataset_version',''))
      ORDER BY v.embedding <=> CAST(:vector AS vector), e.id LIMIT :limit"""), {'vector':str(vector),'model':model,'category':category_id,'limit':limit})
    return [dict(r) for r in result.mappings()]
