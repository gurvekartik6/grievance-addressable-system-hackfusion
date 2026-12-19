from uuid import uuid4
from backend.app.core.auth import Principal
from backend.app.api.v1.endpoints.workspaces.common import capabilities, specialist_access


def test_specialist_navigation_is_grant_scoped():
    dept=uuid4()
    def actor(*codes):
        return Principal(frozenset((code,dept if code.startswith('review:') else None) for code in codes),uuid4())
    reviewer=actor('review:decide','review:sensitive')
    assert specialist_access(reviewer)=={'reviewer':True}
    assert not any(capabilities(reviewer).values())
    assert not reviewer.allows('review:decide',uuid4())
    assert not specialist_access(actor('citizen:self'))
    assert not specialist_access(actor('review:decide','execution:write'))
    assert not specialist_access(actor('field:assigned_only','review:decide'))
    assert specialist_access(actor('devops:read'))=={'monitor':True}
    assert specialist_access(actor('helpdesk:assist'))=={'helpdesk':True}
