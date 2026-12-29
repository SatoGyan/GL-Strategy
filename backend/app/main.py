from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from redis.asyncio import from_url
from app.api.broker import router as broker_router
from app.api.market import router as market_router
from app.api.market_feed import router as market_feed_router
from app.brokers.shoonya_feed import ShoonyaFeedManager
from app.brokers.shoonya_sdk import build_shoonya_api
from app.core.config import settings
from app.db.session import SessionFactory

@asynccontextmanager
async def lifespan(application: FastAPI):
    try:
        application.state.shoonya_api = build_shoonya_api()
    except RuntimeError:
        application.state.shoonya_api = None
    redis_client = from_url(settings.redis_url, decode_responses=True)
    application.state.redis = redis_client
    application.state.feed_manager = ShoonyaFeedManager(session_factory=SessionFactory, redis=redis_client)
    yield
    await application.state.feed_manager.stop()
    await redis_client.aclose()

app = FastAPI(title=settings.app_name, version="0.4.0", description="Shoonya F&O Gainers & Losers trading platform API", lifespan=lifespan)
app.add_middleware(CORSMiddleware, allow_origins=[settings.frontend_url], allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "DELETE"],
    allow_headers=["Authorization", "Content-Type", "X-Request-ID", "X-Admin-Token"])
app.include_router(market_router)
app.include_router(broker_router)
app.include_router(market_feed_router)

@app.get("/api/health", tags=["system"])
async def health():
    return {"status": "ok", "service": "shoonya-algo-backend", "trading_mode": settings.trading_mode,
            "live_trading_enabled": settings.live_trading_enabled}

@app.get("/api/system/readiness", tags=["system"])
async def readiness():
    manager = getattr(app.state, "feed_manager", None)
    state = manager.get_status() if manager else {"connected": False, "fresh": False}
    return {"ready": False, "mode": settings.trading_mode, "live_trading_enabled": settings.live_trading_enabled,
        "checks": {"database": "not_checked", "redis": "not_checked",
        "shoonya": "sdk_initialized" if getattr(app.state, "shoonya_api", None) else "not_configured",
        "market_feed": "connected_fresh" if state.get("connected") and state.get("fresh") else "not_ready"},
        "market_feed": state, "message": "Live feed freshness must be verified before scanner use."}
