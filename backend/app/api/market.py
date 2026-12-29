from decimal import Decimal
from fastapi import APIRouter
from pydantic import BaseModel, Field
from app.strategies.gainers_losers import Quote, ScannerConfig, rank_gainers_losers

router = APIRouter(prefix="/api/market", tags=["market"])
class QuoteInput(BaseModel):
    instrument_id: int
    symbol: str
    ltp: Decimal
    previous_close: Decimal
    volume: int = Field(ge=0)
    is_eligible: bool = True
class RankInput(BaseModel):
    quotes: list[QuoteInput]
    top_n: int = Field(default=20, ge=1, le=100)
    min_volume: int = Field(default=1, ge=0)

@router.post("/rank-preview")
async def rank_preview(request: RankInput):
    quotes = [Quote(instrument_id=q.instrument_id, symbol=q.symbol, ltp=q.ltp,
                    previous_close=q.previous_close, volume=q.volume, is_eligible=q.is_eligible)
              for q in request.quotes]
    gainers, losers = rank_gainers_losers(quotes, ScannerConfig(top_n=request.top_n, min_volume=request.min_volume))
    def encode(items):
        return [{"instrument_id": q.instrument_id, "symbol": q.symbol, "ltp": str(q.ltp),
                 "previous_close": str(q.previous_close), "volume": q.volume,
                 "change_percent": str(q.change_percent.quantize(Decimal("0.0001")))} for q in items]
    return {"gainers": encode(gainers), "losers": encode(losers)}
