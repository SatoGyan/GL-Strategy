from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy.ext.asyncio import AsyncSession
from app.api.broker import require_admin
from app.brokers.instrument_master import download_and_sync_fno_universe
from app.db.session import get_db_session

router = APIRouter(prefix="/api/market-feed", tags=["market-feed"])

@router.post("/sync-universe", dependencies=[Depends(require_admin)])
async def sync_universe(db: AsyncSession = Depends(get_db_session)):
    try:
        count = await download_and_sync_fno_universe(db)
    except Exception as exc:
        raise HTTPException(status_code=502, detail=f"Symbol master sync failed: {type(exc).__name__}") from exc
    return {"synced": True, "universe": "NSE_FO_UNDERLYINGS", "instruments": count}

@router.post("/start", dependencies=[Depends(require_admin)])
async def start_feed(request: Request):
    manager = getattr(request.app.state, "feed_manager", None)
    if manager is None:
        raise HTTPException(status_code=503, detail="Market feed service unavailable")
    try:
        return await manager.start()
    except RuntimeError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc

@router.post("/stop", dependencies=[Depends(require_admin)])
async def stop_feed(request: Request):
    manager = getattr(request.app.state, "feed_manager", None)
    if manager is None:
        raise HTTPException(status_code=503, detail="Market feed service unavailable")
    return await manager.stop()

@router.get("/status", dependencies=[Depends(require_admin)])
async def feed_status(request: Request):
    manager = getattr(request.app.state, "feed_manager", None)
    return manager.get_status() if manager else {"connected": False, "started": False}
