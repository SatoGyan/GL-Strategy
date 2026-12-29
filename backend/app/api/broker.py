from __future__ import annotations

import hmac
from datetime import datetime, timezone
from typing import Any

from fastapi import APIRouter, Depends, Header, HTTPException, Request, status
from pydantic import BaseModel, Field, SecretStr
from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.brokers.shoonya_auth import configured_credentials, exchange_auth_code
from app.core.config import settings
from app.core.security import encrypt_secret
from app.db.session import get_db_session
from app.models.entities import AuditEvent, BrokerSession

router = APIRouter(prefix="/api/broker/shoonya", tags=["broker"])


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
