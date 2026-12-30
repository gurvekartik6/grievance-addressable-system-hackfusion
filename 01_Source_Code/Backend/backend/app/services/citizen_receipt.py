"""Durable, privacy-minimal Resend acknowledgement for citizen submissions.

The event is written in the same transaction as grievance registration. Delivery
uses the outbox UUID as Resend's idempotency key and never includes complaint data.
"""
import asyncio
import logging
from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime
from urllib.error import HTTPError

from sqlalchemy import select

from backend.app.core.config import settings
from backend.app.models.registry import (
    Citizen, ExternalIdentity, Grievance, GrievanceCategory, OutboxEvent, User,
)

logger = logging.getLogger(__name__)
MAX_ATTEMPTS = 5
LEASE_SECONDS = 300


def receipt_text(reference: str) -> str:
    return (
        "Your grievance has been successfully registered in JanSahayak AI.\n\n"
        f"Tracking reference: {reference}\n"
        "Current status: Submitted\n\n"
        "Sign in to the JanSahayak AI portal to view progress and future updates. "
        "This is an automated acknowledgement; please do not reply."
    )


def retry_delay(attempt: int, retry_after=None) -> int:
    """Bounded exponential backoff; honour a valid provider Retry-After value."""
    if retry_after is not None:
        try:
            return max(5, min(900, int(retry_after)))
        except (TypeError, ValueError):
            try:
                parsed = parsedate_to_datetime(str(retry_after))
                if parsed.tzinfo is None:
                    parsed = parsed.replace(tzinfo=timezone.utc)
                seconds = int((parsed - datetime.now(timezone.utc)).total_seconds())
                return max(5, min(900, seconds))
            except (TypeError, ValueError, OverflowError):
                pass
    return max(30, min(900, 30 * (2 ** max(0, attempt - 1))))


def retryable_http_status(status: int) -> bool:
    return status == 408 or status == 409 or status == 429 or 500 <= status <= 599


async def _record_failure(factory, event_id, attempt, message, retry_after=None, retryable=True):
    now = datetime.now(timezone.utc)
    async with factory() as db:
        async with db.begin():
            row = await db.scalar(
                select(OutboxEvent).where(OutboxEvent.id == event_id).with_for_update()
            )
            if row is None or row.status != "pending" or row.attempt_count != attempt:
                return
            if not retryable or attempt >= MAX_ATTEMPTS:
                row.status = "dead_letter"
                row.last_error = message
                return
            row.status = "pending"
            row.available_at = now + timedelta(seconds=retry_delay(attempt, retry_after))
            row.last_error = message


