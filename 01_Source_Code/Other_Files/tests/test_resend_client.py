import io
from urllib.error import HTTPError
from unittest.mock import Mock

import pytest

from backend.app.services import resend_client


def test_shared_client_normalizes_credentials(monkeypatch):
    monkeypatch.setattr(resend_client.settings, "resend_api_key", " test-key ")
    monkeypatch.setattr(resend_client.settings, "resend_from_email", " sender@example.com ")
    provider = Mock(return_value={"id": "receipt-test"})
    monkeypatch.setattr("backend.app.services.live_communication.post_json", provider)
    assert resend_client.send_email("citizen@example.com", {"subject": "Test", "text": "Test"}, "event") == "receipt-test"
    url, headers, payload = provider.call_args.args
    assert url == "https://api.resend.com/emails"
    assert headers["Authorization"] == "Bearer test-key"
    assert headers["Idempotency-Key"] == "event"
    assert payload["from"] == "sender@example.com"


@pytest.mark.parametrize("key,sender,target", [
    ("", "sender@example.com", "citizen@example.com"),
    ("test key", "sender@example.com", "citizen@example.com"),
    ("test-key", "invalid", "citizen@example.com"),
    ("test-key", "sender@example.com", "invalid"),
])
def test_invalid_configuration_never_calls_provider(monkeypatch, key, sender, target):
    monkeypatch.setattr(resend_client.settings, "resend_api_key", key)
    monkeypatch.setattr(resend_client.settings, "resend_from_email", sender)
    provider = Mock()
    monkeypatch.setattr("backend.app.services.live_communication.post_json", provider)
    with pytest.raises(resend_client.ResendConfigurationError):
        resend_client.send_email(target, {}, "event")
    provider.assert_not_called()


def test_diagnostics_only_return_known_error_codes():
    def error(body):
        return HTTPError("https://api.resend.com/emails", 403, "Forbidden", {}, io.BytesIO(body))
    assert resend_client.error_reason(error(b'{"name":"restricted_api_key","message":"private"}')) == "restricted_api_key"
    assert resend_client.error_reason(error(b'{"name":"private@example.com"}')) == "unclassified"
    assert resend_client.error_reason(error(b'<html>Forbidden</html>')) == "unclassified"
