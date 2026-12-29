# Backend

FastAPI service. Requires Python 3.12+, PostgreSQL and Redis.

```bash
python -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
uvicorn app.main:app --reload
```

The initial API exposes health and read-only configuration status only. Broker credentials are server-side. Live trading is disabled and no order placement endpoint is enabled in this bootstrap.
