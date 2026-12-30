"""Add civic community participation, department activities and service ratings."""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = "08_m08_community_actions"
down_revision = "07_m47_resumable_uploads"
branch_labels = None
depends_on = None

def common():
    return [
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
    ]

def upgrade():
    op.create_table("community_supports",
        sa.Column("grievance_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("grievances.id", ondelete="CASCADE"), nullable=False),
        sa.Column("citizen_user_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("status", sa.String(24), nullable=False, server_default="supported"),
        *common(),
        sa.UniqueConstraint("grievance_id", "citizen_user_id", name="uq_community_support_citizen_grievance"),
    )
    op.create_index("ix_community_support_grievance_status", "community_supports", ["grievance_id", "status"])
    op.create_table("community_activities",
        sa.Column("department_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("departments.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("created_by_user_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("users.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("title", sa.String(180), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("activity_type", sa.String(50), nullable=False),
        sa.Column("locality", sa.String(120), nullable=False),
        sa.Column("starts_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("ends_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("capacity", sa.Integer()),
        sa.Column("status", sa.String(24), nullable=False, server_default="draft"),
        sa.Column("completion_summary", sa.String(500)),
        sa.Column("verified_at", sa.DateTime(timezone=True)),
        sa.Column("verified_by_user_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("users.id", ondelete="SET NULL")),
        *common(),
        sa.CheckConstraint("ends_at > starts_at", name="ck_community_activity_dates"),
        sa.CheckConstraint("capacity IS NULL OR capacity > 0", name="ck_community_activity_capacity"),
    )
    op.create_index("ix_community_activity_status_start", "community_activities", ["status", "starts_at"])
    op.create_table("community_volunteers",
        sa.Column("activity_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("community_activities.id", ondelete="CASCADE"), nullable=False),
        sa.Column("citizen_user_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("status", sa.String(24), nullable=False, server_default="registered"),
        sa.Column("verified_at", sa.DateTime(timezone=True)),
        sa.Column("verified_by_user_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("users.id", ondelete="SET NULL")),
        *common(),
        sa.UniqueConstraint("activity_id", "citizen_user_id", name="uq_community_volunteer"),
    )
    op.create_index("ix_community_volunteer_activity_status", "community_volunteers", ["activity_id", "status"])
    op.create_table("civic_service_ratings",
        sa.Column("grievance_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("grievances.id", ondelete="CASCADE"), nullable=False),
        sa.Column("citizen_user_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("rating_type", sa.String(24), nullable=False),
        sa.Column("rating", sa.Integer(), nullable=False),
        sa.Column("resolution_state", sa.String(24)),
        sa.Column("comment", sa.Text()),
        *common(),
        sa.UniqueConstraint("grievance_id", "citizen_user_id", "rating_type", name="uq_civic_rating_type"),
        sa.CheckConstraint("rating >= 1 AND rating <= 5", name="ck_civic_rating_range"),
    )

def downgrade():
    op.drop_table("civic_service_ratings")
    op.drop_index("ix_community_volunteer_activity_status", table_name="community_volunteers")
    op.drop_table("community_volunteers")
    op.drop_index("ix_community_activity_status_start", table_name="community_activities")
    op.drop_table("community_activities")
    op.drop_index("ix_community_support_grievance_status", table_name="community_supports")
    op.drop_table("community_supports")
