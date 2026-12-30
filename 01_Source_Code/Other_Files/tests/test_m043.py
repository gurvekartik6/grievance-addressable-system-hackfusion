import asyncio
from scripts.export_ingest_sql import export

def test_export_all_source_records():
    statements = asyncio.run(export())
    assert len(statements) == 850
    assert sum('INSERT INTO departments ' in s for s in statements) == 20
    assert sum('INSERT INTO grievance_categories ' in s for s in statements) == 30
    assert sum('INSERT INTO evidence_records ' in s for s in statements) == 800
    assert all('ON CONFLICT (id) DO NOTHING' in s for s in statements)
