"""Secure Shoonya OAuth auth-code exchange using the installed Noren SDK."""
from __future__ import annotations

import hashlib
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Any, Protocol

from app.core.config import settings


class ShoonyaApi(Protocol):
    def getAccessToken(
        self,
        authcode: str,
        Secret_Code: str,
        client_id: str,
        UID: str,
    ) -> tuple: ...


@dataclass(frozen=True)
class ShoonyaSession:
    user_id: str
    access_token: str
    expires_at: datetime
    account_id: str | None = None


def build_app_checksum(client_id: str, secret_code: str, auth_code: str) -> str:
    if not all((client_id, secret_code, auth_code)):
        raise ValueError("Shoonya OAuth credentials are required")

    return hashlib.sha256(
        f"{client_id}{secret_code}{auth_code}".encode()
    ).hexdigest()


def exchange_auth_code(
    api: ShoonyaApi,
    *,
    user_id: str,
    client_id: str,
    secret_code: str,
    auth_code: str,
    now: datetime | None = None,
) -> ShoonyaSession:
    if not all((user_id, client_id, secret_code, auth_code)):
        raise ValueError("Shoonya OAuth configuration is incomplete")

    try:
        result: Any = api.getAccessToken(
            auth_code,
            secret_code,
            client_id,
            user_id,
        )
    except Exception:  # noqa: BLE001
        # Do not expose SDK exceptions; they may contain sensitive response data.
        raise RuntimeError("Shoonya authentication request failed") from None

    if not isinstance(result, (tuple, list)) or len(result) != 4:
        raise RuntimeError("Shoonya returned an invalid authentication response")

    access_token, returned_user_id, _refresh_token, account_id = result

    if not all(isinstance(value, str) and value.strip() for value in (
        access_token, returned_user_id, account_id
    )):
        raise RuntimeError("Shoonya authentication response is incomplete")

    if returned_user_id != user_id:
        raise RuntimeError("Shoonya returned an unexpected user identity")

    issued_at = now or datetime.now(UTC)
    if issued_at.tzinfo is None:
        issued_at = issued_at.replace(tzinfo=UTC)

    return ShoonyaSession(
        user_id=user_id,
        access_token=access_token,
        expires_at=issued_at + timedelta(hours=24),
        account_id=account_id,
    )


def configured_credentials() -> dict[str, str]:
    required = {
        "user_id": settings.shoonya_user_id,
        "client_id": settings.shoonya_client_id,
        "secret_code": settings.shoonya_secret_code,
    }

    missing = [key for key, value in required.items() if not value]
    if missing:
        raise RuntimeError(
            f"Missing Shoonya configuration: {', '.join(missing)}"
        )

    return {key: str(value) for key, value in required.items()}
