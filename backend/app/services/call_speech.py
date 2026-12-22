"""Short telephone utterances only. No transcript, audio or credentials in logs."""
import asyncio
import base64
import logging
import io
import os
from pathlib import Path
import subprocess
import sys
import time
import wave
from functools import lru_cache
import httpx
from backend.app.core.config import settings
from backend.app.agents.tracing import trace_step

logger = logging.getLogger(__name__)

LANGUAGES = frozenset(('en','hi','mr','gu','te'))
ENDPOINT = 'https://api.groq.com/openai/v1/audio/transcriptions'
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


async def sarvam_render(text, lang, key, model, speaker):
    if lang not in LANGUAGES or not 0 < len(text) <= 2500:
        raise SpeechUnavailable('Invalid synthesis request')
    try:
        async with asyncio.timeout(8), httpx.AsyncClient(
                timeout=7, follow_redirects=False, trust_env=False) as client:
            response = await client.post('https://api.sarvam.ai/text-to-speech',
                headers={'api-subscription-key': key},
                json={'text': text, 'language_code': lang+'-IN',
                      'model': model, 'speaker': speaker, 'pace': 0.9,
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
    global sarvam_retry_after
    async with slots:
        # Only public, fixed prompts may leave the service for neural synthesis.
        # Dynamic citizen answers and tracking references remain local.
        if fixed and settings.tts_provider == 'sarvam' and settings.sarvam_api_key:
            cache_key = (settings.sarvam_tts_model, settings.sarvam_tts_speaker, lang, text)
            async with sarvam_lock:
                if cache_key in sarvam_cache:
                    with trace_step('call_tts',model=settings.sarvam_tts_model,provider='sarvam',rationale='Reused cached fixed prompt audio; no provider request.'):
                        return sarvam_cache[cache_key]
                if time.monotonic() >= sarvam_retry_after:
                    try:
                        with trace_step('call_tts',model=settings.sarvam_tts_model,provider='sarvam',rationale='Requested neural synthesis for a fixed public prompt.'):
                            pcm = await sarvam_render(text, lang, settings.sarvam_api_key,
                                                      settings.sarvam_tts_model, settings.sarvam_tts_speaker)
                        if len(sarvam_cache) >= 64:
                            sarvam_cache.pop(next(iter(sarvam_cache)))
                        sarvam_cache[cache_key] = pcm
                        logger.info('exotel stage=tts provider=sarvam')
                        return pcm
                    except SpeechUnavailable:
                        sarvam_retry_after = time.monotonic() + 60
                        logger.warning('exotel stage=tts_fallback provider=sarvam')
        with trace_step('call_tts',model='local_voice',provider='local',rationale='Local synthesis path; dynamic citizen content stays local.'):
            return await asyncio.to_thread(prompt_audio if fixed else render, text, lang)


def audio_file(pcm):
    if not 0 < len(pcm) <= 240000 or len(pcm)%2:
        raise ValueError('Invalid telephone audio')
    buf = io.BytesIO()
    with wave.open(buf,'wb') as stream:
        stream.setparams((1,2,8000,0,'NONE','not compressed'))
        stream.writeframes(pcm)
    return buf.getvalue()


async def recognize(client, pcm, lang, key, model):
    global cooldown_until
    if not key or lang not in LANGUAGES or time.monotonic()<cooldown_until:
        raise SpeechUnavailable('Recognition unavailable')
    try:
        async with asyncio.timeout(12):
            response = await client.post(ENDPOINT, headers={'Authorization':'Bearer '+key},
                files={'file':('speech.wav',audio_file(pcm),'audio/wav')},
                data={'model':model,'language':lang,'temperature':'0','response_format':'json'})
        if response.status_code==429:
            delay=response.headers.get('retry-after','')
            cooldown_until=time.monotonic()+min(3600,max(1,int(delay) if delay.isascii() and delay.isdigit() and len(delay)<7 else 60))
            raise SpeechUnavailable('Speech rate limited')
        if response.status_code!=200:
            raise SpeechUnavailable('Recognition unavailable')
        text=response.json().get('text')
        if not isinstance(text,str) or len(text)>600:
            return ''
        return ' '.join(text.split())
    except (httpx.HTTPError,TimeoutError,ValueError,AttributeError):
        raise SpeechUnavailable('Recognition unavailable') from None
