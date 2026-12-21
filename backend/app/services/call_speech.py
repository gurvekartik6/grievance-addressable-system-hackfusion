"""Short telephone utterances only. No transcript, audio or credentials in logs."""
import asyncio
import io
import os
from pathlib import Path
import subprocess
import sys
import time
import wave
from functools import lru_cache
import httpx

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


async def speak(text, lang, *, fixed=False):
    async with slots:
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
