"""Bound request bodies before JSON parsing and retain the stricter photo proposal limit."""
from starlette.responses import JSONResponse

class ProposalLimitMiddleware:
    def __init__(self,app):
        self.app=app
    async def __call__(self,scope,receive,send):
        if scope['type']!='http' or scope.get('method') not in ('POST','PUT','PATCH','DELETE'):
            return await self.app(scope,receive,send)
        path=scope.get('path','')
        photo=path.endswith(('/resolution/propose','/submit-resolution'))
        site=path.endswith('/site-evidence')
        webhook='/webhooks/' in path
        limit=600000 if photo else 220000 if site else 131072 if webhook else 1048576
        async def reject():
            message='Resolution evidence exceeds the upload limit.' if photo else 'Request exceeds the upload limit.'
            await JSONResponse({'code':'REQUEST_TOO_LARGE','message':message,'request_id':scope.get('state',{}).get('request_id'),'details':{}},status_code=413)(scope,receive,send)
        headers=dict(scope.get('headers',[]))
        try:
            if int(headers.get(b'content-length',b'0'))>limit:return await reject()
        except ValueError:
            pass
        chunks=[]
        size=0
        while True:
            message=await receive()
            if message['type']=='http.disconnect':return
            chunk=message.get('body',b'')
            size+=len(chunk)
            if size>limit:return await reject()
            if chunk:chunks.append(chunk)
            if not message.get('more_body',False):break
        delivered=False
        async def replay():
            nonlocal delivered
            if delivered:return await receive()
            delivered=True
            return {'type':'http.request','body':b''.join(chunks),'more_body':False}
        return await self.app(scope,replay,send)
