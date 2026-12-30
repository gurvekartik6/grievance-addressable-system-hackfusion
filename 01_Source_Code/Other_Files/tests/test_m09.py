from fastapi.testclient import TestClient
from backend.app.main import app
from backend.app.core.oidc import jwks_client
import pytest

@pytest.mark.parametrize('url',['http://example.org/keys','https://user:pass@example.org/keys','https://example.org/#x'])
def test_jwks_endpoint_rejection(url):
    with pytest.raises(ValueError): jwks_client(url)

@pytest.mark.parametrize('method,header',[('PUT','authorization'),('POST','idempotency-key')])
def test_browser_preflight(method,header):
    with TestClient(app) as c:
        r=c.options('/api/v1/citizen/profile',headers={'Origin':'http://localhost:3000','Access-Control-Request-Method':method,'Access-Control-Request-Headers':header})
        assert r.status_code==200
