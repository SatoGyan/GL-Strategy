# Shoonya session API

The session endpoints are intentionally admin-gated until the application has a full user identity/RBAC layer.

- Configure `ADMIN_API_TOKEN`, `ENCRYPTION_KEY`, and the Shoonya server-side credentials.
- Initialize an official Shoonya/Noren SDK adapter and assign it to `app.state.shoonya_api` during deployment bootstrap.
- Submit the one-time authorization code to `POST /api/broker/shoonya/session` with `X-Admin-Token`.
- The returned token is never included in API responses. The token is encrypted before being stored in PostgreSQL.
- `GET /api/broker/shoonya/session` returns masked account and expiry status only.

This repository does not yet instantiate the vendor SDK adapter or implement its login callback/market WebSocket lifecycle. Do not expose these endpoints publicly without TLS, rate limiting, secret rotation, and a proper authenticated admin identity. No order placement is implemented here.
