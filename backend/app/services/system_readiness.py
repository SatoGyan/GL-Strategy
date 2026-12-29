"""Runtime readiness checks for the scanner.

A healthy HTTP process is not proof that the database, broker session or
market-data feed is ready. This module deliberately reports each dependency
separately and never starts the feed or submits an order.
"""
from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from sqlalchemy import func, select, text

from app.models.entities import BrokerSession, Instrument


def _utc(value: datetime) -> datetime:
    return value.replace(tzinfo=timezone.utc) if value.tzinfo is None else value


async def collect_readiness(
    *,
    session_factory: Any,
    redis_client: Any,
    shoonya_api: Any,
    feed_manager: Any,
    trading_mode: str,
    live_trading_enabled: bool,
    now: datetime | None = None,
) -> dict[str, Any]:
    current = _utc(now or datetime.now(timezone.utc))
    checks = {
        "trading_safety": "SAFE",
        "database": "NOT_CHECKED",
        "redis": "NOT_CHECKED",
        "universe": "NOT_CHECKED",
        "shoonya": "NOT_CONNECTED",
        "market_feed": "NOT_READY",
    }
    normalized_mode = str(trading_mode).strip().upper()
    if normalized_mode != "PAPER":
        checks["trading_safety"] = "UNSAFE_MODE"
    elif live_trading_enabled:
        checks["trading_safety"] = "LIVE_TRADING_ENABLED"

    active_instruments = 0
    broker_session = None
    feed_state: dict[str, Any] = {
        "connected": False,
        "started": False,
        "fresh": False,
        "subscribed": 0,
        "last_tick_at": None,
        "last_error": None,
        "universe_size": 0,
    }

    try:
        async with session_factory() as db:
            await db.execute(text("SELECT 1"))
            session_result = await db.execute(
                select(BrokerSession)
                .where(
                    BrokerSession.broker == "SHOONYA",
                    BrokerSession.is_active.is_(True),
                )
                .order_by(BrokerSession.id.desc())
                .limit(1)
            )
            broker_session = session_result.scalar_one_or_none()
            count_result = await db.execute(
                select(func.count(Instrument.id)).where(
                    Instrument.exchange == "NSE",
                    Instrument.is_enabled.is_(True),
                )
            )
            active_instruments = int(count_result.scalar_one())
        checks["database"] = "PASS"
        checks["universe"] = "ACTIVE" if active_instruments > 0 else "EMPTY"
    except Exception as exc:  # noqa: BLE001 - report a safe class name only
        checks["database"] = f"ERROR_{type(exc).__name__}"
        checks["universe"] = "NOT_CHECKED"

    if redis_client is not None:
        try:
            await redis_client.ping()
            checks["redis"] = "PASS"
        except Exception as exc:  # noqa: BLE001
            checks["redis"] = f"ERROR_{type(exc).__name__}"
    else:
        checks["redis"] = "NOT_CONFIGURED"

    if shoonya_api is None:
        checks["shoonya"] = "SDK_NOT_CONFIGURED"
    elif broker_session is None:
        checks["shoonya"] = "NOT_CONNECTED"
    elif _utc(broker_session.expires_at) <= current:
        checks["shoonya"] = "SESSION_EXPIRED"
    elif broker_session.status != "CONNECTED":
        checks["shoonya"] = "SESSION_INACTIVE"
    else:
        checks["shoonya"] = "SESSION_ACTIVE"

    if feed_manager is not None:
        try:
            feed_state = feed_manager.get_status()
            if feed_state.get("connected") and feed_state.get("fresh"):
                checks["market_feed"] = "CONNECTED_FRESH"
        except Exception as exc:  # noqa: BLE001
            feed_state = {**feed_state, "last_error": type(exc).__name__}

    required = {
        "trading_safety": "SAFE",
        "database": "PASS",
        "redis": "PASS",
        "universe": "ACTIVE",
        "shoonya": "SESSION_ACTIVE",
        "market_feed": "CONNECTED_FRESH",
    }
    blocking_reasons = [
        f"{key.upper()}_{value}"
        for key, value in required.items()
        if checks[key] != value
    ]
    ready = not blocking_reasons

    return {
        "ready": ready,
        "mode": normalized_mode,
        "live_trading_enabled": bool(live_trading_enabled),
        "checks": checks,
        "active_nse_instruments": active_instruments,
        "market_feed": feed_state,
        "blocking_reasons": blocking_reasons,
        "message": (
            "All scanner prerequisites are verified."
            if ready
            else "Scanner is blocked until every infrastructure and market-data check passes."
        ),
    }
