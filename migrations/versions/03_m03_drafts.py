"""Persist citizen drafts separately from registered grievances."""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import UUID, JSONB
revision = '03_m03_drafts'
down_revision = '02_m02_vector'
branch_labels = None
depends_on = None

def upgrade():
    op.create_table('grievance_drafts',
        sa.Column('id', UUID(as_uuid=True), primary_key=True),
        sa.Column('citizen_user_id', UUID(as_uuid=True), sa.ForeignKey('users.id', ondelete='CASCADE'), nullable=False),
        sa.Column('language', sa.String(12), nullable=False),
        sa.Column('draft_payload', JSONB, nullable=False),
        sa.Column('evidence_manifest', JSONB),
        sa.Column('draft_status', sa.String(40), nullable=False),
        sa.Column('version', sa.Integer, nullable=False),
        sa.Column('expires_at', sa.DateTime(timezone=True)),
        sa.Column('grievance_id', UUID(as_uuid=True), sa.ForeignKey('grievances.id', ondelete='RESTRICT'), unique=True),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False))
    op.create_index('ix_grievance_drafts_citizen_user_id', 'grievance_drafts', ['citizen_user_id'])

def downgrade():
    op.drop_table('grievance_drafts')
