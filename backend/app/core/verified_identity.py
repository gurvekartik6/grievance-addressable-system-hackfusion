"""Get verified identity metadata from the configured issuer, never from the UI."""

import json
from urllib.parse import urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener

from backend.app.services.staff_email import normalize_email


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
        if (
            isinstance(data, dict)
            and data.get("sub") == subject
            and data.get("email_verified") is True
        ):
            return normalize_email(data.get("email"))
    except (OSError, ValueError):
        return None
    return None
