from concurrent.futures import ThreadPoolExecutor
from backend.app.core import verified_identity as vi

def test_cache_isolated_and_deduplicated(monkeypatch):
    vi._cache.clear()
    vi._cooldowns.clear()
    calls=[]
    def fetch(issuer,token,subject):
        calls.append((issuer,token,subject))
        return 'verified@example.org'
    monkeypatch.setattr(vi,'_fetch_email',fetch)
    with ThreadPoolExecutor(max_workers=8) as pool:
        assert list(pool.map(lambda _:vi.userinfo_email('https://issuer.example','token-a','subject-a'),range(8))) == ['verified@example.org']*8
    assert len(calls)==1
    vi.userinfo_email('https://issuer.example','token-b','subject-a')
    vi.userinfo_email('https://issuer.example','token-a','subject-b')
    assert len(calls)==3

def test_cooldown_does_not_grant_identity(monkeypatch):
    vi._cache.clear()
    vi._cooldowns.clear()
    monkeypatch.setattr(vi,'_fetch_email',lambda *args: (_ for _ in ()).throw(AssertionError('unexpected fetch')))
    vi._cooldowns['https://issuer.example']=vi.time.monotonic()+15
    assert vi.userinfo_email('https://issuer.example','token','subject') is None
    vi._cooldowns.clear()
