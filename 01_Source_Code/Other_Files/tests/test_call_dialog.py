import asyncio
import base64
import unittest
from contextlib import ExitStack
from datetime import datetime, timezone, timedelta
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch
from uuid import uuid4

from backend.app.services import calling_agent as agent
from backend.app.services.call_prompts import PROMPTS, digits


class Socket:
    def __init__(self):
        self.state = SimpleNamespace()
        self.events = asyncio.Queue()
        self.events.put_nowait(dict(event='connected'))
        self.events.put_nowait(dict(event='start', start={
            'stream_sid':'s', 'call_sid':'c', 'account_sid':'test',
            'from':'09000000000', 'custom_parameters':{'secret':'x'*40},
            'media_format':{'sample_rate':8000}}))
        self.chunks = []
        self.prompts = []

    async def accept(self):
        pass

    async def close(self):
        pass

    async def receive_json(self):
        return await self.events.get()

    async def send_json(self, msg):
        assert msg['stream_sid']=='s'
        if msg['event']=='media':
            chunk=base64.b64decode(msg['media']['payload'],validate=True)
            assert len(chunk)==1600
            self.chunks.append(chunk)
        else:
            assert msg['event']=='mark'
            pcm=b''.join(self.chunks)
            self.prompts.append(pcm)
            self.chunks.clear()
            self.events.put_nowait(msg)
            if agent.BEEP in pcm:
                for frame in [b'\x00\x10'*160]*4+[bytes(320)]*76:
                    self.events.put_nowait(dict(event='media',stream_sid='s',
                        media={'payload':base64.b64encode(frame).decode()}))


class DialogTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        stack=ExitStack()
        self.addCleanup(stack.close)
        def mock(name, value):
            return stack.enter_context(patch.object(agent,name,value))
        self.user=SimpleNamespace(id=uuid4(),phone_number='+919000000000',is_active=True,is_service_account=False)
        db=MagicMock()
        db.__aenter__.return_value=db
        db.scalars=AsyncMock()
        db.scalars.return_value=MagicMock()
        db.scalars.return_value.all.return_value=[self.user]
        db.get=AsyncMock(return_value=self.user)
        mock('AsyncSessionFactory',lambda:db)
        mock('ready',lambda:True)
        stack.enter_context(patch.object(agent.call_speech.settings, 'sarvam_api_key', 'fixture'))
        stack.enter_context(patch.object(agent.call_speech, 'sarvam_render', AsyncMock(return_value=bytes([1, 0]) * 800)))
        stack.enter_context(patch.object(agent.call_speech, 'sarvam_cache', {}))
        stack.enter_context(patch.object(agent.call_speech, 'sarvam_retry_after', 0))
        mock('cfg',SimpleNamespace(exotel_account_sid='test',exotel_stream_secret='x'*40,
             groq_api_key='fixture',groq_stt_model='fixture'))
        mock('fingerprint',lambda _,key:key)
        mock('bound',AsyncMock(return_value=True))
        mock('lock',AsyncMock())
        self.grant=SimpleNamespace(status='pending',expires_at=datetime.now(timezone.utc)+timedelta(minutes=5),
             request_hash=self.user.phone_number+':123456',response_snapshot=dict(language='en',purpose='status'))
        mock('record',AsyncMock(return_value=self.grant))
        self.status=stack.enter_context(patch('backend.app.services.call_status.latest',AsyncMock(return_value='Closed.')))
        self.stt=stack.enter_context(patch.object(agent.call_speech,'recognize',AsyncMock()))
        sleep=asyncio.sleep
        stack.enter_context(patch.object(asyncio,'sleep',lambda _:sleep(0)))

    async def run_call(self,answers):
        self.stt.side_effect=answers
        ws=Socket()
        await asyncio.wait_for(agent.stream(ws),10)
        self.assertTrue(all(any(pcm) for pcm in ws.prompts))
        return ws

    async def test_hello_retry_success_and_replay(self):
        ws=await self.run_call(['hello','one two three four five six'])
        self.assertEqual(len(ws.prompts),4)
        self.assertEqual(ws.state.outcome,'status_played')
        self.assertEqual(self.grant.status,'used')
        self.assertEqual(len((await self.run_call([])).prompts),1)
        self.status.assert_awaited_once()

    async def test_three_failures(self):
        ws=await self.run_call(['hello','111111','222222'])
        self.assertEqual(len(ws.prompts),5)
        self.assertEqual(self.grant.status,'locked')
        self.status.assert_not_awaited()

    async def test_expiry(self):
        self.grant.expires_at=datetime.now(timezone.utc)-timedelta(seconds=1)
        self.assertEqual(len((await self.run_call([])).prompts),1)
        self.stt.assert_not_awaited()

    async def test_provider_failure_preserves_code(self):
        ws=await self.run_call([agent.call_speech.SpeechUnavailable()])
        self.assertEqual(len(ws.prompts),3)
        self.assertEqual(self.grant.status,'pending')

    def test_languages(self):
        for lang,text in zip(('en','hi','mr','gu','te'),('1-2-3-4-5-6','एक दो तीन चार पांच छह','१२३४५६','૧૨૩૪૫૬','౧౨౩౪౫౬')):
            self.assertEqual(digits(text),'123456')
            self.assertTrue(any(agent.call_speech.render(PROMPTS[lang][0],lang)))
        for bad in ('hello','1234567','12345','hello 123456'):
            self.assertEqual(digits(bad),'')

    async def test_registration_requires_readback_and_confirmation(self):
        self.grant.response_snapshot['purpose']='register'
        service=AsyncMock()
        draft={'draft_id':str(uuid4()), 'version':1}
        service.create_draft.return_value=draft
        service.update_draft.return_value=draft
        service.confirm.return_value={'tracking_reference':'TEST'}
        candidate=dict(id=str(uuid4()),protected=False,name='Pipeline leak',department='Water')
        with patch.object(agent,'CitizenService',return_value=service), patch(
                'backend.app.api.v1.endpoints.assistance.intake_advisory',
                AsyncMock(return_value={'candidates':[candidate]})):
            ws=await self.run_call(['123456','Water pipe leaking','Mudkhed','Three days','Fifty','No','Confirm.'])
        self.assertEqual(ws.state.outcome,'registered')
        service.confirm.assert_awaited_once()
        self.assertEqual(service.update_draft.await_count,5)
        self.assertEqual(sum(agent.BEEP in p for p in ws.prompts),7)
