"""initial durable trading schema"""
from alembic import op
import sqlalchemy as sa
revision = "0001_initial"
down_revision = None
branch_labels = None
depends_on = None

def upgrade():
    op.create_table("global_settings", sa.Column("key", sa.String(120), primary_key=True),
        sa.Column("value_json", sa.Text(), nullable=False), sa.Column("description", sa.String(500)),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False))
    op.create_table("broker_sessions", sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("broker", sa.String(30), nullable=False), sa.Column("account_masked", sa.String(80)),
        sa.Column("encrypted_access_token", sa.Text(), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("status", sa.String(30), nullable=False), sa.Column("is_active", sa.Boolean(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False))
    op.create_index("ix_broker_sessions_broker", "broker_sessions", ["broker"])
    op.create_index("ix_broker_sessions_is_active", "broker_sessions", ["is_active"])
    op.create_table("instruments", sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("exchange", sa.String(12), nullable=False), sa.Column("token", sa.String(40), nullable=False),
        sa.Column("symbol", sa.String(80), nullable=False), sa.Column("trading_symbol", sa.String(100), nullable=False),
        sa.Column("instrument_type", sa.String(20), nullable=False), sa.Column("lot_size", sa.Integer(), nullable=False),
        sa.Column("is_enabled", sa.Boolean(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.UniqueConstraint("exchange", "token", name="uq_instrument_exchange_token"))
    op.create_index("ix_instruments_symbol", "instruments", ["symbol"])
    op.create_table("market_snapshots", sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("instrument_id", sa.Integer(), nullable=False), sa.Column("ltp", sa.Numeric(18,4), nullable=False),
        sa.Column("previous_close", sa.Numeric(18,4), nullable=False), sa.Column("open_price", sa.Numeric(18,4)),
        sa.Column("high_price", sa.Numeric(18,4)), sa.Column("low_price", sa.Numeric(18,4)),
        sa.Column("volume", sa.Integer(), nullable=False), sa.Column("change_percent", sa.Numeric(10,4), nullable=False),
        sa.Column("captured_at", sa.DateTime(timezone=True), nullable=False))
    op.create_index("ix_market_snapshots_instrument_id", "market_snapshots", ["instrument_id"])
    op.create_index("ix_market_snapshots_captured_at", "market_snapshots", ["captured_at"])
    op.create_table("scanner_cycles", sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("completed_at", sa.DateTime(timezone=True)), sa.Column("status", sa.String(24), nullable=False),
        sa.Column("universe", sa.String(40), nullable=False), sa.Column("instruments_seen", sa.Integer(), nullable=False),
        sa.Column("error_message", sa.Text()))
    op.create_index("ix_scanner_cycles_status", "scanner_cycles", ["status"])
    op.create_table("signals", sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("idempotency_key", sa.String(160), nullable=False, unique=True),
        sa.Column("instrument_id", sa.Integer(), nullable=False), sa.Column("side", sa.String(12), nullable=False),
        sa.Column("option_side", sa.String(4), nullable=False), sa.Column("entry_price", sa.Numeric(18,4), nullable=False),
        sa.Column("stop_loss", sa.Numeric(18,4), nullable=False), sa.Column("target", sa.Numeric(18,4), nullable=False),
        sa.Column("quantity", sa.Integer(), nullable=False), sa.Column("strategy_name", sa.String(100), nullable=False),
        sa.Column("trading_mode", sa.String(10), nullable=False), sa.Column("validation_status", sa.String(24), nullable=False),
        sa.Column("execution_status", sa.String(24), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False))
    op.create_index("ix_signals_instrument_id", "signals", ["instrument_id"])
    op.create_index("ix_signals_created_mode", "signals", ["created_at", "trading_mode"])
    op.create_table("audit_events", sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("event_type", sa.String(80), nullable=False), sa.Column("actor", sa.String(100), nullable=False),
        sa.Column("details", sa.Text(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False))
    op.create_index("ix_audit_events_event_type", "audit_events", ["event_type"])

def downgrade():
    for table in ["audit_events", "signals", "scanner_cycles", "market_snapshots", "instruments", "broker_sessions", "global_settings"]:
        op.drop_table(table)
