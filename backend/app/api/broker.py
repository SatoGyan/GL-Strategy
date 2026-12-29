from __future__ import annotations

import hashlib
import hmac
import secrets
from datetime import datetime, timezone
from typing import Any

from fastapi import APIRouter, Depends, Header, HTTPException, Request, status
from fastapi.responses import RedirectResponse
from pydantic import BaseModel, Field, SecretStr
from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.brokers.shoonya_auth import configured_credentials, exchange_auth_code
from app.core.config import settings
from app.core.security import encrypt_secret
from app.db.session import get_db_session
from app.models.entities import AuditEvent, BrokerSession

router = APIRouter(prefix="/api/broker/shoonya", tags=["broker"])

SHOONYA_OAUTH_AUTHORIZE_URL = "https://api.shoonya.com/OAuthlogin/authorize/oauth"
OAUTH_STATE_COOKIE = "shoonya_oauth_state"
OAUTH_STATE_TTL_SECONDS = 300


class AuthCodeRequest(BaseModel):
    auth_code: SecretStr = Field(min_length=4, max_length=512)


def require_admin(x_admin_token: str | None = Header(default=None)) -> None:
    expected = settings.admin_api_token
    if not expected or not x_admin_token or not hmac.compare_digest(expected, x_admin_token):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Admin authentication required")


def _mask_account(account_id: str | None) -> str | None:
    if not account_id:
        return None
    return ("*" * max(0, len(account_id) - 4)) + account_id[-4:]




@router.get("/oauth/login", include_in_schema=False)
async def start_oauth_login(request: Request):
    """Start individual-account OAuth without exposing credentials to the browser.

    Shoonya's individual manual flow documents a code callback but does not
    document the vendor-only state query parameter. Bind the browser flow
    locally with a short-lived, HttpOnly cookie and a one-time Redis key.
    """
    api: Any = getattr(request.app.state, "shoonya_api", None)
    redis_client: Any = getattr(request.app.state, "redis", None)
    if api is None or redis_client is None:
        raise HTTPException(status_code=503, detail="Shoonya login is not available")

    try:
        credentials = configured_credentials()
        state = secrets.token_urlsafe(32)
        state_key = "shoonya:oauth:state:" + hashlib.sha256(state.encode()).hexdigest()
        stored = await redis_client.set(state_key, "1", ex=OAUTH_STATE_TTL_SECONDS, nx=True)
        if not stored:
            raise RuntimeError("Unable to initialize OAuth login")
        login_url = api.getOAuthURL(
            SHOONYA_OAUTH_AUTHORIZE_URL,
            credentials["client_id"],
        )
        if not isinstance(login_url, str) or not login_url.startswith("https://api.shoonya.com/"):
            raise RuntimeError("Shoonya returned an invalid login URL")
    except Exception:  # noqa: BLE001 - do not expose SDK, Redis or credential details
        raise HTTPException(status_code=503, detail="Unable to start Shoonya login") from None

    response = RedirectResponse(login_url, status_code=status.HTTP_302_FOUND)
    response.set_cookie(
        OAUTH_STATE_COOKIE,
        state,
        max_age=OAUTH_STATE_TTL_SECONDS,
        httponly=True,
        secure=settings.app_env == "production",
        samesite="lax",
        path="/api/broker/shoonya/oauth/callback",
    )
    return response


def _oauth_frontend_redirect(result: str) -> RedirectResponse:
    redirect = RedirectResponse(
        url=f"{settings.frontend_url.rstrip('/')}/?broker={result}",
        status_code=status.HTTP_303_SEE_OTHER,
    )
    redirect.delete_cookie(
        OAUTH_STATE_COOKIE,
        path="/api/broker/shoonya/oauth/callback",
        secure=settings.app_env == "production",
        httponly=True,
        samesite="lax",
    )
    return redirect


