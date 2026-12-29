"""Pure PAPER trading lifecycle logic. No broker SDK or live order path exists here."""
from dataclasses import dataclass
from decimal import Decimal
from typing import Literal

Direction = Literal["BUY_CE", "BUY_PE"]
PositionStatus = Literal["OPEN", "CLOSED_SL", "CLOSED_TARGET", "CLOSED_MANUAL"]

@dataclass(frozen=True)
class PaperOrderRequest:
    idempotency_key: str
    instrument_id: int
    symbol: str
    direction: Direction
    entry_price: Decimal
    stop_loss: Decimal
    target: Decimal
    quantity: int
    max_active_positions: int = 1

@dataclass(frozen=True)
class PaperPosition:
    idempotency_key: str
    instrument_id: int
    symbol: str
    direction: Direction
    entry_price: Decimal
    current_price: Decimal
    stop_loss: Decimal
    target: Decimal
    quantity: int
    status: PositionStatus = "OPEN"
    exit_price: Decimal | None = None
    realized_pnl: Decimal = Decimal("0")

def validate_paper_order(request: PaperOrderRequest, *, active_positions: int) -> None:
    if not request.idempotency_key.strip():
        raise ValueError("An idempotency key is required")
    if request.instrument_id <= 0 or not request.symbol.strip():
        raise ValueError("A valid instrument is required")
    if request.quantity <= 0:
        raise ValueError("Quantity must be positive")
    if request.max_active_positions < 1 or active_positions >= request.max_active_positions:
        raise ValueError("MAX_ACTIVE_POSITIONS_REACHED")
    if request.entry_price <= 0:
        raise ValueError("Entry price must be positive")
    if not (Decimal("0") < request.stop_loss < request.entry_price < request.target):
        raise ValueError("For long option buying, require 0 < SL < entry < target")

def open_paper_position(request: PaperOrderRequest, *, fill_price: Decimal, active_positions: int = 0) -> PaperPosition:
    validate_paper_order(request, active_positions=active_positions)
    if fill_price <= 0:
        raise ValueError("A real, positive market quote is required for a PAPER fill")
    if not (request.stop_loss < fill_price < request.target):
        raise ValueError("Actual fill price must remain between stop loss and target")
    return PaperPosition(request.idempotency_key, request.instrument_id, request.symbol,
                         request.direction, fill_price, fill_price, request.stop_loss,
                         request.target, request.quantity)

def mark_paper_position(position: PaperPosition, *, market_price: Decimal) -> PaperPosition:
    if position.status != "OPEN":
        return position
    if market_price <= 0:
        raise ValueError("Market price must be positive")
    status: PositionStatus = "OPEN"
    exit_price = None
    if market_price <= position.stop_loss:
        status, exit_price = "CLOSED_SL", position.stop_loss
    elif market_price >= position.target:
        status, exit_price = "CLOSED_TARGET", position.target
    if exit_price is None:
        return PaperPosition(position.idempotency_key, position.instrument_id, position.symbol,
                             position.direction, position.entry_price, market_price, position.stop_loss,
                             position.target, position.quantity)
    pnl = (exit_price - position.entry_price) * position.quantity
    return PaperPosition(position.idempotency_key, position.instrument_id, position.symbol,
                         position.direction, position.entry_price, market_price, position.stop_loss,
                         position.target, position.quantity, status, exit_price, pnl)
