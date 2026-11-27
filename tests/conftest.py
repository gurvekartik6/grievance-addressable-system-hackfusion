import os

def pytest_sessionstart(session):
    if os.getenv('RUN_DB_INTEGRATION') == '1':
        from backend.app.core.config import settings
        from scripts.isolated_target import require_isolated_target
        require_isolated_target(settings.database_url)
