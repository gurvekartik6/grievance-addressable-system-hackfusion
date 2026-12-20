"""Durable, privacy-minimal Resend acknowledgement for citizen submissions.

The event is written in the same transaction as grievance registration. It is
claimed before network I/O and uses the outbox UUID as Resend's idempotency key.
Only the verified email bound to the submitting OIDC identity is used.
"""
import asyncio
from datetime import datetime, timedelta, timezone
from urllib.error import HTTPError
from sqlalchemy import select

from backend.app.core.config import settings
from backend.app.models.registry import (
    Citizen, ExternalIdentity, Grievance, GrievanceCategory, OutboxEvent, User,
)


def receipt_text(reference: str) -> str:
    return (
        "Your grievance has been successfully registered in JanSahayak AI.\n\n"
        f"Tracking reference: {reference}\n"
        "Current status: Submitted\n\n"
        "Sign in to the JanSahayak AI portal to view progress and future updates. "
        "This is an automated acknowledgement; please do not reply."
    )


async def process_citizen_receipt(factory) -> bool:
    """Send one queued citizen receipt; return whether an event was handled."""
    if not (settings.live_channels and settings.resend_api_key and settings.resend_from_email):
        return False

    async with factory() as db:
        async with db.begin():
            event = await db.scalar(
                select(OutboxEvent)
                .where(
                    OutboxEvent.event_type == "citizen.email_receipt",
                    OutboxEvent.status == "pending",
                    OutboxEvent.available_at <= datetime.now(timezone.utc),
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
                return True

            from backend.app.services.staff_email import normalize_email
            target = normalize_email(user.email)
            if not target:
                event.status = "dead_letter"
                event.last_error = "Receipt not eligible: invalid verified destination"
                return True

            event.status = "dead_letter"
            event.attempt_count += 1
            event.last_error = "Delivery outcome unknown; reconcile with Resend"
            event_id = event.id
            reference = grievance.public_reference
            recipient = target

    # Never hold a database transaction open during provider I/O.
    from backend.app.services.live_communication import post_json
    try:
        result = await asyncio.to_thread(
            post_json,
            "https://api.resend.com/emails",
            {
                "Authorization": "Bearer " + settings.resend_api_key,
                "Idempotency-Key": str(event_id),
            },
            {
                "from": settings.resend_from_email,
                "to": [recipient],
                "subject": "JanSahayak AI — grievance registration confirmed",
                "text": receipt_text(reference),
            },
        )
        receipt_id = result.get("id")
        if not isinstance(receipt_id, str) or not receipt_id or len(receipt_id) > 180:
            raise ValueError("Invalid Resend acknowledgement")
    except HTTPError as exc:
        if exc.code == 429:
            try:
                delay = max(5, min(900, int(exc.headers.get("Retry-After", "30"))))
            except (ValueError, TypeError, AttributeError):
                delay = 30
            async with factory() as db:
                async with db.begin():
                    row = await db.scalar(
                        select(OutboxEvent).where(OutboxEvent.id == event_id).with_for_update()
                    )
                    if row and row.status == "dead_letter" and row.attempt_count < 5:
                        row.status = "pending"
                        row.available_at = datetime.now(timezone.utc) + timedelta(seconds=delay)
                        row.last_error = "Resend rate limit"
        return True
    except Exception:
        # A timeout or transport failure is ambiguous. Do not blindly resend.
        return True

    async with factory() as db:
        async with db.begin():
            row = await db.scalar(
                select(OutboxEvent).where(OutboxEvent.id == event_id).with_for_update()
            )
            if row and row.status == "dead_letter":
                row.status = "published"
                row.published_at = datetime.now(timezone.utc)
                row.last_error = None
    return True
