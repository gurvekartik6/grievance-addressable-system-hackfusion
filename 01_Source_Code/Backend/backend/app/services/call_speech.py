"""Short telephone utterances only. No transcript, audio or credentials in logs."""
import asyncio
import base64
import logging
import io
import os
from pathlib import Path
import subprocess
import struct
import sys
import time
import wave
from functools import lru_cache
import httpx
from backend.app.core.config import settings
from backend.app.agents.tracing import trace_step

logger = logging.getLogger(__name__)

LANGUAGES = frozenset(('en','hi','mr','gu','te'))
STT_ENDPOINT = 'https://api.sarvam.ai/speech-to-text'
TTS_ENDPOINT = 'https://api.sarvam.ai/text-to-speech'
SARVAM_LANGUAGES = {lang: lang+'-IN' for lang in LANGUAGES}
cooldown_until = 0.0
slots = asyncio.Semaphore(2)


class SpeechUnavailable(Exception):
    pass


def render(text, lang):
    if lang not in LANGUAGES:
        raise ValueError('Unsupported voice')
    try:
        pcm = subprocess.run([sys.executable, str(Path(__file__).with_name('local_voice.py')),lang],
            input=text.encode(), stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
            env={k:os.environ[k] for k in ('PATH','PYTHONPATH','LD_LIBRARY_PATH','LANG') if k in os.environ},
            check=True, timeout=6).stdout
    except (OSError, subprocess.SubprocessError):
        raise SpeechUnavailable('Local voice unavailable') from None
    if not pcm or len(pcm)%2:
        raise SpeechUnavailable('Invalid voice output')
    return pcm


# Caller answers and reference numbers must never enter the prompt cache.
prompt_audio = lru_cache(maxsize=40)(render)


sarvam_cache = {}
sarvam_lock = asyncio.Lock()
sarvam_retry_after = 0.0


def configured_tts_model():
    """Normalize the legacy environment spelling used by the browser voice API."""
    model = settings.sarvam_tts_model.strip()
    return "bulbul:v3" if model.lower() == "bulbulv3" else model


async def sarvam_render(text, lang, key, model, speaker):
    if lang not in LANGUAGES or not 0 < len(text) <= 2500:
        raise SpeechUnavailable('Invalid synthesis request')
    try:
        async with asyncio.timeout(8), httpx.AsyncClient(
                timeout=7, follow_redirects=False, trust_env=False) as client:
            response = await client.post(TTS_ENDPOINT,
                headers={'api-subscription-key': key},
                json={'text': text, 'language_code': lang+'-IN',
                      'model': configured_tts_model(), 'speaker': speaker, 'pace': 0.9,
                      'speech_sample_rate': 8000, 'output_audio_codec': 'wav'})
            response.raise_for_status()
            audios = response.json()['audios']
            if not isinstance(audios, list) or len(audios) != 1 or len(audios[0]) > 3000000:
                raise ValueError('Invalid audio response')
            with wave.open(io.BytesIO(base64.b64decode(audios[0], validate=True)), 'rb') as wav:
                if (wav.getnchannels(), wav.getsampwidth(), wav.getframerate(), wav.getcomptype()) != (1, 2, 8000, 'NONE'):
                    raise ValueError('Invalid audio format')
                if not 0 < wav.getnframes() <= 960000:
                    raise ValueError('Invalid audio duration')
                pcm = wav.readframes(wav.getnframes())
                if len(pcm) != wav.getnframes()*2 or not any(pcm):
                    raise ValueError('Invalid audio')
                return pcm
    except (httpx.HTTPError, TimeoutError, ValueError, TypeError, KeyError,
            AttributeError, EOFError, wave.Error):
        raise SpeechUnavailable('Sarvam synthesis unavailable') from None


