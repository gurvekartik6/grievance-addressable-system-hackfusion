"""Deterministic, content-addressed synthetic pack provenance; no complaint text in reports."""
import hashlib
import json
from scripts.data_validation.loader import load_all_datasets
from scripts.data_validation.validate import validate

def manifest(datasets):
    errors=validate(datasets)
    files={}
    for name,rows in sorted(datasets.items()):
        canonical=json.dumps(rows,ensure_ascii=False,sort_keys=True,separators=(',',':')).encode()
        files[name]={'rows':len(rows),'sha256':hashlib.sha256(canonical).hexdigest()}
    version=hashlib.sha256(json.dumps(files,sort_keys=True,separators=(',',':')).encode()).hexdigest()
    return {'schema_version':1,'dataset_version':version,'provenance':'SYNTHETIC_DEMO','files':files,'valid':not errors,'errors':errors}

def main():
    import argparse
    from pathlib import Path
    parser=argparse.ArgumentParser()
    parser.add_argument('--source-dir',type=Path)
    args=parser.parse_args()
    report=manifest(load_all_datasets(args.source_dir))
    print(json.dumps(report,indent=2))
    return int(not report['valid'])

if __name__=='__main__':
    raise SystemExit(main())
