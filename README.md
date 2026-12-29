# Shoonya Algo Trading Terminal

Production-oriented monorepo for an NSE F&O Gainers & Losers trading platform using the Shoonya broker API.

## Safety defaults
- Trading mode is **PAPER**.
- Live order submission is disabled by default and is not wired into the initial scaffold.
- No real broker orders are submitted by setup, tests, CI, or this repository bootstrap.
- Market data and trading state must never be fabricated or stored in browser storage.
- PostgreSQL is the durable source of truth; Redis is cache/pub-sub/coordination only.

## Architecture
- `backend/`: FastAPI, Pydantic settings, async SQLAlchemy, broker adapters, strategy/risk/engine services.
- `frontend/`: Next.js App Router, TypeScript, Tailwind and a server-backed terminal UI.
- `infrastructure/`: local Docker Compose and deployment assets.
- `docs/`: architecture, strategy, security and operations.

## Initial status
This repository is being built in phases. The initial commit establishes the monorepo, safe configuration defaults, health endpoint, database foundation, and dashboard shell. Shoonya authentication, live streaming, strategy execution, order lifecycle, migrations, and operational recovery must be implemented and verified in subsequent commits before being considered operational.

## Development
Backend: Python 3.12+, PostgreSQL 16+, Redis 7+.
Frontend: Node.js 22+.

See `backend/README.md` and `frontend/README.md`. Copy `.env.example` to `.env` and provide local secrets; never commit secrets.
