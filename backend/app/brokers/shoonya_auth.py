"""Shoonya OAuth auth-code exchange.

Uses the currently documented Noren SDK OAuth method. This module never places orders.
"""
from __future__ import annotations

import hashlib
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from typing import Any, Protocol

from app.core.config import settings


class ShoonyaApi(Protocol):
    def gen_access_token(self, *, uid: str, code: str, appkey: str) -> dict[str, Any]: ...


@dataclass(frozen=True)
class ShoonyaSession:
    user_id: str
    access_token: str
    expires_at: datetime
    account_id: str | None = None


def build_app_checksum(client_id: str, secret_code: str, auth_code: str) -> str:
    if not all((client_id, secret_code, auth_code)):
        raise ValueError("client_id, secret_code and auth_code are required")
    return hashlib.sha256(f"{client_id}{secret_code}{auth_code}".encode()).hexdigest()


def exchange_auth_code(
    api: ShoonyaApi,
    *,
    user_id: str,
    client_id: str,
    secret_code: str,
    auth_code: str,
    now: datetime | None = None,
) -> ShoonyaSession:
    checksum = build_app_checksum(client_id, secret_code, auth_code)
    response = api.gen_access_token(uid=user_id, code=auth_code, appkey=checksum)
    if not isinstance(response, dict):
        raise RuntimeError("Shoonya returned an invalid authentication response")
    token = response.get("susertoken") or response.get("access_token")
    if response.get("stat") == "Not_Ok" or not token:
        raise RuntimeError("Shoonya authentication failed; verify API access and OAuth code")
    issued_at = now or datetime.now(timezone.utc)
    return ShoonyaSession(
        user_id=user_id,
        access_token=str(token),
        expires_at=issued_at + timedelta(hours=24),
        account_id=str(response.get("actid") or response.get("account_id") or "") or None,
    )


def configured_credentials() -> dict[str, str]:
    required = {
        "user_id": settings.shoonya_user_id,
        "client_id": settings.shoonya_client_id,
        "secret_code": settings.shoonya_secret_code,
    }
    missing = [key for key, value in required.items() if not value]
    if missing:
        raise RuntimeError(f"Missing Shoonya configuration: {', '.join(missing)}")
    return {key: str(value) for key, value in required.items()}
