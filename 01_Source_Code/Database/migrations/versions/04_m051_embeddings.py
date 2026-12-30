"""Synthetic embedding storage, separate from live grievances."""
from alembic import op
revision = '04_m051_embeddings'
down_revision = '03_m03_drafts'
branch_labels = None
depends_on = None

def upgrade():
    op.execute('CREATE TABLE synthetic_evidence_embeddings (evidence_id uuid REFERENCES evidence_records(id) ON DELETE CASCADE, model text NOT NULL, content_hash text NOT NULL, embedding vector(768) NOT NULL, PRIMARY KEY (evidence_id, model))')

def downgrade():
    op.execute('DROP TABLE synthetic_evidence_embeddings')
