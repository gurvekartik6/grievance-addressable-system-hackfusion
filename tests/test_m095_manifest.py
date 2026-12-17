"""Regenerate SQL batches and verify against the retained source manifest."""
import asyncio
import hashlib
import json
from pathlib import Path
from scripts.export_batches import write_batches

def test_import_manifest(tmp_path):
    source = Path(__file__).resolve().parents[1] / "data" / "import_batches"
    manifest = json.loads((source / "manifest.json").read_text())
    assert len(manifest) == 34
    assert sum(item["records"] for item in manifest) == 850
    regenerated = tmp_path / "regenerated"
    actual = asyncio.run(write_batches(regenerated, 25))
    assert actual == manifest
    for index, item in enumerate(manifest, 1):
        assert item["file"] == f"batch-{index:03}.sql"
        payload = (regenerated / item["file"]).read_bytes()
        assert hashlib.sha256(payload).hexdigest() == item["sha256"]
        assert payload.startswith(b"BEGIN;\n") and payload.endswith(b"COMMIT;\n")
