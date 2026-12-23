from copy import deepcopy
from fastapi.testclient import TestClient
from backend.app.main import app
from backend.app.core.config import settings
from scripts.data_validation.loader import load_all_datasets
from scripts.data_validation.validate import validate
from backend.app.models.base import Base
import backend.app.models


def test_source_data():
    data = load_all_datasets()
    assert sorted(map(len, data.values())) == [20, 30, 800]
    assert validate(data) == []


def test_invalid_reference():
    data = load_all_datasets()
    data['mock_grievance_history.csv'][0]['department_id'] = 'UNKNOWN'
    assert any('unknown department' in error for error in validate(data))


def test_sensitive_closure():
    data = load_all_datasets()
    row = next(r for r in data['mock_grievance_history.csv'] if r['sensitive'] == 'TRUE')
    row['ai_auto_closed'] = 'TRUE'
    assert any('unsafe historical closure' in error for error in validate(data))


def test_duplicate_id():
    data = load_all_datasets()
    rows = data['department_directory.csv']
    rows.append(deepcopy(rows[0]))
    assert any('invalid ID' in error for error in validate(data))


def test_metadata():
    assert len(Base.metadata.tables) == 47
    assert len(Base.metadata.sorted_tables) == 47


def test_liveness():
    with TestClient(app) as client:
        response = client.get('/api/v1/health/live')
        assert response.status_code == 200
        assert response.headers['x-request-id']
        assert response.json()['status'] == 'ok'


def test_readiness_unconfigured(monkeypatch):
    import backend.app.infrastructure.database.engine as db
    monkeypatch.setattr(db, 'engine', None)
    with TestClient(app) as client:
        assert client.get('/api/v1/health/ready').status_code == 503


def test_writes_fail_closed(monkeypatch):
    monkeypatch.setattr(settings, 'environment', 'production')
    with TestClient(app) as client:
        assert client.post('/api/v1/departments', json={}).status_code == 401
        assert client.patch('/api/v1/departments/00000000-0000-0000-0000-000000000000', json={}).status_code == 401
