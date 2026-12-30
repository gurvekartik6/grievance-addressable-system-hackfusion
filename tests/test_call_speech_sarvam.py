"""Sarvam-only speech provider tests for the Exotel calling agent."""
import io
import wave
from types import SimpleNamespace
from unittest.mock import AsyncMock

import httpx
import pytest

from backend.app.services import call_speech, calling_agent


def telephone_pcm():
    return b"\x01\x00" * 1600


@pytest.mark.asyncio
async def test_sarvam_stt_uses_saaras_and_regional_language(monkeypatch):
    monkeypatch.setattr(call_speech.settings, "sarvam_api_key", "test-key")
    monkeypatch.setattr(call_speech.settings, "stt_provider", "sarvam")
    monkeypatch.setattr(call_speech, "cooldown_until", 0)
    client = SimpleNamespace(post=AsyncMock(return_value=httpx.Response(
        200, json={"transcript": "  पाणी   येत नाही  "}
    )))

    result = await call_speech.recognize(client, telephone_pcm(), "mr")

    assert result == "पाणी येत नाही"
    args, kwargs = client.post.await_args
    assert args[0] == call_speech.STT_ENDPOINT
    assert kwargs["headers"]["api-subscription-key"] == "test-key"
    assert kwargs["data"] == {
        "model": "saaras:v4", "language_code": "mr-IN", "mode": "transcribe"
    }
    assert kwargs["files"]["file"][2] == "audio/wav"
    wav_bytes = kwargs["files"]["file"][1]
    with wave.open(io.BytesIO(wav_bytes), "rb") as wav:
        assert wav.getframerate() == 16000
        assert wav.getnchannels() == 1
        assert wav.getsampwidth() == 2


@pytest.mark.asyncio
async def test_sarvam_stt_requires_its_own_api_key(monkeypatch):
    monkeypatch.setattr(call_speech.settings, "sarvam_api_key", "")
    monkeypatch.setattr(call_speech.settings, "stt_provider", "groq")
    client = SimpleNamespace(post=AsyncMock())

    with pytest.raises(call_speech.SpeechUnavailable):
        await call_speech.recognize(client, telephone_pcm(), "en")
    client.post.assert_not_awaited()


@pytest.mark.asyncio
async def test_sarvam_stt_provider_error_is_safely_reported(monkeypatch):
    monkeypatch.setattr(call_speech.settings, "sarvam_api_key", "test-key")
    monkeypatch.setattr(call_speech.settings, "stt_provider", "sarvam")
    monkeypatch.setattr(call_speech, "cooldown_until", 0)
    client = SimpleNamespace(post=AsyncMock(return_value=httpx.Response(401)))

    with pytest.raises(call_speech.SpeechUnavailable):
        await call_speech.recognize(client, telephone_pcm(), "en")


@pytest.mark.asyncio
async def test_sarvam_tts_failure_does_not_silently_fallback(monkeypatch):
    monkeypatch.setattr(call_speech.settings, "sarvam_api_key", "test-key")
    monkeypatch.setattr(call_speech.settings, "tts_provider", "sarvam")
    monkeypatch.setattr(call_speech, "sarvam_render", AsyncMock(
        side_effect=call_speech.SpeechUnavailable()
    ))
    monkeypatch.setattr(call_speech, "sarvam_retry_after", 0)
    monkeypatch.setattr(call_speech, "sarvam_cache", {})
    monkeypatch.setattr(call_speech, "render", lambda *_: (_ for _ in ()).throw(
        AssertionError("local TTS fallback used")
    ))

    with pytest.raises(call_speech.SpeechUnavailable):
        await call_speech.speak("Public prompt", "mr", fixed=True)



@pytest.mark.parametrize(
    ("configured", "expected"),
    [("bulbulv3", "bulbul:v3"), ("bulbul:v3", "bulbul:v3")],
)
def test_telephone_tts_normalizes_sarvam_model(monkeypatch, configured, expected):
    monkeypatch.setattr(call_speech.settings, "sarvam_tts_model", configured)
    assert call_speech.configured_tts_model() == expected


def test_calling_agent_requires_sarvam_not_groq(monkeypatch):
    monkeypatch.setattr(calling_agent, "cfg", SimpleNamespace(
        exotel_account_sid="account",
        stt_provider="sarvam",
        sarvam_api_key="sarvam-key",
        sarvam_tts_model="bulbulv3",
        sarvam_tts_speaker="shubh",
        tts_provider="sarvam",
        exotel_stream_secret="x" * 40,
        communication_binding_secret="y" * 40,
        isolated_demo_mode=False,
        groq_api_key="",
    ))
    assert calling_agent.ready()
    calling_agent.cfg.sarvam_api_key = ""
    assert not calling_agent.ready()
