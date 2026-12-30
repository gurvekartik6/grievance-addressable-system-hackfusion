"""Bounded process-local infrastructure metrics. No request content, IDs or route labels."""
from collections import deque
from datetime import datetime, timezone
from threading import Lock
from time import monotonic, time
import math

BUCKETS=(0.01,0.025,0.05,0.1,0.25,0.5,1,2.5,5,10,30,60)
CLASSES=('2xx','3xx','4xx','5xx','other')
STARTED=monotonic()
STARTED_AT=datetime.now(timezone.utc)
_lock=Lock()
_counts={key:0 for key in CLASSES}
_hist=[0]*len(BUCKETS)
_total=0.0
_inflight=0
_security={401:0,403:0,429:0}
_minutes=deque(maxlen=60)

def begin():
    global _inflight
    with _lock:_inflight+=1

def finish(status,seconds):
    global _total,_inflight
    seconds=max(0.0,float(seconds))
    if not math.isfinite(seconds):seconds=0.0
    key=f'{status//100}xx' if isinstance(status,int) and 200<=status<600 else 'other'
    minute=int(time()//60)
    with _lock:
        _inflight=max(0,_inflight-1)
        _counts[key]+=1
        if status in _security:_security[status]+=1
        _total+=seconds
        for index,limit in enumerate(BUCKETS):
            if seconds<=limit:_hist[index]+=1
        if not _minutes or _minutes[-1]['minute']!=minute:
            _minutes.append({'minute':minute,'requests':0,'server_errors':0,'seconds':0.0})
        point=_minutes[-1]
        point['requests']+=1
        point['server_errors']+=int(key=='5xx')
        point['seconds']+=seconds

def snapshot():
    cutoff=int(time()//60)-59
    with _lock:
        count=sum(_counts.values())
        points=[dict(x) for x in _minutes if x['minute']>=cutoff]
        threshold=math.ceil(count*0.95)
        p95=next((limit for limit,n in zip(BUCKETS,_hist) if n>=threshold),None) if count else None
        return {'started_at':STARTED_AT.isoformat(),'process_age_seconds':round(monotonic()-STARTED,1),
            'requests':count,'status_counts':dict(_counts),'inflight':_inflight,
            'server_errors':_counts['5xx'],'mean_ms':round(_total*1000/count,1) if count else None,
            'p95_upper_ms':p95*1000 if p95 is not None else None,
            'p95_above_max_bucket':bool(count and p95 is None),
            'security_counts':{str(k):v for k,v in _security.items()},
            'history':[{'at':datetime.fromtimestamp(p['minute']*60,timezone.utc).isoformat(),
                'requests':p['requests'],'server_errors':p['server_errors'],
                'mean_ms':round(p['seconds']*1000/p['requests'],1)} for p in points],
            'scope':'current_process_only'}

def prometheus_text():
    with _lock:
        counts=dict(_counts);hist=list(_hist);total=_total;inflight=_inflight;security=dict(_security)
    count=sum(counts.values())
    lines=['# HELP jansahayak_http_requests_total Completed HTTP responses by status class.',
           '# TYPE jansahayak_http_requests_total counter']
    lines += [f'jansahayak_http_requests_total{{status_class="{key}"}} {value}' for key,value in counts.items()]
    lines += ['# HELP jansahayak_http_duration_seconds HTTP response duration histogram.',
              '# TYPE jansahayak_http_duration_seconds histogram']
    lines += [f'jansahayak_http_duration_seconds_bucket{{le="{limit:g}"}} {n}' for limit,n in zip(BUCKETS,hist)]
    lines += [f'jansahayak_http_duration_seconds_bucket{{le="+Inf"}} {count}',
              f'jansahayak_http_duration_seconds_count {count}',f'jansahayak_http_duration_seconds_sum {total}',
              '# TYPE jansahayak_http_inflight gauge',f'jansahayak_http_inflight {inflight}',
              '# TYPE jansahayak_process_age_seconds gauge',f'jansahayak_process_age_seconds {monotonic()-STARTED}',
              '# TYPE jansahayak_http_security_responses_total counter']
    lines += [f'jansahayak_http_security_responses_total{{code="{key}"}} {n}' for key,n in security.items()]
    from backend.app.infrastructure.database.engine import engine
    if engine is not None:
        try:
            pool=engine.pool
            lines += ['# TYPE jansahayak_db_pool_checked_out gauge',f'jansahayak_db_pool_checked_out {pool.checkedout()}',
                      '# TYPE jansahayak_db_pool_size gauge',f'jansahayak_db_pool_size {pool.size()}']
        except Exception:pass
    return '\n'.join(lines)+'\n'
