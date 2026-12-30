import asyncio
from types import SimpleNamespace as NS
from unittest.mock import AsyncMock, Mock
from urllib.error import HTTPError
from uuid import uuid4

import pytest

from backend.app.services import citizen_receipt


def test_receipt_contains_tracking_reference_without_complaint_details():
    message = citizen_receipt.receipt_text("JS-TEST-123")
    assert "Tracking reference: JS-TEST-123" in message
    assert "Current status: Submitted" in message
    assert "Sign in to the JanSahayak AI portal" in message
    assert "<html" not in message.lower()


@pytest.mark.parametrize("status", [408, 409, 429, 500, 502, 503, 599])
def test_retryable_provider_statuses(status):
    assert citizen_receipt.retryable_http_status(status)


@pytest.mark.parametrize("status", [400, 401, 403, 404, 422])
def test_permanent_provider_statuses(status):
    assert not citizen_receipt.retryable_http_status(status)


def test_retry_delay_is_bounded_and_exponential():
    assert citizen_receipt.retry_delay(1) == 30
    assert citizen_receipt.retry_delay(2) == 60
    assert citizen_receipt.retry_delay(10) == 900
    assert citizen_receipt.retry_delay(1, "120") == 120
    assert citizen_receipt.retry_delay(1, "99999") == 900


class FakeDB:
    def __init__(self, event, objects, scalar_values):
        self.event = event
        self.objects = objects
        self.scalar_values = list(scalar_values)

    async def __aenter__(self):
        return self

    async def __aexit__(self, exc_type, exc, tb):
        return False

    def begin(self):
        return self

    async def scalar(self, statement):
        if self.scalar_values:
            return self.scalar_values.pop(0)
        return self.event

    async def get(self, model, key):
        return self.objects.get(model)


def make_factory(event, objects, scalar_values):
    def factory():
        return FakeDB(event, objects, scalar_values)
    return factory


def eligible_fixture():
    from backend.app.models.registry import Citizen, ExternalIdentity, Grievance, GrievanceCategory, User

    event = NS(
        id=uuid4(), aggregate_type="grievance", aggregate_id=uuid4(),
        status="pending", attempt_count=0, available_at=None, created_at=None,
        last_error=None, published_at=None, payload={"binding":binding()},
    )
    grievance = NS(
        id=event.aggregate_id, category_id=uuid4(), citizen_id=uuid4(),
        is_sensitive=False, identity_hidden=False, description="Street light not working",
        public_reference="JS-TEST-123",
    )
    category = NS(sensitive=False, identity_hiding=False)
    citizen = NS(user_id=uuid4())
    user = NS(id=citizen.user_id, email="citizen@fixture.org", is_active=True, is_service_account=False)
    objects = {Grievance: grievance, GrievanceCategory: category, Citizen: citizen, User: user}
    return event, objects


@pytest.mark.asyncio
async def test_successful_resend_request_publishes_event(monkeypatch):
    from backend.app.models.registry import ExternalIdentity

    monkeypatch.setattr(citizen_receipt.settings, "live_channels", True)
    monkeypatch.setattr(citizen_receipt.settings, "resend_api_key", "test-key")
    monkeypatch.setattr(citizen_receipt.settings, "resend_from_email", "sender@example.com")
    event, objects = eligible_fixture()
    provider = Mock(return_value="re_test_123")
    monkeypatch.setattr("backend.app.services.resend_client.send_email", provider)
    factory = make_factory(event, objects, [event, object(), event])

    assert await citizen_receipt.process_citizen_receipt(factory)
    assert event.status == "published"
    assert event.attempt_count == 1
    args = provider.call_args.args
    assert args[0] == 'citizen@fixture.org'
    assert args[2] == event.id
    assert 'Street light not working' not in args[1]['text']


@pytest.mark.asyncio
async def test_provider_429_retries_with_same_event_id(monkeypatch):
    monkeypatch.setattr(citizen_receipt.settings, "live_channels", True)
    monkeypatch.setattr(citizen_receipt.settings, "resend_api_key", "test-key")
    monkeypatch.setattr(citizen_receipt.settings, "resend_from_email", "sender@example.com")
    event, objects = eligible_fixture()
    headers = {"Retry-After": "45"}
    provider = Mock(side_effect=HTTPError("https://api.resend.com/emails", 429, "rate limited", headers, None))
    monkeypatch.setattr("backend.app.services.resend_client.send_email", provider)
    factory = make_factory(event, objects, [event, object(), event])

    assert await citizen_receipt.process_citizen_receipt(factory)
    assert event.status == "pending"
    assert event.attempt_count == 1
    assert event.last_error == "Resend HTTP 429"
    assert 40 <= (event.available_at - __import__("datetime").datetime.now(__import__("datetime").timezone.utc)).total_seconds() <= 45


