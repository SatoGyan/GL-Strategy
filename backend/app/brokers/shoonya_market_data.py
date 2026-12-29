from dataclasses import dataclass
from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation
from typing import Any

@dataclass(frozen=True)
class MarketQuote:
    exchange: str
    token: str
    trading_symbol: str
    ltp: Decimal
    previous_close: Decimal
    volume: int
    received_at: datetime
    @property
    def change_percent(self) -> Decimal:
        if self.previous_close <= 0:
            return Decimal("0")
        return (self.ltp - self.previous_close) * Decimal("100") / self.previous_close

def normalize_quote(payload: dict[str, Any], *, exchange: str, token: str) -> MarketQuote:
    try:
        ltp, close = Decimal(str(payload["lp"])), Decimal(str(payload["c"]))
        volume = int(payload.get("v") or 0)
    except (KeyError, ValueError, TypeError, InvalidOperation) as exc:
        raise ValueError("Shoonya quote is missing valid lp/c/v fields") from exc
    if ltp <= 0 or close <= 0 or volume < 0:
        raise ValueError("Shoonya quote contains invalid price or volume values")
    return MarketQuote(exchange, token, str(payload.get("tsym") or token),
                       ltp, close, volume, datetime.now(timezone.utc))

def is_quote_fresh(quote: MarketQuote, *, now: datetime | None = None, max_age_seconds: int = 10) -> bool:
    current = now or datetime.now(timezone.utc)
    if quote.received_at.tzinfo is None:
        return False
    age = (current - quote.received_at).total_seconds()
    return 0 <= age <= max_age_seconds
