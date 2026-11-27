import asyncio
import hashlib
import pytest
from scripts.export_batches import write_batches

def test_batches(tmp_path):
    directory=tmp_path/'batches'
    manifest=asyncio.run(write_batches(directory))
    assert len(manifest)==34
    assert sum(x['records'] for x in manifest)==850
    assert all(hashlib.sha256((directory/x['file']).read_bytes()).hexdigest()==x['sha256'] for x in manifest)
    with pytest.raises(FileExistsError): asyncio.run(write_batches(directory))
