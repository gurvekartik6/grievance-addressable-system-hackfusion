"""Add common audit timestamps and enforce append-only escalation history."""

from alembic import op
import sqlalchemy as sa

revision = "12_m10_escalation_integrity"
down_revision = "11_m09_policy_escalation"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column(
        "policy_escalation_events",
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
    )
    op.add_column(
        "policy_escalation_events",
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
    )
    op.execute("""
        CREATE FUNCTION prevent_policy_escalation_event_mutation()
        RETURNS trigger LANGUAGE plpgsql AS $$
        BEGIN
            RAISE EXCEPTION 'policy escalation history is append-only';
        END;
        $$
    """)
    op.execute("""
        CREATE TRIGGER trg_policy_escalation_events_immutable
        BEFORE UPDATE OR DELETE ON policy_escalation_events
        FOR EACH ROW EXECUTE FUNCTION prevent_policy_escalation_event_mutation()
    """)


def downgrade():
    op.execute(
        "DROP TRIGGER IF EXISTS trg_policy_escalation_events_immutable ON policy_escalation_events"
    )
    op.execute("DROP FUNCTION IF EXISTS prevent_policy_escalation_event_mutation()")
    op.drop_column("policy_escalation_events", "updated_at")
    op.drop_column("policy_escalation_events", "created_at")
