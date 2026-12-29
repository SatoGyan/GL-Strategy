from decimal import Decimal

from app.strategies.gainers_losers import Quote, ScannerConfig, generate_candidates, rank_gainers_losers


def q(i: int, change: str, **kwargs) -> Quote:
    return Quote(i, f"SYM{i}", Decimal("100") * (1 + Decimal(change) / 100), Decimal("100"), 1000, **kwargs)


def test_rank_top_gainers_and_losers():
    gainers, losers = rank_gainers_losers([q(1, "4"), q(2, "-3"), q(3, "2")], ScannerConfig(top_n=1))
    assert [x.instrument_id for x in gainers] == [1]
    assert [x.instrument_id for x in losers] == [2]


def test_percentage_change_alone_never_creates_signal():
    quote = q(1, "4", trend_confirmed=False, breakout_confirmed=False)
    assert generate_candidates([quote], [], ScannerConfig()) == []


def test_gainer_requires_confirmed_trend_and_breakout():
    quote = q(1, "4", trend_confirmed=True, breakout_confirmed=True)
    signals = generate_candidates([quote], [], ScannerConfig())
    assert len(signals) == 1
    assert signals[0].direction == "BUY_CE"
