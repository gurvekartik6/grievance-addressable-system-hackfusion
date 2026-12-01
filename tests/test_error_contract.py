from fastapi import FastAPI,HTTPException
from fastapi.testclient import TestClient
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy.exc import OperationalError,IntegrityError
from backend.app.core.error_handlers import register_exception_handlers
from backend.app.middleware.request_context import RequestContextMiddleware

def test_error_contract_and_redaction():
    app=FastAPI()
    app.add_middleware(RequestContextMiddleware)
    app.add_middleware(CORSMiddleware,allow_origins=['https://example.invalid'],expose_headers=['X-Request-ID','Retry-After'])
    register_exception_handlers(app)
    @app.get('/rule')
    async def rule(): raise HTTPException(409,'Officer designation and acknowledgement required')
    @app.get('/private')
    async def private(): raise HTTPException(403,'private-token')
    @app.get('/quota')
    async def quota(): raise HTTPException(429,'quota',headers={'Retry-After':'7'})
    @app.get('/database')
    async def database(): raise OperationalError('private-sql',{},Exception('private-connection'))
    @app.get('/conflict')
    async def conflict(): raise IntegrityError('private-sql',{},Exception('private-value'))
    @app.get('/unexpected')
    async def unexpected(): raise RuntimeError('private-exception')
    with TestClient(app) as client:
        for path,status in [('rule',409),('private',403),('quota',429),('database',503),('conflict',409),('unexpected',500),('missing',404)]:
            response=client.get('/'+path,headers={'Origin':'https://example.invalid'})
            assert response.status_code==status
            assert response.json()['request_id']==response.headers['x-request-id']
            assert response.headers['access-control-allow-origin']=='https://example.invalid'
            assert 'private-' not in response.text
        assert client.get('/rule').json()['message']=='Officer designation and acknowledgement required'
        assert client.get('/quota').headers['retry-after']=='7'
