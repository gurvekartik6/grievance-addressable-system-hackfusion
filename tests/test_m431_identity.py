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
