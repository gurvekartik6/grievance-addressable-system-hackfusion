from types import SimpleNamespace
from backend.app.services.staff_email import normalize_email,verified_email
def test_verified_staff_email_claims():
    settings=SimpleNamespace(oidc_email_claim='email',oidc_email_verified_claim='email_verified')
    assert verified_email({'email':' Water@department.example.org ','email_verified':True},settings)=='water@department.example.org'
    for claims in ({'email':'staff@domain.org'},{'email':'staff@domain.org','email_verified':'true'},{'email':'demo-water@example.invalid','email_verified':True}):
        assert verified_email(claims,settings) is None
    assert normalize_email('someone@example.com') is None
    assert normalize_email('not an email') is None
