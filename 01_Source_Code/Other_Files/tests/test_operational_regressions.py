"""Offline checks for reported quantities, locality, and trace attribution."""
import os
import sys
import unittest
from contextlib import nullcontext
from types import SimpleNamespace
from unittest.mock import Mock, patch

from backend.app.agents.adaptive_intake import locality_proposal, resolved_locality
from backend.app.agents.intake_hints import hints
from backend.app.agents.tracing import trace_step


class IntakeTests(unittest.TestCase):
    def test_telugu(self):
        result = hints('౫ రోజులుగా నీరు లేదు, ౨౦ మంది')
        self.assertEqual(result['duration_as_reported'], '౫ రోజులుగా')
        self.assertEqual(result['affected_population']['count'], 20)
        self.assertTrue(result['requires_confirmation'])

    def test_gujarati(self):
        result = hints('૩ દિવસથી પાણી નથી, ૪૦ લોકોને')
        self.assertEqual(result['duration_as_reported'], '૩ દિવસથી')
        self.assertEqual(result['affected_population']['count'], 40)

    def test_ward(self):
        for text in ['વોર્ડ ૧૨', 'వార్డు ౧౨', 'वार्ड १२', 'Ward 12']:
            self.assertEqual(locality_proposal(text), 'Ward 12')
        self.assertIsNone(locality_proposal('Ward 12, વોર્ડ ૧૩'))
        self.assertEqual(resolved_locality('Ward 12','Bhokar')[0], 'Bhokar')

    def test_never_use_numeric_tail(self):
        for text in ['12345678 people', '1.25 people', '12,000 people']:
            self.assertIsNone(hints(text)['affected_population'])
        self.assertIsNone(hints('12345 days')['duration_as_reported'])


class TraceTests(unittest.TestCase):
    def trace(self, actual, expected):
        observation = SimpleNamespace(trace_id=actual, update=Mock())
        client = SimpleNamespace(start_as_current_observation=lambda **kw: nullcontext(observation))
        with patch.dict(os.environ, LANGFUSE_ENABLED='1'), patch.dict(
            sys.modules, langfuse=SimpleNamespace(get_client=lambda:client)
        ):
            with trace_step('risk', expected) as started:
                return started

    def test_mismatch(self):
        with self.assertLogs('jansahayak.agents', level='WARNING') as logs:
            self.assertFalse(self.trace('b'*32,'a'*32))
        self.assertNotIn('b'*32, repr(logs.output))
        self.assertNotIn('a'*32, repr(logs.output))

    def test_match(self):
        self.assertTrue(self.trace('a'*32,'a'*32))
