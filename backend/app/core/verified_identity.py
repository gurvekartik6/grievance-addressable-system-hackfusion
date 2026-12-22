"""Get verified identity metadata from the configured issuer, never from the UI."""

import json
import time
import threading
from hashlib import sha256
from collections import OrderedDict

_cache = OrderedDict()
_guard = threading.Lock()
_stripes = [threading.Lock() for _ in range(32)]
_cooldowns = OrderedDict()
_MAX_CACHE = 1024

from urllib.error import HTTPError
from urllib.parse import urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener

from backend.app.services.staff_email import normalize_email
from backend.app.core.logging import get_logger

logger = get_logger(__name__)


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


def _fetch_email(issuer, token, subject):
    parsed = urlsplit(issuer)
    if (
        parsed.scheme != "https"
        or not parsed.hostname
        or parsed.username
        or parsed.password
        or parsed.query
        or parsed.fragment
    ):
        return None
    try:
        request = Request(
            issuer.rstrip("/") + "/userinfo", headers={"Authorization": "Bearer " + token}
        )
        with build_opener(NoRedirect()).open(request, timeout=4) as response:
            data = json.loads(response.read(16384))
        if not isinstance(data, dict) or data.get("sub") != subject:
            logger.warning("Staff UserInfo subject or response invalid")
            return None
        if data.get("email_verified") is not True:
            logger.info("Staff UserInfo email verification absent or false")
            return None
        email = normalize_email(data.get("email"))
        if not email:
            logger.info("Staff UserInfo email missing or invalid")
        return email
    except HTTPError as exc:
        logger.warning("Staff UserInfo returned HTTP %s", exc.code)
        if exc.code == 429:
            try: delay = max(1, min(60, int(exc.headers.get("Retry-After", "15"))))
            except (ValueError, TypeError): delay = 15
            with _guard:
                _cooldowns[issuer] = time.monotonic() + delay
                while len(_cooldowns) > 32: _cooldowns.popitem(last=False)
    except (OSError, ValueError) as exc:
        logger.warning("Staff UserInfo unavailable: %s", type(exc).__name__)
    return None

def userinfo_email(issuer, token, subject):
    """Cache only issuer-confirmed metadata for the exact validated token."""
    key = (issuer, subject, sha256(token.encode()).digest())
    stripe = _stripes[int.from_bytes(key[2][:2], 'big') % len(_stripes)]
    with stripe:
        with _guard:
            now = time.monotonic()
            entry = _cache.get(key)
            if entry and entry[0] > now:
                _cache.move_to_end(key)
                return entry[1]
            if _cooldowns.get(issuer, 0) > now:
                return None
        email = _fetch_email(issuer, token, subject)
        with _guard:
            _cache[key] = (time.monotonic() + (60 if email else 5), email)
            _cache.move_to_end(key)
            while len(_cache) > _MAX_CACHE:
                _cache.popitem(last=False)
        return email
