"""Store privacy-safe search documents for explicitly published grievances."""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = "09_m01_public_duplicate_search"
down_revision = "08_m08_community_actions"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "public_grievance_search_documents",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("grievance_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("grievances.id", ondelete="CASCADE"), nullable=False, unique=True),
        sa.Column("public_id", postgresql.UUID(as_uuid=True), nullable=False, unique=True),
        sa.Column("category", sa.String(120), nullable=False),
        sa.Column("locality", sa.String(160), nullable=False),
        sa.Column("approved_summary", sa.String(600), nullable=False),
        sa.Column("publication_status", sa.String(24), nullable=False, server_default="published"),
        sa.Column("reviewed_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.Column("withdrawn_at", sa.DateTime(timezone=True)),
        sa.Column("search_vector", postgresql.TSVECTOR(), sa.Computed("to_tsvector('simple', coalesce(category,'') || ' ' || coalesce(locality,'') || ' ' || coalesce(approved_summary,''))", persisted=True)),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.CheckConstraint("publication_status IN ('published','withdrawn')", name="ck_public_grievance_search_status"),
        sa.CheckConstraint("length(trim(approved_summary)) BETWEEN 20 AND 600", name="ck_public_grievance_search_summary"),
    )
    op.create_index("ix_public_grievance_search_vector", "public_grievance_search_documents", ["search_vector"], postgresql_using="gin")
    op.create_index("ix_public_grievance_search_locality_category", "public_grievance_search_documents", [sa.text("lower(locality)"), sa.text("lower(category)")], postgresql_where=sa.text("publication_status = 'published'"))


def downgrade():
    op.drop_index("ix_public_grievance_search_locality_category", table_name="public_grievance_search_documents")
    op.drop_index("ix_public_grievance_search_vector", table_name="public_grievance_search_documents")
    op.drop_table("public_grievance_search_documents")
