from datetime import datetime, timezone

import pytest

from app.api.broker import _mask_account, require_admin
from app.brokers.shoonya_auth import build_app_checksum, exchange_auth_code


def test_mask_account():
    assert _mask_account("123456789") == "*****6789"
    assert _mask_account("123") == "123"
    assert _mask_account(None) is None


def test_admin_token_required(monkeypatch):
    from app.api import broker
    monkeypatch.setattr(broker.settings, "admin_api_token", "a-very-long-test-token")
    require_admin("a-very-long-test-token")
    with pytest.raises(Exception):
        require_admin("wrong-token")


def test_exchange_auth_code_uses_sdk_protocol():
    class FakeShoonya:
        def gen_access_token(self, *, uid, code, appkey):
            assert uid == "USER1"
            assert code == "one-time-code"
            assert appkey == build_app_checksum("CLIENT", "SECRET", "one-time-code")
            return {"stat": "Ok", "susertoken": "opaque-token", "actid": "12345678"}

    fixed_now = datetime(2026, 12, 29, tzinfo=timezone.utc)
    result = exchange_auth_code(
        FakeShoonya(), user_id="USER1", client_id="CLIENT",
        secret_code="SECRET", auth_code="one-time-code", now=fixed_now,
    )
    assert result.access_token == "opaque-token"
    assert result.account_id == "12345678"
    assert result.expires_at == datetime(2026, 12, 30, tzinfo=timezone.utc)
