from typing import Literal
from uuid import UUID
from fastapi import APIRouter,Depends,HTTPException,Response
from pydantic import BaseModel,ConfigDict,Field
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from backend.app.core.department_names import normalize_department_name, normalized_department_name_sql
from backend.app.core.auth import principal
from backend.app.infrastructure.database.session import get_db_session
from backend.app.api.v1.endpoints.enrollment import require_admin,enrollment_lock
from backend.app.services.staff_email import APPROVAL_SCOPE,DIRECTORY_SCOPE,normalize_email,key
from backend.app.models.registry import IdempotencyRecord,Department,User,AuditLog
router=APIRouter()
class Approval(BaseModel):
    model_config=ConfigDict(extra='forbid',str_strip_whitespace=True)
    email:str=Field(min_length=3,max_length=254)
    name:str=Field(min_length=1,max_length=160)
    portal:Literal['officer','department','admin','field','supervisor']
    department_id:UUID|None=None
@router.get('/admin/staff-email-approvals')
async def list_approvals(response:Response,actor=Depends(principal),db=Depends(get_db_session)):
    require_admin(actor);response.headers['Cache-Control']='no-store'
    rows=(await db.scalars(select(IdempotencyRecord).where(IdempotencyRecord.scope==APPROVAL_SCOPE).order_by(IdempotencyRecord.created_at.desc()).limit(200))).all()
    return [{'id':str(x.id),'status':x.status,**(x.response_snapshot or {})} for x in rows]
@router.post('/admin/staff-email-approvals',status_code=201)
async def approve(data:Approval,actor=Depends(principal),db=Depends(get_db_session)):
    require_admin(actor)
    email=normalize_email(data.email)
    if not email: raise HTTPException(422,'Valid operational email required')
    async with db.begin():
        await enrollment_lock(db)
        if data.portal=='admin':
            if data.department_id: raise HTTPException(422,'Invalid department scope')
        else:
            department=await db.get(Department,data.department_id) if data.department_id else None
            if not department or not department.is_active: raise HTTPException(422,'Active staff department required')
        if await db.scalar(select(User.id).where(User.email==email)): raise HTTPException(409,'Staff email already assigned')
        digest=key(email)
        row=await db.scalar(select(IdempotencyRecord).where(IdempotencyRecord.scope==APPROVAL_SCOPE,IdempotencyRecord.idempotency_key==digest).with_for_update())
        if row and row.status!='revoked': raise HTTPException(409,'Staff email already approved')
        snapshot={'email':email,'name':data.name,'portal':data.portal,'department_id':str(data.department_id) if data.department_id else None}
        if row: row.status='pending';row.response_snapshot=snapshot
        else:
            row=IdempotencyRecord(scope=APPROVAL_SCOPE,idempotency_key=digest,request_hash=digest,status='pending',response_snapshot=snapshot)
            db.add(row);await db.flush()
        db.add(AuditLog(actor_user_id=actor.user_id,actor_type='user',action='identity.staff_email_approved',subject_type='staff_email_approval',subject_id=row.id,after_snapshot={'portal':data.portal,'department_id':snapshot['department_id']}))
    return {'status':'pending'}
@router.post('/admin/staff-email-approvals/{approval_id}/revoke')
async def revoke(approval_id:UUID,actor=Depends(principal),db=Depends(get_db_session)):
    require_admin(actor)
    async with db.begin():
        await enrollment_lock(db)
        row=await db.scalar(select(IdempotencyRecord).where(IdempotencyRecord.id==approval_id,IdempotencyRecord.scope==APPROVAL_SCOPE).with_for_update())
        if not row or row.status!='pending': raise HTTPException(409,'Approval no longer pending')
        row.status='revoked'
        db.add(AuditLog(actor_user_id=actor.user_id,actor_type='user',action='identity.staff_email_revoked',subject_type='staff_email_approval',subject_id=row.id))
    return {'status':'revoked'}
@router.get('/admin/department-contact-directory')
async def directory(response:Response,actor=Depends(principal),db=Depends(get_db_session)):
    require_admin(actor);response.headers['Cache-Control']='no-store'
    rows=(await db.execute(select(IdempotencyRecord,Department.name).join(Department,Department.id==IdempotencyRecord.resource_id).where(IdempotencyRecord.scope==DIRECTORY_SCOPE).order_by(Department.name).limit(200))).all()
    return [{'department':name,**(row.response_snapshot or {})} for row,name in rows]

class NewDepartment(BaseModel):
    model_config=ConfigDict(extra='forbid',str_strip_whitespace=True)
    code:str=Field(min_length=2,max_length=40,pattern=r'^[A-Za-z0-9_-]+$')
    name:str=Field(min_length=2,max_length=180)
@router.post('/admin/staff-departments',status_code=201)
async def create_department(data:NewDepartment,actor=Depends(principal),db=Depends(get_db_session)):
    require_admin(actor)
    name=normalize_department_name(data.name)
    if len(name)<2: raise HTTPException(422,'Department name is required')
    try:
        async with db.begin():
            await enrollment_lock(db)
            if await db.scalar(select(Department.id).where(Department.code==data.code.upper())): raise HTTPException(409,'Department already exists')
            if await db.scalar(select(Department.id).where(Department.is_active.is_(True),normalized_department_name_sql(Department.name)==name.lower()).limit(1)): raise HTTPException(409,'A department with this name already exists. Select the existing department instead.')
            d=Department(code=data.code.upper(),name=name,is_active=True,is_real_contact=False)
            db.add(d);await db.flush()
            db.add(AuditLog(actor_user_id=actor.user_id,actor_type='user',action='department.created',subject_type='department',subject_id=d.id,after_snapshot={'code':d.code}))
            return {'id':str(d.id),'name':d.name,'code':d.code}
    except IntegrityError as exc:
        raise HTTPException(409,'Department conflicts with an existing record. Select the existing department instead.') from exc
