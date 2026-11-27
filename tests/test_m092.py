import pytest
from scripts.isolated_target import require_isolated_target

def test_isolated_target(monkeypatch):
    monkeypatch.setenv('ENVIRONMENT','testing')
    monkeypatch.setenv('JANSAHAYAK_TEST_DB_HOST','test.example')
    require_isolated_target('postgresql://test.example/db')
    with pytest.raises(ValueError):
        require_isolated_target('postgresql://main.example/db')
    monkeypatch.setenv('ENVIRONMENT','production')
    with pytest.raises(ValueError):
        require_isolated_target('postgresql://test.example/db')
