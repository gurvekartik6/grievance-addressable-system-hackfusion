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
    print("Production readiness, anonymous authorization, CORS and frontend checks passed")

if __name__ == "__main__":
    main()
