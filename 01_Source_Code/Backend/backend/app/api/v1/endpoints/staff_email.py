from typing import Literal
from uuid import UUID
from fastapi import APIRouter,Depends,HTTPException,Response
from pydantic import BaseModel,ConfigDict,Field
from sqlalchemy import select,func
from sqlalchemy.exc import IntegrityError
from backend.app.core.department_names import normalize_department_name, normalized_department_name_sql
from backend.app.core.auth import principal
from backend.app.infrastructure.database.session import get_db_session
from backend.app.api.v1.endpoints.enrollment import require_admin,enrollment_lock
from backend.app.services.staff_email import APPROVAL_SCOPE,DIRECTORY_SCOPE,normalize_email,key,has_pending_invite
from backend.app.models.registry import IdempotencyRecord,Department,User,AuditLog
from backend.app.services.staff_roles import check_slot,department_scope,roster,change_status
router=APIRouter()
class Approval(BaseModel):
    model_config=ConfigDict(extra='forbid',str_strip_whitespace=True)
    email:str=Field(min_length=3,max_length=254)
    name:str=Field(min_length=1,max_length=160)
    portal:Literal['officer','department']
    protected:bool=False
    department_id:UUID|None=None
@router.get('/admin/staff-email-approvals')
async def list_approvals(response:Response,actor=Depends(principal),db=Depends(get_db_session)):
    require_admin(actor);response.headers['Cache-Control']='no-store'
    rows=(await db.scalars(select(IdempotencyRecord).where(IdempotencyRecord.scope==APPROVAL_SCOPE).order_by((IdempotencyRecord.status=='pending').desc(),IdempotencyRecord.created_at.desc()).limit(1000))).all()
    return [{'id':str(x.id),'status':x.status,**(x.response_snapshot or {})} for x in rows]
@router.post('/admin/staff-email-approvals',status_code=201)
async def approve(data:Approval,actor=Depends(principal),db=Depends(get_db_session)):
    if data.portal=='department':
        require_admin(actor)
        raise HTTPException(409,'Department administrators require a single-use email-bound invitation')
    if not actor.allows('intelligence:admin'):
        if department_scope(actor)!=data.department_id or data.portal!='officer' or data.protected:
            raise HTTPException(403,'Department officer approval required')
    email=normalize_email(data.email)
    if not email: raise HTTPException(422,'Valid operational email required')
    async with db.begin():
        await enrollment_lock(db)
        await check_slot(db,data.portal,data.department_id)
        if await db.scalar(select(User.id).where(func.lower(User.email)==email)): raise HTTPException(409,'Staff email already assigned')
        if await has_pending_invite(db,email):
            raise HTTPException(409,'Staff email already approved')
        digest=key(email)
        row=await db.scalar(select(IdempotencyRecord).where(IdempotencyRecord.scope==APPROVAL_SCOPE,IdempotencyRecord.idempotency_key==digest).with_for_update())
        if row and row.status!='revoked': raise HTTPException(409,'Staff email already approved')
        snapshot={'model':43,'protected':data.protected,'email':email,'name':data.name,'portal':data.portal,'department_id':str(data.department_id) if data.department_id else None}
        if row: row.status='pending';row.response_snapshot=snapshot
        else:
            row=IdempotencyRecord(scope=APPROVAL_SCOPE,idempotency_key=digest,request_hash=digest,status='pending',response_snapshot=snapshot)
            db.add(row);await db.flush()
        db.add(AuditLog(actor_user_id=actor.user_id,actor_type='user',action='identity.staff_email_approved',subject_type='staff_email_approval',subject_id=row.id,after_snapshot={'portal':data.portal,'department_id':snapshot['department_id']}))
    return {'status':'pending'}
@router.post('/admin/staff-email-approvals/{approval_id}/revoke')
async def revoke(approval_id:UUID,actor=Depends(principal),db=Depends(get_db_session)):
    async with db.begin():
        await enrollment_lock(db)
        row=await db.scalar(select(IdempotencyRecord).where(IdempotencyRecord.id==approval_id,IdempotencyRecord.scope==APPROVAL_SCOPE).with_for_update())
        if not row or row.status!='pending': raise HTTPException(409,'Approval no longer pending')
        if not actor.allows('intelligence:admin'):
            data=row.response_snapshot or {}
            if data.get('department_id')!=str(department_scope(actor)) or data.get('portal')!='officer' or data.get('protected'):
                raise HTTPException(403,'Department officer approval required')
        row.status='revoked'
        db.add(AuditLog(actor_user_id=actor.user_id,actor_type='user',action='identity.staff_email_revoked',subject_type='staff_email_approval',subject_id=row.id))
    return {'status':'revoked'}
