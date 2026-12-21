import unittest
from types import SimpleNamespace
from urllib.error import HTTPError, URLError
from json import JSONDecodeError
from backend.app.services.n8n_diagnostics import failure_reason, remember_failure


class Diagnostics(unittest.TestCase):
    def test_no_provider_data(self):
        for error, label in [
            (HTTPError('secret', 403, 'secret', {}, None), 'http_403'),
            (URLError(TimeoutError('secret')), 'timeout'),
            (URLError('secret'), 'network_error'),
            (JSONDecodeError('secret', 'secret', 0), 'invalid_response'),
            (ValueError('secret'), 'invalid_acknowledgement'),
            (RuntimeError('secret'), 'dispatch_error'),
        ]:
            self.assertEqual(failure_reason(error), label)

    def test_late_errors(self):
        event = SimpleNamespace(aggregate_id=1, status='dead_letter')
        n = SimpleNamespace(id=1, channel='n8n', status='delivery_unknown', attempt_count=2)
        self.assertFalse(remember_failure(event, n, 'timeout', 1))
        self.assertTrue(remember_failure(event, n, 'http_401', 2))
        self.assertEqual(event.last_error, 'n8n: http_401')
        n.status = 'workflow_completed'
        n.last_error = None
        self.assertFalse(remember_failure(event, n, 'timeout', 2))
        self.assertIsNone(n.last_error)
