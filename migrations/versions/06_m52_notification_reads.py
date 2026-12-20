"""Support paginated inbox reads without blocking deliveries during index builds."""
from alembic import op
import sqlalchemy as sa

revision = "06_m52_notification_reads"
down_revision = "05_m43_department_dedup"
branch_labels = None
depends_on = None


def upgrade():
    with op.get_context().autocommit_block():
        for field in ("recipient_user_id", "citizen_id"):
            op.create_index("ix_notifications_" + field + "_recent", "notifications",
                            [field, sa.text("created_at DESC"), "id"],
                            postgresql_concurrently=True, if_not_exists=True)


def downgrade():
    with op.get_context().autocommit_block():
        for field in ("recipient_user_id", "citizen_id"):
            op.drop_index("ix_notifications_" + field + "_recent", table_name="notifications",
                          postgresql_concurrently=True, if_exists=True)
