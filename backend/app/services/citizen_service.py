from contextlib import nullcontext
import hashlib
import json
from datetime import datetime, timezone, timedelta
from uuid import uuid4
from fastapi import HTTPException
from sqlalchemy import select, or_
from sqlalchemy.dialects.postgresql import insert
from backend.app.models.registry import (Citizen, User, GrievanceDraft, Grievance, GrievanceCategory, Department,
    GrievanceDepartment, GrievanceStatusHistory, SLARecord, AuditLog, OutboxEvent, IdempotencyRecord, HumanReview)
from backend.app.core.config import settings
from backend.app.domain.grievance import missing_fields, sla_due, validate_transition
from backend.app.agents.assistance import protected_description

def should_queue_citizen_receipt(account, protected: bool) -> bool:
    """Only queue a receipt for a non-protected case and a bound citizen email."""
    return bool(
        not protected
        and settings.live_channels
        and settings.resend_api_key
        and settings.resend_from_email
        and account is not None
        and account.email
    )


def queue_citizen_receipt(db, grievance_id, account, protected: bool) -> bool:
    """Add the privacy-minimal receipt to the caller's grievance transaction."""
    if not should_queue_citizen_receipt(account, protected):
        return False
    from backend.app.services.channel_consent import fingerprint, normalized
    binding = fingerprint('email', normalized('email',account.email))
    if not binding:
        return False
    db.add(OutboxEvent(
¶»§q«^