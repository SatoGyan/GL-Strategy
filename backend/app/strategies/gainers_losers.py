from dataclasses import dataclass
from decimal import Decimal
from typing import Literal, Sequence


@dataclass(frozen=True)
class Quote:
    instrument_id: int
    symbol: str
    ltp: Decimal
    previous_close: Decimal
    volume: int
    is_eligible: bool = True
    trend_confirmed: bool = False
    breakout_confirmed: bool = False
    breakdown_confirmed: bool = False
    open_equals_low: bool = False
    open_equals_high: bool = False

    @property
    def change_percent(self) -> Decimal:
        if self.previous_close <= 0:
            return Decimal("0")
        return (self.ltp - self.previous_close) * Decimal("100") / self.previous_close


@dataclass(frozen=True)
class ScannerConfig:
    top_n: int = 20
    min_volume: int = 1
    min_abs_change_percent: Decimal = Decimal("0")
    require_trend: bool = True
    require_breakout: bool = True
    require_open_low_for_gainers: bool = False
    require_open_high_for_losers: bool = False


@dataclass(frozen=True)
class StrategySignal:
    instrument_id: int
    symbol: str
    direction: Literal["BUY_CE", "BUY_PE"]
    change_percent: Decimal


def rank_gainers_losers(
    quotes: Sequence[Quote], config: ScannerConfig = ScannerConfig()
) -> tuple[list[Quote], list[Quote]]:
    eligible = [
        q for q in quotes
        if q.is_eligible and q.volume >= config.min_volume and q.previous_close > 0
    ]
    gainers = sorted(
        (q for q in eligible if q.change_percent > 0),
        key=lambda q: q.change_percent,
        reverse=True,
    )[: config.top_n]
    losers = sorted(
        (q for q in eligible if q.change_percent < 0),
        key=lambda q: q.change_percent,
    )[: config.top_n]
    return gainers, losers


def generate_candidates(
    gainers: Sequence[Quote],
    losers: Sequence[Quote],
    config: ScannerConfig = ScannerConfig(),
) -> list[StrategySignal]:
    signals: list[StrategySignal] = []
    for quote, direction in [
        *((q, "BUY_CE") for q in gainers),
        *((q, "BUY_PE") for q in losers),
    ]:
        if abs(quote.change_percent) < config.min_abs_change_percent:
            continue
        if config.require_trend and not quote.trend_confirmed:
            continue
        if config.require_breakout:
            confirmed = quote.breakout_confirmed if direction == "BUY_CE" else quote.breakdown_confirmed
            if not confirmed:
                continue
        if direction == "BUY_CE" and config.require_open_low_for_gainers and not quote.open_equals_low:
            continue
        if direction == "BUY_PE" and config.require_open_high_for_losers and not quote.open_equals_high:
            continue
        signals.append(StrategySignal(quote.instrument_id, quote.symbol, direction, quote.change_percent))
    return signals
