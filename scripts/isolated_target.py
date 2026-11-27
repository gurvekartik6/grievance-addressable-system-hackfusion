"""Fail closed for manually invoked database diagnostics/imports.
The operator must obtain the exact isolated endpoint from Neon branch metadata.
This is a host pin, not independent branch identity attestation.
"""
import os
from sqlalchemy.engine import make_url


def require_isolated_target(url):
    expected = os.getenv('JANSAHAYAK_TEST_DB_HOST', '')
    if not url or not expected or make_url(url).host != expected:
        raise ValueError('Explicit isolated database host required')
    if os.getenv('ENVIRONMENT') != 'testing':
        raise ValueError('Testing environment required')
