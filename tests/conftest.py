import os

def pytest_sessionstart(session):
    # Never inherit production credentials/configuration for offline tests.
    if os.getenv('RUN_DB_INTEGRATION') == '1':
        from backend.app.core.config import settings
        from scripts.isolated_target import require_isolated_target
        require_isolated_target(settings.database_url)
    else:
        os.environ.update({
            'ENVIRONMENT': 'testing',
            'DATABASE_URL': '',
            'DATABASE_SSL': 'disable',
            'OIDC_ISSUER': '',
            'OIDC_AUDIENCE': '',
            'OIDC_PUBLIC_KEY': '',
            'OIDC_JWKS_URL': '',
            'OIDC_AUTO_PROVISION_CITIZENS': 'false',
            'CORS_ORIGINS': '["http://localhost:3000"]',
            'LANGFUSE_ENABLED': '0',
            'DEBUG': 'false',
        })
