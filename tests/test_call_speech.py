import io
import unittest
import wave
import httpx
from backend.app.services import call_speech as speech


class SpeechTests(unittest.IsolatedAsyncioTestCase):
    async def asyncTearDown(self):
        speech.cooldown_until=0

    def test_voices_and_telephone_format(self):
        for lang, phrase in [('en','What happened?'),('hi','समस्या बताएं।'),('mr','समस्या सांगा.'),
                             ('gu','સમસ્યા જણાવો.'),('te','సమస్య ఏమిటి?')]:
            with self.subTest(lang=lang):
                pcm=speech.render(phrase,lang)
                self.assertTrue(any(pcm))
                with wave.open(io.BytesIO(speech.audio_file(pcm))) as wav:
                    self.assertEqual(wav.getparams()[:3],(1,2,8000))
                    self.assertEqual(wav.readframes(wav.getnframes()),pcm)

    async def test_request_and_transcript(self):
        def mock(req):
            self.assertIn(b'RIFF',req.content)
            self.assertIn(b'whisper-large-v3',req.content)
            self.assertIn(b'name="language"\r\n\r\nmr',req.content)
            return httpx.Response(200,json={'text':' पाणी नाही '})
        async with httpx.AsyncClient(transport=httpx.MockTransport(mock)) as client:
            self.assertEqual(await speech.recognize(client,bytes(3200),'mr','fixture','whisper-large-v3'),'पाणी नाही')

    async def test_throttle(self):
        requests=[]
        def mock(req):
            requests.append(req)
            return httpx.Response(429,headers={'retry-after':'20'})
        async with httpx.AsyncClient(transport=httpx.MockTransport(mock)) as client:
            for _ in range(2):
                with self.assertRaises(speech.SpeechUnavailable):
                    await speech.recognize(client,bytes(320),'en','fixture','whisper-large-v3')
        self.assertEqual(len(requests),1)

    async def test_timeout(self):
        def mock(req):
            raise httpx.ReadTimeout('timeout')
        async with httpx.AsyncClient(transport=httpx.MockTransport(mock)) as client:
            with self.assertRaises(speech.SpeechUnavailable):
                await speech.recognize(client,bytes(320),'en','fixture','whisper-large-v3')

    def test_invalid_frames(self):
        for invalid in (b'',bytes(321),bytes(240002)):
            with self.assertRaises(ValueError):
                speech.audio_file(invalid)


if __name__=='__main__':
    unittest.main()
