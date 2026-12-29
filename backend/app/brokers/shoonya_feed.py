import asyncio
import json
import logging
from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation
from typing import Any

import websockets
from redis.asyncio import Redis
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.brokers.shoonya_market_data import normalize_quote
from app.core.config import settings
from app.core.security import decrypt_secret
from app.models.entities import BrokerSession, Instrument, MarketSnapshot

logger = logging.getLogger(__name__)
WS_URL = "wss://api.shoonya.com/NorenWSAPI/"


class ShoonyaFeedManager:
    def __init__(self, *, session_factory: async_sessionmaker[AsyncSession], redis: Redis, max_stale_seconds: int = 10):
        self.session_factory, self.redis = session_factory, redis
        self.max_stale_seconds = max_stale_seconds
        self.status = {"connected": False, "started": False, "subscribed": 0, "last_tick_at": None, "last_error": None, "reconnects": 0}
        self._instrument_ids = {}
        self._subscriptions = []
        self._ticks = {}
        self._task = None
        self._stop = asyncio.Event()

    async def start(self):
        if self._task and not self._task.done():
            return self.get_status()
        async with self.session_factory() as db:
            session = (await db.execute(select(BrokerSession).where(
                BrokerSession.broker == "SHOONYA", BrokerSession.is_active.is_(True)
            ).order_by(BrokerSession.id.desc()).limit(1))).scalar_one_or_none()
            if not session or session.expires_at <= datetime.now(timezone.utc):
                raise RuntimeError("A valid Shoonya session is required")
            instruments = (await db.execute(select(Instrument).where(
                Instrument.exchange == "NSE", Instrument.is_enabled.is_(True)
            ))).scalars().all()
            if not instruments:
                raise RuntimeError("Sync NSE F&O underlying symbol master before starting feed")
            if not session.encrypted_account_id:
                raise RuntimeError("Shoonya session lacks encrypted actid; reconnect broker session")
            self._instrument_ids = {(i.exchange, i.token): i.id for i in instruments}
            self._subscriptions = [f"{i.exchange}|{i.token}" for i in instruments]
            self._actid = decrypt_secret(session.encrypted_account_id)
            self._token = decrypt_secret(session.encrypted_access_token)
            self._uid = settings.shoonya_user_id
        if not all((self._uid, self._actid, self._token)):
            raise RuntimeError("Shoonya UID, actid or access token missing")
        self._stop = asyncio.Event()
        self._task = asyncio.create_task(self._run(), name="shoonya-market-websocket")
        self.status.update({"started": True, "last_error": None})
        return self.get_status()

    async def _run(self):
        delay = 1
        while not self._stop.is_set():
            try:
                async with websockets.connect(WS_URL, ping_interval=20, ping_timeout=20, close_timeout=5, max_size=2**20) as ws:
                    await ws.send(json.dumps({"t": "a", "uid": self._uid, "actid": self._actid, "source": "API", "accesstoken": self._token}))
                    ack = json.loads(await asyncio.wait_for(ws.recv(), timeout=10))
                    if ack.get("t") != "ak" or ack.get("s") != "Ok":
                        raise RuntimeError("Shoonya WebSocket authentication rejected")
                    await ws.send(json.dumps({"t": "t", "k": "#".join(self._subscriptions)}))
                    self.status.update({"connected": True, "subscribed": len(self._subscriptions), "last_error": None})
                    delay = 1
                    async for raw in ws:
                        if self._stop.is_set():
                            break
                        try:
                            msg = json.loads(raw)
                        except (TypeError, json.JSONDecodeError):
                            continue
                        if isinstance(msg, dict) and msg.get("t") in {"tk", "tf"}:
                            await self._on_tick(msg)
                        elif isinstance(msg, dict) and msg.get("t") == "ck":
                            await ws.send(json.dumps({"t": "pong"}))
            except asyncio.CancelledError:
                raise
            except Exception as exc:
                self.status.update({"connected": False, "subscribed": 0, "last_error": type(exc).__name__, "reconnects": self.status["reconnects"] + 1})
                logger.warning("Shoonya feed reconnecting after %s", type(exc).__name__)
                try:
                    await asyncio.wait_for(self._stop.wait(), timeout=delay)
                except asyncio.TimeoutError:
                    pass
                delay = min(delay * 2, 30)
        self.status.update({"connected": False, "started": False, "subscribed": 0})

    async def _on_tick(self, msg: dict[str, Any]):
        exchange, token = str(msg.get("e") or ""), str(msg.get("tk") or "")
        key = (exchange, token)
        instrument_id = self._instrument_ids.get(key)
        if not instrument_id:
            return
        merged = self._ticks.setdefault(key, {})
        merged.update({k: v for k, v in msg.items() if v not in (None, "")})
        if not merged.get("lp") or not merged.get("c"):
            return
        try:
            quote = normalize_quote(merged, exchange=exchange, token=token)
            now = quote.received_at
            async with self.session_factory() as db:
                db.add(MarketSnapshot(
                    instrument_id=instrument_id, ltp=quote.ltp, previous_close=quote.previous_close,
                    open_price=_decimal(merged.get("o")), high_price=_decimal(merged.get("h")),
                    low_price=_decimal(merged.get("l")), volume=quote.volume,
                    change_percent=quote.change_percent, captured_at=now,
                ))
                await db.commit()
            await self.redis.set(f"market:latest:{exchange}:{token}", json.dumps({
                "instrument_id": instrument_id, "exchange": exchange, "token": token,
                "symbol": quote.trading_symbol, "ltp": str(quote.ltp),
                "previous_close": str(quote.previous_close), "change_percent": str(quote.change_percent),
                "volume": quote.volume, "received_at": now.isoformat(),
            }), ex=self.max_stale_seconds * 3)
            self.status["last_tick_at"] = now.isoformat()
            self.status["last_error"] = None
        except (ValueError, InvalidOperation):
            self.status["last_error"] = "invalid_tick"
        except Exception as exc:
            self.status["last_error"] = "tick_persist_failed"
            logger.exception("Tick persistence failed: %s", type(exc).__name__)

    def get_status(self):
        fresh = False
        last = self.status.get("last_tick_at")
        if last:
            try:
                age = (datetime.now(timezone.utc) - datetime.fromisoformat(last)).total_seconds()
                fresh = 0 <= age <= self.max_stale_seconds
            except ValueError:
                pass
        return {**self.status, "fresh": fresh, "universe_size": len(self._subscriptions)}

    async def stop(self):
        self._stop.set()
        if self._task and not self._task.done():
            self._task.cancel()
            try:
                await self._task
            except asyncio.CancelledError:
                pass
        self.status.update({"connected": False, "started": False, "subscribed": 0})
        return self.get_status()


def _decimal(value):
    try:
        return Decimal(str(value)) if value not in (None, "") else None
    except InvalidOperation:
        return None
