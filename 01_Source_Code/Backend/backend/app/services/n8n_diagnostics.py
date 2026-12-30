"""Only fixed labels and HTTP status codes may leave the transport layer."""
from json import JSONDecodeError
from urllib.error import HTTPError, URLError


def failure_reason(exc):
    if isinstance(exc, HTTPError) and isinstance(exc.code, int) and 100 <= exc.code <= 599:
        return f'http_{exc.code}'
    if isinstance(exc, URLError):
        return 'timeout' if isinstance(exc.reason, TimeoutError) else 'network_error'
    if isinstance(exc, TimeoutError):
        return 'timeout'
    if isinstance(exc, (JSONDecodeError, UnicodeError)):
        return 'invalid_response'
    if isinstance(exc, ValueError):
        return 'invalid_acknowledgement'
    if isinstance(exc, OSError):
        return 'network_error'
    return 'dispatch_error'


def remember_failure(event, notification, reason, attempt):
    # Late callbacks and newer attempts take precedence over the HTTP response.
    if (not event or not notification or notification.channel != 'n8n'
            or event.status != 'dead_letter' or notification.status != 'delivery_unknown'
            or notification.attempt_count != attempt or event.aggregate_id != notification.id):
        return False
    event.last_error = notification.last_error = 'n8n: ' + reason
    return True