async def process_citizen_receipt(factory) -> bool:
    """Send one queued citizen receipt with bounded, idempotent retries."""
    if not (settings.live_channels and settings.resend_api_key and settings.resend_from_email):
        return False

    async with factory() as db:
        async with db.begin():
            now = datetime.now(timezone.utc)
            event = await db.scalar(
                select(OutboxEvent)
                .where(
                    OutboxEvent.event_type == "citizen.email_receipt",
                    OutboxEvent.status == "pending",
                    OutboxEvent.available_at <= now,
                )
                .order_by(OutboxEvent.created_at, OutboxEvent.id)
                .limit(1)
                .with_for_update(skip_locked=True)
            )
            if event is None:
                return False
            grievance = await db.get(Grievance, event.aggregate_id)
            category = await db.get(GrievanceCategory, grievance.category_id) if grievance else None
            citizen = (
                await db.get(Citizen, grievance.citizen_id)
                if grievance and grievance.citizen_id else None
            )
            user = await db.get(User, citizen.user_id) if citizen and citizen.user_id else None

            from backend.app.agents.assistance import protected_description
            protected = bool(
                not grievance or not category or grievance.is_sensitive or grievance.identity_hidden
                or category.sensitive or category.identity_hiding
                or protected_description(grievance.description if grievance else "")
            )
            identity = await db.scalar(
                select(ExternalIdentity.id).where(
                    ExternalIdentity.user_id == user.id,
                    ExternalIdentity.provider == settings.oidc_provider,
                ).limit(1)
            ) if user else None
            if (event.aggregate_type != "grievance" or protected or not user or not user.is_active
                    or user.is_service_account or not user.email or not identity
                    or not grievance.public_reference):
                event.status = "dead_letter"
                event.last_error = "Receipt not eligible: verified citizen destination unavailable"
                logger.warning("Citizen receipt ineligible event_id=%s", event.id)
                return True

            from backend.app.services.staff_email import normalize_email
            target = normalize_email(user.email)
            if not target:
                event.status = "dead_letter"
                event.last_error = "Receipt not eligible: invalid verified destination"
                logger.warning("Citizen receipt has invalid destination event_id=%s", event.id)
                return True

            from backend.app.services.channel_consent import allowed, outbound_target, fingerprint
            payload = event.payload or {}
            if (not await allowed(db,user.id,'email',claim=True)
                    or target != await outbound_target(db,user.id,'email')
                    or payload.get('binding') != fingerprint('email',target)
                    or (payload.get('recovery') and grievance.status != 'submitted')
                    or event.attempt_count >= MAX_ATTEMPTS):
                event.status = 'dead_letter'
                event.last_error = 'Receipt consent, destination or retry limit unavailable'
                return True
            # Keep the event pending with a lease. A process crash during provider I/O
            # therefore becomes retryable, while the stable idempotency key prevents
            # duplicate Resend submissions within the provider's idempotency window.
            event.attempt_count += 1
            attempt = event.attempt_count
            event.available_at = now + timedelta(seconds=LEASE_SECONDS)
            event.last_error = "Resend delivery attempt in progress"
            event_id = event.id
            reference = grievance.public_reference
            recipient = target
            language = getattr(user, 'preferred_language', 'en')

    from backend.app.services.resend_client import send_email, error_reason, ResendConfigurationError
    try:
        from backend.app.services.email_agent import compose
        message = compose("grievance.submitted", language, citizen=True, details={"Tracking ID": reference})
        from backend.app.agents.tracing import trace_step
        with trace_step('provider_dispatch'):
            receipt_id = await asyncio.to_thread(
                send_email, recipient,
                message, event_id,
            )
    except ResendConfigurationError as exc:
        await _record_failure(factory, event_id, attempt, str(exc), retryable=False)
        logger.warning("Citizen receipt configuration invalid event_id=%s", event_id)
        return True
    except HTTPError as exc:
        retry_after = exc.headers.get("Retry-After") if exc.headers else None
        message = f"Resend HTTP {exc.code}"
        reason = error_reason(exc)
        if reason != "unclassified":
            message += f" ({reason})"
        await _record_failure(
            factory, event_id, attempt,
            message if retryable_http_status(exc.code) else message + " (permanent)",
            retry_after if retryable_http_status(exc.code) else None,
            retryable=retryable_http_status(exc.code),
        )
        logger.warning("Citizen receipt provider response event_id=%s status=%s reason=%s", event_id, exc.code, reason)
        return True
    except Exception as exc:
        error_type = type(exc).__name__
        await _record_failure(factory, event_id, attempt, f"Resend transport failure ({error_type})")
        logger.warning(
            "Citizen receipt provider transport failure event_id=%s error_type=%s",
            event_id, error_type,
        )
        return True

    async with factory() as db:
        async with db.begin():
            from backend.app.services.provider_callbacks import receipt_lock, receipt_row
            key = await receipt_lock(db, "email", receipt_id)
            observation = await receipt_row(db, key)
            row = await db.scalar(
                select(OutboxEvent).where(OutboxEvent.id == event_id).with_for_update()
            )
            if row and row.status == "pending" and row.attempt_count == attempt:
                row.status = "published"
                row.published_at = datetime.now(timezone.utc)
                row.last_error = None
                row.payload = {**(getattr(row, "payload", None) or {}), "provider_receipt_key": key,
                               "delivery_status": observation.status if observation else "provider_accepted"}
                logger.info("Citizen receipt accepted by Resend event_id=%s", event_id)
    return True


