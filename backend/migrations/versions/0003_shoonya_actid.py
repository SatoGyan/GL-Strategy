"""Persist encrypted Shoonya actid for WebSocket handshake."""
from alembic import op
import sqlalchemy as sa
revision = "0003_shoonya_actid"
down_revision = "0002_paper_trading"
branch_labels = None
depends_on = None

def upgrade():
    op.add_column("broker_sessions", sa.Column("encrypted_account_id", sa.Text(), nullable=True))

def downgrade():
    op.drop_column("broker_sessions", "encrypted_account_id")
