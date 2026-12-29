from cryptography.fernet import Fernet
from fastapi.testclient import TestClient

from app.api import broker
from app.core.security import decrypt_secret
from app.db.session import get_db_session
from app.main import app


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


class FakeShoonya:
    def getAccessToken(self, authcode, Secret_Code, client_id, UID):
        return (
            "http-test-access-token",
            "USER1",
            "http-test-refresh-token",
            "12345678",
        )


def configure_http_test(monkeypatch, db, api):
    monkeypatch.setattr(broker.settings, "admin_api_token", "test-admin-token")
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
    monkeypatch.setattr(app.state, "shoonya_api", api, raising=False)

    async def override_db():
        yield db

    monkeypatch.setitem(app.dependency_overrides, get_db_session, override_db)


def test_http_session_requires_admin_token(monkeypatch):
    db = FakeDB()
    configure_http_test(monkeypatch, db, FakeShoonya())

    response = TestClient(app).post(
        "/api/broker/shoonya/session",
        json={"auth_code": "one-time-code"},
    )

    assert response.status_code == 401
    assert response.json()["detail"] == "Admin authentication required"
    assert db.execute_calls == 0
    assert db.added == []
    assert db.committed is False


def test_http_session_connects_and_hides_token(monkeypatch):
    from app.models.entities import AuditEvent, BrokerSession

    db = FakeDB()
    configure_http_test(monkeypatch, db, FakeShoonya())

    response = TestClient(app).post(
        "/api/broker/shoonya/session",
        headers={"X-Admin-Token": "test-admin-token"},
        json={"auth_code": "one-time-code"},
    )

    assert response.status_code == 200
    payload = response.json()

    assert payload["connected"] is True
    assert payload["broker"] == "SHOONYA"
    assert payload["account"] == "****5678"
    assert payload["token_exposed"] is False
    assert "access_token" not in payload
    assert "http-test-access-token" not in response.text

    session = next(x for x in db.added if isinstance(x, BrokerSession))
    audit = next(x for x in db.added if isinstance(x, AuditEvent))

    assert decrypt_secret(session.encrypted_access_token) == "http-test-access-token"
    assert decrypt_secret(session.encrypted_account_id) == "12345678"
    assert session.is_active is True
    assert session.status == "CONNECTED"
    assert audit.event_type == "SHOONYA_SESSION_CONNECTED"
    assert db.execute_calls == 1
    assert db.committed is True


def test_http_failed_auth_does_not_persist_or_leak_error(monkeypatch):
    class FailedShoonya:
        def getAccessToken(self, *args):
            raise RuntimeError("sensitive broker response")

    db = FakeDB()
    configure_http_test(monkeypatch, db, FailedShoonya())

    response = TestClient(app).post(
        "/api/broker/shoonya/session",
        headers={"X-Admin-Token": "test-admin-token"},
        json={"auth_code": "one-time-code"},
    )

    assert response.status_code == 503
    assert "sensitive broker response" not in response.text
    assert db.execute_calls == 0
    assert db.added == []
    assert db.committed is False
