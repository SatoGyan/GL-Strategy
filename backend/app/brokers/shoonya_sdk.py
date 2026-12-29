"""Thin factory for the official Shoonya OAuth Python SDK.

The SDK object is created at process startup only when server-side credentials
are configured. OAuth authorization still requires a fresh one-time code.
"""
from __future__ import annotations

from app.core.config import settings


REST_URL = "https://api.shoonya.com/NorenWClientAPI/"
WEBSOCKET_URL = "wss://api.shoonya.com/NorenWSAPI/"


def build_shoonya_api():
    if not all((settings.shoonya_user_id, settings.shoonya_client_id, settings.shoonya_secret_code)):
        return None
    try:
        from NorenRestApiPy.NorenApi import NorenApi
    except ImportError as exc:
        raise RuntimeError(
            "Shoonya SDK missing. Install the optional 'shoonya' backend dependency."
        ) from exc
    return NorenApi(host=REST_URL, websocket=WEBSOCKET_URL)