@router.get("/oauth/callback", include_in_schema=False)
async def oauth_callback(
    request: Request,
    code: str | None = None,
    error: str | None = None,
    db: AsyncSession = Depends(get_db_session),
):
    """Validate the initiating browser, exchange the one-time code and persist it."""
    state = request.cookies.get(OAUTH_STATE_COOKIE)
    redis_client: Any = getattr(request.app.state, "redis", None)
    if not state or redis_client is None:
        raise HTTPException(status_code=400, detail="Shoonya login request is missing or expired")

    state_key = "shoonya:oauth:state:" + hashlib.sha256(state.encode()).hexdigest()
    try:
        valid_state = await redis_client.getdel(state_key)
    except Exception:  # noqa: BLE001
        raise HTTPException(status_code=503, detail="Shoonya login validation unavailable") from None
    if valid_state != "1":
        raise HTTPException(status_code=400, detail="Shoonya login request is invalid or already used")

    if error or not code:
        return _oauth_frontend_redirect("cancelled")

    try:
        await create_session(AuthCodeRequest(auth_code=code), request, db)
    except HTTPException:
        return _oauth_frontend_redirect("error")

    return _oauth_frontend_redirect("connected")


@router.post("/session", dependencies=[Depends(require_admin)])
async def create_session(
    payload: AuthCodeRequest,
    request: Request,
    db: AsyncSession = Depends(get_db_session),
):
    """Exchange one-time Shoonya auth code and persist encrypted session token."""
    api: Any = getattr(request.app.state, "shoonya_api", None)
    if api is None:
        raise HTTPException(status_code=503, detail="Shoonya SDK adapter is not initialized")
    try:
        credentials = configured_credentials()
        session = exchange_auth_code(
            api,
            user_id=credentials["user_id"],
            client_id=credentials["client_id"],
            secret_code=credentials["secret_code"],
            auth_code=payload.auth_code.get_secret_value(),
        )
        if not session.account_id:
            raise RuntimeError("Shoonya did not return actid; refusing to store an incomplete session")
        encrypted_token = encrypt_secret(session.access_token)
        encrypted_actid = encrypt_secret(session.account_id)
    except (RuntimeError, ValueError) as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    await db.execute(update(BrokerSession).where(
        BrokerSession.broker == "SHOONYA", BrokerSession.is_active.is_(True)
    ).values(is_active=False, status="REPLACED"))
    row = BrokerSession(
        broker="SHOONYA",
        account_masked=_mask_account(session.account_id or session.user_id),
        encrypted_access_token=encrypted_token,
        encrypted_account_id=encrypted_actid,
        expires_at=session.expires_at,
        status="CONNECTED",
        is_active=True,
    )
    db.add(row)
    db.add(AuditEvent(
        event_type="SHOONYA_SESSION_CONNECTED",
        actor="ADMIN",
        details='{"broker":"SHOONYA","token_persisted":"encrypted"}',
    ))
    await db.commit()
    return {
        "connected": True,
        "broker": "SHOONYA",
        "account": row.account_masked,
        "expires_at": row.expires_at.isoformat(),
        "token_exposed": False,
    }


@router.get("/session", dependencies=[Depends(require_admin)])
async def session_status(db: AsyncSession = Depends(get_db_session)):
    result = await db.execute(
        select(BrokerSession)
        .where(BrokerSession.broker == "SHOONYA", BrokerSession.is_active.is_(True))
        .order_by(BrokerSession.id.desc())
        .limit(1)
    )
    row = result.scalar_one_or_none()
    if row is None:
        return {"connected": False, "broker": "SHOONYA"}
    expired = row.expires_at <= datetime.now(timezone.utc)
    if expired and row.status == "CONNECTED":
        row.status = "EXPIRED"
        row.is_active = False
        await db.commit()
    return {
        "connected": not expired and row.status == "CONNECTED",
        "broker": "SHOONYA",
        "account": row.account_masked,
        "expires_at": row.expires_at.isoformat(),
        "status": "EXPIRED" if expired else row.status,
    }
