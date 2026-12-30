"""Department name and database uniqueness regression tests."""
import os
from uuid import uuid4

import pytest

from backend.app.core.department_names import normalize_department_name
from scripts.data_validation.validate import validate


def test_normalizes_department_spacing():
    assert normalize_department_name('  Water\t  Supply  Department  ') == 'Water Supply Department'


def test_source_duplicate_department_names_are_rejected():
    def row(code, name):
        return {'department_id': code, 'department_name': name,
                'is_real_contact': 'FALSE', 'contact_email_demo': 'sample@example.invalid'}
    errors = validate({
        'department_directory.csv': [row('D002', 'Water Supply Department'),
                                     row('OTHER', ' water  supply DEPARTMENT ')],
        'grievance_category_master.csv': [],
        'mock_grievance_history.csv': [],
    })
    assert errors == ['OTHER: duplicate or empty department name']


@pytest.mark.asyncio
@pytest.mark.skipif(os.getenv('RUN_DB_INTEGRATION') != '1', reason='Disposable PostgreSQL only')
async def test_active_duplicate_rejected_by_database():
    from sqlalchemy.exc import IntegrityError
    from backend.app.core.config import settings
    from scripts.isolated_target import require_isolated_target
    from backend.app.infrastructure.database.session import AsyncSessionFactory
    from backend.app.infrastructure.database.engine import dispose_database_engine
    from backend.app.models.registry import Department

    require_isolated_target(settings.database_url)
    key = uuid4().hex
    try:
        async with AsyncSessionFactory() as db:
            db.add(Department(code='A'+key, name='Regression '+key))
            await db.flush()
            with pytest.raises(IntegrityError):
                async with db.begin_nested():
                    db.add(Department(code='B'+key, name='  REGRESSION   '+key.upper()+' '))
                    await db.flush()
            await db.rollback()
    finally:
        await dispose_database_engine()
