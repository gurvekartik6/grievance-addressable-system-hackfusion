"""Read-only GitHub Actions observations; fixed endpoints, bounded cache and schema."""
import asyncio
from datetime import datetime,timezone
import json
import re
from time import monotonic
from urllib.request import Request,build_opener,HTTPRedirectHandler
from backend.app.core.config import settings

WORKFLOWS={'foundation':'foundation.yml','dependency_lock':'dependency-lock.yml','security':'security-scan.yml'}
JOB_NAMES={'verify','postgres','frontend','dependency-security','isolated-acceptance','release-gate','resolve','resolve-frontend','resolve-production','resolve-development','resolve-semantic','commit-locks','python-dependencies','npm-dependencies','container-scan'}
STATES={'queued','in_progress','completed','waiting','requested','pending'}
RESULTS={'success','failure','cancelled','skipped','timed_out','neutral','action_required','stale','startup_failure'}
_cache=None
_cached_at=0.0
_lock=asyncio.Lock()

class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self,*args,**kwargs):return None

def sha(value):
    return value if isinstance(value,str) and re.fullmatch(r'[0-9a-f]{40,64}',value) else None

def timestamp(value):
    try:
        date=datetime.fromisoformat(value.replace('Z','+00:00'))
        return date.astimezone(timezone.utc).isoformat() if date.tzinfo else None
    except (AttributeError,TypeError,ValueError):return None

def get_json(path,repo,token):
    req=Request('https://api.github.com/repos/'+repo+path,headers={
        'Authorization':'Bearer '+token,'Accept':'application/vnd.github+json',
        'X-GitHub-Api-Version':'2022-11-28','User-Agent':'JanSahayak-DevOps'})
    with build_opener(NoRedirect()).open(req,timeout=4) as response:
        raw=response.read(524289)
    if len(raw)>524288:raise ValueError('Response too large')
    data=json.loads(raw)
    if not isinstance(data,dict):raise ValueError('Invalid response')
    return data

def read_workflow(key,file,repo,token):
    try:
        runs=get_json('/actions/workflows/'+file+'/runs?branch=main&per_page=1',repo,token).get('workflow_runs')
        if not isinstance(runs,list):raise ValueError()
        if not runs:return {'workflow':key,'state':'no_runs','jobs':[]}
        run=runs[0]
        rid=run.get('id')
        if type(rid) is not int or rid<1:raise ValueError()
        state=run.get('status');conclusion=run.get('conclusion')
        item={'workflow':key,'state':state if state in STATES else 'unknown',
            'conclusion':conclusion if conclusion in RESULTS else None,'sha':sha(run.get('head_sha')),
            'observed_at':timestamp(run.get('updated_at')),'url':'https://github.com/'+repo+'/actions/runs/'+str(rid),'jobs':[]}
        try:
            jobs=get_json('/actions/runs/'+str(rid)+'/jobs?per_page=50',repo,token).get('jobs',[])
            item['jobs']=[{'name':j['name'],'state':j['status'] if j.get('status') in STATES else 'unknown',
                'conclusion':j.get('conclusion') if j.get('conclusion') in RESULTS else None}
                for j in jobs if isinstance(j,dict) and j.get('name') in JOB_NAMES]
        except Exception:item['jobs_unavailable']=True
        return item
    except Exception:return {'workflow':key,'state':'unavailable','jobs':[]}

async def observations():
    global _cache,_cached_at
    token=settings.devops_github_token;repo=settings.devops_github_repository
    if not token or not re.fullmatch(r'[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+',repo):
        return {'state':'not_configured','workflows':[],'fetched_at':None}
    async with _lock:
        if _cache is not None and monotonic()-_cached_at<90:return _cache
        rows=await asyncio.gather(*(asyncio.to_thread(read_workflow,key,file,repo,token) for key,file in WORKFLOWS.items()))
        _cache={'state':'unavailable' if all(row['state']=='unavailable' for row in rows) else 'observed',
            'workflows':rows,'fetched_at':datetime.now(timezone.utc).isoformat()}
        _cached_at=monotonic()
        return _cache
