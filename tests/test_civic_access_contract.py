"""Civic access release contracts. Database cases require the existing disposable DB guard."""
import asyncio
import os
from types import SimpleNamespace
from uuid import uuid4
from datetime import datetime,timezone,timedelta
import pytest
from fastapi import HTTPException
from pydantic import ValidationError
from sqlalchemy import select
from backend.app.core.auth import Principal
from backend.app.api.v1.endpoints.civic_access import Evidence,Assisted,Transfer
from backend.app.api.v1.endpoints.community import Publish,Subscribe
from backend.app.services.civic_access import citizen,helper,reviewer,ordinary

def test_permission_boundaries():
    uid,dep=uuid4(),uuid4()
    with pytest.raises(HTTPException):helper(Principal(frozenset({('citizen:self',None)}),uid))
    with pytest.raises(HTTPException):citizen(Principal(frozenset({('intelligence:admin',None)}),uid))
    scoped=Principal(frozenset({('review:decide',dep)}),uid)
    reviewer(scoped,dep)
    with pytest.raises(HTTPException):reviewer(scoped,uuid4())
    with pytest.raises(HTTPException):reviewer(Principal(frozenset({('review:decide',dep),('field:assigned_only',dep)}),uid),dep)

@pytest.mark.parametrize('body',[{'consent':False,'landmark':'Public road'},{'consent':1,'landmark':'Public road'},{'consent':True,'latitude':19.0},{'consent':True,'latitude':91,'longitude':77},{'consent':True,'latitude':float('nan'),'longitude':77},{'consent':True}])
def test_evidence_requires_explicit_consent_and_valid_payload(body):
    with pytest.raises(ValidationError):Evidence(**body)

def test_publication_requires_boolean_and_transfer_reason_is_allowlisted():
    with pytest.raises(ValidationError):Publish(enabled='yes')
    with pytest.raises(ValidationError):Subscribe(enabled=True,affected='true')
    with pytest.raises(ValidationError):Transfer(version=1,category_id=uuid4(),reason='arbitrary')
    assert Evidence(consent=True,latitude=19.123,longitude=77.123).consent is True

def test_protected_master_cannot_be_overridden():
    g=SimpleNamespace(is_sensitive=False,identity_hidden=False,description='Broken public streetlight')
    c=SimpleNamespace(sensitive=False,identity_hiding=False,policy_metadata={'record':{'sensitive':'TRUE','identity_hiding':'FALSE'}})
    assert not ordinary(g,c)

@pytest.mark.skipif(os.getenv('RUN_DB_INTEGRATION')!='1',reason='Disposable migrated PostgreSQL only')
def test_assisted_draft_is_owned_and_consent_is_single_use():
    from backend.app.infrastructure.database.session import AsyncSessionFactory
    from backend.app.infrastructure.database.engine import dispose_database_engine
    from backend.app.models.registry import User,Role,Permission,RolePermission,UserRole,Department,GrievanceCategory,GrievanceDraft
    from backend.app.schemas.citizen import DraftCreate
    from backend.app.services.civic_access import issue_consent,revoke_consent,assisted_create
    from backend.app.services.citizen_service import CitizenService
    async def run():
        owner,admin,dept,cat,role=uuid4(),uuid4(),uuid4(),uuid4(),uuid4()
        try:
            async with AsyncSessionFactory() as db:
                async with db.begin():
                    permission=await db.scalar(select(Permission).where(Permission.code=='citizen:self'))
                    if not permission:
                        permission=Permission(id=uuid4(),code='citizen:self');db.add(permission)
                    db.add_all([User(id=owner,display_name='Assisted test citizen'),User(id=admin,display_name='Assisted test operator'),Department(id=dept,code='dept-'+dept.hex,name=f'Test department {dept.hex}'),Role(id=role,code='role-'+role.hex,name='Test citizen')])
                    await db.flush()
                    db.add_all([RolePermission(role_id=role,permission_id=permission.id),UserRole(user_id=owner,role_id=role),GrievanceCategory(id=cat,code='cat-'+cat.hex,name='Streetlight',responsible_department_id=dept,sla_days=3,policy_metadata={'record':{'sensitive':'FALSE','identity_hiding':'FALSE'}})])
                owner_actor=Principal(frozenset({('citizen:self',None)}),owner)
                admin_actor=Principal(frozenset({('intelligence:admin',None)}),admin)
                grant=await issue_consent(db,owner_actor)
                draft=DraftCreate(language='en',draft_fields={'description':'Sample public streetlight fault','locality_reference':'Sample locality','category_candidate':cat})
                assert await assisted_create(db,admin_actor,grant['code'],draft)=={'status':'draft_ready'}
                with pytest.raises(HTTPException):await assisted_create(db,admin_actor,grant['code'],draft)
                async with db.begin():
                    rows=await CitizenService(db,owner).drafts()
                    assert len(rows)==1 and rows[0]['status']=='awaiting_citizen_confirmation'
                    assert not await CitizenService(db,admin).drafts()
                another=await issue_consent(db,owner_actor)
                await revoke_consent(db,owner_actor)
                with pytest.raises(HTTPException):await assisted_create(db,admin_actor,another['code'],draft)
        finally:await dispose_database_engine()
    asyncio.run(run())

