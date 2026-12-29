from datetime import date, datetime, timezone
from decimal import Decimal

from app.core.market_calendar import is_trading_day, market_phase
from app.engines.risk import RiskLimits, RiskSnapshot, evaluate_entry_risk


def test_weekend_and_exchange_holidays_are_not_trading_days():
    assert not is_trading_day(date(2026, 12, 26))
    assert not is_trading_day(date(2026, 12, 25), {date(2026, 12, 25)})


def test_market_phase_uses_ist():
    # 03:45 UTC is 09:15 IST.
    assert market_phase(datetime(2026, 12, 29, 3, 45, tzinfo=timezone.utc)) == "REGULAR"


def test_risk_engine_returns_all_blocking_reasons():
    limits = RiskLimits()
    snapshot = RiskSnapshot(
        active_positions=1, trades_today=1, realized_pnl_today=Decimal("-2500"),
        estimated_trade_loss=Decimal("1200"), capital_required=Decimal("10000"),
        available_capital=Decimal("5000"), consecutive_losses=2,
        broker_ready=False, market_data_fresh=False,
    )
    reasons = evaluate_entry_risk(limits, snapshot)
    assert "MAX_ACTIVE_POSITIONS_REACHED" in reasons
    assert "MAX_DAILY_LOSS_REACHED" in reasons
    assert "BROKER_NOT_READY" in reasons
    assert "MARKET_DATA_STALE" in reasons
