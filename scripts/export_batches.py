"""Export bounded, individually transactional SQL batches and checksum manifest."""
import argparse
import asyncio
import hashlib
import json
from pathlib import Path
from scripts.export_ingest_sql import export

async def write_batches(directory, size=25):
    if not 1 <= size <= 100: raise ValueError('Batch size must be 1–100')
    statements = await export()
    directory.mkdir(parents=True, exist_ok=False)
    manifest = []
    for start in range(0, len(statements), size):
        batch = statements[start:start+size]
        payload = ('BEGIN;\nSET LOCAL standard_conforming_strings = on;\n'+';\n'.join(batch)+';\nCOMMIT;\n').encode()
        name = f'batch-{start//size+1:03}.sql'
        (directory/name).write_bytes(payload)
        manifest.append(dict(file=name, records=len(batch), sha256=hashlib.sha256(payload).hexdigest()))
    (directory/'manifest.json').write_text(json.dumps(manifest,indent=2),encoding='utf-8')
    return manifest

if __name__ == '__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('directory',type=Path)
    parser.add_argument('--size',type=int,default=25)
    args=parser.parse_args()
    print(f'Exported {len(asyncio.run(write_batches(args.directory,args.size)))} batches; no database writes')
