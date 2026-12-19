"""Read-only production checks; never sends credentials or citizen data."""
import json
from urllib.request import Request, urlopen
from urllib.error import HTTPError

BASE = "https://jansahayak-api-cm0q.onrender.com/api/v1"
ORIGIN = "https://grievance-addressable-system-hackfu.vercel.app"

def probe(path, expected, method="GET", headers=None):
    request = Request(BASE + path, method=method, headers=headers or {})
    try:
        response = urlopen(request, timeout=60)
    except HTTPError as exc:
        response = exc
    with response:
        assert response.status == expected, (path, response.status, expected)
        return response.headers, response.read(65536)

def check_session_endpoint():
    # No real credentials or tokens: verify deployed route fails closed and leaves an empty session untouched.
    url = ORIGIN + '/api/session'
    for headers in ({}, {'X-JanSahayak-Session':'1','Origin':'https://external.example','Sec-Fetch-Site':'cross-site'}):
        try:
            with urlopen(Request(url,headers=headers),timeout=30) as response:
                raise AssertionError(('Session request should be forbidden',response.status))
        except HTTPError as exc:
            assert exc.code==403, ('Session origin check',exc.code)
            assert 'no-store' in exc.headers.get('Cache-Control','')
    with urlopen(Request(url,headers={'X-JanSahayak-Session':'1','Sec-Fetch-Site':'same-origin'}),timeout=30) as response:
        assert response.status==200
        assert json.loads(response.read(4096))=={'token':None}
        assert 'no-store' in response.headers.get('Cache-Control','')
        # A delayed anonymous GET must never overwrite a newer, authenticated cookie.
        assert not any('jansahayak_session=' in v.lower() for v in response.headers.get_all('Set-Cookie', []))
    print('Production session endpoint: anonymous, origin and cache checks passed')


def main():
    probe("/health/live", 200)
    _, body = probe("/health/ready", 200)
    assert json.loads(body)["database"] == "connected"
    probe("/workspace/access", 401)
    headers, _ = probe("/workspace/access", 200, "OPTIONS", {
        "Origin": ORIGIN, "Access-Control-Request-Method": "GET",
        "Access-Control-Request-Headers": "authorization,content-type",
    })
    assert headers.get("Access-Control-Allow-Origin") == ORIGIN
    with urlopen(ORIGIN, timeout=60) as response:
        assert response.status == 200
        body = response.read(524288).lower()
        assert b"jansahayak" in body and b"public grievance services" in body, "Expected public homepage not returned"
    check_session_endpoint()
    print("Production readiness, anonymous authorization, CORS and frontend checks passed")

if __name__ == "__main__":
    main()
