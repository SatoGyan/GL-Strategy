"""Daily Shoonya symbol-master sync for NSE F&O cash-equity universe."""
from __future__ import annotations

import csv
import io
import zipfile
from dataclasses import dataclass

import httpx
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.entities import Instrument

NSE_MASTER_URL = "https://api.shoonya.com/NSE_symbols.txt.zip"
NFO_MASTER_URL = "https://api.shoonya.com/NFO_symbols.txt.zip"


@dataclass(frozen=True)
class MasterRow:
    exchange: str
    token: str
    symbol: str
    trading_symbol: str
    instrument_type: str
    lot_size: int


def _read_archive(content: bytes) -> list[dict[str, str]]:
    with zipfile.ZipFile(io.BytesIO(content)) as archive:
        names = [name for name in archive.namelist() if name.lower().endswith(".txt")]
        if not names:
            raise ValueError("Symbol master archive has no TXT file")
        raw = archive.read(names[0]).decode("utf-8-sig")
    sample = raw[:8192]
    try:
        dialect = csv.Sniffer().sniff(sample, delimiters="|,;\t")
    except csv.Error:
        dialect = csv.excel
    reader = csv.DictReader(io.StringIO(raw), dialect=dialect)
    if not reader.fieldnames:
        raise ValueError("Symbol master is missing its header row")
    return [
        {str(key).strip().lower(): str(value or "").strip() for key, value in row.items() if key}
        for row in reader
    ]


def _value(row: dict[str, str], *names: str) -> str:
    for name in names:
        value = row.get(name.lower())
        if value:
            return value
    return ""


def parse_fno_equity_universe(nse_bytes: bytes, nfo_bytes: bytes) -> list[MasterRow]:
    """Select stock underlyings from FUTSTK contracts and map to NSE cash tokens."""
    nfo_rows = _read_archive(nfo_bytes)
    underlying_symbols = {
        _value(row, "symbol", "underlying", "underlyingsymbol").upper()
        for row in nfo_rows
        if _value(row, "instrument", "instname", "instrumenttype").upper() in {"FUTSTK", "FUTSTK "}
    }
    underlying_symbols.discard("")
    nse_rows = _read_archive(nse_bytes)
    result: dict[str, MasterRow] = {}
    for row in nse_rows:
        symbol = _value(row, "symbol", "underlying").upper()
        token = _value(row, "token", "tk")
        trading_symbol = _value(row, "tradingsymbol", "trading_symbol", "tsym")
        instrument = _value(row, "instrument", "instname", "instrumenttype").upper()
        if not symbol or symbol not in underlying_symbols or not token or not trading_symbol:
            continue
        if instrument and instrument not in {"EQ", "EQUITY", "STK"}:
            continue
        try:
            lot_size = int(_value(row, "lotsize", "lot_size") or "1")
        except ValueError:
            lot_size = 1
        result[symbol] = MasterRow("NSE", token, symbol, trading_symbol, "EQ", max(lot_size, 1))
    if not result:
        raise ValueError("No NSE cash instruments matched NFO FUTSTK universe; refusing empty overwrite")
    return sorted(result.values(), key=lambda item: item.symbol)


async def download_and_sync_fno_universe(db: AsyncSession) -> int:
    timeout = httpx.Timeout(30.0, connect=10.0)
    async with httpx.AsyncClient(timeout=timeout, follow_redirects=True) as client:
        nse_response, nfo_response = await _download_both(client)
    rows = parse_fno_equity_universe(nse_response, nfo_response)
    for item in rows:
        result = await db.execute(
            select(Instrument).where(Instrument.exchange == item.exchange, Instrument.token == item.token)
        )
        existing = result.scalar_one_or_none()
        if existing is None:
            db.add(Instrument(
                exchange=item.exchange, token=item.token, symbol=item.symbol,
                trading_symbol=item.trading_symbol, instrument_type=item.instrument_type,
                lot_size=item.lot_size, is_enabled=True,
            ))
        else:
            existing.symbol = item.symbol
            existing.trading_symbol = item.trading_symbol
            existing.instrument_type = item.instrument_type
            existing.lot_size = item.lot_size
            existing.is_enabled = True
    await db.commit()
    return len(rows)


async def _download_both(client: httpx.AsyncClient) -> tuple[bytes, bytes]:
    import asyncio
    nse, nfo = await asyncio.gather(client.get(NSE_MASTER_URL), client.get(NFO_MASTER_URL))
    nse.raise_for_status()
    nfo.raise_for_status()
    return nse.content, nfo.content
