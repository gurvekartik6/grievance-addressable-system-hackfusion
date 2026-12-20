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
    host=os.getenv('LANGFUSE_BASE_URL','https://cloud.langfuse.com').rstrip('/')
    if host not in {'https://cloud.langfuse.com','https://us.cloud.langfuse.com','https://jp.cloud.langfuse.com'}:
        raise ValueError('Unsupported Langfuse cloud endpoint')
    now=datetime.now(timezone.utc)
    query=urlencode({'traceId':trace_id,'fields':'core','limit':10,
        'fromStartTime':(now-timedelta(hours=1)).isoformat(),'toStartTime':(now+timedelta(minutes=1)).isoformat()})
    req=Request(host+'/api/public/v2/observations?'+query,headers={
        'Authorization':'Bearer '+os.environ['LANGFUSE_SECRET_KEY'],
        'langfuse-project-id':os.environ['LANGFUSE_PUBLIC_KEY']})
    with build_opener(NoRedirect()).open(req,timeout=8) as response:
        data=json.loads(response.read(262144))
    return any(row.get('traceId')==trace_id for row in data.get('data',[]) if isinstance(row,dict))
