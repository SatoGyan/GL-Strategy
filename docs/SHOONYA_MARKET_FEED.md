# Shoonya market feed and F&O universe

## Admin endpoints

All endpoints require `X-Admin-Token` and TLS:

- `POST /api/market-feed/sync-universe`: downloads the official NSE and NFO Symbol Master ZIP files and maps FUTSTK underlyings to NSE cash tokens.
- `POST /api/market-feed/start`: starts one raw Shoonya WebSocket connection after validating a persisted, unexpired broker session and a non-empty instrument universe.
- `GET /api/market-feed/status`: returns connection and tick-freshness state.
- `POST /api/market-feed/stop`: stops the feed.

The WebSocket uses Shoonya's documented connect frame (`t=a`, UID, ACTID, source API, access token), waits for `t=ak, s=Ok`, then sends a touchline subscription frame. On disconnect it reconnects with exponential backoff and re-subscribes. Latest ticks are cached in Redis; every accepted tick is also persisted to PostgreSQL `market_snapshots`. A tick is not considered fresh until an actual market update has arrived.

The first subscription snapshot may provide percentage change (`pc`) rather than previous close (`c`); the normalizer derives the previous close from LTP and percentage change when needed. Delta frames are merged with the latest known fields for that token.

This feed does not submit orders and does not auto-start a scanner. Verify broker connectivity, actual live tick freshness, and market-hours behavior before enabling scanner workers. Live trading remains disabled.
