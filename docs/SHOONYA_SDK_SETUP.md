# Shoonya SDK setup

Install the optional SDK extra in the backend environment:

```bash
pip install -e ".[shoonya]"
```

The runtime factory imports `NorenApi` from `NorenRestApiPy.NorenApi` and configures the official REST and WebSocket endpoints. Set `SHOONYA_USER_ID`, `SHOONYA_CLIENT_ID`, and `SHOONYA_SECRET_CODE` on the backend server. The SDK object is initialized at startup, but no login is attempted until a fresh OAuth authorization code is explicitly submitted to the admin-gated session endpoint.

Official SDK login method: `gen_access_token(uid=..., code=..., appkey=...)`, where appkey is SHA-256 of client ID + secret code + authorization code. Access tokens are short-lived (24 hours); re-login requires a fresh OAuth authorization code. See Shoonya's official Quick Start and Authentication Overview.

This setup does not start the market WebSocket, scanner worker, or order execution. Live order placement remains disabled.
