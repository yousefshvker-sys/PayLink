
"""Add payment tables and align wallet schema.

Revision ID: a91c4e7d2f60
Revises: 843e153d504d
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "a91c4e7d2f60"
down_revision: str | Sequence[str] | None = "843e153d504d"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    # 1. Update existing wallets.
    op.add_column(
        "wallets",
        sa.Column(
            "wallet_type",
            sa.String(length=20),
            nullable=False,
            server_default="USER",
        ),
    )

    # Existing wallets remain USER wallets.
    op.alter_column(
        "wallets",
        "wallet_type",
        server_default=None,
    )

    op.alter_column(
        "wallets",
        "owner_user_id",
        existing_type=sa.String(length=36),
        nullable=True,
    )

    op.create_check_constraint(
        "ck_wallet_type_owner",
        "wallets",
        "(wallet_type = 'USER' AND owner_user_id IS NOT NULL) "
        "OR (wallet_type = 'SYSTEM' AND owner_user_id IS NULL)",
    )

    op.create_index(
        "ix_wallets_wallet_type",
        "wallets",
        ["wallet_type"],
        unique=False,
    )

    op.create_index(
        "uq_single_system_wallet",
        "wallets",
        ["wallet_type"],
        unique=True,
        sqlite_where=sa.text("wallet_type = 'SYSTEM'"),
        postgresql_where=sa.text("wallet_type = 'SYSTEM'"),
    )

    # 2. Create payments table.
    op.create_table(
        "payments",
        sa.Column("id", sa.String(length=36), primary_key=True),
        sa.Column("user_id", sa.String(length=36), nullable=False),
        sa.Column("wallet_id", sa.String(length=36), nullable=False),
        sa.Column("biller_id", sa.String(length=36), nullable=False),
        sa.Column("service_id", sa.String(length=36), nullable=False),
        sa.Column("agent_id", sa.String(length=36), nullable=True),
        sa.Column("biller_code", sa.String(length=50), nullable=False),
        sa.Column("biller_request", sa.JSON(), nullable=False),
        sa.Column("amount", sa.Numeric(12, 2), nullable=False),
        sa.Column("fee", sa.Numeric(12, 2), nullable=False),
        sa.Column(
            "status",
            sa.String(length=30),
            nullable=False,
            server_default="INITIATED",
        ),
        sa.Column("idempotency_key", sa.String(length=255), nullable=False),
        sa.Column("reference", sa.String(length=100), nullable=True),
        sa.Column("failure_reason", sa.String(length=500), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"]),
        sa.ForeignKeyConstraint(["wallet_id"], ["wallets.id"]),
        sa.ForeignKeyConstraint(["biller_id"], ["billers.id"]),
        sa.ForeignKeyConstraint(["service_id"], ["services.id"]),
        sa.ForeignKeyConstraint(["agent_id"], ["users.id"]),
        sa.UniqueConstraint(
            "user_id",
            "idempotency_key",
            name="uq_payment_user_idempotency",
        ),
        sa.UniqueConstraint("reference", name="uq_payments_reference"),
    )

    op.create_index("ix_payments_user_id", "payments", ["user_id"])
    op.create_index("ix_payments_wallet_id", "payments", ["wallet_id"])
    op.create_index("ix_payments_status", "payments", ["status"])

    # 3. Create payment events table.
    op.create_table(
        "payment_events",
        sa.Column("id", sa.String(length=36), primary_key=True),
        sa.Column("payment_id", sa.String(length=36), nullable=False),
        sa.Column("old_status", sa.String(length=30), nullable=True),
        sa.Column("new_status", sa.String(length=30), nullable=False),
        sa.Column("event", sa.String(length=50), nullable=False),
        sa.Column("reason", sa.String(length=500), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(["payment_id"], ["payments.id"]),
    )

    op.create_index(
        "ix_payment_events_payment_id",
        "payment_events",
        ["payment_id"],
    )

    # 4. Connect ledger entries to payments.
    op.create_foreign_key(
        "fk_ledger_entries_payment_id_payments",
        "ledger_entries",
        "payments",
        ["payment_id"],
        ["id"],
    )

    op.create_index(
        "ix_ledger_entries_payment_id",
        "ledger_entries",
        ["payment_id"],
    )


def downgrade() -> None:
    op.drop_index(
        "ix_ledger_entries_payment_id",
        table_name="ledger_entries",
    )

    op.drop_constraint(
        "fk_ledger_entries_payment_id_payments",
        "ledger_entries",
        type_="foreignkey",
    )

    op.drop_index(
        "ix_payment_events_payment_id",
        table_name="payment_events",
    )
    op.drop_table("payment_events")

    op.drop_index("ix_payments_status", table_name="payments")
    op.drop_index("ix_payments_wallet_id", table_name="payments")
    op.drop_index("ix_payments_user_id", table_name="payments")
    op.drop_table("payments")

    op.drop_index("uq_single_system_wallet", table_name="wallets")
    op.drop_index("ix_wallets_wallet_type", table_name="wallets")

    op.drop_constraint(
        "ck_wallet_type_owner",
        "wallets",
        type_="check",
    )

    op.drop_column("wallets", "wallet_type")

    # Restore the original wallet schema.
    op.alter_column(
        "wallets",
        "owner_user_id",
        existing_type=sa.String(length=36),
        nullable=False,
    )
