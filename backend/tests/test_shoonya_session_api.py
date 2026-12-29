import asyncio
from datetime import UTC, datetime
from types import SimpleNamespace

import pytest
from cryptography.fernet import Fernet
from fastapi import HTTPException

from app.api import broker
from app.api.broker import (
    AuthCodeRequest,
    _mask_account,
    create_session,
    require_admin,
)
from app.brokers.shoonya_auth import (
    build_app_checksum,
    exchange_auth_code,
)
from app.core.security import decrypt_secret


def test_mask_account():
    assert _mask_account("123456789") == "*****6789"
    assert _mask_account("123") == "123"
    assert _mask_account(None) is None


def test_admin_token_required(monkeypatch):
    monkeypatch.setattr(
        broker.settings, "admin_api_token", "a-very-long-test-token"
    )
    require_admin("a-very-long-test-token")

    with pytest.raises(HTTPException):
        require_admin("wrong-token")


def test_checksum():
    assert len(build_app_checksum("CLIENT", "SECRET", "code")) == 64


def test_exchange_auth_code_uses_installed_sdk_signature():
    class FakeShoonya:
        def getAccessToken(self, authcode, Secret_Code, client_id, UID):
            assert (authcode, Secret_Code, client_id, UID) == (
                "one-time-code", "SECRET", "CLIENT", "USER1"
            )
            return (
                "opaque-access-token",
                "USER1",
                "unused-refresh-token",
                "12345678",
            )

    fixed_now = datetime(2026, 12, 29, tzinfo=UTC)
    result = exchange_auth_code(
        FakeShoonya(),
        user_id="USER1",
        client_id="CLIENT",
        secret_code="SECRET",
        auth_code="one-time-code",
        now=fixed_now,
    )

    assert result.access_token == "opaque-access-token"
    assert result.account_id == "12345678"
    assert result.expires_at == datetime(2026, 12, 30, tzinfo=UTC)


def test_exchange_rejects_invalid_sdk_response():
    class FakeShoonya:
        def getAccessToken(self, *args):
            return None

    with pytest.raises(RuntimeError, match="invalid authentication response"):
        exchange_auth_code(
            FakeShoonya(),
            user_id="USER1",
            client_id="CLIENT",
            secret_code="SECRET",
            auth_code="one-time-code",
        )


def test_exchange_rejects_wrong_user():
    class FakeShoonya:
        def getAccessToken(self, *args):
            return ("token", "OTHER_USER", "refresh", "12345678")

    with pytest.raises(RuntimeError, match="unexpected user identity"):
        exchange_auth_code(
            FakeShoonya(),
            user_id="USER1",
            client_id="CLIENT",
            secret_code="SECRET",
            auth_code="one-time-code",
        )


def test_exchange_hides_sdk_exception():
    class FakeShoonya:
        def getAccessToken(self, *args):
            raise RuntimeError("sensitive response must not leak")

    with pytest.raises(RuntimeError) as exc:
        exchange_auth_code(
            FakeShoonya(),
            user_id="USER1",
            client_id="CLIENT",
            secret_code="SECRET",
            auth_code="one-time-code",
        )

    assert "sensitive response" not in str(exc.value)


class FakeDB:
    def __init__(self):
        self.added = []
        self.execute_calls = 0
        self.committed = False

    async def execute(self, statement):
        self.execute_calls += 1

    def add(self, obj):
        self.added.append(obj)

    async def commit(self):
        self.committed = True


def fake_request(api):
    return SimpleNamespace(
        app=SimpleNamespace(
            state=SimpleNamespace(shoonya_api=api)
        )
    )


def test_session_api_persists_only_encrypted_credentials(monkeypatch):
    from app.models.entities import AuditEvent, BrokerSession

    monkeypatch.setattr(
        broker.settings,
        "encryption_key",
        Fernet.generate_key().decode(),
    )
    monkeypatch.setattr(
        broker,
        "configured_credentials",
        lambda: {
            "user_id": "USER1",
            "client_id": "CLIENT",
            "secret_code": "SECRET",
        },
    )

    class FakeShoonya:
        def getAccessToken(self, *args):
            return ("test-access-token", "USER1", "refresh-token", "12345678")

    db = FakeDB()

    response = asyncio.run(
        create_session(
            AuthCodeRequest(auth_code="one-time-code"),
            fake_request(FakeShoonya()),
            db,
        )
    )

    session = next(x for x in db.added if isinstance(x, BrokerSession))
    audit = next(x for x in db.added if isinstance(x, AuditEvent))

    assert response["connected"] is True
    assert response["broker"] == "SHOONYA"
    assert response["account"] == "****5678"
    assert response["token_exposed"] is False
    assert "access_token" not in response

    assert session.encrypted_access_token != "test-access-token"
    assert session.encrypted_account_id != "12345678"

    assert decrypt_secret(session.encrypted_access_token) == "test-access-token"
    assert decrypt_secret(session.encrypted_account_id) == "12345678"

    assert session.is_active is True
    assert session.status == "CONNECTED"
    assert audit.event_type == "SHOONYA_SESSION_CONNECTED"
    assert "token_persisted" in audit.details
    assert db.execute_calls == 1
    assert db.committed is True


def test_failed_auth_does_not_replace_existing_session(monkeypatch):
    monkeypatch.setattr(
        broker,
        "configured_credentials",
        lambda: {
            "user_id": "USER1",
            "client_id": "CLIENT",
            "secret_code": "SECRET",
        },
    )

    class FakeShoonya:
        def getAccessToken(self, *args):
            raise RuntimeError("sensitive broker response")

    db = FakeDB()

    with pytest.raises(HTTPException) as exc:
        asyncio.run(
            create_session(
                AuthCodeRequest(auth_code="one-time-code"),
                fake_request(FakeShoonya()),
                db,
            )
        )

    assert exc.value.status_code == 503
    assert "sensitive broker response" not in str(exc.value.detail)
    assert db.execute_calls == 0
    assert db.added == []
    assert db.committed is False
