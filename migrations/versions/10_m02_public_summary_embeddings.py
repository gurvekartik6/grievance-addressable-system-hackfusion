"""Add embeddings and summary reviewer metadata."""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql
revision='10_m02_public_summary_embeddings'
down_revision='09_m01_public_duplicate_search'
branch_labels=None
depends_on=None
def upgrade():
    op.add_column('public_grievance_search_documents', sa.Column('summary_embedding', postgresql.JSONB(), nullable=True))
    op.add_column('public_grievance_search_documents', sa.Column('embedding_model', sa.String(180), nullable=True))
    op.add_column('public_grievance_search_documents', sa.Column('summary_reviewed_by', postgresql.UUID(as_uuid=True), nullable=True))
def downgrade():
    op.drop_column('public_grievance_search_documents','summary_reviewed_by')
    op.drop_column('public_grievance_search_documents','embedding_model')
    op.drop_column('public_grievance_search_documents','summary_embedding')
