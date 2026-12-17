"""Export the same validated ingestion statements for SQL-only environments."""
import argparse
import asyncio
from pathlib import Path
from sqlalchemy.dialects import postgresql
from sqlalchemy.dialects.postgresql import insert
from scripts.import_records import reference_records
from scripts.data_validation.validate import validate
from scripts.data_validation.loader import load_all_datasets

class Collector:
    def __init__(self): self.statements = []
    def begin(self): return self
    async def __aenter__(self): return self
    async def __aexit__(self, *args): return False
    async def execute(self, statement):
        # JSONB values have no built-in literal renderer; quote via PostgreSQL syntax.
        import json
        from sqlalchemy.dialects.postgresql import JSONB
        class Dialect(postgresql.dialect): pass
        class LiteralJSON(JSONB):
            def literal_processor(self, dialect):
                return lambda value: "'" + json.dumps(value, ensure_ascii=True).replace("'", "''") + "'::jsonb"
        dialect = Dialect()
        dialect.colspecs = {**dialect.colspecs, JSONB: LiteralJSON}
        self.statements.append(str(statement.compile(dialect=dialect, compile_kwargs={'literal_binds': True})))

async def export():
    collector = Collector()
    datasets = load_all_datasets()
    if validate(datasets):
        raise ValueError('Invalid source dataset')
    for model, values in reference_records(datasets):
        await collector.execute(insert(model).values(**values).on_conflict_do_nothing(index_elements=['id']))
    return collector.statements

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('output', type=Path)
    args = parser.parse_args()
    statements = asyncio.run(export())
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text('BEGIN;\nSET LOCAL standard_conforming_strings = on;\n' + ';\n'.join(statements) + ';\nCOMMIT;\n', encoding='utf-8')
    print(f'Exported {len(statements)} statements; no database writes performed')

if __name__ == '__main__': main()
