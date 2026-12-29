# Backend

FastAPI service. Requires Python 3.12+, PostgreSQL and Redis.

```bash
cd backend
python -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
alembic upgrade head
uvicorn app.main:app --reload
```

The API currently exposes health/readiness and a deterministic ranking preview endpoint. The preview accepts explicitly supplied quote payloads and is not a live market feed. Shoonya OAuth checksum/session exchange helpers and quote normalization are present, but end-to-end login, SDK wiring, encrypted session persistence and WebSocket streaming are not yet complete.

Live order placement is not implemented. PAPER remains the only configured trading mode, and no order API is enabled in this bootstrap.