@pytest.mark.skipif(os.getenv('RUN_DB_INTEGRATION')!='1',reason='Disposable migrated PostgreSQL only')
def test_jurisdiction_preserves_reference_deadline_and_requires_second_reviewer():
    from backend.app.infrastructure.database.session import AsyncSessionFactory
    from backend.app.infrastructure.database.engine import dispose_database_engine
    from backend.app.models.registry import User,Department,GrievanceCategory,Grievance,GrievanceDepartment,SLARecord,PolicyVersion
    from backend.app.services.civic_access import request_transfer,decide_transfer
    from backend.app.domain.policy import LEGACY
    async def run():
        a,b,d1,d2,c1,c2,gid=[uuid4() for _ in range(7)]
        submitted=datetime.now(timezone.utc);deadline=submitted+timedelta(days=2)
        try:
            async with AsyncSessionFactory() as db:
                async with db.begin():
                    db.add_all([User(id=a,display_name='Source reviewer'),User(id=b,display_name='Receiver reviewer'),Department(id=d1,code='d'+d1.hex,name=f'Source {d1.hex}'),Department(id=d2,code='d'+d2.hex,name=f'Target {d2.hex}')]);await db.flush()
                    db.add_all([GrievanceCategory(id=c1,code='c'+c1.hex,name='Street services',responsible_department_id=d1,sla_days=2),GrievanceCategory(id=c2,code='c'+c2.hex,name='Road service',responsible_department_id=d2,sla_days=5)]);await db.flush()
                    db.add_all([Grievance(id=gid,public_reference=gid.hex,category_id=c1,title='Road issue',description='Sample public road issue',status='triage',submitted_at=submitted,due_at=deadline),PolicyVersion(policy_key='category:'+str(c2),version=1,status='active',rules=LEGACY,effective_from=submitted-timedelta(minutes=1))]);await db.flush()
                    db.add_all([GrievanceDepartment(grievance_id=gid,department_id=d1,involvement_type='primary'),SLARecord(grievance_id=gid,target_at=deadline)])
                source=Principal(frozenset({('review:decide',d1),('review:decide',d2)}),a)
                receiver=Principal(frozenset({('review:decide',d2)}),b)
                result=await request_transfer(db,gid,source,Transfer(version=1,category_id=c2,reason='incorrect_department'))
                from uuid import UUID
                rid=UUID(result['id'])
                with pytest.raises(HTTPException):await decide_transfer(db,rid,source,'accept')
                assert (await decide_transfer(db,rid,receiver,'accept'))['status']=='accepted'
                async with db.begin():
                    g=await db.get(Grievance,gid)
                    assert g.public_reference==gid.hex and g.due_at==deadline and g.category_id==c2
                    assert g.status=='submitted'
                    route=await db.scalar(select(GrievanceDepartment).where(GrievanceDepartment.grievance_id==gid))
                    assert route.department_id==d2
        finally:await dispose_database_engine()
    asyncio.run(run())


def test_malformed_imported_policy_fails_closed():
    from backend.app.services.civic_access import category_ordinary
    for value in ({'record':None},{'record':[]},['unexpected'],{'record':{'sensitive':'FALSE'}}):
        assert not category_ordinary(SimpleNamespace(sensitive=False,identity_hiding=False,policy_metadata=value))
    assert category_ordinary(SimpleNamespace(sensitive=False,identity_hiding=False,policy_metadata={}))
