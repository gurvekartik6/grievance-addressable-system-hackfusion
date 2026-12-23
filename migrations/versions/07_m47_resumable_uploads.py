"""Add resumable private object-storage upload sessions.

Revision ID: 07_m47_resumable_uploads
Revises: 06_m52_notification_reads
"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = "07_m47_resumable_uploads"
down_revision = "06_m52_notification_reads"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "offline_attachment_uploads",
        sa.Column("grievance_id", sa.UUID(), nullable=False),
        sa.Column("uploaded_by_user_id", sa.UUID(), nullable=False),
        sa.Column("attachment_id", sa.UUID(), nullable=False),
        sa.Column("object_key", sa.String(length=500), nullable=False),
        sa.Column("multipart_upload_id", sa.String(length=500), nullable=False),
        sa.Column("original_filename", sa.String(length=255), nullable=False),
        sa.Column("content_type", sa.String(length=120), nullable=False),
        sa.Column("size_bytes", sa.Integer(), nullable=False),
        sa.Column("sha256_hash", sa.String(length=64), nullable=False),
        sa.Column("status", sa.String(length=30), nullable=False),
        sa.Column("completed_parts", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.CheckConstraint("size_bytes > 0 AND size_bytes <= 15728640", name="ck_offline_upload_size"),
        sa.ForeignKeyConstraint(["attachment_id"], ["grievance_attachments.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["grievance_id"], ["grievances.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["uploaded_by_user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("attachment_id"),
        sa.UniqueConstraint("multipart_upload_id"),
        sa.UniqueConstraint("object_key"),
    )
    op.create_index("ix_offline_upload_owner_status", "offline_attachment_uploads",
                    ["uploaded_by_user_id", "status"], unique=False)


def downgrade():
    op.drop_index("ix_offline_upload_owner_status", table_name="offline_attachment_uploads")
    op.drop_table("offline_attachment_uploads")
