from alembic import op
import sqlalchemy as sa

revision = "0001_member1_wallet"
down_revision = None
branch_labels = None
depends_on = None

def upgrade():
    op.create_table(
        "accounts",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("full_name", sa.String(150), nullable=False),
        sa.Column("email", sa.String(255), nullable=False, unique=True),
        sa.Column("account_type", sa.String(20), nullable=False),
        sa.Column("verification_level", sa.String(20), nullable=False, server_default="basic"),
        sa.Column("is_blocked", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("created_at", sa.DateTime(), nullable=False),
    )
    op.create_table(
        "wallets",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("account_id", sa.Integer(), sa.ForeignKey("accounts.id"), nullable=False, unique=True),
        sa.Column("available_balance", sa.Numeric(14, 2), nullable=False, server_default="0.00"),
        sa.Column("held_balance", sa.Numeric(14, 2), nullable=False, server_default="0.00"),
        sa.Column("updated_at", sa.DateTime()),
        sa.CheckConstraint("available_balance >= 0", name="ck_wallet_available_nonnegative"),
        sa.CheckConstraint("held_balance >= 0", name="ck_wallet_held_nonnegative"),
    )
    op.create_table(
        "ledger_entries",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("wallet_id", sa.Integer(), sa.ForeignKey("wallets.id"), nullable=False),
        sa.Column("entry_type", sa.String(30), nullable=False),
        sa.Column("amount", sa.Numeric(14, 2), nullable=False),
        sa.Column("available_delta", sa.Numeric(14, 2), nullable=False),
        sa.Column("held_delta", sa.Numeric(14, 2), nullable=False),
        sa.Column("reference", sa.String(100), nullable=False),
        sa.Column("description", sa.String(255), nullable=False, server_default=""),
        sa.Column("created_at", sa.DateTime(), nullable=False),
    )
    op.create_index("ix_ledger_wallet_created", "ledger_entries", ["wallet_id", "created_at"])
    op.create_table(
        "wallet_holds",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("wallet_id", sa.Integer(), sa.ForeignKey("wallets.id"), nullable=False),
        sa.Column("payment_reference", sa.String(100), nullable=False, unique=True),
        sa.Column("amount", sa.Numeric(14, 2), nullable=False),
        sa.Column("status", sa.String(20), nullable=False, server_default="active"),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime()),
        sa.CheckConstraint("amount > 0", name="ck_hold_amount_positive"),
    )
    op.create_table(
        "payment_records",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("payment_reference", sa.String(100), nullable=False, unique=True),
        sa.Column("status", sa.String(30), nullable=False),
        sa.Column("amount", sa.Numeric(14, 2), nullable=False),
        sa.Column("updated_at", sa.DateTime()),
    )
    op.create_table(
        "reconciliation_mismatches",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("payment_reference", sa.String(100), nullable=False),
        sa.Column("paylink_status", sa.String(30), nullable=False),
        sa.Column("settlement_status", sa.String(30), nullable=False),
        sa.Column("paylink_amount", sa.Numeric(14, 2)),
        sa.Column("settlement_amount", sa.Numeric(14, 2)),
        sa.Column("reason", sa.String(255), nullable=False),
        sa.Column("reviewed", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("created_at", sa.DateTime(), nullable=False),
    )

def downgrade():
    op.drop_table("reconciliation_mismatches")
    op.drop_table("payment_records")
    op.drop_table("wallet_holds")
    op.drop_index("ix_ledger_wallet_created", table_name="ledger_entries")
    op.drop_table("ledger_entries")
    op.drop_table("wallets")
    op.drop_table("accounts")
