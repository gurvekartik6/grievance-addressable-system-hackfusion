from types import SimpleNamespace
from backend.app.services.governance import snapshot_matches

def test_review_policy_snapshot_drift():
    policy=SimpleNamespace(id='p',version=1)
    evaluation={'sensitive':False,'auto_close_allowed':False}
    snapshot={'policy_id':'p','policy_version':1,'department_id':'d',**evaluation}
    assert snapshot_matches(snapshot,policy,'d',evaluation)
    assert not snapshot_matches(snapshot,policy,'other',evaluation)
    assert not snapshot_matches(snapshot,policy,'d',{**evaluation,'sensitive':True})
    policy.version=2
    assert not snapshot_matches(snapshot,policy,'d',evaluation)
