"""Sarvam contract and privacy tests; no network or paid synthesis."""
import asyncio
import base64
import io
import json
import wave
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock

import httpx
import pytest

from backend.app.services import call_speech as speech

PCM = b'\x01\x02' * 160


def encoded_wav(rate=8000, channels=1, width=2, pcm=PCM):
    buf = io.BytesIO()
    with wave.open(buf, 'wb') as wav:
        wav.setparams((channels, width, rate, 0, 'NONE', 'not compressed'))
        wav.writeframes(pcm)
    return base64.b64encode(buf.getvalue()).decode()


def mock_http(monkeypatch, handler):
    original = httpx.AsyncClient
    monkeypatch.setattr(speech.httpx, 'AsyncClient',
                        lambda **kwargs: original(transport=httpx.MockTransport(handler), **kwargs))


@pytest.mark.asyncio
@pytest.mark.parametrize('lang', ['en', 'hi', 'mr', 'gu', 'te'])
async def test_sarvam_language_and_pcm(monkeypatch, lang):
    def handler(request):
        assert str(request.url) == 'https://api.sarvam.ai/text-to-speech'
        assert request.headers['api-subscription-key'] == 'fake-key'
        assert json.loads(request.content) == {
            'text': 'Public prompt', 'language_code': lang+'-IN',
            'model': 'bulbul:v3', 'speaker': 'shubh', 'pace': 0.9,
            'speech_sample_rate': 8000, 'output_audio_codec': 'wav'}
        return httpx.Response(200, json={'audios': [encoded_wav()]})
    mock_http(monkeypatch, handler)
    assert await speech.sarvam_render('Public prompt', lang, 'fake-key', 'bulbul:v3', 'shubh') == PCM


@pytest.mark.asyncio
@pytest.mark.parametrize('status', [401, 429, 500, 503])
async def test_sarvam_http_failure(monkeypatch, status):
    mock_http(monkeypatch, lambda request: httpx.Response(status))
    with pytest.raises(speech.SpeechUnavailable):
        await speech.sarvam_render('Prompt', 'en', 'fake-key', 'bulbul:v3', 'shubh')


@pytest.mark.asyncio
@pytest.mark.parametrize('payload', [
    {}, {'audios': []}, {'audios': ['invalid!']},
    {'audios': [encoded_wav(rate=16000)]},
    {'audios': [encoded_wav(channels=2)]},
    {'audios': [encoded_wav(width=1)]},
    {'audios': [encoded_wav(pcm=b'\x00\x00'*160)]},
])
async def test_sarvam_invalid_audio(monkeypatch, payload):
    mock_http(monkeypatch, lambda request: httpx.Response(200, json=payload))
    with pytest.raises(speech.SpeechUnavailable):
        await speech.sarvam_render('Prompt', 'en', 'fake-key', 'bulbul:v3', 'shubh')


@pytest.mark.asyncio
async def test_sarvam_timeout(monkeypatch):
    def handler(request):
        raise httpx.ReadTimeout('mock timeout', request=request)
    mock_http(monkeypatch, handler)
    with pytest.raises(speech.SpeechUnavailable):
        await speech.sarvam_render('Prompt', 'en', 'fake-key', 'bulbul:v3', 'shubh')


@pytest.fixture
def provider(monkeypatch):
    cfg = SimpleNamespace(tts_provider='sarvam', sarvam_api_key='fake-key',
                          sarvam_tts_model='bulbul:v3', sarvam_tts_speaker='shubh')
    remote = AsyncMock(return_value=PCM)
    local = Mock(return_value=b'local')
    fixed_local = Mock(return_value=b'fixed-local')
    for name, value in [('settings', cfg), ('sarvam_render', remote),
                        ('render', local), ('prompt_audio', fixed_local),
                        ('sarvam_cache', {}), ('sarvam_retry_after', 0.0),
                        ('slots', asyncio.Semaphore(2)), ('sarvam_lock', asyncio.Lock())]:
        monkeypatch.setattr(speech, name, value)
    return cfg, remote, local, fixed_local


@pytest.mark.asyncio
async def test_sarvam_cache_and_language_isolation(provider):
    _, remote, _, _ = provider
    assert await speech.speak('Prompt', 'en', fixed=True) == PCM
    assert await speech.speak('Prompt', 'en', fixed=True) == PCM
    assert await speech.speak('Prompt', 'hi', fixed=True) == PCM
    assert remote.await_count == 2


@pytest.mark.asyncio
async def test_sarvam_dynamic_text_uses_configured_model(provider):
    _, remote, local, _ = provider
    assert await speech.speak('Citizen-specific response', 'en') == PCM
    remote.assert_awaited_once()
    local.assert_not_called()


@pytest.mark.asyncio
async def test_sarvam_failure_does_not_silently_fallback(provider):
    _, remote, local, fixed_local = provider
    remote.side_effect = speech.SpeechUnavailable('mock failure')
    with pytest.raises(speech.SpeechUnavailable):
        await speech.speak('Public prompt', 'en', fixed=True)
    remote.assert_awaited_once()
    local.assert_not_called()
    fixed_local.assert_not_called()
    assert not speech.sarvam_cache


@pytest.mark.asyncio
@pytest.mark.parametrize('mode,key', [('espeak', 'fake-key'), ('sarvam', '')])
async def test_sarvam_disabled_or_missing_key(provider, mode, key):
    cfg, remote, _, fixed_local = provider
    cfg.tts_provider, cfg.sarvam_api_key = mode, key
    with pytest.raises(speech.SpeechUnavailable):
        await speech.speak('Prompt', 'en', fixed=True)
    remote.assert_not_awaited()
    fixed_local.assert_not_called()

