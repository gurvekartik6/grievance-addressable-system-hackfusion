"""Read-only comparison of live public tables, columns, types and nullability."""
import asyncio
from sqlalchemy import inspect
from sqlalchemy.dialects import postgresql
from backend.app.models.registry import ALL_MODELS
from backend.app.models.base import Base
from backend.app.infrastructure.database.engine import engine

def compare(connection):
    inspector = inspect(connection)
    expected = Base.metadata.tables
    tables = set(inspector.get_table_names(schema='public'))
    checkpoints = {'checkpoints', 'checkpoint_blobs', 'checkpoint_writes', 'checkpoint_migrations'}
    actual = tables - {'alembic_version', 'synthetic_evidence_embeddings', 'public_grievance_search_documents'} - checkpoints
    issues = [f'missing table: {t}' for t in sorted(set(expected)-actual)]
    issues += [f'extra table: {t}' for t in sorted(actual-set(expected))]
    for name in sorted(actual & set(expected)):
        columns = {c['name']: c for c in inspector.get_columns(name,schema='public')}
        for col in expected[name].columns:
            other = columns.pop(col.name,None)
            if other is None: issues.append(f'missing column: {name}.{col.name}'); continue
            if col.nullable != other['nullable']: issues.append(f'nullability: {name}.{col.name}')
            if col.type.compile(dialect=postgresql.dialect()) != other['type'].compile(dialect=postgresql.dialect()): issues.append(f'type: {name}.{col.name}')
        issues.extend(f'extra column: {name}.{c}' for c in columns)
    # This publication search projection is migration-managed SQL, not an ORM model.
    # Validate its presence and required contract separately instead of treating it as an
    # unexpected table in the ORM metadata comparison.
    if not inspector.has_table("public_grievance_search_documents", schema="public"):
        issues.append("missing table: public_grievance_search_documents")
    else:
        public_columns = {c["name"]: c for c in inspector.get_columns("public_grievance_search_documents", schema="public")}
        required_public_columns = {"id", "grievance_id", "public_id", "category", "locality",
            "approved_summary", "publication_status", "reviewed_at", "withdrawn_at",
            "search_vector", "created_at", "updated_at", "summary_embedding",
            "embedding_model", "summary_reviewed_by"}
        missing_public = required_public_columns - set(public_columns)
        if missing_public:
            issues.append("missing public search columns: " + ", ".join(sorted(missing_public)))
        checks = {item["name"] for item in inspector.get_check_constraints("public_grievance_search_documents", schema="public")}
        if not {"ck_public_grievance_search_status", "ck_public_grievance_search_summary"} <= checks:
            issues.append("public search publication constraints mismatch")
        indexes = {item["name"] for item in inspector.get_indexes("public_grievance_search_documents", schema="public")}
        if not {"ix_public_grievance_search_vector", "ix_public_grievance_search_locality_category"} <= indexes:
            issues.append("public search indexes mismatch")
    if not inspector.has_table("synthetic_evidence_embeddings", schema="public"):
        issues.append("missing table: synthetic_evidence_embeddings")
    else:
        # PostgreSQL's vector extension is not registered with SQLAlchemy's inspector.
        # Read catalog nullability directly and check the vector dimension below.
        from sqlalchemy import text
        cols = connection.execute(text("""
            SELECT attname, attnotnull FROM pg_attribute
            WHERE attrelid = 'public.synthetic_evidence_embeddings'::regclass
              AND attnum > 0 AND NOT attisdropped
        """)).all()
        cols = dict(cols)
        if set(cols) != {"evidence_id", "model", "content_hash", "embedding"} or not all(cols.values()):
            issues.append("embedding columns or nullability mismatch")
        if inspector.get_pk_constraint("synthetic_evidence_embeddings", schema="public")["constrained_columns"] != ["evidence_id", "model"]:
            issues.append("embedding primary key mismatch")
        fk = inspector.get_foreign_keys("synthetic_evidence_embeddings", schema="public")
        if not any(f["constrained_columns"] == ["evidence_id"] and f["referred_table"] == "evidence_records" and f["referred_columns"] == ["id"] and f.get("options", {}).get("ondelete") == "CASCADE" for f in fk):
            issues.append("embedding foreign key mismatch")
        vector_type = connection.scalar(text("SELECT format_type(atttypid, atttypmod) FROM pg_attribute WHERE attrelid = 'public.synthetic_evidence_embeddings'::regclass AND attname = 'embedding'"))
        if vector_type != "vector(768)": issues.append("embedding dimension mismatch")
    present = tables & checkpoints
    if present and present != checkpoints:
        issues.append('Incomplete LangGraph checkpoint schema')
    if present == checkpoints:
        for name, keys in {'checkpoints': ['thread_id', 'checkpoint_ns', 'checkpoint_id'], 'checkpoint_blobs': ['thread_id', 'checkpoint_ns', 'channel', 'version'], 'checkpoint_writes': ['thread_id', 'checkpoint_ns', 'checkpoint_id', 'task_id', 'idx'], 'checkpoint_migrations': ['v']}.items():
            if inspector.get_pk_constraint(name, schema='public')['constrained_columns'] != keys:
                issues.append(f'Checkpoint primary key mismatch: {name}')
    return issues

async def main():
    from backend.app.core.config import settings
    from scripts.isolated_target import require_isolated_target
    require_isolated_target(settings.database_url)
    if engine is None: raise RuntimeError('DATABASE_URL required')
    try:
        async with engine.connect() as connection:
            issues = await connection.run_sync(compare)
        print('\n'.join(issues) if issues else 'Table and column comparison passed')
        if issues: raise SystemExit(1)
    finally: await engine.dispose()

if __name__ == '__main__': asyncio.run(main())