@pytest.mark.asyncio
async def test_transport_failure_is_retryable_not_silently_dead_lettered(monkeypatch):
    monkeypatch.setattr(citizen_receipt.settings, "live_channels", True)
    monkeypatch.setattr(citizen_receipt.settings, "resend_api_key", "test-key")
    monkeypatch.setattr(citizen_receipt.settings, "resend_from_email", "sender@example.com")
    event, objects = eligible_fixture()
    monkeypatch.setattr("backend.app.services.resend_client.send_email", Mock(side_effect=TimeoutError()))
    factory = make_factory(event, objects, [event, object(), event])

    assert await citizen_receipt.process_citizen_receipt(factory)
    assert event.status == "pending"
    assert event.attempt_count == 1
    assert "TimeoutError" in event.last_error


@pytest.mark.asyncio
async def test_protected_grievance_never_calls_provider(monkeypatch):
    monkeypatch.setattr(citizen_receipt.settings, "live_channels", True)
    monkeypatch.setattr(citizen_receipt.settings, "resend_api_key", "test-key")
    monkeypatch.setattr(citizen_receipt.settings, "resend_from_email", "sender@example.com")
    event, objects = eligible_fixture()
    from backend.app.models.registry import Grievance
    objects[Grievance].is_sensitive = True
    provider = Mock()
    monkeypatch.setattr("backend.app.services.resend_client.send_email", provider)
    factory = make_factory(event, objects, [event])

    assert await citizen_receipt.process_citizen_receipt(factory)
    assert event.status == "dead_letter"
    provider.assert_not_called()


def test_confirmation_queues_receipt_in_the_same_transaction(monkeypatch):
    from backend.app.services import citizen_service

    monkeypatch.setattr(citizen_service.settings, "live_channels", True)
    monkeypatch.setattr(citizen_service.settings, "resend_api_key", "test-key")
    monkeypatch.setattr(citizen_service.settings, "resend_from_email", "sender@example.com")
    from backend.app.models.registry import OutboxEvent

    class Collector:
        def __init__(self):
            self.items = []
        def add(self, item):
            self.items.append(item)

    collector = Collector()
    grievance_id = uuid4()
    account = NS(email="citizen@fixture.org")
    assert citizen_service.queue_citizen_receipt(collector, grievance_id, account, False)
    assert len(collector.items) == 1
    event = collector.items[0]
    assert isinstance(event, OutboxEvent)
    assert event.aggregate_type == "grievance"
    assert event.aggregate_id == grievance_id
    assert event.event_type == "citizen.email_receipt"
    assert event.payload == {'binding':binding()}


def test_citizen_receipt_queue_requires_bound_email(monkeypatch):
    from backend.app.services import citizen_service

    monkeypatch.setattr(citizen_service.settings, "live_channels", True)
    monkeypatch.setattr(citizen_service.settings, "resend_api_key", "test-key")
    monkeypatch.setattr(citizen_service.settings, "resend_from_email", "sender@example.com")
    assert not citizen_service.should_queue_citizen_receipt(NS(email=None), False)
    assert not citizen_service.should_queue_citizen_receipt(NS(email="citizen@fixture.org"), True)
    assert citizen_service.should_queue_citizen_receipt(NS(email="citizen@fixture.org"), False)


@pytest.mark.asyncio
async def test_userinfo_email_fallback_applies_to_citizen_confirmation(monkeypatch):
    from types import SimpleNamespace
    from backend.app.core import auth
    from backend.app.services import staff_email

    monkeypatch.setattr(auth.settings, "oidc_issuer", "https://issuer.example.com/")
    monkeypatch.setattr(auth.settings, "oidc_audience", "jansahayak-api")
    monkeypatch.setattr(auth.settings, "oidc_public_key", "configured")
    monkeypatch.setattr(auth.settings, "oidc_jwks_url", "")
    monkeypatch.setattr(staff_email, "verified_email", lambda claims, settings: None)
    monkeypatch.setattr(auth, "decode_access", lambda token, settings: {
        "sub": "auth0|citizen-1", "scope": "openid email", "aud": "jansahayak-api",
    })
    userinfo = Mock(return_value="citizen@fixture.org")
    monkeypatch.setattr("backend.app.core.verified_identity.userinfo_email", userinfo)
    credentials = NS(credentials="synthetic-token")
    request = NS(url=NS(path="/api/v1/citizen/drafts/123/confirm"))

    subject = await auth.verify_token(credentials=credentials, request=request)
    assert subject.email == "citizen@fixture.org"
    userinfo.assert_called_once()


