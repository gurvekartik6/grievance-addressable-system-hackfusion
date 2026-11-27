"""Configured HTTPS JWKS endpoint; never accept token-provided key URLs."""
from functools import lru_cache
from urllib.parse import urlsplit
import jwt

@lru_cache(maxsize=4)
def jwks_client(url):
    p = urlsplit(url)
    if p.scheme != 'https' or not p.hostname or p.username or p.password or p.fragment:
        raise ValueError('Invalid JWKS endpoint')
    return jwt.PyJWKClient(url, cache_jwk_set=True, lifespan=300, timeout=5)

def decode_access(token, settings):
    key = settings.oidc_public_key
    if settings.oidc_jwks_url:
        key = jwks_client(settings.oidc_jwks_url).get_signing_key_from_jwt(token).key
    return jwt.decode(token, key, algorithms=['RS256'], issuer=settings.oidc_issuer,
                      audience=settings.oidc_audience,
                      options={'require':['exp','iat','iss','aud','sub']})
