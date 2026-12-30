"""Fuse verified lexical and dense rankings without inventing confidence."""
import math

def hybrid_rank(lexical, semantic, *, limit=5):
    if type(limit) is not int or not 1<=limit<=10:
        raise ValueError('Invalid fusion limit')
    merged={}
    for name,ranking in (('lexical',lexical),('semantic',semantic)):
        seen=set()
        for rank,ref in enumerate(ranking[:10],1):
            key=ref.get('source_reference') or ref.get('source_id')
            digest=ref.get('content_hash')
            if not isinstance(key,str) or not key or not isinstance(digest,str) or len(digest)!=64:
                continue
            if key in seen:continue
            seen.add(key)
            item=merged.setdefault(key,{'source_reference':key,'content_hash':digest,'fusion_score':0.0,'lexical_rank':None,'semantic_rank':None})
            if item['content_hash']!=digest:
                raise ValueError('Conflicting evidence hashes')
            item[name+'_rank']=rank
            item['fusion_score']+=1/(60+rank)
            value=ref.get('similarity') if name=='semantic' else ref.get('score')
            if type(value) in (float,int) and math.isfinite(value):
                item[name+'_score']=round(float(value),4)
            if name=='semantic':
                item['historical_resolution']=ref.get('historical_resolution')
    return sorted(merged.values(),key=lambda e:(-e['fusion_score'],e['source_reference']))[:limit]
