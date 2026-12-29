from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.core.config import settings


@asynccontextmanager
async def lifespan(_: FastAPI):
    # External connections and background workers are deliberately not started
    # until their lifecycle and distributed-lock implementations are installed.
    yield


app = FastAPI(
    title=settings.app_name,
    version="0.1.0",
    description="Shoonya F&O Gainers & Losers trading platform API",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[settings.frontend_url],
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "DELETE"],
    allow_headers=["Authorization", "Content-Type", "X-Request-ID"],
)


@app.get("/api/health", tags=["system"])
async def health() -> dict[str, str | bool]:
    return {
        "status": "ok",
        "service": "shoonya-algo-backend",
        "trading_mode": settings.trading_mode,
        "live_trading_enabled": settings.live_trading_enabled,
    }


@app.get("/api/system/readiness", tags=["system"])
async def readiness() -> dict[str, object]:
    return {
        "ready": False,
        "mode": settings.trading_mode,
        "live_trading_enabled": settings.live_trading_enabled,
        "checks": {
            "database": "not_checked",
            "redis": "not_checked",
            "shoonya": "not_configured",
            "market_feed": "not_connected",
        },
        "message": "Infrastructure and broker adapters are not yet initialized.",
    }
