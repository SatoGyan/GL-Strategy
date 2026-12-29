"""persisted PAPER order and trade lifecycle"""
from alembic import op
import sqlalchemy as sa

revision = "0002_paper_trading"
down_revision = "0001_initial"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "paper_orders",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("idempotency_key", sa.String(160), nullable=False, unique=True),
        sa.Column("instrument_id", sa.Integer(), nullable=False),
        sa.Column("trading_symbol", sa.String(100), nullable=False),
        sa.Column("direction", sa.String(12), nullable=False),
        sa.Column("quantity", sa.Integer(), nullable=False),
        sa.Column("order_type", sa.String(20), nullable=False),
        sa.Column("status", sa.String(24), nullable=False),
        sa.Column("requested_price", sa.Numeric(18, 4), nullable=False),
        sa.Column("average_fill_price", sa.Numeric(18, 4), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )
    op.create_index("ix_paper_orders_instrument_id", "paper_orders", ["instrument_id"])
    op.create_table(
        "paper_positions",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("order_id", sa.Integer(), nullable=False, unique=True),
        sa.Column("instrument_id", sa.Integer(), nullable=False),
        sa.Column("trading_symbol", sa.String(100), nullable=False),
        sa.Column("direction", sa.String(12), nullable=False),
        sa.Column("quantity", sa.Integer(), nullable=False),
        sa.Column("entry_price", sa.Numeric(18, 4), nullable=False),
        sa.Column("current_price", sa.Numeric(18, 4), nullable=False),
        sa.Column("stop_loss", sa.Numeric(18, 4), nullable=False),
        sa.Column("target", sa.Numeric(18, 4), nullable=False),
        sa.Column("status", sa.String(24), nullable=False),
        sa.Column("opened_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("closed_at", sa.DateTime(timezone=True)),
    )
    op.create_index("ix_paper_positions_instrument_id", "paper_positions", ["instrument_id"])
    op.create_index("ix_paper_positions_status", "paper_positions", ["status"])
    op.create_table(
        "paper_trades",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("position_id", sa.Integer(), nullable=False, unique=True),
        sa.Column("instrument_id", sa.Integer(), nullable=False),
        sa.Column("trading_symbol", sa.String(100), nullable=False),
        sa.Column("direction", sa.String(12), nullable=False),
        sa.Column("quantity", sa.Integer(), nullable=False),
        sa.Column("entry_price", sa.Numeric(18, 4), nullable=False),
        sa.Column("exit_price", sa.Numeric(18, 4), nullable=False),
        sa.Column("gross_pnl", sa.Numeric(18, 4), nullable=False),
        sa.Column("exit_reason", sa.String(24), nullable=False),
        sa.Column("opened_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("closed_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_paper_trades_instrument_id", "paper_trades", ["instrument_id"])


def downgrade():
    op.drop_table("paper_trades")
    op.drop_table("paper_positions")
    op.drop_table("paper_orders")
