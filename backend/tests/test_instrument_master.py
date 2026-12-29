import io
import zipfile

from app.brokers.instrument_master import parse_fno_equity_universe


def _zip(text: str) -> bytes:
    stream = io.BytesIO()
    with zipfile.ZipFile(stream, "w") as archive:
        archive.writestr("symbols.txt", text)
    return stream.getvalue()


def test_maps_fno_stock_underlying_to_nse_cash_token():
    nfo = _zip("Exchange,Token,LotSize,Symbol,TradingSymbol,Expiry,Instrument,OptionType,StrikePrice,TickSize\nNFO,100,250,ABC,ABC26JANFUT,26-JAN-2027,FUTSTK,,0,0.05\nNFO,101,75,NIFTY,NIFTY26JANFUT,26-JAN-2027,FUTIDX,,0,0.05\n")
    nse = _zip("Exchange,Token,LotSize,Symbol,TradingSymbol,Expiry,Instrument,OptionType,StrikePrice,TickSize\nNSE,22,1,ABC,ABC-EQ,,,EQ,,,0.05\nNSE,26000,1,NIFTY,NIFTY 50,,,INDEX,,,0.05\n")
    rows = parse_fno_equity_universe(nse, nfo)
    assert len(rows) == 1
    assert rows[0].symbol == "ABC"
    assert rows[0].token == "22"
    assert rows[0].trading_symbol == "ABC-EQ"
