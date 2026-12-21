"""Read only metadata from the supported Langfuse Cloud observations API."""
import os
import json
import re
from datetime import datetime, timezone, timedelta
from urllib.parse import urlencode
from urllib.request import Request, build_opener, HTTPRedirectHandler

class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None

def trace_visible(trace_id):
    if not isinstance(trace_id,str) or not re.fullmatch(r'[a-f0-9]{32}',trace_id):
        return False
    return any(row.get('traceId')==trace_id for row in observations(trace_id) if isinstance(row,dict))


def observations(trace_id=None):
    host=os.getenv('LANGFUSE_BASE_URL','https://cloud.langfuse.com').rstrip('/')
    if host not in {'https://cloud.langfuse.com','https://us.cloud.langfuse.com','https://jp.cloud.langfuse.com'}:
        raise ValueError('Unsupported Langfuse cloud endpoint')
    now=datetime.now(timezone.utc)
    query=urlencode({**({'traceId':trace_id} if trace_id else {}),'fields':'core' if trace_id else 'core,basic','limit':10 if trace_id else 100,
        'fromStartTime':(now-timedelta(hours=1 if trace_id else 24)).isoformat(),'toStartTime':(now+timedelta(minutes=1)).isoformat()})
    req=Request(host+'/api/public/v2/observations?'+query,headers={
        'Authorization':'Bearer '+os.environ['LANGFUSE_SECRET_KEY'],
        'langfuse-project-id':os.environ['LANGFUSE_PUBLIC_KEY']})
    with build_opener(NoRedirect()).open(req,timeout=8) as response:
        data=json.loads(response.read(262144))
    return data.get('data', [])


def audit_recent():
    """One bounded metadata read per worker startup, never log remote payloads."""
    from backend.app.agents.tracing import STAGES, logger
    try:
        names = {row['name'] for row in observations() if isinstance(row, dict)
                 and row.get('name') in STAGES and row.get('traceId')}
        logger.info('langfuse_verified_stages=%s', ','.join(sorted(names)) or 'none')
    except Exception as exc:
        logger.warning('langfuse_stage_check_unavailable type=%s', type(exc).__name__)
