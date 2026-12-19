from types import SimpleNamespace
import pytest
from backend.app.services.staff_email import normalize_email,verified_email
def test_verified_staff_email_claims():
    settings=SimpleNamespace(oidc_email_claim='email',oidc_email_verified_claim='email_verified')
    assert verified_email({'email':' Water@department.example.org ','email_verified':True},settings)=='water@department.example.org'
    for claims in ({'email':'staff@domain.org'},{'email':'staff@domain.org','email_verified':'true'},{'email':'demo-water@example.invalid','email_verified':True}):
        assert verified_email(claims,settings) is None
    assert normalize_email('someone@example.com') is None
    assert normalize_email('not an email') is None


def test_staff_department_selector_returns_distinct_codes():
    import asyncio
    from unittest.mock import AsyncMock, MagicMock
    from uuid import uuid4
    from backend.app.api.v1.endpoints.enrollment import staff_departments

    actor=SimpleNamespace(user_id=uuid4(),allows=lambda _:True)
    original=SimpleNamespace(id=uuid4(),name='Water Supply Department',code='D002')
    manual=SimpleNamespace(id=uuid4(),name='Water Supply Department',code='WATER')
    db=MagicMock()
    db.scalars=AsyncMock(return_value=MagicMock(all=lambda:[original,manual]))
    rows=asyncio.run(staff_departments(actor=actor,db=db))
    assert rows==[
        {'id':str(original.id),'name':original.name,'code':'D002'},
        {'id':str(manual.id),'name':manual.name,'code':'WATER'},
    ]

def test_duplicate_department_name_is_rejected(monkeypatch):
    import asyncio
    from unittest.mock import AsyncMock, MagicMock
    from uuid import uuid4
    import pytest
    from fastapi import HTTPException
    from backend.app.api.v1.endpoints import staff_email

    actor=SimpleNamespace(user_id=uuid4(),allows=lambda _:True)
    db=MagicMock()
    db.scalar=AsyncMock(side_effect=[None,uuid4()])
    monkeypatch.setattr(staff_email,'enrollment_lock',AsyncMock())
    with pytest.raises(HTTPException) as exc:
        asyncio.run(staff_email.create_department(
            staff_email.NewDepartment(code='WATER',name=' water supply department '),
            actor=actor,db=db))
    assert exc.value.status_code==409
    db.add.assert_not_called()

def test_department_admin_email_requires_single_use_invitation():
    import asyncio
    from types import SimpleNamespace
    from uuid import uuid4
    import pytest
    from fastapi import HTTPException
    from backend.app.api.v1.endpoints.staff_email import Approval,approve

    actor=SimpleNamespace(user_id=uuid4(),allows=lambda _:True)
    with pytest.raises(HTTPException) as exc:
        asyncio.run(approve(
            Approval(email='dept@staff.example.org',name='Department admin',
                portal='department',department_id=uuid4()),
            actor=actor,db=None))
    assert exc.value.status_code==409

@pytest.mark.parametrize('email',[None,'different@staff.example.org'])
def test_department_invitation_rejects_nonmatching_verified_email(email):
    import asyncio
    from contextlib import asynccontextmanager
    from datetime import datetime,timezone,timedelta
    from types import SimpleNamespace
    from uuid import uuid4
    import pytest
    from fastapi import HTTPException
    from backend.app.api.v1.endpoints.enrollment import Enrollment,enroll

    department_id=uuid4()
    user=SimpleNamespace(id=uuid4(),is_active=True,is_service_account=False)
    invitation=SimpleNamespace(
        scope='staff_enrollment',
        status='pending',
        expires_at=datetime.now(timezone.utc)+timedelta(hours=1),
        response_snapshot={'model':43,'portal':'department','department_id':str(department_id),
            'email':'approved@staff.example.org'},
    )
    class Database:
        def __init__(self):
            self.results=iter([user,invitation,None])
        @asynccontextmanager
        async def begin(self):
            yield
        async def execute(self,*args,**kwargs):
            return None
        async def scalar(self,*args,**kwargs):
            return next(self.results)
        async def scalars(self,*args,**kwargs):
            return SimpleNamespace(all=lambda:['self_registered_citizen'])
        async def get(self,*args,**kwargs):
            return SimpleNamespace(id=department_id,is_active=True)

    actor=SimpleNamespace(
        user_id=user.id,
        verified_email=email,
        allows=lambda permission:permission=='citizen:self',
    )
    with pytest.raises(HTTPException) as exc:
        asyncio.run(enroll(
            Enrollment(portal='department',invitation='single-use-code-123456789012',display_name='Staff'),
            actor=actor,db=Database()))
    assert exc.value.status_code==403