@pytest.mark.asyncio
async def test_unverified_or_unavailable_userinfo_does_not_supply_email(monkeypatch):
    from backend.app.core import auth
    from backend.app.services import staff_email

    monkeypatch.setattr(auth.settings, "oidc_issuer", "https://issuer.example.com/")
    monkeypatch.setattr(auth.settings, "oidc_audience", "jansahayak-api")
    monkeypatch.setattr(auth.settings, "oidc_public_key", "configured")
    monkeypatch.setattr(auth.settings, "oidc_jwks_url", "")
    monkeypatch.setattr(staff_email, "verified_email", lambda claims, settings: None)
    monkeypatch.setattr(auth, "decode_access", lambda token, settings: {
        "sub": "auth0|citizen-2", "scope": "openid email", "aud": "jansahayak-api",
    })
    monkeypatch.setattr("backend.app.core.verified_identity.userinfo_email", Mock(return_value=None))
    credentials = NS(credentials="synthetic-token")
    request = NS(url=NS(path="/api/v1/citizen/drafts/123/confirm"))

    subject = await auth.verify_token(credentials=credentials, request=request)
    assert subject.email is None


@pytest.mark.asyncio
async def test_worker_runs_receipt_before_monitoring_failure(monkeypatch):
    from scripts import execution_worker

    monkeypatch.setattr(execution_worker.settings, "isolated_demo_mode", True)
    receipt = AsyncMock(return_value=True)
    monkeypatch.setattr(execution_worker, "process_citizen_receipt", receipt)
    monkeypatch.setattr(execution_worker, "monitor_one", AsyncMock(side_effect=RuntimeError("monitor failed")))
    with pytest.raises(RuntimeError):
        await execution_worker.run(factory=make_factory(None,{},[]), once=True)
    receipt.assert_awaited_once()


@pytest.mark.asyncio
async def test_permanent_resend_rejection_dead_letters_event(monkeypatch):
    monkeypatch.setattr(citizen_receipt.settings, "live_channels", True)
    monkeypatch.setattr(citizen_receipt.settings, "resend_api_key", "test-key")
    monkeypatch.setattr(citizen_receipt.settings, "resend_from_email", "sender@example.com")
    event, objects = eligible_fixture()
    provider = Mock(side_effect=HTTPError("https://api.resend.com/emails", 400, "bad request", {}, None))
    monkeypatch.setattr("backend.app.services.resend_client.send_email", provider)
    factory = make_factory(event, objects, [event, object(), event])

    assert await citizen_receipt.process_citizen_receipt(factory)
    assert event.status == "dead_letter"
    assert event.last_error.startswith("Resend HTTP 400")


@pytest.mark.asyncio
async def test_fifth_failed_attempt_dead_letters_event(monkeypatch):
    monkeypatch.setattr(citizen_receipt.settings, "live_channels", True)
    monkeypatch.setattr(citizen_receipt.settings, "resend_api_key", "test-key")
    monkeypatch.setattr(citizen_receipt.settings, "resend_from_email", "sender@example.com")
    event, objects = eligible_fixture()
    event.attempt_count = 4
    monkeypatch.setattr("backend.app.services.resend_client.send_email", Mock(side_effect=TimeoutError()))
    factory = make_factory(event, objects, [event, object(), event])

    assert await citizen_receipt.process_citizen_receipt(factory)
    assert event.attempt_count == 5
    assert event.status == "dead_letter"


