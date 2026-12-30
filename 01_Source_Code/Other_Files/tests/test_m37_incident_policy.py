from datetime import datetime,timezone,timedelta
from types import SimpleNamespace as NS
from uuid import uuid4
from backend.app.services.incident_coordination import compatible,eligible

def fixtures():
    c=NS(id=uuid4(),policy_metadata={'record':{'sensitive':'FALSE','identity_hiding':'FALSE'}},sensitive=False,identity_hiding=False)
    now=datetime.now(timezone.utc)
    attrs=dict(category_id=c.id,source_grievance_id=None,locality_code=' Ward  3 ',description='no water',is_sensitive=False,identity_hidden=False,status='assigned',submitted_at=now)
    return NS(id=uuid4(),**attrs),NS(id=uuid4(),**attrs),c

def test_confirmation_requires_current_compatible_cases():
    a,b,c=fixtures()
    b.locality_code='ward 3'
    assert compatible(a,b,c)
    b.status='resolved'
    assert not compatible(a,b,c)
    b.status='assigned';b.submitted_at+=timedelta(days=4)
    assert not compatible(a,b,c)

def test_protected_or_unverified_master_is_excluded():
    a,b,c=fixtures()
    b.description='exposed wire'
    assert not compatible(a,b,c)
    c.policy_metadata={}
    assert not eligible(a,c)
