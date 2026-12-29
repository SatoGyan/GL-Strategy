from contextlib import asynccontextmanager
import logging

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.broker import router as broker_router
from app.api.market import router as market_router
from app.brokers.shoonya_sdk import build_shoonya_api
from app.core.config import settings

logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(application: FastAPI):
    # The SDK is initialized only when credentials exist. No login or orders are
    # triggered at startup; the OAuth code exchange remains an explicit action.
    try:
        application.state.shoonya_api = build_shoonya_api()
    except RuntimeError:
        logger.exception("Shoonya SDK could not be initialized")
        application.state.shoonya_api = None
    yield


app = FastAPI(
    title=settings.app_name,
    version="0.3.1",
    description="Shoonya F&O Gainers & Losers trading platform API",
    lifespan=lifespan,
)
app.add_middleware(
    CORSMiddleware,
    allow_origins=[settings.frontend_url],
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "DELETE"],
    allow_headers=["Authorization", "Content-Type", "X-Request-ID", "X-Admin-Token"],
)
app.include_router(market_router)
app.include_router(broker_router)


@app.get("/api/health", tags=["system"])
async def health():
    return {
        "status": "ok",
        "service": "shoonya-algo-backend",
        "trading_mode": settings.trading_mode,
        "live_trading_enabled": settings.live_trading_enabled,
    }


@app.get("/api/system/readiness", tags=["system"])
async def readiness():
    return {
        "ready": False,
        "mode": settings.trading_mode,
        "live_trading_enabled": settings.live_trading_enabled,
        "checks": {
            "database": "not_checked",
            "redis": "not_checked",
            "shoonya": "sdk_initialized" if getattr(app.state, "shoonya_api", None) else "not_configured",
            "market_feed": "not_connected",
        },
        "message": "Broker login, database connectivity and streaming feed still require runtime verification.",
    }