@router.get('/admin/department-contact-directory')
async def directory(response:Response,actor=Depends(principal),db=Depends(get_db_session)):
    require_admin(actor);response.headers['Cache-Control']='no-store'
    r = IdempotencyRecord
    preferred = (select(r.id).where(r.scope==DIRECTORY_SCOPE, r.resource_id==Department.id)
        .order_by((r.status=='configured').desc(),r.updated_at.desc(),r.id)
        .correlate(Department).limit(1).scalar_subquery())
    rows = (await db.execute(select(r, Department.id, Department.name).select_from(Department)
        .join(r, r.id==preferred).where(Department.is_active.is_(True)).order_by(Department.name))).all()
    return [{'department_id':str(department_id),'department':name,**(row.response_snapshot or {})} for row,department_id,name in rows]

class DepartmentContactEmail(BaseModel):
    model_config=ConfigDict(extra='forbid',str_strip_whitespace=True)
    email:str=Field(min_length=3,max_length=254)

@router.put('/admin/staff-departments/{department_id}/contact-email')
async def set_department_contact_email(department_id:UUID,data:DepartmentContactEmail,actor=Depends(principal),db=Depends(get_db_session)):
    require_admin(actor)
    email=normalize_email(data.email)
    if not email: raise HTTPException(422,'Valid operational email required')
    async with db.begin():
        await enrollment_lock(db)
        department=await db.get(Department,department_id)
        if not department or not department.is_active: raise HTTPException(404,'Department unavailable')
        row=await db.scalar(select(IdempotencyRecord).where(
            IdempotencyRecord.scope==DIRECTORY_SCOPE,
            IdempotencyRecord.resource_id==department_id,
        ).order_by((IdempotencyRecord.status=='configured').desc(),
            IdempotencyRecord.updated_at.desc(),IdempotencyRecord.id).limit(1).with_for_update())
        snapshot=dict(row.response_snapshot or {}) if row else {}
        snapshot.update({
            'email':email,
            'source_id':department.source_department_id,
            'operational':True,
        })
        if row:
            row.request_hash=key(email)
            row.status='configured'
            row.response_snapshot=snapshot
        else:
            digest=key(department.source_department_id or 'department-contact:'+str(department_id))
            row=IdempotencyRecord(
                scope=DIRECTORY_SCOPE,
                idempotency_key=digest,
                request_hash=key(email),
                status='configured',
                resource_type='department',
                resource_id=department_id,
                response_snapshot=snapshot,
            )
            db.add(row)
            await db.flush()
        db.add(AuditLog(
            actor_user_id=actor.user_id,
            actor_type='user',
            action='department.contact_email_updated',
            subject_type='department',
            subject_id=department_id,
            after_snapshot={'operational':True},
        ))
    return {'department_id':str(department_id),'email':email,'operational':True}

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
            if await db.scalar(select(Department.id).where(func.upper(Department.code)==data.code.upper()).limit(1)): raise HTTPException(409,'Department code already exists')
            if await db.scalar(select(Department.id).where(Department.is_active.is_(True),normalized_department_name_sql(Department.name)==name.lower()).limit(1)): raise HTTPException(409,'Department name already exists')
            d=Department(code=data.code.upper(),name=name,is_active=True,is_real_contact=False)
            db.add(d);await db.flush()
            db.add(AuditLog(actor_user_id=actor.user_id,actor_type='user',action='department.created',subject_type='department',subject_id=d.id,after_snapshot={'code':d.code}))
            return {'id':str(d.id),'name':d.name,'code':d.code}
    except IntegrityError as exc:
        raise HTTPException(409,'Department already exists') from exc


@router.get('/department/officers')
async def team(response:Response,actor=Depends(principal),db=Depends(get_db_session)):
    response.headers['Cache-Control']='private, no-store'
    d=department_scope(actor)
    department=await db.get(Department,d)
    if not department or not department.is_active:
        raise HTTPException(403,'Department unavailable')
    r=IdempotencyRecord
    pending=(await db.scalars(select(r).where(r.scope==APPROVAL_SCOPE,r.status=='pending',
        r.response_snapshot['model'].astext=='43',r.response_snapshot['portal'].astext=='officer',
        r.response_snapshot['department_id'].astext==str(d)))).all()
    return {'department_id':str(d),'department_name':department.name,'officers':await roster(db,d),
        'pending':[{'id':str(x.id),**x.response_snapshot} for x in pending]}

class Status(BaseModel):
    model_config=ConfigDict(extra='forbid')
    active:bool

@router.post('/department/officers/{uid}/status')
async def officer_status(uid:UUID,data:Status,actor=Depends(principal),db=Depends(get_db_session)):
    async with db.begin():
        return await change_status(db,actor,uid,data.active)
