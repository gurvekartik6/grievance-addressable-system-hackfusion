"""Shared Resend request validation and privacy-safe diagnostics."""
import json
import re
from email.utils import parseaddr

from backend.app.core.config import settings

EMAIL = re.compile(r"[^\s@<>]+@[^\s@<>]+\.[^\s@<>]+")
ERROR_NAMES = frozenset({
    "validation_error", "missing_api_key", "invalid_api_key",
    "restricted_api_key", "invalid_from_address", "invalid_access",
    "not_found", "rate_limit_exceeded", "application_error",
    "internal_server_error", "security_error", "invalid_parameter",
})

class ResendConfigurationError(ValueError):
    pass

def error_reason(exc):
    try:
        payload = json.loads(exc.read(8192))
        name = payload.get("name") if isinstance(payload, dict) else None
        if isinstance(name, str) and name in ERROR_NAMES:
            return name
    except (ValueError, OSError, TypeError, AttributeError, RecursionError):
        pass
    return "unclassified"

def send_email(target, message, idempotency_key):
    from backend.app.services.live_communication import post_json
    key = settings.resend_api_key.strip()
    sender = settings.resend_from_email.strip()
    if not key or any(c.isspace() for c in key):
        raise ResendConfigurationError("Invalid Resend credential format")
    if not sender or any(c in sender for c in "\r\n") or not EMAIL.fullmatch(parseaddr(sender)[1]):
        raise ResendConfigurationError("Invalid Resend sender format")
    if not isinstance(target, str) or not EMAIL.fullmatch(target):
        raise ResendConfigurationError("Invalid Resend recipient format")
    result = post_json("https://api.resend.com/emails", {
        "Authorization": "Bearer " + key,
        "User-Agent": "JanSahayak-AI/1.0",
        "Idempotency-Key": str(idempotency_key),
    }, {**message, "from": sender, "to": [target]})
    receipt = result.get("id") if isinstance(result, dict) else None
    if not isinstance(receipt, str) or not receipt or len(receipt) > 180:
        raise ValueError("Invalid Resend acknowledgement")
    return receipt
