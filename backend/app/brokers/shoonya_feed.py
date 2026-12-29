"""Single-connection Shoonya market feed with DB snapshots and Redis latest ticks."""
from __future__ import annotations

import asyncio
import logging
from datetime import datetime, timezone
from typing import Any

from redis.asyncio import Redis
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.core.security import decrypt_secret
from app.models.entities import BrokerSession, Instrument, MarketSnapshot
from app.brokers.shoonya_market_data import normalize_quote

logger = logging.getLogger(__name__)


class ShoonyaFeedManager:
    def __init__(self, *, api: Any, session_factory: async_sessionmaker[AsyncSession],
                 redis: Redis, max_stale_seconds: int = 10):
        self.api = api
        self.session_factory = session_factory
        self.redis = redis
        self.max_stale_seconds = max_stale_seconds
        self.loop: asyncio.AbstractEventLoop | None = None
        self.status: dict[str, Any] = {
            "connected": False, "started": False, "subscribed": 0,
            "last_tick_at": None, "last_error": None,
        }
        self._instrument_ids: dict[tuple[str, str], int] = {}
        self._subscriptions: list[str] = []
        self._started = False

    async def start(self) -> dict[str, Any]:
        if self._started:
            return self.get_status()
        self.loop = asyncio.get_running_loop()
        async with self.session_factory() as db:
            session_result = await db.execute(
                select(BrokerSession)
                .where(BrokerSession.broker == "SHOONYA", BrokerSession.is_active.is_(True))
                .order_by(BrokerSession.id.desc()).limit(1)
            )
            broker_session = session_result.scalar_one_or_none()
            if broker_session is None or broker_session.expires_at <= datetime.now(timezone.utc):
                raise RuntimeError("A valid Shoonya session is required before starting market feed")
            instrument_result = await db.execute(
                select(Instrument).where(Instrument.exchange == "NSE", Instrument.is_enabled.is_(True))
            )
            instruments = instrument_result.scalars().all()
            if not instruments:
                raise RuntimeError("NSE F&O underlying universe is empty; sync symbol master first")
            self._instrument_ids = {(item.exchange, item.token): item.id for item in instruments}
            self._subscriptions = [f"{item.exchange}|{item.token}" for item in instruments]
            token = decrypt_secret(broker_session.encrypted_access_token)
            set_session = getattr(self.api, "set_session", None)
            if not callable(set_session):
                raise RuntimeError("Installed Shoonya SDK does not expose set_session(uid, actid, token)")
            account_id = broker_session.account_masked
            # The SDK needs the real actid, not the masked account. Do not infer it.
            raise RuntimeError(
                "Feed cannot start safely: BrokerSession must persist encrypted account id separately; "
                "masked account display value is not an SDK actid."
            )

    def _on_open(self) -> None:
        self.status["connected"] = True
        self.status["last_error"] = None
        try:
            self.api.subscribe(self._subscriptions)
            self.status["subscribed"] = len(self._subscriptions)
        except Exception as exc:
            self.status["last_error"] = "subscribe_failed"
            logger.exception("Shoonya subscribe failed: %s", type(exc).__name__)

    def _on_close(self) -> None:
        self.status["connected"] = False
        self.status["subscribed"] = 0

    def _on_error(self, error: Any) -> None:
        self.status["connected"] = False
        self.status["last_error"] = str(error)[:300]

    def _on_tick(self, payload: dict[str, Any]) -> None:
        if not isinstance(payload, dict):
            return
        exchange = str(payload.get("e") or "NSE")
        token = str(payload.get("tk") or "")
        if not token or (exchange, token) not in self._instrument_ids or not self.loop:
            return
        asyncio.run_coroutine_threadsafe(self._persist_tick(payload, exchange, token), self.loop)

    async def _persist_tick(self, payload: dict[str, Any], exchange: str, token: str) -> None:
        try:
            quote = normalize_quote(payload, exchange=exchange, token=token)
            instrument_id = self._instrument_ids[(exchange, token)]
            now = quote.received_at
            snapshot = MarketSnapshot(
                instrument_id=instrument_id, ltp=quote.ltp, previous_close=quote.previous_close,
                open_price=_decimal(payload.get("o")), high_price=_decimal(payload.get("h")),
                low_price=_decimal(payload.get("l")), volume=quote.volume,
                change_percent=quote.change_percent, captured_at=now,
            )
            async with self.session_factory() as db:
                db.add(snapshot)
                await db.commit()
            await self.redis.set(
                f"market:latest:{exchange}:{token}",
                _json_quote(quote, instrument_id),
                ex=self.max_stale_seconds * 3,
            )
            self.status["last_tick_at"] = now.isoformat()
            self.status["last_error"] = None
        except Exception as exc:
            self.status["last_error"] = "tick_persist_failed"
            logger.exception("Could not persist market tick: %s", type(exc).__name__)

    def get_status(self) -> dict[str, Any]:
        last = self.status.get("last_tick_at")
        fresh = False
        if last:
            try:
                fresh = (datetime.now(timezone.utc) - datetime.fromisoformat(last)).total_seconds() <= self.max_stale_seconds
            except ValueError:
                fresh = False
        return {**self.status, "fresh": fresh, "universe_size": len(self._subscriptions)}

    async def stop(self) -> dict[str, Any]:
        close = getattr(self.api, "close_websocket", None)
        if callable(close):
            close()
        self._started = False
        self.status.update({"connected": False, "started": False, "subscribed": 0})
        return self.get_status()


def _decimal(value: Any):
    from decimal import Decimal, InvalidOperation
    try:
        return Decimal(str(value)) if value not in (None, "") else None
    except InvalidOperation:
        return None


def _json_quote(quote, instrument_id: int) -> str:
    import json
    return json.dumps({
        "instrument_id": instrument_id, "exchange": quote.exchange, "token": quote.token,
        "symbol": quote.trading_symbol, "ltp": str(quote.ltp),
        "previous_close": str(quote.previous_close), "change_percent": str(quote.change_percent),
        "volume": quote.volume, "received_at": quote.received_at.isoformat(),
    })
