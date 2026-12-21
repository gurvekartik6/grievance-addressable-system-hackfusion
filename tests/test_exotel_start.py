import unittest
from backend.app.services.exotel_start import caller_number, rejection


class StartTests(unittest.TestCase):
    def test_normalization(self):
        for prefix in ('', '0', '+91', '91', '0091'):
            self.assertEqual(caller_number(prefix+'90000 00000'), '+919000000000')
        for value in ('hidden',None,'123','9000000000x'):
            self.assertIsNone(caller_number(value))

    def test_stream(self):
        secret='s'*40
        start=dict(account_sid='test',call_sid='ca1',stream_sid='s1',media_format={'sample_rate':'8000'},
                   custom_parameters={'secret':secret})
        start['from']='09000000000'
        def check(**change):
            return rejection(dict(event='start',stream_sid='s1',start={**start,**change}), 'test',secret)
        self.assertIsNone(check())
        self.assertEqual(check(custom_parameters={}), 'missing_secret')
        self.assertEqual(check(custom_parameters={'secret':'other'}), 'invalid_secret')
        self.assertEqual(check(account_sid='wrong'), 'account_mismatch')
        self.assertEqual(check(stream_sid='wrong'), 'stream_mismatch')
        self.assertEqual(check(media_format={'sample_rate':16000}), 'unsupported_rate')
        self.assertEqual(check(**{'from':None}), 'caller_unavailable')