@pytest.mark.asyncio
async def test_queue_to_resend_acceptance_flow(monkeypatch):
    from datetime import datetime, timedelta, timezone
    from backend.app.models.registry import OutboxEvent
    from backend.app.services import citizen_service

    monkeypatch.setattr(citizen_service.settings, "live_channels", True)
    monkeypatch.setattr(citizen_service.settings, "resend_api_key", "test-key")
    monkeypatch.setattr(citizen_service.settings, "resend_from_email", "sender@example.com")
    monkeypatch.setattr(citizen_receipt.settings, "live_channels", True)
    monkeypatch.setattr(citizen_receipt.settings, "resend_api_key", "test-key")
    monkeypatch.setattr(citizen_receipt.settings, "resend_from_email", "sender@example.com")

    class Collector:
        def __init__(self):
            self.items = []
        def add(self, item):
            self.items.append(item)

    collector = Collector()
    from backend.app.models.registry import Citizen, Grievance, GrievanceCategory, User
    grievance_id = uuid4()
    account = NS(id=uuid4(), email="citizen@fixture.org", is_active=True, is_service_account=False)
    assert citizen_service.queue_citizen_receipt(collector, grievance_id, account, False)
    event = collector.items[0]
    assert isinstance(event, OutboxEvent)
    event.id = uuid4()
    event.status = "pending"
    event.attempt_count = 0
    event.available_at = datetime.now(timezone.utc) - timedelta(seconds=1)
    event.created_at = datetime.now(timezone.utc)
    event.published_at = None

    grievance = NS(
        id=grievance_id, category_id=uuid4(), citizen_id=uuid4(),
        is_sensitive=False, identity_hidden=False, description="Public street light issue",
        public_reference="JS-END-TO-END",
    )
    category = NS(sensitive=False, identity_hiding=False)
    citizen = NS(user_id=account.id)
    objects = {Grievance: grievance, GrievanceCategory: category, Citizen: citizen, User: account}
    provider = Mock(return_value="re_end_to_end")
    monkeypatch.setattr("backend.app.services.resend_client.send_email", provider)
    factory = make_factory(event, objects, [event, object(), event])

    assert await citizen_receipt.process_citizen_receipt(factory)
    assert event.status == "published"
    assert provider.call_args.args[0] == "citizen@fixture.org"
    assert provider.call_args.args[1]["text"].find("Public street light issue") == -1


@pytest.mark.asyncio
async def test_worker_cancellation_leaves_receipt_recoverable(monkeypatch):
    from datetime import datetime, timezone

    monkeypatch.setattr(citizen_receipt.settings, "live_channels", True)
    monkeypatch.setattr(citizen_receipt.settings, "resend_api_key", "test-key")
    monkeypatch.setattr(citizen_receipt.settings, "resend_from_email", "sender@example.com")
    event, objects = eligible_fixture()
    provider = Mock(side_effect=asyncio.CancelledError())
    monkeypatch.setattr("backend.app.services.resend_client.send_email", provider)
    factory = make_factory(event, objects, [event, object(), event])

    with pytest.raises(asyncio.CancelledError):
        await citizen_receipt.process_citizen_receipt(factory)
    assert event.status == "pending"
    assert event.attempt_count == 1
    assert event.last_error == "Resend delivery attempt in progress"

    event.available_at = datetime.now(timezone.utc)
    provider.side_effect = None
    provider.return_value = {"id": "re_recovered"}
    assert await citizen_receipt.process_citizen_receipt(factory)
    assert event.status == "published"
    assert event.attempt_count == 2


def binding():
    from backend.app.services.channel_consent import fingerprint
    return fingerprint('email','citizen@fixture.org')


@pytest.fixture(autouse=True)
def receipt_context(monkeypatch):
    from backend.app.services import channel_consent, provider_callbacks
    monkeypatch.setattr(channel_consent.settings,'communication_binding_secret','x'*32)
    monkeypatch.setattr(channel_consent,'allowed',AsyncMock(return_value=True))
    monkeypatch.setattr(channel_consent,'outbound_target',AsyncMock(return_value='citizen@fixture.org'))
    monkeypatch.setattr(provider_callbacks,'receipt_lock',AsyncMock(return_value='key'))
    monkeypatch.setattr(provider_callbacks,'receipt_row',AsyncMock(return_value=None))


@pytest.mark.asyncio
async def test_withdrawal_blocks_dispatch(monkeypatch):
    from backend.app.services import channel_consent
    monkeypatch.setattr(channel_consent,'allowed',AsyncMock(return_value=False))
    for field,value in [('live_channels',True),('resend_api_key','test'),('resend_from_email','sender@fixture.org')]:
        monkeypatch.setattr(citizen_receipt.settings,field,value)
    event,objects=eligible_fixture()
    send=Mock()
    monkeypatch.setattr('backend.app.services.resend_client.send_email',send)
    await citizen_receipt.process_citizen_receipt(make_factory(event,objects,[event,object()]))
    send.assert_not_called()
    assert event.status=='dead_letter'
