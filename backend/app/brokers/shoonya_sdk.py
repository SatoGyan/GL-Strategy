"""Shoonya SDK factory with safe SDK logging configuration."""
from __future__ import annotations

import logging

from app.core.config import settings

REST_URL = "https://api.shoonya.com/NorenWClientAPI/"
WEBSOCKET_URL = "wss://api.shoonya.com/NorenWSAPI/"


def build_shoonya_api():
    if not all((
        settings.shoonya_user_id,
        settings.shoonya_client_id,
        settings.shoonya_secret_code,
    )):
        return None

    try:
        from NorenRestApiPy.NorenApi import NorenApi
    except ImportError as exc:
        raise RuntimeError(
            "Shoonya SDK missing. Install the optional 'shoonya' backend dependency."
        ) from exc

    sdk_logger = logging.getLogger("NorenRestApiPy.NorenApi")
    sdk_logger.setLevel(logging.WARNING)

    return NorenApi(host=REST_URL, websocket=WEBSOCKET_URL)
