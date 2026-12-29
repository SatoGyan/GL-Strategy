from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.broker import router as broker_router
from app.api.market import router as market_router
from app.core.config import settings


@asynccontextmanager
async def lifespan(_: FastAPI):
    # Workers start only after migrations, recovery and distributed locking are implemented.
    yield


app = FastAPI(
    title=settings.app_name,
    version="0.3.0",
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
            "shoonya": "adapter_not_initialized",
            "market_feed": "not_connected",
        },
        "message": "External infrastructure and broker adapters are not yet initialized.",
    }
