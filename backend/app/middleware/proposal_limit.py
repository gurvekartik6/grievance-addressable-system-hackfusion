"""Reject oversized resolution proposals before JSON parsing."""
from starlette.responses import JSONResponse

class ProposalLimitMiddleware:
    def __init__(self,app):
        self.app=app
    async def __call__(self,scope,receive,send):
        if scope['type']!='http' or scope.get('method')!='POST' or not scope.get('path','').endswith('/resolution/propose'):
            return await self.app(scope,receive,send)
        chunks=[]
        size=0
        while True:
            message=await receive()
            if message['type']=='http.disconnect':return
            chunk=message.get('body',b'')
            size+=len(chunk)
            if size>600000:
                return await JSONResponse({'code':'REQUEST_TOO_LARGE','message':'Resolution evidence exceeds the upload limit.','request_id':scope.get('state',{}).get('request_id'),'details':{}},status_code=413)(scope,receive,send)
            chunks.append(chunk)
            if not message.get('more_body',False):break
        delivered=False
        async def replay():
            nonlocal delivered
            if delivered:return await receive()
            delivered=True
            return {'type':'http.request','body':b''.join(chunks),'more_body':False}
        return await self.app(scope,replay,send)
