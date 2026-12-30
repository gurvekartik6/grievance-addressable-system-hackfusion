import os

def pytest_sessionstart(session):
    # Never inherit production credentials/configuration for offline tests.
    isolated_acceptance = os.getenv('RUN_ISOLATED_ACCEPTANCE') == '1'
    database_integration = os.getenv('RUN_DB_INTEGRATION') == '1'
    if isolated_acceptance or database_integration:
        # Both acceptance modes require an explicitly pinned disposable DB.
        # Never relax the isolated-mode validator to make tests pass.
        from backend.app.core.config import settings
        from scripts.isolated_target import require_isolated_target
        require_isolated_target(settings.database_url)
        if isolated_acceptance and not settings.isolated_demo_mode:
            raise RuntimeError('Isolated acceptance requires ISOLATED_DEMO_MODE=true')
        if not isolated_acceptance and settings.isolated_demo_mode:
            raise RuntimeError('Run isolated account acceptance in its own database job')
    else:
        os.environ.update({
            'ENVIRONMENT': 'testing',
            'ISOLATED_DEMO_MODE': 'false',
            'DEMO_SIGNING_KEY': '',
            'SIMULATED_CHANNELS': 'false',
            'LOCAL_EMBEDDING_MODEL_PATH': '',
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
