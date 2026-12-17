from fastapi import APIRouter,Depends,HTTPException,Request,Response
from pydantic import BaseModel,ConfigDict,Field,SecretStr
from backend.app.infrastructure.database.session import get_db_session
from backend.app.services.demo_identity import enabled,authenticate,renew
from backend.app.core.auth import bearer
from fastapi.security import HTTPAuthorizationCredentials
from backend.app.core.rate_limits import take_quota
from collections import OrderedDict
from time import monotonic
router=APIRouter()
attempts=OrderedDict()
class Login(BaseModel):
    model_config=ConfigDict(extra='forbid')
    email:str=Field(min_length=3,max_length=254)
    password:SecretStr
@router.post('/demo/login')
async def login(data:Login,request:Request,response:Response,db=Depends(get_db_session)):
    if not enabled(): raise HTTPException(404,'Unavailable')
    # The local demonstration server must bind to loopback; no production route.
    if not request.client or request.client.host not in ('127.0.0.1','::1','localhost','testclient'): raise HTTPException(404,'Unavailable')
    pwd=data.password.get_secret_value()
    if len(pwd)>256: raise HTTPException(401,'Invalid credentials')
    now=monotonic()
    key=request.client.host
    start,count=attempts.get(key,(now,0))
    if now-start>60: start,count=now,0
    if count>=30: raise HTTPException(429,'Retry later')
    attempts[key]=(start,count+1)
    token=await authenticate(db,data.email,pwd)
    if not token: raise HTTPException(401,'Invalid credentials')
    response.headers['Cache-Control']='no-store'
    return {'access_token':token,'token_type':'Bearer'}


@router.post('/demo/renew')
async def renew_session(request:Request,response:Response,credentials:HTTPAuthorizationCredentials|None=Depends(bearer),db=Depends(get_db_session)):
    if not enabled() or not request.client or request.client.host not in ('127.0.0.1','::1','localhost','testclient'):
        raise HTTPException(404,'Unavailable')
    if not credentials:raise HTTPException(401,'Invalid access token')
    token=await renew(db,credentials.credentials)
    if not token:raise HTTPException(401,'Session renewal unavailable')
    response.headers['Cache-Control']='no-store'
    return {'access_token':token,'token_type':'Bearer'}
