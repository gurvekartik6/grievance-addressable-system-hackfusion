from fastapi import APIRouter,Depends,HTTPException,Query,Request,Response
from backend.app.core.auth import principal
from backend.app.infrastructure.database.session import get_db_session
from backend.app.schemas.simulation import SimulatedMessage
from backend.app.services.communication_inbox import receive,history
from backend.app.services.demo_identity import enabled

router=APIRouter()
def local_only(request):
    if not enabled() or not request.client or request.client.host not in ('127.0.0.1','::1','localhost','testclient'):
        raise HTTPException(404,'Unavailable')

@router.post('/demo/communication/inbox')
async def inbox(data:SimulatedMessage,request:Request,response:Response,actor=Depends(principal),db=Depends(get_db_session)):
    local_only(request)
    response.headers['Cache-Control']='no-store'
    return await receive(db,actor,data)

@router.get('/demo/communication/inbox')
async def list_inbox(request:Request,response:Response,offset:int=Query(0,ge=0),limit:int=Query(20,ge=1,le=50),actor=Depends(principal),db=Depends(get_db_session)):
    local_only(request)
    response.headers['Cache-Control']='no-store'
    return await history(db,actor,offset,limit)
