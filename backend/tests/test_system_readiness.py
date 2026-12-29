from contextlib import asynccontextmanager
from datetime import UTC, datetime, timedelta
from types import SimpleNamespace

import pytest

from app.services.system_readiness import collect_readiness


class FakeResult:
    def __init__(self, value=None):
        self.value = value

    def scalar_one_or_none(self):
        return self.value

    def scalar_one(self):
        return self.value


class FakeDB:
    def __init__(self, broker_session, instrument_count):
        self.results = [FakeResult(None), FakeResult(broker_session), FakeResult(instrument_count)]

    async def execute(self, _statement):
        return self.results.pop(0)


def factory_for(db):
    @asynccontextmanager
    async def factory():
        yield db
    return factory


class FakeRedis:
    async def ping(self):
        return True


class FakeFeed:
    def get_status(self):
        return {"connected": True, "fresh": True, "started": True, "subscribed": 218}


@pytest.mark.asyncio
async def test_readiness_passes_only_when_all_dependencies_are_verified():
    now = datetime(2026, 12, 29, 9, 30, tzinfo=UTC)
    broker_session = SimpleNamespace(
        expires_at=now + timedelta(hours=12),
        status="CONNECTED",
    )
    result = await collect_readiness(
        session_factory=factory_for(FakeDB(broker_session, 218)),
        redis_client=FakeRedis(),
        shoonya_api=object(),
        feed_manager=FakeFeed(),
        trading_mode="PAPER",
        live_trading_enabled=False,
        now=now,
    )

    assert result["ready"] is True
    assert result["mode"] == "PAPER"
    assert result["live_trading_enabled"] is False
    assert result["checks"] == {
        "trading_safety": "SAFE",
        "database": "PASS",
        "redis": "PASS",
        "universe": "ACTIVE",
        "shoonya": "SESSION_ACTIVE",
        "market_feed": "CONNECTED_FRESH",
    }
    assert result["blocking_reasons"] == []


@pytest.mark.asyncio
async def test_readiness_blocks_expired_session_and_empty_universe():
    now = datetime(2026, 12, 29, 9, 30, tzinfo=UTC)
    broker_session = SimpleNamespace(
        expires_at=now - timedelta(seconds=1),
        status="CONNECTED",
    )
    result = await collect_readiness(
        session_factory=factory_for(FakeDB(broker_session, 0)),
        redis_client=FakeRedis(),
        shoonya_api=object(),
        feed_manager=FakeFeed(),
        trading_mode="PAPER",
        live_trading_enabled=False,
        now=now,
    )

    assert result["ready"] is False
    assert result["checks"]["universe"] == "EMPTY"
    assert result["checks"]["shoonya"] == "SESSION_EXPIRED"
    assert "UNIVERSE_ACTIVE" in result["blocking_reasons"]
    assert "SHOONYA_SESSION_ACTIVE" in result["blocking_reasons"]


@pytest.mark.asyncio
async def test_readiness_handles_unavailable_redis_without_claiming_ready():
    now = datetime(2026, 12, 29, 9, 30, tzinfo=UTC)
    broker_session = SimpleNamespace(
        expires_at=now + timedelta(hours=12),
        status="CONNECTED",
    )

    class BrokenRedis:
        async def ping(self):
            raise ConnectionError("redis unavailable")

    result = await collect_readiness(
        session_factory=factory_for(FakeDB(broker_session, 218)),
        redis_client=BrokenRedis(),
        shoonya_api=object(),
        feed_manager=FakeFeed(),
        trading_mode="PAPER",
        live_trading_enabled=False,
        now=now,
    )

    assert result["ready"] is False
    assert result["checks"]["redis"] == "ERROR_ConnectionError"
    assert "REDIS_PASS" in result["blocking_reasons"]


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("trading_mode", "live_trading_enabled", "expected_check"),
    [
        ("LIVE", False, "UNSAFE_MODE"),
        ("PAPER", True, "LIVE_TRADING_ENABLED"),
    ],
)
async def test_readiness_blocks_unsafe_trading_configuration(
    trading_mode, live_trading_enabled, expected_check
):
    now = datetime(2026, 12, 29, 9, 30, tzinfo=UTC)
    broker_session = SimpleNamespace(
        expires_at=now + timedelta(hours=12),
        status="CONNECTED",
    )
    result = await collect_readiness(
        session_factory=factory_for(FakeDB(broker_session, 218)),
        redis_client=FakeRedis(),
        shoonya_api=object(),
        feed_manager=FakeFeed(),
        trading_mode=trading_mode,
        live_trading_enabled=live_trading_enabled,
        now=now,
    )

    assert result["ready"] is False
    assert result["mode"] == trading_mode
    assert result["live_trading_enabled"] is live_trading_enabled
    assert result["checks"]["trading_safety"] == expected_check
    assert "TRADING_SAFETY_SAFE" in result["blocking_reasons"]
