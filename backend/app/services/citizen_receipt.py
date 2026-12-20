"""Durable, privacy-minimal Resend acknowledgement for citizen submissions.

The event is written in the same transaction as grievance registration. Delivery
uses the outbox UUID as Resend's idempotency key and never includes complaint data.
"""
import asyncio
import logging
import json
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

    from backend.app.services.live_communication import post_json
    try:
        result = await asyncio.to_thread(
            post_json,
            "https://api.resend.com/emails",
            {
                "Authorization": "Bearer " + settings.resend_api_key.strip(),
                "User-Agent": "JanSahayak-AI/1.0",
                "Idempotency-Key": str(event_id),
            },
            {
                "from": settings.resend_from_email.strip(),
                "to": [recipient],
                "subject": "JanSahayak AI — grievance registration confirmed",
                "text": receipt_text(reference),
            },
        )
        receipt_id = result.get("id") if isinstance(result, dict) else None
        if not isinstance(receipt_id, str) or not receipt_id or len(receipt_id) > 180:
            raise ValueError("Invalid Resend acknowledgement")
    except HTTPError as exc:
        retry_after = exc.headers.get("Retry-After") if exc.headers else None
        message = f"Resend HTTP {exc.code}"
        # Never persist raw provider bodies or addresses.
        reason = "unclassified"
        try:
            payload = json.loads(exc.read(8192))
            name = payload.get("name") if isinstance(payload, dict) else None
            if name in (
                "validation_error", "missing_api_key", "invalid_api_key",
                "restricted_api_key", "invalid_from_address", "invalid_access",
                "not_found", "rate_limit_exceeded", "application_error",
                "internal_server_error", "security_error", "invalid_parameter",
            ):
                reason = name
        except (ValueError, OSError, TypeError):
            pass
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
            row = await db.scalar(
                select(OutboxEvent).where(OutboxEvent.id == event_id).with_for_update()
            )
            if row and row.status == "pending" and row.attempt_count == attempt:
                row.status = "published"
                row.published_at = datetime.now(timezone.utc)
                row.last_error = None
                logger.info("Citizen receipt accepted by Resend event_id=%s", event_id)
    return True
