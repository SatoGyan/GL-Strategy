from cryptography.fernet import Fernet
from fastapi.testclient import TestClient

from app.api import broker
from app.core.security import decrypt_secret
from app.db.session import get_db_session
from app.main import app


class FakeRedis:
    def __init__(self):
        self.values = {}

    async def set(self, key, value, ex=None, nx=False):
        if nx and key in self.values:
            return False
        self.values[key] = value
        return True

    async def getdel(self, key):
        return self.values.pop(key, None)

    async def aclose(self):
        return None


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
    def getOAuthURL(self, oauth_url, api_key):
        return f"{oauth_url}?client_id={api_key}"

    def getAccessToken(self, authcode, Secret_Code, client_id, UID):
        assert (authcode, Secret_Code, client_id, UID) == (
            "one-time-code", "test-secret", "TEST_CLIENT", "TEST_USER"
        )
        return ("oauth-access-token", "TEST_USER", "unused-refresh", "12345678")


def configure_oauth_test(monkeypatch, db, redis_client, api):
    from app import main

    monkeypatch.setattr(main, "from_url", lambda *args, **kwargs: redis_client)
    monkeypatch.setattr(main, "build_shoonya_api", lambda: api)
    monkeypatch.setattr(broker.settings, "app_env", "production")
    monkeypatch.setattr(broker.settings, "frontend_url", "https://gl-strategy.digiqly.com")
    monkeypatch.setattr(
        broker.settings, "encryption_key", Fernet.generate_key().decode()
    )
    monkeypatch.setattr(
        broker, "configured_credentials",
        lambda: {
            "user_id": "TEST_USER",
            "client_id": "TEST_CLIENT",
            "secret_code": "test-secret",
        },
    )

    async def override_db():
        yield db

    monkeypatch.setitem(app.dependency_overrides, get_db_session, override_db)


def test_oauth_login_redirects_and_sets_http_only_browser_binding(monkeypatch):
    redis_client = FakeRedis()
    db = FakeDB()
    configure_oauth_test(monkeypatch, db, redis_client, FakeShoonya())

    with TestClient(app, base_url="https://testserver") as client:
        response = client.get(
            "/api/broker/shoonya/oauth/login",
            follow_redirects=False,
        )

    assert response.status_code == 302
    assert response.headers["location"] == (
        "https://api.shoonya.com/OAuthlogin/authorize/oauth?client_id=TEST_CLIENT"
    )
    cookie = response.headers["set-cookie"].lower()
    assert "httponly" in cookie
    assert "secure" in cookie
    assert "samesite=lax" in cookie
    assert "max-age=300" in cookie
    assert "shoonya:oauth:state:" in next(iter(redis_client.values), "")


def test_oauth_callback_exchanges_code_and_persists_encrypted_session(monkeypatch):
    from app.models.entities import AuditEvent, BrokerSession

    redis_client = FakeRedis()
    db = FakeDB()
    configure_oauth_test(monkeypatch, db, redis_client, FakeShoonya())

    with TestClient(app, base_url="https://testserver") as client:
        start = client.get(
            "/api/broker/shoonya/oauth/login",
            follow_redirects=False,
        )
        assert start.status_code == 302
        callback = client.get(
            "/api/broker/shoonya/oauth/callback?code=one-time-code",
            follow_redirects=False,
        )
        replay = client.get(
            "/api/broker/shoonya/oauth/callback?code=one-time-code",
            follow_redirects=False,
        )

    assert callback.status_code == 303
    assert "max-age=0" in callback.headers["set-cookie"].lower()
    assert callback.headers["location"] == "https://gl-strategy.digiqly.com/?broker=connected"
    assert replay.status_code == 400
    assert "oauth-access-token" not in callback.text

    session = next(row for row in db.added if isinstance(row, BrokerSession))
    audit = next(row for row in db.added if isinstance(row, AuditEvent))
    assert decrypt_secret(session.encrypted_access_token) == "oauth-access-token"
    assert decrypt_secret(session.encrypted_account_id) == "12345678"
    assert session.is_active is True
    assert session.status == "CONNECTED"
    assert audit.event_type == "SHOONYA_SESSION_CONNECTED"
    assert db.committed is True


def test_oauth_callback_rejects_missing_browser_binding(monkeypatch):
    redis_client = FakeRedis()
    db = FakeDB()
    configure_oauth_test(monkeypatch, db, redis_client, FakeShoonya())

    with TestClient(app, base_url="https://testserver") as client:
        response = client.get(
            "/api/broker/shoonya/oauth/callback?code=one-time-code",
            follow_redirects=False,
        )

    assert response.status_code == 400
    assert db.execute_calls == 0
    assert db.added == []
    assert db.committed is False
