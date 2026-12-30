"""Compatibility and audio-framing tests for the Sarvam telephone pipeline."""
import io
import unittest
import wave
from types import SimpleNamespace
from unittest.mock import AsyncMock

import httpx

from backend.app.services import call_speech as speech


class SpeechTests(unittest.IsolatedAsyncioTestCase):
    async def asyncTearDown(self):
        speech.cooldown_until = 0

    def test_audio_file_converts_telephone_pcm_to_sarvam_wav(self):
        pcm = b"\x01\x00" * 1600
        with wave.open(io.BytesIO(speech.audio_file(pcm)), "rb") as wav:
            self.assertEqual(wav.getparams()[:3], (1, 2, 16000))
            self.assertEqual(wav.getnframes(), 3200)

    async def test_sarvam_transcript(self):
        speech.settings.stt_provider = "sarvam"
        speech.settings.sarvam_api_key = "fixture"
        client = SimpleNamespace(post=AsyncMock(return_value=httpx.Response(
            200, json={"transcript": " पाणी नाही ", "language_code": "mr-IN"}
        )))
        self.assertEqual(await speech.recognize(client, bytes(3200), "mr"), "पाणी नाही")
        self.assertEqual(client.post.await_args.kwargs["data"]["model"], "saaras:v4")

    def test_invalid_frames(self):
        for invalid in (b"", bytes(321), bytes(240002)):
            with self.assertRaises(ValueError):
                speech.audio_file(invalid)


if __name__ == "__main__":
    unittest.main()
