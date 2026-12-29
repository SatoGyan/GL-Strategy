from datetime import datetime, timedelta, timezone
from decimal import Decimal
import pytest
from app.brokers.shoonya_market_data import MarketQuote, is_quote_fresh, normalize_quote

def test_normalize_shoonya_quote():
    quote = normalize_quote({"lp": "125.5", "c": "120", "v": "1000", "tsym": "ABC-EQ"}, exchange="NSE", token="123")
    assert quote.ltp == Decimal("125.5")
    assert quote.change_percent.quantize(Decimal("0.001")) == Decimal("4.583")

def test_reject_quote_without_close():
    with pytest.raises(ValueError):
        normalize_quote({"lp": "100"}, exchange="NSE", token="1")

def test_stale_quote_is_not_fresh():
    quote = MarketQuote("NSE", "1", "ABC", Decimal("100"), Decimal("99"), 10,
                        datetime.now(timezone.utc) - timedelta(seconds=20))
    assert not is_quote_fresh(quote)
