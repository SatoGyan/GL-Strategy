from decimal import Decimal
import pytest
from app.engines.paper_trading import PaperOrderRequest, mark_paper_position, open_paper_position, validate_paper_order

def request(**changes):
    values = dict(idempotency_key="signal-001", instrument_id=1, symbol="NIFTY26JAN25000CE",
                  direction="BUY_CE", entry_price=Decimal("100"), stop_loss=Decimal("80"),
                  target=Decimal("140"), quantity=25, max_active_positions=1)
    values.update(changes)
    return PaperOrderRequest(**values)

def test_paper_position_opens_from_supplied_market_fill():
    pos = open_paper_position(request(), fill_price=Decimal("101"))
    assert pos.status == "OPEN" and pos.entry_price == Decimal("101")

def test_max_active_positions_blocks_second_entry():
    with pytest.raises(ValueError, match="MAX_ACTIVE_POSITIONS_REACHED"):
        validate_paper_order(request(), active_positions=1)

def test_stop_loss_closes_position_and_calculates_pnl():
    pos = open_paper_position(request(), fill_price=Decimal("100"))
    closed = mark_paper_position(pos, market_price=Decimal("75"))
    assert closed.status == "CLOSED_SL" and closed.exit_price == Decimal("80")
    assert closed.realized_pnl == Decimal("-500")

def test_target_closes_position_and_calculates_pnl():
    pos = open_paper_position(request(), fill_price=Decimal("100"))
    closed = mark_paper_position(pos, market_price=Decimal("145"))
    assert closed.status == "CLOSED_TARGET" and closed.exit_price == Decimal("140")
    assert closed.realized_pnl == Decimal("1000")

def test_invalid_risk_levels_are_rejected():
    with pytest.raises(ValueError):
        validate_paper_order(request(stop_loss=Decimal("110")), active_positions=0)

def test_fill_outside_configured_risk_range_is_rejected():
    with pytest.raises(ValueError, match="Actual fill price"):
        open_paper_position(request(), fill_price=Decimal("150"))
