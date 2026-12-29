from dataclasses import dataclass
from decimal import Decimal


@dataclass(frozen=True)
class RiskLimits:
    max_active_positions: int = 1
    max_trades_per_day: int = 1
    max_daily_loss: Decimal = Decimal("2000")
    max_trade_loss: Decimal = Decimal("1000")
    max_capital_usage_percent: Decimal = Decimal("50")
    max_consecutive_losses: int = 2


@dataclass(frozen=True)
class RiskSnapshot:
    active_positions: int
    trades_today: int
    realized_pnl_today: Decimal
    estimated_trade_loss: Decimal
    capital_required: Decimal
    available_capital: Decimal
    consecutive_losses: int
    broker_ready: bool
    market_data_fresh: bool


def evaluate_entry_risk(limits: RiskLimits, snapshot: RiskSnapshot) -> list[str]:
    """Return every blocking reason; this function never submits an order."""
    reasons: list[str] = []
    if snapshot.active_positions >= limits.max_active_positions:
        reasons.append("MAX_ACTIVE_POSITIONS_REACHED")
    if snapshot.trades_today >= limits.max_trades_per_day:
        reasons.append("MAX_TRADES_PER_DAY_REACHED")
    if snapshot.realized_pnl_today <= -abs(limits.max_daily_loss):
        reasons.append("MAX_DAILY_LOSS_REACHED")
    if snapshot.estimated_trade_loss > abs(limits.max_trade_loss):
        reasons.append("MAX_TRADE_LOSS_EXCEEDED")
    if snapshot.available_capital <= 0 or snapshot.capital_required > snapshot.available_capital:
        reasons.append("INSUFFICIENT_AVAILABLE_CAPITAL")
    elif snapshot.capital_required * Decimal("100") / snapshot.available_capital > limits.max_capital_usage_percent:
        reasons.append("CAPITAL_USAGE_LIMIT_EXCEEDED")
    if snapshot.consecutive_losses >= limits.max_consecutive_losses:
        reasons.append("MAX_CONSECUTIVE_LOSSES_REACHED")
    if not snapshot.broker_ready:
        reasons.append("BROKER_NOT_READY")
    if not snapshot.market_data_fresh:
        reasons.append("MARKET_DATA_STALE")
    return reasons
