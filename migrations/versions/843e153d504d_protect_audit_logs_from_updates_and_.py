 
"""protect audit logs from updates and deletes

Revision ID: 843e153d504d
Revises: 3bd61ec93903
"""

from collections.abc import Sequence

from alembic import op

revision: str = "843e153d504d"
down_revision: str | Sequence[str] | None = "3bd61ec93903"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.execute(
        """
        CREATE OR REPLACE FUNCTION prevent_audit_log_changes()
        RETURNS TRIGGER AS $$
        BEGIN
            RAISE EXCEPTION 'Audit logs are immutable';
        END;
        $$ LANGUAGE plpgsql;
        """
    )

    op.execute(
        """
        CREATE TRIGGER audit_logs_immutable
        BEFORE UPDATE OR DELETE ON audit_logs
        FOR EACH ROW
        EXECUTE FUNCTION prevent_audit_log_changes();
        """
    )


def downgrade() -> None:
    op.execute(
        """
        DROP TRIGGER IF EXISTS audit_logs_immutable ON audit_logs;
        """
    )

    op.execute(
        """
        DROP FUNCTION IF EXISTS prevent_audit_log_changes();
        """
    )
