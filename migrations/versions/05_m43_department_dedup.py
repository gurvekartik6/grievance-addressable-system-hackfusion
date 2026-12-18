"""Merge the known manual WATER duplicate into the imported D002 master.

All linked workflow, identity and invitation records are retained. The merge is
transactional and only matches the exact known codes, provenance and names.
"""
from alembic import op

revision = '05_m43_department_dedup'
down_revision = '04_m051_embeddings'
branch_labels = None
depends_on = None

STATEMENTS = (
    "SET LOCAL lock_timeout = '10s'",
    "SELECT pg_advisory_xact_lock(9050602)",
    "LOCK TABLE departments, user_roles, department_memberships, grievance_categories, grievance_departments, assignments, work_orders, idempotency_records IN SHARE ROW EXCLUSIVE MODE",
    "WITH pair AS (SELECT a.id AS old_id,b.id AS new_id FROM departments a JOIN departments b ON b.code='D002' AND b.source_department_id='D002' AND b.is_active IS TRUE WHERE a.code='WATER' AND a.source_department_id IS NULL AND lower(btrim(regexp_replace(a.name, '[[:space:]]+', ' ', 'g')))='water supply department' AND lower(btrim(regexp_replace(b.name, '[[:space:]]+', ' ', 'g')))='water supply department') UPDATE assignments AS t SET department_id=p.new_id,updated_at=now() FROM pair p WHERE t.department_id=p.old_id",
    "WITH pair AS (SELECT a.id AS old_id,b.id AS new_id FROM departments a JOIN departments b ON b.code='D002' AND b.source_department_id='D002' AND b.is_active IS TRUE WHERE a.code='WATER' AND a.source_department_id IS NULL AND lower(btrim(regexp_replace(a.name, '[[:space:]]+', ' ', 'g')))='water supply department' AND lower(btrim(regexp_replace(b.name, '[[:space:]]+', ' ', 'g')))='water supply department') UPDATE department_memberships AS t SET department_id=p.new_id,updated_at=now() FROM pair p WHERE t.department_id=p.old_id",
    "WITH pair AS (SELECT a.id AS old_id,b.id AS new_id FROM departments a JOIN departments b ON b.code='D002' AND b.source_department_id='D002' AND b.is_active IS TRUE WHERE a.code='WATER' AND a.source_department_id IS NULL AND lower(btrim(regexp_replace(a.name, '[[:space:]]+', ' ', 'g')))='water supply department' AND lower(btrim(regexp_replace(b.name, '[[:space:]]+', ' ', 'g')))='water supply department') UPDATE grievance_categories AS t SET responsible_department_id=p.new_id,updated_at=now() FROM pair p WHERE t.responsible_department_id=p.old_id",
    "WITH pair AS (SELECT a.id AS old_id,b.id AS new_id FROM departments a JOIN departments b ON b.code='D002' AND b.source_department_id='D002' AND b.is_active IS TRUE WHERE a.code='WATER' AND a.source_department_id IS NULL AND lower(btrim(regexp_replace(a.name, '[[:space:]]+', ' ', 'g')))='water supply department' AND lower(btrim(regexp_replace(b.name, '[[:space:]]+', ' ', 'g')))='water supply department') UPDATE grievance_departments AS t SET department_id=p.new_id,updated_at=now() FROM pair p WHERE t.department_id=p.old_id",
    "WITH pair AS (SELECT a.id AS old_id,b.id AS new_id FROM departments a JOIN departments b ON b.code='D002' AND b.source_department_id='D002' AND b.is_active IS TRUE WHERE a.code='WATER' AND a.source_department_id IS NULL AND lower(btrim(regexp_replace(a.name, '[[:space:]]+', ' ', 'g')))='water supply department' AND lower(btrim(regexp_replace(b.name, '[[:space:]]+', ' ', 'g')))='water supply department') UPDATE user_roles AS t SET scope_department_id=p.new_id,updated_at=now() FROM pair p WHERE t.scope_department_id=p.old_id",
    "WITH pair AS (SELECT a.id AS old_id,b.id AS new_id FROM departments a JOIN departments b ON b.code='D002' AND b.source_department_id='D002' AND b.is_active IS TRUE WHERE a.code='WATER' AND a.source_department_id IS NULL AND lower(btrim(regexp_replace(a.name, '[[:space:]]+', ' ', 'g')))='water supply department' AND lower(btrim(regexp_replace(b.name, '[[:space:]]+', ' ', 'g')))='water supply department') UPDATE work_orders AS t SET department_id=p.new_id,updated_at=now() FROM pair p WHERE t.department_id=p.old_id",
    "WITH pair AS (SELECT a.id AS old_id,b.id AS new_id FROM departments a JOIN departments b ON b.code='D002' AND b.source_department_id='D002' AND b.is_active IS TRUE WHERE a.code='WATER' AND a.source_department_id IS NULL AND lower(btrim(regexp_replace(a.name, '[[:space:]]+', ' ', 'g')))='water supply department' AND lower(btrim(regexp_replace(b.name, '[[:space:]]+', ' ', 'g')))='water supply department') UPDATE idempotency_records AS r SET response_snapshot=jsonb_set(r.response_snapshot,'{department_id}',to_jsonb(p.new_id::text)),updated_at=now() FROM pair p WHERE r.scope IN ('staff_email_approval','staff_enrollment') AND r.response_snapshot->>'department_id'=p.old_id::text",
    "WITH pair AS (SELECT a.id AS old_id,b.id AS new_id FROM departments a JOIN departments b ON b.code='D002' AND b.source_department_id='D002' AND b.is_active IS TRUE WHERE a.code='WATER' AND a.source_department_id IS NULL AND lower(btrim(regexp_replace(a.name, '[[:space:]]+', ' ', 'g')))='water supply department' AND lower(btrim(regexp_replace(b.name, '[[:space:]]+', ' ', 'g')))='water supply department') UPDATE idempotency_records AS r SET resource_id=p.new_id,updated_at=now() FROM pair p WHERE r.resource_type='department' AND r.resource_id=p.old_id",
    "WITH pair AS (SELECT a.id AS old_id,b.id AS new_id FROM departments a JOIN departments b ON b.code='D002' AND b.source_department_id='D002' AND b.is_active IS TRUE WHERE a.code='WATER' AND a.source_department_id IS NULL AND lower(btrim(regexp_replace(a.name, '[[:space:]]+', ' ', 'g')))='water supply department' AND lower(btrim(regexp_replace(b.name, '[[:space:]]+', ' ', 'g')))='water supply department') SELECT 1 / CASE WHEN EXISTS (SELECT 1 FROM pair p WHERE EXISTS (SELECT 1 FROM user_roles WHERE scope_department_id=p.old_id) OR EXISTS (SELECT 1 FROM department_memberships WHERE department_id=p.old_id) OR EXISTS (SELECT 1 FROM idempotency_records WHERE resource_id=p.old_id OR response_snapshot::text LIKE '%' || p.old_id::text || '%')) THEN 0 ELSE 1 END AS all_references_moved",
    "WITH pair AS (SELECT a.id AS old_id,b.id AS new_id FROM departments a JOIN departments b ON b.code='D002' AND b.source_department_id='D002' AND b.is_active IS TRUE WHERE a.code='WATER' AND a.source_department_id IS NULL AND lower(btrim(regexp_replace(a.name, '[[:space:]]+', ' ', 'g')))='water supply department' AND lower(btrim(regexp_replace(b.name, '[[:space:]]+', ' ', 'g')))='water supply department') INSERT INTO audit_logs (id,actor_type,action,subject_type,subject_id,before_snapshot,after_snapshot,created_at,updated_at) SELECT gen_random_uuid(),'system','department.duplicate_merged','department',p.new_id,jsonb_build_object('department_id',p.old_id,'code','WATER'),jsonb_build_object('department_id',p.new_id,'code','D002'),now(),now() FROM pair p",
    "WITH pair AS (SELECT a.id AS old_id,b.id AS new_id FROM departments a JOIN departments b ON b.code='D002' AND b.source_department_id='D002' AND b.is_active IS TRUE WHERE a.code='WATER' AND a.source_department_id IS NULL AND lower(btrim(regexp_replace(a.name, '[[:space:]]+', ' ', 'g')))='water supply department' AND lower(btrim(regexp_replace(b.name, '[[:space:]]+', ' ', 'g')))='water supply department') DELETE FROM departments d USING pair p WHERE d.id=p.old_id",
    "CREATE UNIQUE INDEX IF NOT EXISTS uq_department_active_normalized_name ON departments (lower(btrim(regexp_replace(name, '[[:space:]]+', ' ', 'g')))) WHERE is_active IS TRUE",
)


def upgrade():
    for statement in STATEMENTS:
        op.execute(statement)


def downgrade():
    # A downgrade cannot safely recreate the merged department or its old grants.
    # Only remove the uniqueness rule. The data consolidation is intentionally retained.
    op.execute('DROP INDEX IF EXISTS uq_department_active_normalized_name')