def recoverable(event):
    """Never replay a transport timeout or an accepted request."""
    if event.event_type != 'citizen.email_receipt':
        return False
    payload = event.payload or {}
    return (event.event_type == 'citizen.email_receipt' and event.status == 'dead_letter'
            and event.published_at is None and event.aggregate_type == 'grievance'
            and not any(k in payload for k in ('provider_receipt_key','delivery_status','recovery'))
            and (event.last_error or '').startswith(('Resend HTTP 401 ', 'Resend HTTP 403 '))
            and event.attempt_count == 1)


async def queue_recovery(db, event, *, approved=False):
    from backend.app.models.registry import Notification
    from backend.app.services.channel_consent import allowed, outbound_target, fingerprint
    if not recoverable(event):
        return False
    now = datetime.now(timezone.utc)
    if not approved and (event.created_at < now - timedelta(hours=24) or
                         event.created_at > now - timedelta(minutes=15)):
        return False
    g = await db.get(Grievance, event.aggregate_id)
    if not g or g.status != 'submitted' or g.is_sensitive or g.identity_hidden:
        return False
    citizen = await db.get(Citizen, g.citizen_id)
    if not citizen or not citizen.user_id:
        return False
    if await db.scalar(select(Notification.id).where(Notification.channel=='email',
            Notification.citizen_id==citizen.id, Notification.template_key=='grievance.submitted',
            Notification.payload['grievance_id'].as_string()==str(g.id)).limit(1)):
        return False
    uid = citizen.user_id
    if not await allowed(db, uid, 'email', claim=True):
        return False
    binding = fingerprint('email', await outbound_target(db, uid, 'email'))
    if not binding or (event.payload or {}).get('binding', binding if approved else None) != binding:
        return False
    event.payload = {**(event.payload or {}), 'binding': binding,
                     'recovery': 'admin' if approved else 'automatic', 'prior_error': event.last_error}
    event.status, event.available_at, event.last_error = 'pending', now, None
    return True


async def recover_receipts(factory):
    if not settings.live_channels or settings.isolated_demo_mode:
        return
    async with factory() as db, db.begin():
        now = datetime.now(timezone.utc)
        await alert_exceptions(db,now)
        if not settings.resend_api_key or not settings.resend_from_email:
            return
        rows = await db.scalars(select(OutboxEvent).where(
            OutboxEvent.event_type=='citizen.email_receipt', OutboxEvent.status=='dead_letter',
            OutboxEvent.created_at.between(now-timedelta(hours=24),now-timedelta(minutes=15)),
            OutboxEvent.attempt_count==1, OutboxEvent.payload['binding'].as_string().is_not(None)
        ).order_by(OutboxEvent.available_at).limit(10).with_for_update(skip_locked=True))
        for row in rows:
            if not await queue_recovery(db,row):
                row.available_at = now


async def alert_exceptions(db, now):
    from sqlalchemy.dialects.postgresql import insert
    from uuid import uuid5, NAMESPACE_URL
    from backend.app.models.registry import Notification, UserRole, RolePermission, Permission
    # Debounce operator alerts. Exclude active claims and disclose no recipient data.
    failed = await db.scalar(select(OutboxEvent.id).where(
        OutboxEvent.event_type.in_(('communication.live','citizen.email_receipt')),
        OutboxEvent.status=='dead_letter', OutboxEvent.created_at>=now-timedelta(days=1),
        OutboxEvent.available_at<now-timedelta(minutes=10)).limit(1))
    if not failed:
        return
    admins = await db.scalars(select(User.id).join(UserRole, UserRole.user_id==User.id)
        .join(RolePermission,RolePermission.role_id==UserRole.role_id)
        .join(Permission,Permission.id==RolePermission.permission_id)
        .where(User.is_active.is_(True),User.is_service_account.is_(False),
               UserRole.scope_department_id.is_(None),Permission.code=='outbox:recover').distinct())
    for uid in admins:
        nid=uuid5(NAMESPACE_URL,f'communication:review:{uid}:{now.date()}')
        await db.execute(insert(Notification).values(id=nid,channel='in_app',recipient_user_id=uid,
            template_key='communication.review_required',status='pending',payload={})
            .on_conflict_do_nothing(index_elements=['id']))
