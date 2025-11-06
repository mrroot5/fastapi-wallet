"""Initial migration

Revision ID: 20250104_0001
Revises:
Create Date: 2025-01-04 00:01:00.000000

"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision: str = "20250104_0001"
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    # Create user_role enum
    user_role = postgresql.ENUM("regular", "staff", "superuser", name="user_role")
    user_role.create(op.get_bind())

    # Create transaction_type enum
    transaction_type = postgresql.ENUM(
        "deposit", "withdrawal", "transfer_in", "transfer_out", name="transaction_type"
    )
    transaction_type.create(op.get_bind())

    # Create transaction_status enum
    transaction_status = postgresql.ENUM(
        "pending", "completed", "failed", "cancelled", name="transaction_status"
    )
    transaction_status.create(op.get_bind())

    # Create recurrence_type enum
    recurrence_type = postgresql.ENUM("daily", "weekly", "monthly", name="recurrence_type")
    recurrence_type.create(op.get_bind())

    # Create users table
    op.create_table(
        "users",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, nullable=False),
        sa.Column("email", sa.String(length=255), nullable=False),
        sa.Column("password_hash", sa.String(length=255), nullable=False),
        sa.Column("fullname", sa.String(length=255), nullable=False),
        sa.Column("role", user_role, nullable=False, server_default="regular"),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default="true"),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("id", name="users_id_unique"),
        sa.UniqueConstraint("email", name="users_email_unique"),
    )
    op.create_index("ix_users_email", "users", ["email"], unique=True)

    # Create wallets table
    op.create_table(
        "wallets",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, nullable=False),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("balance", sa.Numeric(precision=18, scale=6), nullable=False, server_default="0"),
        sa.Column("currency", sa.String(length=3), nullable=False, server_default="EUR"),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default="true"),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], name="wallets_user_id_fkey", ondelete="CASCADE"),
        sa.CheckConstraint("balance >= 0", name="balance_non_negative"),
        sa.UniqueConstraint("id", name="wallets_id_unique"),
    )
    op.create_index("ix_wallets_user_id", "wallets", ["user_id"])

    # Create transactions table
    op.create_table(
        "transactions",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, nullable=False),
        sa.Column("wallet_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("amount", sa.Numeric(precision=18, scale=6), nullable=False),
        sa.Column("transaction_type", transaction_type, nullable=False),
        sa.Column("status", transaction_status, nullable=False, server_default="pending"),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("scheduled_for", sa.DateTime(timezone=True), nullable=True),
        sa.Column("recurrence_type", recurrence_type, nullable=True),
        sa.Column("performed_by", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["wallet_id"], ["wallets.id"], name="transactions_wallet_id_fkey", ondelete="CASCADE"
        ),
        sa.ForeignKeyConstraint(
            ["performed_by"], ["users.id"], name="transactions_performed_by_fkey", ondelete="SET NULL"
        ),
        sa.CheckConstraint("amount > 0", name="amount_positive"),
        sa.UniqueConstraint("id", name="transactions_id_unique"),
    )
    op.create_index("ix_transactions_wallet_id", "transactions", ["wallet_id"])
    op.create_index("ix_transactions_status", "transactions", ["status"])
    op.create_index(
        "ix_transactions_wallet_updated",
        "transactions",
        ["wallet_id", "updated_at"],
    )
    op.create_index(
        "ix_transactions_status_updated",
        "transactions",
        ["status", "updated_at"],
    )


def downgrade() -> None:
    """Downgrade schema."""
    # Drop tables
    op.drop_table("transactions")
    op.drop_table("wallets")
    op.drop_table("users")

    # Drop enums
    op.execute("DROP TYPE IF EXISTS recurrence_type")
    op.execute("DROP TYPE IF EXISTS transaction_status")
    op.execute("DROP TYPE IF EXISTS transaction_type")
    op.execute("DROP TYPE IF EXISTS user_role")