async def speak(text, lang, *, fixed=False):
    """Synthesize every telephone utterance with the configured Sarvam TTS model."""
    global sarvam_retry_after
    if settings.tts_provider.strip().lower() != "sarvam":
        raise SpeechUnavailable("Sarvam TTS provider is not enabled")
    if not settings.sarvam_api_key:
        raise SpeechUnavailable("Sarvam synthesis is not configured")
    if lang not in LANGUAGES or not 0 < len(text) <= 2500:
        raise SpeechUnavailable("Invalid synthesis request")

    async with slots:
        cache_key = (configured_tts_model(), settings.sarvam_tts_speaker, lang, text)
        async with sarvam_lock:
            if fixed and cache_key in sarvam_cache:
                with trace_step(
                    "call_tts", model=configured_tts_model(), provider="sarvam",
                    rationale="Reused cached fixed public prompt audio.",
                ):
                    return sarvam_cache[cache_key]
            if time.monotonic() < sarvam_retry_after:
                raise SpeechUnavailable("Sarvam synthesis is cooling down")
            try:
                with trace_step(
                    "call_tts", model=configured_tts_model(), provider="sarvam",
                    rationale="Synthesized telephone response using the configured Sarvam TTS model.",
                ):
                    pcm = await sarvam_render(
                        text, lang, settings.sarvam_api_key,
                        configured_tts_model(), settings.sarvam_tts_speaker,
                    )
            except SpeechUnavailable:
                sarvam_retry_after = time.monotonic() + 60
                logger.warning("exotel stage=tts_unavailable provider=sarvam")
                raise
            if fixed:
                if len(sarvam_cache) >= 64:
                    sarvam_cache.pop(next(iter(sarvam_cache)))
                sarvam_cache[cache_key] = pcm
            logger.info("exotel stage=tts provider=sarvam")
            return pcm


def audio_file(pcm):
    """Wrap Exotel 8 kHz mono PCM as 16 kHz WAV for Sarvam speech recognition."""
    if not 0 < len(pcm) <= 240000 or len(pcm)%2:
        raise ValueError('Invalid telephone audio')
    samples = struct.unpack('<' + 'h' * (len(pcm) // 2), pcm)
    # Linear interpolation doubles the sample rate without introducing a
    # discontinuity at frame boundaries. Exotel's source remains 8 kHz.
    upsampled = bytearray()
    for index, sample in enumerate(samples):
        following = samples[index + 1] if index + 1 < len(samples) else sample
        upsampled.extend(struct.pack('<hh', sample, (sample + following) // 2))
    buf = io.BytesIO()
    with wave.open(buf,'wb') as stream:
        stream.setparams((1,2,16000,0,'NONE','not compressed'))
        stream.writeframes(upsampled)
    return buf.getvalue()


async def recognize(client, pcm, lang):
    """Transcribe an 8 kHz telephone utterance using Sarvam STT."""
    global cooldown_until
    key = settings.sarvam_api_key
    if (settings.stt_provider.strip().lower() != "sarvam" or not key
            or lang not in LANGUAGES or time.monotonic() < cooldown_until):
        raise SpeechUnavailable('Sarvam recognition unavailable')
    try:
        async with asyncio.timeout(12):
            response = await client.post(
                STT_ENDPOINT,
                headers={'api-subscription-key': key},
                files={'file': ('speech.wav', audio_file(pcm), 'audio/wav')},
                data={'model': 'saaras:v4', 'language_code': 'unknown',
                      'mode': 'transcribe'},
            )
        if response.status_code == 429:
            delay = response.headers.get('retry-after', '')
            cooldown_until = time.monotonic() + min(
                3600, max(1, int(delay) if delay.isascii() and delay.isdigit() and len(delay) < 7 else 60)
            )
            raise SpeechUnavailable('Sarvam speech rate limited')
        if response.status_code != 200:
            raise SpeechUnavailable('Sarvam recognition unavailable')
        payload = response.json()
        transcript = payload.get('transcript')
        detected = payload.get('language_code')
        if not isinstance(transcript, str) or len(transcript) > 600:
            return ''
        if not isinstance(detected, str):
            logger.warning('exotel stage=stt_language_missing')
            return ''
        detected = detected.strip().lower().replace('_', '-')
        expected = SARVAM_LANGUAGES[lang]
        # Sarvam may return either "mr-IN" or the short language code.
        if detected not in {expected.lower(), lang}:
            logger.info('exotel stage=stt_language_mismatch expected=%s detected=%s',
                        expected, detected[:12])
            return ''
        return ' '.join(transcript.split())
    except (httpx.HTTPError, TimeoutError, ValueError, TypeError, AttributeError, KeyError):
        raise SpeechUnavailable('Sarvam recognition unavailable') from None
