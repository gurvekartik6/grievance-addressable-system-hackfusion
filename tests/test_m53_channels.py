import unittest

from backend.app.services.phone_agents import MESSAGES, sms_agent, whatsapp_agent


class ChannelTests(unittest.TestCase):
    def test_sms_lifecycle(self):
        for language in ('en','mr','hi','gu','te'):
            messages = {sms_agent(event, language) for event in (
                'grievance.submitted','execution.assignment_acknowledged','lifecycle.resolved','lifecycle.closed')}
            self.assertEqual(len(messages),4)
            self.assertTrue(all(message.startswith('JanSahayak AI: ') for message in messages))
            self.assertIn(language, MESSAGES)

    def test_template_selection(self):
        template = 'HX' + 'a'*32
        result = whatsapp_agent('+911234567890','+911234567891',
                               {'mr': 'HX'+'b'*32, 'lifecycle.closed:mr': template},'mr','lifecycle.closed')
        self.assertEqual(result['ContentSid'], template)
        self.assertNotIn('Body',result)
        self.assertEqual(result['To'],'whatsapp:+911234567890')

    def test_missing_template(self):
        with self.assertRaises(ValueError):
            whatsapp_agent('+911234567890','+911234567891',{},'en','grievance.submitted')


class RecoveryTests(unittest.TestCase):
    def test_recovery_boundaries(self):
        from types import SimpleNamespace
        from backend.app.services.citizen_receipt import recoverable
        row = SimpleNamespace(event_type='citizen.email_receipt',status='dead_letter',published_at=None,
                              aggregate_type='grievance',last_error='Resend HTTP 403 (permanent)',
                              attempt_count=1,payload={})
        self.assertTrue(recoverable(row))
        for key,value in [('payload',{'provider_receipt_key':'key'}),('attempt_count',2),
                          ('payload',{'recovery':'admin'}),('last_error','Resend transport failure')]:
            self.assertFalse(recoverable(SimpleNamespace(**{**vars(row),key:value})))

    def test_signed_callback(self):
        from backend.app.services import n8n_completion as n
        from unittest.mock import patch
        from uuid import uuid4
        import json,time,hmac
        from fastapi import HTTPException
        stamp=str(int(time.time()))
        secret='a'*32
        body=json.dumps(dict(event_id=str(uuid4()),dispatch_id=str(uuid4()),status='completed')).encode()
        signature='sha256='+hmac.digest(secret.encode(),stamp.encode()+b'.'+body,'sha256').hex()
        headers={'x-jansahayak-timestamp':stamp,'x-jansahayak-signature':signature}
        with patch.object(n.settings,'n8n_callback_secret',secret),patch.object(n.settings,'live_channels',True):
            self.assertEqual(n.verify(body,headers)[2],'completed')
            with self.assertRaises(HTTPException):
                n.verify(body+b' ',headers)


class CallTests(unittest.IsolatedAsyncioTestCase):
    async def test_wrong_secret_never_starts_intake(self):
        from unittest.mock import AsyncMock,patch
        from backend.app.services import calling_agent as agent
        ws=AsyncMock()
        ws.receive_json.return_value={'event':'start','start':{'account_sid':agent.cfg.exotel_account_sid,
            'media_format':{'sample_rate':'8000'},'custom_parameters':{'secret':'incorrect'}}}
        with patch.object(agent,'conversation',AsyncMock()) as run:
            await agent.stream(ws)
            run.assert_not_awaited()
            ws.close.assert_awaited_once()

    async def test_phone_verification_fails_closed(self):
        from backend.app.services import contact_identity as c
        from unittest.mock import AsyncMock,patch
        from fastapi import HTTPException
        with patch.object(c.cfg,'twilio_verify_service_sid',''),patch.object(c,'verify_request') as send:
            with self.assertRaises(HTTPException):
                await c.verify(AsyncMock(),AsyncMock(),'+911234567890',None)
            send.assert_not_called()
