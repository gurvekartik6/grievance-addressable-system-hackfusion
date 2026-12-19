"""Offline verification of the UserInfo fallback and scoped staff permissions."""

from io import BytesIO
from json import dumps
from uuid import uuid4
import pytest
from fastapi import HTTPException
from backend.app.core import verified_identity
from backend.app.core.auth import Principal
from backend.app.services.staff_roles import GRANTS, department_scope
from backend.app.api.v1.endpoints.workspaces.common import capabilities


@pytest.mark.parametrize(
    "sub,verified,expected",
    [
        ("person", True, "user@staff.local.org"),
        ("other", True, None),
        ("person", "true", None),
        ("person", False, None),
    ],
)
def test_subject_and_verified_claim_required(monkeypatch, sub, verified, expected):
    class Issuer:
        def open(self, request, timeout):
            assert request.full_url == "https://issuer.invalid/userinfo"
            return BytesIO(
                dumps(
                    {"sub": sub, "email_verified": verified, "email": "USER@staff.local.org"}
                ).encode()
            )

    monkeypatch.setattr(verified_identity, "build_opener", lambda *a: Issuer())
    assert verified_identity.userinfo_email("https://issuer.invalid/", "test", "person") == expected
    assert verified_identity.userinfo_email("http://issuer.invalid/", "test", "person") is None


def test_each_staff_member_has_one_portal_and_no_cross_department_management():
    d = uuid4()
    for role in GRANTS:
        scope = None if role == "admin" else d
        actor = Principal(frozenset((code, scope) for code in GRANTS[role]), uuid4())
        assert [name for name, allowed in capabilities(actor).items() if allowed] == [
            role.removeprefix("restricted_")
        ]
        if role == "department":
            assert department_scope(actor) == d
            assert not actor.allows("department:manage", uuid4())
        else:
            with pytest.raises(HTTPException):
                department_scope(actor)


@pytest.mark.parametrize("scope,audience,verified", [
    ("openid email", ["api"], None),
    ("openid", ["api"], None),
    ("", ["api", "https://issuer.invalid/userinfo"], None),
    ("", ["api"], None),
    ("openid email", ["api"], False),
])
def test_enrollment_rechecks_verified_identity_with_issuer(monkeypatch, scope, audience, verified):
    import asyncio
    from types import SimpleNamespace
    from fastapi.security import HTTPAuthorizationCredentials
    from backend.app.core import auth
    from backend.app.services import demo_identity

    monkeypatch.setattr(demo_identity, "enabled", lambda: False)
    for key, value in {"oidc_issuer": "https://issuer.invalid/", "oidc_audience": "api",
                       "oidc_public_key": "synthetic", "oidc_email_claim": "email",
                       "oidc_email_verified_claim": "email_verified"}.items():
        monkeypatch.setattr(auth.settings, key, value)
    claims = {"sub":"person", "scope":scope, "aud":audience}
    if verified is not None:
        claims["email_verified"] = verified
    monkeypatch.setattr(auth, "decode_access", lambda *args: claims)
    class Issuer:
        def open(self, request, timeout):
            assert request.full_url == "https://issuer.invalid/userinfo"
            return BytesIO(dumps({"sub":"person","email_verified":True,
                                  "email":"user@staff.local.org"}).encode())
    monkeypatch.setattr(verified_identity, "build_opener", lambda *args: Issuer())
    request = SimpleNamespace(url=SimpleNamespace(path="/api/v1/workspace/enroll"))
    subject = asyncio.run(auth.verify_token(
        HTTPAuthorizationCredentials(scheme="Bearer", credentials="synthetic"), request))
    assert subject == "person" and subject.email == "user@staff.local.org"


def test_userinfo_http_failure_does_not_leak_identity(monkeypatch, caplog):
    from urllib.error import HTTPError
    class Issuer:
        def open(self, request, timeout):
            raise HTTPError(request.full_url, 401, "private-token-detail", None, None)
    monkeypatch.setattr(verified_identity, "build_opener", lambda *args: Issuer())
    assert verified_identity.userinfo_email("https://issuer.invalid/", "private-token", "private-subject") is None
    assert "HTTP 401" in caplog.text
    assert "private-token" not in caplog.text and "private-subject" not in caplog.text
