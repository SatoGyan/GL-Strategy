import json

import pytest
from cryptography.fernet import Fernet
from httpx import ASGITransport, AsyncClient
from sqlalchemy import delete, select, text
from sqlalchemy.engine import make_url
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app.api import broker
from app.core.config import settings
from app.core.security import decrypt_secret
from app.db.session import get_db_session
from app.main import app
from app.models.entities import AuditEvent, BrokerSession

TEST_DB = "shoonya_algo_test_20261229"


class FakeShoonya:
    def getAccessToken(self, authcode, Secret_Code, client_id, UID):
        assert authcode == "integration-test-code"
        return (
            "postgres-integration-access-token",
            "USER1",
            "postgres-integration-refresh-token",
            "12345678",
        )


@pytest.mark.asyncio
async def test_shoonya_http_session_persists_in_real_postgres(monkeypatch):
    # Never permit this test to connect to the production database.
    test_url = make_url(settings.database_url).set(database=TEST_DB)

    assert test_url.database == TEST_DB
    assert test_url.database != "shoonya_algo"

    engine = create_async_engine(test_url, pool_pre_ping=True)
    TestSession = async_sessionmaker(engine, expire_on_commit=False)

    try:
        async with engine.connect() as connection:
            current_db = await connection.scalar(text("SELECT current_database()"))
            assert current_db == TEST_DB

        monkeypatch.setattr(
            broker.settings,
            "admin_api_token",
            "postgres-integration-admin-token",
        )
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
        monkeypatch.setattr(app.state, "shoonya_api", FakeShoonya(), raising=False)

        async with TestSession() as cleanup_db:
            await cleanup_db.execute(delete(AuditEvent))
            await cleanup_db.execute(delete(BrokerSession))
            await cleanup_db.commit()

        async def override_db():
            async with TestSession() as session:
                yield session

        monkeypatch.setitem(
            app.dependency_overrides,
            get_db_session,
            override_db,
        )

        transport = ASGITransport(app=app)

        async with AsyncClient(
            transport=transport,
            base_url="http://test",
        ) as client:
            response = await client.post(
                "/api/broker/shoonya/session",
                headers={
                    "X-Admin-Token": "postgres-integration-admin-token",
                },
                json={"auth_code": "integration-test-code"},
            )

        assert response.status_code == 200, response.text

        payload = response.json()
        assert payload["connected"] is True
        assert payload["account"] == "****5678"
        assert payload["token_exposed"] is False
        assert "postgres-integration-access-token" not in response.text

        async with TestSession() as verify_db:
            result = await verify_db.execute(
                select(BrokerSession).where(
                    BrokerSession.broker == "SHOONYA",
                    BrokerSession.is_active.is_(True),
                )
            )
            session = result.scalar_one()

            assert session.status == "CONNECTED"
            assert session.account_masked == "****5678"
            assert session.encrypted_access_token != "postgres-integration-access-token"
            assert session.encrypted_account_id != "12345678"

            assert decrypt_secret(session.encrypted_access_token) == (
                "postgres-integration-access-token"
            )
            assert decrypt_secret(session.encrypted_account_id) == "12345678"

            audit_result = await verify_db.execute(
                select(AuditEvent).where(
                    AuditEvent.event_type == "SHOONYA_SESSION_CONNECTED"
                )
            )
            audit = audit_result.scalar_one()

            details = json.loads(audit.details)
            assert details["broker"] == "SHOONYA"
            assert details["token_persisted"] == "encrypted"

    finally:
        await engine.dispose()
