"""Get verified identity metadata from the configured issuer, never from the UI."""

import json
from urllib.error import HTTPError
from urllib.parse import urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener

from backend.app.services.staff_email import normalize_email
from backend.app.core.logging import get_logger

logger = get_logger(__name__)


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


def userinfo_email(issuer, token, subject):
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
    except (OSError, ValueError) as exc:
        logger.warning("Staff UserInfo unavailable: %s", type(exc).__name__)
    return None
